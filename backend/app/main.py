"""API FastAPI de segmentation des dégradations routières (étape T2).

Routes :
  GET  /health              état de l'API et du modèle (toujours 200, ``status`` = ok | degraded)
  GET  /model/info          informations du modèle servi (alias : /model/metadata, frontend)
  POST /predict             image + ``task`` -> zones, masque encodé, statistiques, temps
  POST /predict/visualize   même entrée -> image annotée (PNG par défaut, JSON sur demande)

Erreurs (corps ``ErrorResponse`` : ``{code, message, detail}``) :
  400 TASK_NOT_SUPPORTED   task=waste : aucun modèle de déchets, aucune inférence lancée
  400 INVALID_IMAGE        fichier vide ou non décodable comme image
  413 FILE_TOO_LARGE       fichier au-delà de MAX_UPLOAD_MB
  422 VALIDATION_ERROR     paramètre manquant ou hors des valeurs admises
  503 MODEL_NOT_LOADED     modèle absent, refusé (empreinte) ou non chargé

Variables d'environnement propres à l'API (celles du moteur : voir ``config.py``) :
  MAX_UPLOAD_MB   taille maximale d'un fichier envoyé (défaut 15)
  CORS_ORIGINS    origines autorisées, séparées par des virgules (défaut http://localhost:3000)
  MODEL_NAME      nom du modèle exposé (défaut smartmunicipality-roads)
  METRICS_PORT    port interne des métriques, hors de l'API (défaut : désactivé ; monitoring.py)

Le moteur (``inference.py``) est réutilisé tel quel ; ce module ne fait que valider les
entrées, appeler le moteur hors de la boucle asynchrone et mettre en forme les réponses.
PyTorch n'est jamais importé.
"""

import base64
import os
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Literal, Optional

import cv2
import numpy as np
import onnxruntime as ort
from fastapi import Depends, FastAPI, File, Form, Header, Query, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response

from .auth import Authenticator, auth_settings_from_env, principal_dependency
from .config import get_settings
from .db import Persistence, persistence_settings_from_env
from .inference import (
    InvalidImageError,
    ModelNotLoadedError,
    SegmentationEngine,
    colorize,
    decode_image,
    mask_to_base64_png,
)
from .inspections import (
    AnnotationMismatch,
    AnnotationUnavailable,
    build_inspections_router,
    locations_enabled,
    teams_enabled,
)
from .monitoring import Monitoring, MonitoringMiddleware
from .security import security_settings_from_env, validate_security
from .teams import build_teams_router
from .schemas import (
    ErrorResponse,
    HealthResponse,
    ModelMetadataResponse,
    PredictResponse,
    PredictVisualizeResponse,
)

API_VERSION = "1.3.0"  # T2 1.0 ; P1 persistance ; P2 authentification ; P3 agrégations
SUPPORTED_TASKS = ("road",)
OVERLAY_ALPHA = 0.5
READ_CHUNK = 1 << 20

Task = Literal["road", "waste"]


# ----------------------------------------------------------------------------- erreurs
class APIError(Exception):
    """Erreur métier convertie en réponse JSON ``ErrorResponse``."""

    def __init__(self, status_code, code, message, detail=None, headers=None):
        super().__init__(message)
        self.status_code, self.code, self.message, self.detail = (
            status_code,
            code,
            message,
            detail,
        )
        self.headers = headers


def _error_body(code, message, detail=None):
    return ErrorResponse(code=code, message=message, detail=detail).model_dump()


def _error_responses(*codes):
    descriptions = {
        400: "Tâche non prise en charge ou image invalide",
        401: "Authentification requise ou jeton invalide",
        413: "Fichier trop volumineux",
        422: "Paramètres invalides",
        503: "Modèle non chargé",
    }
    return {c: {"model": ErrorResponse, "description": descriptions[c]} for c in codes}


# ----------------------------------------------------------------------------- utilitaires
def _env_int(name, default):
    return int(os.environ.get(name, str(default)))


def _model_version(info):
    sha = info.get("onnx_sha256") or ""
    return f"{info.get('model_id') or 'model'}-{info.get('variant')}-{sha[:8]}"


def _execution_provider(engine):
    if engine is None or not engine.is_loaded:
        return None
    return engine.model_info().get("provider")


def _require_loaded(engine):
    if engine is None or not engine.is_loaded:
        reason = getattr(engine, "load_error", None) or "modèle non chargé"
        raise APIError(
            503,
            "MODEL_NOT_LOADED",
            "Le modèle n'est pas disponible.",
            {"reason": reason},
        )


async def _read_upload(file, limit):
    """Lit le fichier par blocs et s'arrête dès que la limite est dépassée."""
    chunks, size = [], 0
    while True:
        chunk = await file.read(READ_CHUNK)
        if not chunk:
            break
        size += len(chunk)
        if size > limit:
            raise APIError(
                413,
                "FILE_TOO_LARGE",
                "Fichier trop volumineux.",
                {"max_bytes": limit},
            )
        chunks.append(chunk)
    return b"".join(chunks)


@dataclass
class Prediction:
    """Résultat du moteur et image décodée (nécessaire à la visualisation)."""

    rgb: np.ndarray
    result: object
    data: bytes = b""  # octets envoyés (persistance des inspections)


def _infer(engine, data):
    """Décodage + inférence (synchrone, exécuté dans un thread)."""
    t0 = time.perf_counter()
    rgb = decode_image(data)
    decode_ms = (time.perf_counter() - t0) * 1000
    result = engine.predict_array(rgb)
    result.timing_ms["decode_ms"] = decode_ms
    result.timing_ms["total_ms"] += decode_ms
    return Prediction(rgb=rgb, result=result, data=data)


def render_overlay(rgb, mask, colors, alpha=OVERLAY_ALPHA):
    """Superpose les classes d'intérêt (fond exclu) à l'image ; renvoie un PNG (octets)."""
    color_mask = colorize(mask, colors)
    fg = mask > 0
    out = rgb.copy()
    blend = rgb.astype(np.float32) * (1 - alpha) + color_mask.astype(np.float32) * alpha
    out[fg] = blend[fg].round().astype(np.uint8)
    ok, buf = cv2.imencode(".png", cv2.cvtColor(out, cv2.COLOR_RGB2BGR))
    if not ok:
        raise RuntimeError("encodage PNG impossible")
    return buf.tobytes()


def render_stored_annotation(engine, image_bytes, mask_png, classes):
    """Image annotée d'une inspection ENREGISTRÉE : image décodée comme à l'inférence
    (orientation EXIF appliquée) + masque stocké ; aucune nouvelle inférence.

    La palette est celle du modèle chargé, utilisée seulement si ses classes sont exactement
    celles de l'inspection (sinon les couleurs ne correspondraient pas aux indices).
    """
    if engine is None or not getattr(engine, "is_loaded", False):
        raise AnnotationUnavailable("moteur d'inférence non chargé (palette inconnue)")
    if list(engine.classes) != list(classes):
        raise AnnotationUnavailable(
            "inspection produite par un modèle aux classes différentes"
        )
    rgb = decode_image(image_bytes)
    mask = cv2.imdecode(np.frombuffer(mask_png, np.uint8), cv2.IMREAD_UNCHANGED)
    if mask is None or mask.ndim != 2:
        raise AnnotationMismatch("masque illisible ou non mono-canal")
    if mask.shape != rgb.shape[:2]:
        raise AnnotationMismatch(
            f"masque {mask.shape[1]}x{mask.shape[0]} ≠ image {rgb.shape[1]}x{rgb.shape[0]}"
        )
    if int(mask.max(initial=0)) >= len(classes):
        raise AnnotationMismatch("indice de classe hors palette")
    return render_overlay(rgb, mask, engine.colors)


def build_predict_payload(result, classes):
    """PredictionResult -> dictionnaire conforme à ``PredictResponse``."""
    t = result.timing_ms
    mask_h, mask_w = result.mask.shape[:2]
    return {
        "task": "road",
        "detections": [
            {
                "class_id": r["class_id"],
                "class_name": r["class_name"],
                "confidence": r["confidence"],
                "bbox": r["bbox"],
                "mask": r["polygon"],
                "area_ratio": r["area_ratio"],
            }
            for r in result.regions
        ],
        "image_width": result.image_width,
        "image_height": result.image_height,
        "inference_ms": t["inference_ms"],
        "server_ms": t["total_ms"],
        "model_version": _model_version(result.model),
        "class_stats": result.class_stats,
        "mask": {
            "encoding": "png_base64",
            "width": mask_w,
            "height": mask_h,
            "data": mask_to_base64_png(result.mask),
            "classes": list(classes),
        },
        "timing_ms": {
            k: t[k]
            for k in (
                "decode_ms",
                "preprocess_ms",
                "inference_ms",
                "postprocess_ms",
                "total_ms",
            )
        },
    }


# ----------------------------------------------------------------------------- application
_FROM_ENV = object()


def create_app(
    engine=None,
    max_upload_bytes=None,
    load_on_startup=True,
    persistence=_FROM_ENV,
    auth=None,
    security=None,
):
    """Construit l'application.

    ``engine`` permet d'injecter un moteur (tests) ; sinon le moteur est construit au
    démarrage à partir de l'environnement. Un échec de chargement laisse l'API en mode
    dégradé (``/health`` le signale, les prédictions répondent 503) au lieu d'empêcher
    le démarrage.

    ``persistence`` : objet ``Persistence`` (tests), ``None`` (désactivée) ou, par défaut,
    configuration lue dans l'environnement (DATABASE_URL + STORAGE_DIR, voir ``db.py``).
    ``auth`` : ``Authenticator`` (tests) ou, par défaut, configuration de l'environnement
    (AUTH_MODE, SUPABASE_URL, voir ``auth.py``) ; protège les routes ``/inspections``.
    ``security`` : ``SecuritySettings`` (tests) ou configuration de l'environnement (APP_ENV,
    PUBLIC_PREDICT, CORS_ORIGINS, voir ``security.py``). Une configuration de production
    dangereuse lève ``InsecureConfiguration`` : l'application ne démarre pas.
    """
    limit = max_upload_bytes or _env_int("MAX_UPLOAD_MB", 15) * 1024 * 1024
    security = security or security_settings_from_env()
    auth = auth or Authenticator(auth_settings_from_env())
    validate_security(security, auth.settings)
    origins = list(security.cors_origins)
    monitoring = Monitoring()
    model_name = os.environ.get("MODEL_NAME", "smartmunicipality-roads")

    @asynccontextmanager
    async def lifespan(app):
        app.state.started_at = time.monotonic()
        if app.state.engine is None and load_on_startup:
            eng = SegmentationEngine(get_settings())
            try:
                await run_in_threadpool(eng.load)
            except ModelNotLoadedError:
                pass  # état dégradé : eng.load_error est exposé par /health
            app.state.engine = eng
        if app.state.persistence is None and persistence_config is not None:
            try:
                app.state.persistence = await run_in_threadpool(
                    Persistence(persistence_config).init
                )
            except Exception as e:  # base injoignable, dossier non inscriptible…
                app.state.persistence_error = f"{type(e).__name__}: {e}"
        elif app.state.persistence is not None:
            await run_in_threadpool(app.state.persistence.init)
        monitoring.model_loaded.set_function(
            lambda: bool(getattr(app.state.engine, "is_loaded", False))
        )
        monitoring.start_server()
        yield
        monitoring.stop_server()
        if app.state.persistence is not None:
            app.state.persistence.dispose()

    app = FastAPI(
        title="SmartMunicipality-AI — API de segmentation routière",
        version=API_VERSION,
        description=(
            "Segmentation sémantique des fissures et nids-de-poule (Pothole Mix v2, "
            "R1 U-Net/ResNet-34 servi en ONNX). La tâche `waste` n'est pas disponible."
        ),
        lifespan=lifespan,
    )
    app.state.engine = engine
    app.state.started_at = time.monotonic()
    if persistence is _FROM_ENV:
        persistence_config, app.state.persistence = (
            persistence_settings_from_env(),
            None,
        )
    else:
        persistence_config, app.state.persistence = None, persistence
    app.state.persistence_error = None
    app.state.auth = auth
    app.state.security = security
    app.state.monitoring = monitoring
    current_principal = principal_dependency(APIError)

    async def predict_access(
        request: Request,
        authorization: Optional[str] = Header(None, include_in_schema=False),
    ):
        """/predict* : jeton exigé sauf si PUBLIC_PREDICT (défaut hors production)."""
        if not app.state.security.public_predict:
            current_principal(request, authorization)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_methods=["GET", "POST", "PATCH", "PUT"],
        allow_headers=["*"],
        expose_headers=[
            "X-Inference-Ms",
            "X-Total-Ms",
            "X-Model-Version",
            "X-Regions-Count",
            "X-Image-Width",
            "X-Image-Height",
        ],
    )
    # ajouté en dernier, donc le plus externe : compte aussi les réponses du CORS
    app.add_middleware(MonitoringMiddleware, monitoring=monitoring)

    @app.exception_handler(APIError)
    async def _api_error(request: Request, exc: APIError):
        request.state.error_code = exc.code
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_body(exc.code, exc.message, exc.detail),
            headers=exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_error(request: Request, exc: RequestValidationError):
        request.state.error_code = "VALIDATION_ERROR"
        return JSONResponse(
            status_code=422,
            content=_error_body(
                "VALIDATION_ERROR",
                "Paramètres de requête invalides.",
                {"errors": jsonable_encoder(exc.errors())},
            ),
        )

    async def run_prediction(file, task):
        """Chemin commun à /predict et /predict/visualize."""
        if task not in SUPPORTED_TASKS:
            raise APIError(
                400,
                "TASK_NOT_SUPPORTED",
                f"La tâche '{task}' n'est pas disponible : seul 'road' est servi.",
                {"task": task, "supported": list(SUPPORTED_TASKS)},
            )
        eng = app.state.engine
        _require_loaded(eng)
        data = await _read_upload(file, limit)
        try:
            pred = await run_in_threadpool(_infer, eng, data)
        except InvalidImageError as e:
            raise APIError(400, "INVALID_IMAGE", "Image invalide.", {"reason": str(e)})
        except ModelNotLoadedError as e:
            raise APIError(
                503,
                "MODEL_NOT_LOADED",
                "Le modèle n'est pas disponible.",
                {"reason": str(e)},
            )
        monitoring.prediction(pred.rgb, pred.result, _model_version(pred.result.model))
        return pred

    @app.get("/health", response_model=HealthResponse, tags=["système"])
    async def health():
        eng = app.state.engine
        persistence_state = app.state.persistence
        loaded = bool(eng is not None and eng.is_loaded)
        return HealthResponse(
            status="ok" if loaded else "degraded",
            model_loaded=loaded,
            gpu_available="CUDAExecutionProvider" in ort.get_available_providers(),
            execution_provider=_execution_provider(eng),
            version=API_VERSION,
            model_version=_model_version(eng.model_info()) if loaded else None,
            uptime_seconds=time.monotonic() - app.state.started_at,
            load_error=(
                None
                if loaded
                else getattr(eng, "load_error", None) or "modèle non chargé"
            ),
            environment=app.state.security.environment,
            auth_mode=app.state.auth.settings.mode,
            public_predict=app.state.security.public_predict,
            persistence=(
                "enabled"
                if persistence_state is not None
                else "unavailable" if app.state.persistence_error else "disabled"
            ),
            schema_version=getattr(persistence_state, "schema_version", None),
            features={
                "road_segmentation": loaded,
                # registre des tâches : « waste » n'y figurera qu'avec un vrai modèle servi
                "waste_detection": "waste" in SUPPORTED_TASKS and loaded,
                "gps_locations": bool(persistence_state)
                and locations_enabled(persistence_state),
                "teams": bool(persistence_state) and teams_enabled(persistence_state),
                "annotated_images": persistence_state is not None and loaded,
            },
        )

    @app.get(
        "/model/info",
        response_model=ModelMetadataResponse,
        responses=_error_responses(503),
        tags=["modèle"],
    )
    @app.get(
        "/model/metadata",
        response_model=ModelMetadataResponse,
        responses=_error_responses(503),
        tags=["modèle"],
        summary="Model Metadata (alias de /model/info, utilisé par le frontend)",
    )
    async def model_info():
        eng = app.state.engine
        _require_loaded(eng)
        info = eng.model_info()
        metrics = {}
        if info.get("val_miou_fg") is not None:
            metrics["val_miou_fg"] = float(info["val_miou_fg"])
        return ModelMetadataResponse(
            name=model_name,
            version=_model_version(info),
            framework="onnxruntime",
            task="road",
            segmentation="semantic",
            architecture=info.get("architecture"),
            variant=info["variant"],
            classes=info["classes"],
            colors=dict(zip(info["classes"], info["colors"])),
            input_size=info["input_size"],
            metrics=metrics,
            onnx_file=info["onnx_file"],
            onnx_sha256=info["onnx_sha256"],
            opset=info.get("opset"),
            mlflow_run_id=info.get("mlflow_run_id"),
            execution_provider=info.get("provider"),
        )

    @app.post(
        "/predict",
        response_model=PredictResponse,
        responses=_error_responses(400, 401, 413, 422, 503),
        tags=["prédiction"],
        dependencies=[Depends(predict_access)],
    )
    async def predict(
        file: UploadFile = File(..., description="Image (JPEG, PNG…)"),
        task: Task = Form("road", description="road (servi) | waste (refusé : 400)"),
    ):
        pred = await run_prediction(file, task)
        return build_predict_payload(pred.result, app.state.engine.classes)

    @app.post(
        "/predict/visualize",
        responses={
            200: {
                "content": {
                    "image/png": {},
                    "application/json": {
                        "schema": {
                            "$ref": "#/components/schemas/PredictVisualizeResponse"
                        }
                    },
                },
                "description": "Image annotée PNG (défaut) ou JSON (`annotated_image` base64)",
            },
            **_error_responses(400, 401, 413, 422, 503),
        },
        response_model=PredictVisualizeResponse,
        tags=["prédiction"],
        dependencies=[Depends(predict_access)],
    )
    async def predict_visualize(
        file: UploadFile = File(..., description="Image (JPEG, PNG…)"),
        task: Task = Form("road", description="road (servi) | waste (refusé : 400)"),
        response_format: Literal["png", "json"] = Query(
            "png",
            description="png : image seule ; json : réponse /predict + annotated_image",
        ),
    ):
        pred = await run_prediction(file, task)
        eng = app.state.engine
        res = pred.result
        png = await run_in_threadpool(render_overlay, pred.rgb, res.mask, eng.colors)
        if response_format == "json":
            payload = build_predict_payload(res, eng.classes)
            payload["annotated_image"] = base64.b64encode(png).decode("ascii")
            return PredictVisualizeResponse(**payload)
        headers = {
            "X-Inference-Ms": f"{res.timing_ms['inference_ms']:.1f}",
            "X-Total-Ms": f"{res.timing_ms['total_ms']:.1f}",
            "X-Model-Version": _model_version(res.model),
            "X-Regions-Count": str(len(res.regions)),
            "X-Image-Width": str(res.image_width),
            "X-Image-Height": str(res.image_height),
            "Cache-Control": "no-store",
            "Content-Disposition": 'inline; filename="prediction.png"',
        }
        return Response(content=png, media_type="image/png", headers=headers)

    app.include_router(
        build_inspections_router(
            APIError,
            run_prediction,
            _model_version,
            annotate=lambda request, image, mask, classes: render_stored_annotation(
                getattr(request.app.state, "engine", None), image, mask, classes
            ),
        )
    )
    app.include_router(build_teams_router(APIError))

    return app


app = create_app()
