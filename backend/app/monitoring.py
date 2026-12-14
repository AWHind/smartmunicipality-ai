"""Surveillance de l'API : journaux JSON et métriques Prometheus.

Journaux (une ligne JSON par événement, sortie standard) : ``prediction`` et ``error``. Seuls les
champs construits ici sont écrits : jamais d'image, de nom de fichier, de position GPS, d'identité,
d'adresse IP, de jeton, d'URL réelle (la route est son modèle : ``/inspections/{inspection_id}``)
ni de texte d'exception. Le journal d'accès d'Uvicorn, qui écrit IP et URL complète
(``?q=<nom de fichier>``), est remplacé par ces événements.

Métriques : exposées par un serveur HTTP SÉPARÉ, désactivé par défaut. Elles ne sont jamais une
route de l'API, car le frontend relaie toutes les routes de l'API vers l'extérieur.

Variables d'environnement :
  METRICS_PORT   port du serveur de métriques (vide ou 0 = désactivé, défaut)
  METRICS_HOST   adresse d'écoute (défaut 127.0.0.1)

La surveillance ne modifie aucune réponse et son échec n'interrompt jamais une requête.
"""

import contextvars
import json
import logging
import os
import sys
import time
import traceback
import uuid
from datetime import datetime, timezone

from prometheus_client import (
    CollectorRegistry,
    Counter,
    Gauge,
    Histogram,
    start_http_server,
)

logger = logging.getLogger("smartmunicipality.api")
request_id = contextvars.ContextVar("request_id", default=None)

LATENCY_BUCKETS = (0.005, 0.025, 0.1, 0.25, 0.5, 1, 2, 5, 10, 30, 60)
RATIO_BUCKETS = (0, 0.001, 0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1)
CONFIDENCE_BUCKETS = (0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 1)
CLIENT_CLOSED = 499  # client parti avant la réponse (convention nginx)
# codes d'erreur de l'inférence (main.py) ; HTTP_500 : exception imprévue
INFERENCE_ERRORS = (
    "FILE_TOO_LARGE",
    "HTTP_500",
    "INVALID_IMAGE",
    "MODEL_NOT_LOADED",
    "TASK_NOT_SUPPORTED",
    "VALIDATION_ERROR",
)


# ----------------------------------------------------------------------------- journaux
class JsonFormatter(logging.Formatter):
    """Événement + champs explicites. Le texte des exceptions n'est jamais écrit."""

    def format(self, record):
        entry = {
            "timestamp": datetime.fromtimestamp(record.created, timezone.utc).isoformat(
                timespec="milliseconds"
            ),
            "level": record.levelname.lower(),
            "event": record.getMessage(),
            "request_id": request_id.get(),
        }
        return json.dumps(entry | getattr(record, "fields", {}), ensure_ascii=False)


def strip_exception_values(record):
    """Filtre : garde le type et les lignes de code d'une erreur, pas son message.

    Le message peut contenir des données (SQLAlchemy y écrit les valeurs de la requête).
    """
    if record.exc_info and record.exc_info[0] is not None:
        kind, _, tb = record.exc_info
        record.exc_text = "".join(traceback.format_tb(tb)) + kind.__name__
        record.exc_info = None
    return True


def configure_logging():
    """Idempotent : l'application est construite plusieurs fois dans les tests."""
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(JsonFormatter())
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False
        logging.getLogger("uvicorn.error").addFilter(strip_exception_values)
    logging.getLogger("uvicorn.access").disabled = True


def log_event(level, event, **fields):
    logger.log(level, event, extra={"fields": fields})


# ----------------------------------------------------------------------------- métriques
class Monitoring:
    """Métriques d'une application (registre propre) et journalisation des événements."""

    def __init__(self):
        configure_logging()
        self.registry = registry = CollectorRegistry()
        self._server = None

        def make(kind, name, doc, labels=(), **kwargs):
            return kind(f"sm_{name}", doc, labels, registry=registry, **kwargs)

        self.requests = make(
            Counter, "http_requests", "Requêtes HTTP", ("method", "route", "status")
        )
        self.duration = make(
            Histogram,
            "http_request_duration_seconds",
            "Durée des requêtes HTTP",
            ("method", "route"),
            buckets=LATENCY_BUCKETS,
        )
        self.errors = make(Counter, "errors", "Erreurs par code", ("code",))
        self.predictions = make(
            Counter, "predictions", "Prédictions réussies", ("model_version",)
        )
        self.stages = make(
            Histogram,
            "prediction_duration_seconds",
            "Durée d'une prédiction par étape",
            ("stage",),
            buckets=LATENCY_BUCKETS,
        )
        self.regions = make(
            Counter, "detected_regions", "Zones détectées", ("class_name",)
        )
        self.images_with = make(
            Counter,
            "images_with_class",
            "Images où la classe apparaît",
            ("class_name",),
        )
        self.ratio = make(
            Histogram,
            "class_pixel_ratio",
            "Part de l'image occupée par la classe",
            ("class_name",),
            buckets=RATIO_BUCKETS,
        )
        self.confidence = make(
            Histogram,
            "region_confidence",
            "Confiance moyenne des zones détectées",
            ("class_name",),
            buckets=CONFIDENCE_BUCKETS,
        )
        self.model_loaded = make(Gauge, "model_loaded", "1 si le modèle est chargé")

    # -- séries initiales
    def initialize(self, app):
        """Crée les séries à zéro au démarrage, sans compter aucun événement.

        Une série n'existe sinon qu'à son premier événement, que Prometheus (``increase``,
        ``rate``) ne peut pas compter : la première erreur échapperait aux alertes.
        """
        try:
            self._initialize(app)
        except Exception as e:  # jamais au détriment du démarrage
            log_event(logging.ERROR, "monitoring_failed", error=type(e).__name__)

    def _initialize(self, app):
        from .main import _model_version  # ici seulement : main importe ce module

        for route, operations in app.openapi()["paths"].items():
            for method, operation in operations.items():
                self.duration.labels(method.upper(), route)
                for status in {*operation["responses"], "500"}:
                    self.requests.labels(method.upper(), route, status)
        for code in INFERENCE_ERRORS:
            self.errors.labels(code)
        engine = app.state.engine
        if not getattr(engine, "is_loaded", False):
            return
        info = engine.model_info()
        self.predictions.labels(_model_version(info))
        for name in info["classes"][1:]:  # 0 = fond
            for metric in (self.regions, self.images_with, self.ratio, self.confidence):
                metric.labels(name)

    # -- serveur de métriques
    def start_server(self, env=None):
        """Démarre le port interne si METRICS_PORT est défini -> port, ou None."""
        env = os.environ if env is None else env
        if env.get("METRICS_PORT", "") in ("", "0"):
            return None
        host = env.get("METRICS_HOST") or "127.0.0.1"
        try:
            port = int(env["METRICS_PORT"])
            self._server = start_http_server(port, host, self.registry)
        except (OSError, OverflowError, ValueError) as e:  # occupé ou invalide
            log_event(logging.ERROR, "metrics_server_failed", error=type(e).__name__)
            return None
        log_event(logging.INFO, "metrics_server_started", port=port)
        return port

    def stop_server(self):
        if self._server:
            server, thread = self._server
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)
            self._server = None

    # -- événements
    def prediction(self, rgb, result, model_version):
        """Une prédiction réussie. ``rgb`` ne sert qu'à deux moyennes globales (drift)."""
        try:
            self._prediction(rgb, result, model_version)
        except Exception as e:  # jamais au détriment de la réponse
            log_event(logging.ERROR, "monitoring_failed", error=type(e).__name__)

    def _prediction(self, rgb, result, model_version):
        self.predictions.labels(model_version).inc()
        timing = {k: float(v) for k, v in result.timing_ms.items()}
        for key, ms in timing.items():
            self.stages.labels(key.removesuffix("_ms")).observe(ms / 1000)
        classes = {}
        for stat in result.class_stats:
            name, ratio = stat["class_name"], float(stat["pixel_ratio"])
            found = [r for r in result.regions if r["class_name"] == name]
            classes[name] = {
                "pixel_ratio": round(ratio, 6),
                "mean_confidence": round(float(stat["mean_confidence"]), 4),
                "regions": len(found),
            }
            if stat["class_id"] == 0:  # fond
                continue
            self.ratio.labels(name).observe(ratio)
            self.regions.labels(name).inc(len(found))
            if stat["pixel_count"]:
                self.images_with.labels(name).inc()
            for region in found:
                self.confidence.labels(name).observe(region["confidence"])
        sample = rgb[::8, ::8]  # 1 pixel sur 64 : coût négligeable
        log_event(
            logging.INFO,
            "prediction",
            model_version=model_version,
            image_width=result.image_width,
            image_height=result.image_height,
            brightness=round(float(sample.mean()), 2),
            contrast=round(float(sample.std()), 2),
            timing_ms={k: round(v, 2) for k, v in timing.items()},
            classes=classes,
        )

    def request(self, scope, status, seconds, error=None):
        """Fin d'une requête : compteurs, et un événement ``error`` à partir de 400."""
        route = getattr(scope.get("route"), "path", None) or "unmatched"
        method = scope["method"] if scope["method"] in METHODS else "OTHER"
        self.requests.labels(method, route, str(status)).inc()
        self.duration.labels(method, route).observe(seconds)
        if status < 400:
            return
        code = scope.get("state", {}).get("error_code") or f"HTTP_{status}"
        self.errors.labels(code).inc()
        log_event(
            logging.ERROR if status >= 500 else logging.WARNING,
            "error",
            method=method,
            route=route,
            status=status,
            code=code,
            duration_ms=round(seconds * 1000, 2),
            **({"exception": error} if error else {}),
        )


METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"}


class MonitoringMiddleware:
    """Middleware ASGI pur : observe le statut et la durée, ne touche ni corps ni en-têtes."""

    def __init__(self, app, monitoring):
        self.app, self.monitoring = app, monitoring

    async def __call__(self, scope, receive, send):
        if scope["type"] == "lifespan":

            async def started(message):
                if message["type"] == "lifespan.startup.complete":  # moteur chargé
                    self.monitoring.initialize(scope["app"])
                await send(message)

            await self.app(scope, receive, started)
            return
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        status, error = CLIENT_CLOSED, None
        start, token = time.perf_counter(), request_id.set(uuid.uuid4().hex)

        async def observe(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, observe)
        except Exception as e:
            status, error = 500, type(e).__name__
            raise
        finally:
            self.monitoring.request(
                scope, status, time.perf_counter() - start, error=error
            )
            request_id.reset(token)
