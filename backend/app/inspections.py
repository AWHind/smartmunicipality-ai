"""Routes persistantes ``/inspections`` (P1).

Une inspection est l'analyse RÉELLE d'une image par le modèle servi : elle est produite par le
même chemin d'inférence que ``POST /predict`` (fonction injectée par ``main.create_app``), puis
enregistrée (image et masque dans STORAGE_DIR, régions et statistiques en base).

Déduplication : une image est identifiée par le SHA256 de ses octets. Si la même image a déjà
été analysée par le même modèle (SHA256 ONNX) avec les mêmes paramètres de post-traitement,
l'inspection existante est renvoyée telle quelle (``deduplicated: true``, HTTP 200) : aucune
ligne ni aucun fichier n'est modifié. Sinon une nouvelle inspection est créée (HTTP 201) ; le
fichier image déjà stocké est réutilisé, jamais réécrit.

Statut, sévérité et notes ne changent que par ``PATCH`` (saisie manuelle), et chaque changement
est historisé. La sévérité n'est jamais déduite du modèle.

Propriété (P2) : toutes les routes exigent un appelant authentifié (``auth.py``) et TOUTES les
requêtes SQL sont filtrées sur ``Inspection.created_by == <sub du jeton>``. Une inspection d'un
autre utilisateur (ou sans propriétaire, créée avant P2) répond 404, comme une inspection
inexistante. La déduplication est limitée aux inspections du même propriétaire : une image déjà
envoyée par un autre utilisateur ne donne jamais accès à son inspection ; seul le FICHIER image,
identifié par son contenu, est partagé dans le stockage, sans aucune donnée personnelle.

P3 : position GPS (``store_gps``) et agrégations ``/inspections/stats``, ``/trends`` et
``/locations``, toutes calculées en SQL sur les seules inspections de l'appelant. Une position
n'est enregistrée que si l'utilisateur le demande ET que l'image contient un GPS EXIF valide ;
elle n'est jamais estimée. Base en version 2 : positions indisponibles, le reste fonctionne.
"""

import hashlib
import io
import json
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Literal, Optional

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse, Response
from PIL import Image as PILImage
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from .auth import Principal, principal_dependency
from .db_models import (
    SEVERITIES,
    STATUSES,
    ClassStat,
    Image,
    Inspection,
    InspectionAssignment,
    InspectionLocation,
    ModelVersion,
    Region,
    StatusChange,
)
from .gps import read_exif_gps
from .privacy import strip_gps
from .severity import LEVELS, factors_from, suggest_severity
from .teams import current_assignments, teams_available
from .inference import mask_to_png
from .inspection_schemas import (
    InspectionCreated,
    InspectionDetail,
    InspectionLocations,
    InspectionPage,
    InspectionStats,
    InspectionSummary,
    InspectionTrends,
    InspectionUpdate,
)
from .schemas import ErrorResponse
from .storage import StorageError, sha256_bytes

MIME_BY_FORMAT = {
    "JPEG": ("image/jpeg", "jpg"),
    "PNG": ("image/png", "png"),
    "WEBP": ("image/webp", "webp"),
    "BMP": ("image/bmp", "bmp"),
    "TIFF": ("image/tiff", "tif"),
    "GIF": ("image/gif", "gif"),
}
SORTS = {
    "-created_at": (Inspection.created_at.desc(), Inspection.id.desc()),
    "created_at": (Inspection.created_at.asc(), Inspection.id.asc()),
    "-region_count": (Inspection.region_count.desc(), Inspection.id.desc()),
    "region_count": (Inspection.region_count.asc(), Inspection.id.asc()),
}


def _aware(dt):
    """SQLite rend des dates naïves : elles sont stockées en UTC."""
    return dt if dt is None or dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _utc(dt):
    """Borne de filtre en UTC (une date sans fuseau est supposée UTC)."""
    return (
        dt.replace(tzinfo=timezone.utc)
        if dt.tzinfo is None
        else dt.astimezone(timezone.utc)
    )


def _image_format(data):
    try:
        with PILImage.open(io.BytesIO(data)) as im:
            return MIME_BY_FORMAT.get(
                im.format or "", ("application/octet-stream", "bin")
            )
    except Exception:  # déjà validée par le moteur ; repli prudent
        return "application/octet-stream", "bin"


def _params(engine):
    s = engine.settings
    params = {
        "min_region_pixels": s.min_region_pixels,
        "max_regions_per_class": s.max_regions_per_class,
        "polygon_epsilon": s.polygon_epsilon,
        "input_size": engine.input_size,
    }
    key = hashlib.sha256(json.dumps(params, sort_keys=True).encode()).hexdigest()
    return params, key


# ----------------------------------------------------------------------------- persistance
def _get_or_create_model_version(session, info, version):
    mv = session.scalar(
        select(ModelVersion).where(ModelVersion.onnx_sha256 == info["onnx_sha256"])
    )
    if mv is None:
        mv = ModelVersion(
            onnx_sha256=info["onnx_sha256"],
            version=version,
            model_id=info.get("model_id"),
            architecture=info.get("architecture"),
            variant=info.get("variant"),
            onnx_file=info.get("onnx_file"),
            opset=info.get("opset"),
            classes=list(info.get("classes") or []),
            val_miou_fg=info.get("val_miou_fg"),
            mlflow_run_id=info.get("mlflow_run_id"),
        )
        session.add(mv)
        session.flush()
    return mv


def _find_existing(session, owner, image_sha, onnx_sha, params_key):
    """Doublon DU MÊME PROPRIÉTAIRE uniquement."""
    return session.scalar(
        select(Inspection)
        .join(Image, Inspection.image_id == Image.id)
        .join(ModelVersion, Inspection.model_version_id == ModelVersion.id)
        .where(
            Inspection.created_by == owner,
            Image.sha256 == image_sha,
            ModelVersion.onnx_sha256 == onnx_sha,
            Inspection.params_key == params_key,
        )
    )


@dataclass(frozen=True)
class _Upload:
    """Ce qui est déjà écrit dans le stockage pour une prédiction."""

    owner: str
    data: bytes
    filename: Optional[str]
    sha256: str
    mime: str
    image_path: str
    mask_path: str
    mask_sha256: str
    location: Optional[tuple] = None


def locations_enabled(persistence):
    """Positions disponibles seulement à partir du schéma version 3."""
    return getattr(persistence, "schema_version", 0) >= 3


def teams_enabled(persistence):
    """Équipes et affectations disponibles seulement à partir du schéma version 4."""
    return teams_available(persistence)


def persist_prediction(
    persistence, engine, owner, data, filename, result, version, location=None
):
    """Enregistre une prédiction pour ``owner`` ; retourne (id, dédupliquée?).

    ``location`` : (latitude, longitude) GPS EXIF réelle, ou None. Une inspection existante
    (déduplication) est renvoyée telle quelle : sa position n'est pas modifiée.
    """
    if not owner:
        raise ValueError("propriétaire obligatoire")
    info = result.model
    params, params_key = _params(engine)
    # M4 : la copie stockée ne conserve jamais le bloc GPS EXIF (la position, si demandée, est
    # déjà extraite des octets envoyés). Les octets envoyés ne sont pas modifiés.
    data, _gps_stripped = strip_gps(data)
    image_sha = sha256_bytes(data)
    with persistence.sessions() as session:
        existing = _find_existing(
            session, owner, image_sha, info["onnx_sha256"], params_key
        )
        if existing is not None:
            return existing.id, True

    # Fichiers d'abord (adressés par contenu, jamais écrasés) : un échec de la base ensuite
    # ne laisse au pire qu'un fichier orphelin réutilisable, jamais une ligne sans fichier.
    mime, ext = _image_format(data)
    image_path, _, _ = persistence.storage.put("images", data, ext)
    mask_path, mask_sha, _ = persistence.storage.put(
        "masks", mask_to_png(result.mask), "png"
    )
    upload = _Upload(
        owner,
        data,
        filename,
        image_sha,
        mime,
        image_path,
        mask_path,
        mask_sha,
        location if locations_enabled(persistence) else None,
    )

    last_error = None
    for _attempt in range(2):  # une reprise en cas d'insertion concurrente
        with persistence.sessions() as session:
            try:
                inspection_id = _insert_inspection(
                    session, info, version, params, params_key, upload, result
                )
                session.commit()
                return inspection_id, False
            except IntegrityError as e:
                session.rollback()
                last_error = e
                existing = _find_existing(
                    session, owner, image_sha, info["onnx_sha256"], params_key
                )
                if existing is not None:
                    return existing.id, True
    raise last_error


def _insert_inspection(session, info, version, params, params_key, upload, result):
    mv = _get_or_create_model_version(session, info, version)
    image = session.scalar(select(Image).where(Image.sha256 == upload.sha256))
    if image is None:
        image = Image(
            sha256=upload.sha256,
            storage_path=upload.image_path,
            mime_type=upload.mime,
            size_bytes=len(upload.data),
            width=result.image_width,
            height=result.image_height,
        )
        session.add(image)
        session.flush()
    t = result.timing_ms
    inspection = Inspection(
        image_id=image.id,
        model_version_id=mv.id,
        created_by=upload.owner,
        original_filename=upload.filename[:255] if upload.filename else None,
        task="road",
        params=params,
        params_key=params_key,
        region_count=len(result.regions),
        image_width=result.image_width,
        image_height=result.image_height,
        mask_path=upload.mask_path,
        mask_sha256=upload.mask_sha256,
        timing_ms={k: float(v) for k, v in t.items()},
        inference_ms=float(t["inference_ms"]),
        server_ms=float(t["total_ms"]),
        status="new",
    )
    inspection.regions = [
        Region(
            position=i,
            class_id=r["class_id"],
            class_name=r["class_name"],
            confidence=float(r["confidence"]),
            bbox=[float(v) for v in r["bbox"]],
            polygon=[[float(x), float(y)] for x, y in r["polygon"]],
            area_pixels=r.get("area_pixels"),
            area_ratio=float(r["area_ratio"]),
        )
        for i, r in enumerate(result.regions)
    ]
    inspection.class_stats = [
        ClassStat(
            class_id=s["class_id"],
            class_name=s["class_name"],
            pixel_count=int(s["pixel_count"]),
            pixel_ratio=float(s["pixel_ratio"]),
            mean_confidence=float(s["mean_confidence"]),
        )
        for s in result.class_stats
    ]
    session.add(inspection)
    session.flush()
    if upload.location is not None:
        lat, lon = upload.location
        session.add(
            InspectionLocation(
                inspection_id=inspection.id, latitude=lat, longitude=lon, source="exif"
            )
        )
        session.flush()
    return inspection.id


def _regions_by_class(session, ids):
    counts = {i: {} for i in ids}
    if not ids:
        return counts
    rows = session.execute(
        select(Region.inspection_id, Region.class_name, func.count())
        .where(Region.inspection_id.in_(ids))
        .group_by(Region.inspection_id, Region.class_name)
    )
    for inspection_id, name, n in rows:
        counts[inspection_id][name] = n
    return counts


def _located_ids(session, persistence, ids):
    if not ids or not locations_enabled(persistence):
        return set()
    return set(
        session.scalars(
            select(InspectionLocation.inspection_id).where(
                InspectionLocation.inspection_id.in_(ids)
            )
        )
    )


def _suggested_levels(session, scope):
    """Niveau de sévérité SUGGÉRÉ par inspection, en 2 requêtes groupées.

    ``scope`` : condition SQLAlchemy sur ``Inspection`` (ids d'une page, ou propriétaire).
    """
    factors = {}
    for ins_id, name, ratio in session.execute(
        select(ClassStat.inspection_id, ClassStat.class_name, ClassStat.pixel_ratio)
        .join(Inspection, ClassStat.inspection_id == Inspection.id)
        .where(scope, ClassStat.class_name.in_(("crack", "pothole")))
    ):
        factors.setdefault(ins_id, {"_conf_sum": 0.0, "_n": 0})[
            f"{name}_pixel_ratio"
        ] = ratio
    for ins_id, name, n, largest, conf_sum in session.execute(
        select(
            Region.inspection_id,
            Region.class_name,
            func.count(Region.id),
            func.max(Region.area_ratio),
            func.sum(Region.confidence),
        )
        .join(Inspection, Region.inspection_id == Inspection.id)
        .where(scope)
        .group_by(Region.inspection_id, Region.class_name)
    ):
        f = factors.setdefault(ins_id, {"_conf_sum": 0.0, "_n": 0})
        f[f"{name}_regions"] = n
        if name == "pothole":
            f["largest_pothole_area_ratio"] = largest
        f["_conf_sum"] += float(conf_sum or 0.0)
        f["_n"] += n
    levels = {}
    for ins_id, f in factors.items():
        n = f.pop("_n")
        conf_sum = f.pop("_conf_sum")
        f["mean_region_confidence"] = conf_sum / n if n else None
        levels[ins_id] = suggest_severity(f)["level"]
    return levels


def _summary(ins, by_class, has_location=False, suggested=None, team=None):
    return {
        "id": ins.id,
        "task": ins.task,
        "status": ins.status,
        "severity": ins.severity,
        "severity_source": ins.severity_source,
        "region_count": ins.region_count,
        "regions_by_class": by_class,
        "image_width": ins.image_width,
        "image_height": ins.image_height,
        "original_filename": ins.original_filename,
        "image_sha256": ins.image.sha256,
        "model_version": ins.model_version.version,
        "inference_ms": ins.inference_ms,
        "created_at": _aware(ins.created_at),
        "updated_at": _aware(ins.updated_at),
        "has_location": has_location,
        "suggested_severity": suggested,
        "assigned_team": team,
    }


def _location_of(session, persistence, inspection_id):
    if not locations_enabled(persistence):
        return None
    loc = session.get(InspectionLocation, inspection_id)
    if loc is None:
        return None
    return {
        "latitude": loc.latitude,
        "longitude": loc.longitude,
        "source": loc.source,
        "recorded_at": _aware(loc.recorded_at),
    }


def _detail(session, ins, persistence):
    by_class = _regions_by_class(session, [ins.id])[ins.id]
    mv, img = ins.model_version, ins.image
    location = _location_of(session, persistence, ins.id)
    stats = [
        {"class_name": s.class_name, "pixel_ratio": s.pixel_ratio}
        for s in ins.class_stats
    ]
    regions = [
        {
            "class_name": r.class_name,
            "confidence": r.confidence,
            "area_ratio": r.area_ratio,
        }
        for r in ins.regions
    ]
    suggestion = suggest_severity(factors_from(stats, regions))
    assignment = None
    if teams_enabled(persistence):
        cur = current_assignments(session, [ins.id]).get(ins.id)
        if cur:
            assignment = {"team_id": cur[0], "team_name": cur[1], "assigned_at": cur[2]}
    return {
        **_summary(
            ins,
            by_class,
            location is not None,
            suggestion["level"],
            assignment["team_name"] if assignment else None,
        ),
        "assignment": assignment,
        "suggested_severity_detail": suggestion,
        "location": location,
        "notes": ins.notes,
        "created_by": ins.created_by,
        "params": ins.params,
        "timing_ms": ins.timing_ms,
        "server_ms": ins.server_ms,
        "image": {
            "sha256": img.sha256,
            "mime_type": img.mime_type,
            "size_bytes": img.size_bytes,
            "width": img.width,
            "height": img.height,
            "original_filename": ins.original_filename,
        },
        "model": {
            "version": mv.version,
            "onnx_sha256": mv.onnx_sha256,
            "model_id": mv.model_id,
            "architecture": mv.architecture,
            "variant": mv.variant,
            "opset": mv.opset,
            "val_miou_fg": mv.val_miou_fg,
            "mlflow_run_id": mv.mlflow_run_id,
        },
        "class_stats": [
            {
                "class_id": s.class_id,
                "class_name": s.class_name,
                "pixel_count": s.pixel_count,
                "pixel_ratio": s.pixel_ratio,
                "mean_confidence": s.mean_confidence,
            }
            for s in ins.class_stats
        ],
        "regions": [
            {
                "id": r.id,
                "class_id": r.class_id,
                "class_name": r.class_name,
                "confidence": r.confidence,
                "bbox": r.bbox,
                "mask": r.polygon,
                "area_ratio": r.area_ratio,
                "area_pixels": r.area_pixels,
            }
            for r in ins.regions
        ],
        "history": [
            {
                "field": h.field,
                "old_value": h.old_value,
                "new_value": h.new_value,
                "comment": h.comment,
                "changed_by": h.changed_by,
                "changed_at": _aware(h.changed_at),
            }
            for h in ins.history
        ],
        "image_url": f"/inspections/{ins.id}/image",
        "mask_url": f"/inspections/{ins.id}/mask",
        "mask_sha256": ins.mask_sha256,
    }


# ----------------------------------------------------------------------------- agrégations
def _percentile(sorted_values, q):
    """Percentile linéaire (q dans [0, 1]) d'une liste triée non vide."""
    if len(sorted_values) == 1:
        return sorted_values[0]
    pos = q * (len(sorted_values) - 1)
    lo = int(pos)
    hi = min(lo + 1, len(sorted_values) - 1)
    return sorted_values[lo] + (sorted_values[hi] - sorted_values[lo]) * (pos - lo)


def compute_stats(session, persistence, owner, classes):
    """Statistiques des inspections de ``owner`` (requêtes agrégées, aucune par ligne)."""
    mine = Inspection.created_by == owner
    total, images, first, last = session.execute(
        select(
            func.count(Inspection.id),
            func.count(func.distinct(Inspection.image_id)),
            func.min(Inspection.created_at),
            func.max(Inspection.created_at),
        ).where(mine)
    ).one()
    with_regions = session.scalar(
        select(func.count(Inspection.id)).where(mine, Inspection.region_count > 0)
    )
    region_rows = session.execute(
        select(
            Region.class_name,
            func.count(Region.id),
            func.count(func.distinct(Region.inspection_id)),
        )
        .join(Inspection, Region.inspection_id == Inspection.id)
        .where(mine)
        .group_by(Region.class_name)
    ).all()
    regions_by_class = {c: 0 for c in classes}
    inspections_by_class = {c: 0 for c in classes}
    for name, n_regions, n_inspections in region_rows:
        regions_by_class[name] = n_regions
        inspections_by_class[name] = n_inspections
    status_counts = {st: 0 for st in STATUSES}
    for st, n in session.execute(
        select(Inspection.status, func.count()).where(mine).group_by(Inspection.status)
    ):
        status_counts[st] = n
    severity_counts = {sv: 0 for sv in SEVERITIES}
    severity_counts["unset"] = 0
    for sv, n in session.execute(
        select(Inspection.severity, func.count())
        .where(mine)
        .group_by(Inspection.severity)
    ):
        severity_counts[sv or "unset"] = n
    values = sorted(
        float(v) for v in session.scalars(select(Inspection.inference_ms).where(mine))
    )
    inference = None
    if values:
        inference = {
            "count": len(values),
            "mean": sum(values) / len(values),
            "median": _percentile(values, 0.5),
            "p95": _percentile(values, 0.95),
            "min": values[0],
            "max": values[-1],
        }
    located = None
    if locations_enabled(persistence):
        located = session.scalar(
            select(func.count(InspectionLocation.inspection_id))
            .join(Inspection, InspectionLocation.inspection_id == Inspection.id)
            .where(mine)
        )
    suggested_counts = {lv: 0 for lv in LEVELS}
    suggested_counts["none"] = 0
    levels = _suggested_levels(session, mine)
    for _ in range(
        total - len(levels)
    ):  # inspections sans aucune statistique ni région
        suggested_counts["none"] += 1
    for lv in levels.values():
        suggested_counts[lv or "none"] += 1
    return {
        "suggested_severity_counts": suggested_counts,
        "total_inspections": total,
        "distinct_images": images,
        "inspections_with_regions": with_regions,
        "regions_total": sum(regions_by_class.values()),
        "regions_by_class": regions_by_class,
        "inspections_by_class": inspections_by_class,
        "status_counts": status_counts,
        "severity_counts": severity_counts,
        "inference_ms": inference,
        "first_inspection_at": _aware(first),
        "last_inspection_at": _aware(last),
        "location_storage": locations_enabled(persistence),
        "located_inspections": located,
    }


def _bucket_start(dt, bucket):
    day = datetime(dt.year, dt.month, dt.day, tzinfo=timezone.utc)
    if bucket == "day":
        return day
    if bucket == "week":
        return day - timedelta(days=day.weekday())  # lundi (ISO)
    return day.replace(day=1)


def _next_bucket(start, bucket):
    if bucket == "day":
        return start + timedelta(days=1)
    if bucket == "week":
        return start + timedelta(days=7)
    return (start.replace(day=28) + timedelta(days=4)).replace(day=1)


def compute_trends(session, owner, bucket, periods, classes, now=None):
    """Séries temporelles des ``periods`` dernières périodes (UTC), périodes vides incluses."""
    now = now or datetime.now(timezone.utc)
    starts = [_bucket_start(now, bucket)]
    for _ in range(periods - 1):
        prev = _bucket_start(starts[0] - timedelta(days=1), bucket)
        starts.insert(0, prev)
    begin = starts[0]
    mine = (Inspection.created_by == owner, Inspection.created_at >= begin)
    rows = session.execute(
        select(Inspection.id, Inspection.created_at, Inspection.region_count).where(
            *mine
        )
    ).all()
    per_inspection = {}
    for ins_id, name, n in session.execute(
        select(Region.inspection_id, Region.class_name, func.count(Region.id))
        .join(Inspection, Region.inspection_id == Inspection.id)
        .where(*mine)
        .group_by(Region.inspection_id, Region.class_name)
    ):
        per_inspection.setdefault(ins_id, {})[name] = n
    buckets = {
        st: {
            "inspections": 0,
            "regions": 0,
            "regions_by_class": {c: 0 for c in classes},
        }
        for st in starts
    }
    for ins_id, created_at, region_count in rows:
        key = _bucket_start(_aware(created_at), bucket)
        if key not in buckets:
            continue
        b = buckets[key]
        b["inspections"] += 1
        b["regions"] += region_count
        for name, n in per_inspection.get(ins_id, {}).items():
            b["regions_by_class"][name] = b["regions_by_class"].get(name, 0) + n
    return {
        "bucket": bucket,
        "timezone": "UTC",
        "points": [
            {"start": st, "end": _next_bucket(st, bucket), **buckets[st]}
            for st in starts
        ],
    }


def compute_locations(session, persistence, owner, limit):
    mine = Inspection.created_by == owner
    total = session.scalar(select(func.count(Inspection.id)).where(mine))
    if not locations_enabled(persistence):
        return {
            "location_storage": False,
            "reason": "La base n'est pas en version 3 : lancez la migration "
            "« python -m backend.app.migrate apply » pour enregistrer des positions GPS.",
            "total_inspections": total,
            "located_inspections": 0,
            "points": [],
        }
    query = (
        select(Inspection, InspectionLocation)
        .join(InspectionLocation, InspectionLocation.inspection_id == Inspection.id)
        .where(mine)
    )
    located = session.scalar(select(func.count()).select_from(query.subquery()))
    pairs = session.execute(
        query.order_by(Inspection.created_at.desc(), Inspection.id.desc()).limit(limit)
    ).all()
    by_class = _regions_by_class(session, [ins.id for ins, _ in pairs])
    return {
        "location_storage": True,
        "reason": None,
        "total_inspections": total,
        "located_inspections": located,
        "points": [
            {
                "inspection_id": ins.id,
                "latitude": loc.latitude,
                "longitude": loc.longitude,
                "source": loc.source,
                "status": ins.status,
                "severity": ins.severity,
                "region_count": ins.region_count,
                "regions_by_class": by_class[ins.id],
                "original_filename": ins.original_filename,
                "created_at": _aware(ins.created_at),
            }
            for ins, loc in pairs
        ],
    }


# ----------------------------------------------------------------------------- routeur
class AnnotationUnavailable(Exception):
    """Rendu impossible pour l'instant (moteur non chargé, palette d'un autre modèle…)."""


class AnnotationMismatch(Exception):
    """Image et masque enregistrés incohérents (dimensions, indices de classe)."""


def build_inspections_router(
    api_error, run_prediction, model_version_of, annotate=None
):
    """Construit le routeur.

    ``api_error(status, code, message, detail)`` crée l'exception d'erreur de l'API,
    ``run_prediction(file, task)`` est le chemin d'inférence de ``/predict`` et
    ``model_version_of(info)`` le libellé de version (identiques à ceux de ``main.py``).
    ``annotate(request, image_bytes, mask_png, classes)`` rend l'image annotée d'une
    inspection enregistrée (PNG) à partir de l'image et du masque STOCKÉS, sans nouvelle
    inférence ; il lève ``AnnotationUnavailable`` / ``AnnotationMismatch``.
    """
    errors = {c: {"model": ErrorResponse} for c in (400, 401, 404, 413, 422, 500, 503)}

    current_principal = principal_dependency(api_error)

    router = APIRouter(
        prefix="/inspections",
        tags=["inspections"],
        dependencies=[Depends(current_principal)],
    )

    def persistence_of(request):
        persistence = getattr(request.app.state, "persistence", None)
        if persistence is None:
            reason = getattr(request.app.state, "persistence_error", None)
            if reason:
                raise api_error(
                    503,
                    "PERSISTENCE_UNAVAILABLE",
                    "La persistance n'a pas pu être initialisée.",
                    {"reason": reason},
                )
            raise api_error(
                503,
                "PERSISTENCE_DISABLED",
                "La persistance n'est pas configurée (DATABASE_URL et STORAGE_DIR).",
                None,
            )
        return persistence

    def load(session, inspection_id, principal):
        """Inspection DU propriétaire ; sinon 404 (existence non révélée)."""
        ins = session.scalar(
            select(Inspection).where(
                Inspection.id == inspection_id,
                Inspection.created_by == principal.user_id,
            )
        )
        if ins is None:
            raise api_error(
                404,
                "INSPECTION_NOT_FOUND",
                "Inspection introuvable.",
                {"id": inspection_id},
            )
        return ins

    def read_file(persistence, relative, sha):
        try:
            return persistence.storage.read(relative, sha)
        except StorageError as e:
            raise api_error(
                500, "STORAGE_ERROR", "Fichier stocké indisponible.", {"reason": str(e)}
            )

    @router.post(
        "",
        response_model=InspectionCreated,
        status_code=201,
        responses={200: {"model": InspectionCreated}, **errors},
        summary="Analyser une image et enregistrer l'inspection",
    )
    async def create_inspection(
        request: Request,
        file: UploadFile = File(..., description="Image (JPEG, PNG…)"),
        task: Literal["road", "waste"] = Form("road"),
        store_gps: bool = Form(
            False,
            description="Enregistrer la position GPS EXIF de la photo, si elle en contient",
        ),
        principal: Principal = Depends(current_principal),
    ):
        if task == "road":
            persistence_of(request)  # avant toute inférence
        prediction = await run_prediction(file, task)  # 400 waste, 503, 413, 400 image
        persistence = persistence_of(request)
        engine = request.app.state.engine
        result = prediction.result
        location = read_exif_gps(prediction.data) if store_gps else None
        try:
            inspection_id, dedup = await run_in_threadpool(
                persist_prediction,
                persistence,
                engine,
                principal.user_id,
                prediction.data,
                file.filename,
                result,
                model_version_of(result.model),
                location,
            )
        except StorageError as e:
            raise api_error(
                500,
                "STORAGE_ERROR",
                "Écriture du stockage impossible.",
                {"reason": str(e)},
            )

        def detail():
            with persistence.sessions() as session:
                return _detail(
                    session, load(session, inspection_id, principal), persistence
                )

        if not store_gps:
            gps_status = "not_requested"
        elif dedup:
            gps_status = "existing"
        elif not locations_enabled(persistence):
            gps_status = "storage_unavailable"
        elif location is None:
            gps_status = "not_in_image"
        else:
            gps_status = "stored"
        body = InspectionCreated(
            **await run_in_threadpool(detail), deduplicated=dedup, gps_status=gps_status
        )
        return JSONResponse(
            status_code=200 if dedup else 201, content=body.model_dump(mode="json")
        )

    @router.get("", response_model=InspectionPage, responses=errors)
    def list_inspections(
        request: Request,
        page: int = Query(1, ge=1),
        page_size: int = Query(20, ge=1, le=100),
        status: Optional[Literal[STATUSES]] = None,
        severity: Optional[Literal[SEVERITIES]] = None,
        class_name: Optional[str] = Query(
            None, max_length=32, description="Au moins une région de cette classe"
        ),
        has_regions: Optional[bool] = None,
        has_location: Optional[bool] = Query(
            None, description="Avec (true) ou sans (false) position GPS enregistrée"
        ),
        team_id: Optional[int] = Query(
            None, ge=1, description="Affectées à cette équipe (schéma v4)"
        ),
        created_from: Optional[datetime] = None,
        created_to: Optional[datetime] = None,
        q: Optional[str] = Query(
            None, max_length=255, description="Nom de fichier contient"
        ),
        sort: Literal[tuple(SORTS)] = "-created_at",
        principal: Principal = Depends(current_principal),
    ):
        persistence = persistence_of(request)
        filters = [Inspection.created_by == principal.user_id]  # isolation
        if status:
            filters.append(Inspection.status == status)
        if severity:
            filters.append(Inspection.severity == severity)
        if class_name:
            filters.append(
                select(Region.id)
                .where(
                    Region.inspection_id == Inspection.id,
                    Region.class_name == class_name,
                )
                .exists()
            )
        if has_regions is not None:
            filters.append(
                Inspection.region_count > 0
                if has_regions
                else Inspection.region_count == 0
            )
        if has_location is not None:
            if locations_enabled(persistence):
                located = select(InspectionLocation.inspection_id).where(
                    InspectionLocation.inspection_id == Inspection.id
                )
                filters.append(located.exists() if has_location else ~located.exists())
            elif has_location:
                filters.append(
                    Inspection.id.is_(None)
                )  # aucune position possible en v2
        if team_id is not None:
            if teams_enabled(persistence):
                filters.append(
                    select(InspectionAssignment.id)
                    .where(
                        InspectionAssignment.inspection_id == Inspection.id,
                        InspectionAssignment.team_id == team_id,
                        InspectionAssignment.ended_at.is_(None),
                    )
                    .exists()
                )
            else:
                filters.append(Inspection.id.is_(None))
        if created_from:
            filters.append(Inspection.created_at >= _utc(created_from))
        if created_to:
            filters.append(Inspection.created_at <= _utc(created_to))
        if q:
            # recherche littérale : % et _ saisis par l'utilisateur ne sont pas des jokers
            pattern = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            filters.append(
                Inspection.original_filename.ilike(f"%{pattern}%", escape="\\")
            )
        with persistence.sessions() as session:
            base = select(Inspection).where(*filters)
            total = session.scalar(select(func.count()).select_from(base.subquery()))
            items = session.scalars(
                base.order_by(*SORTS[sort])
                .offset((page - 1) * page_size)
                .limit(page_size)
            ).all()
            ids = [i.id for i in items]
            by_class = _regions_by_class(session, ids)
            located = _located_ids(session, persistence, ids)
            suggested = (
                _suggested_levels(session, Inspection.id.in_(ids)) if ids else {}
            )
            teams = (
                current_assignments(session, ids) if teams_enabled(persistence) else {}
            )
            return InspectionPage(
                items=[
                    InspectionSummary(
                        **_summary(
                            i,
                            by_class[i.id],
                            i.id in located,
                            suggested.get(i.id),
                            teams[i.id][1] if i.id in teams else None,
                        )
                    )
                    for i in items
                ],
                total=total,
                page=page,
                page_size=page_size,
            )

    def model_classes(request):
        eng = getattr(request.app.state, "engine", None)
        try:
            names = list(eng.classes) if eng is not None and eng.is_loaded else []
        except Exception:
            names = []
        return [c for c in names if c != "background"] or ["crack", "pothole"]

    @router.get("/stats", response_model=InspectionStats, responses=errors)
    def inspection_stats(
        request: Request, principal: Principal = Depends(current_principal)
    ):
        """Indicateurs calculés sur les inspections de l'appelant uniquement."""
        persistence = persistence_of(request)
        with persistence.sessions() as session:
            return InspectionStats(
                **compute_stats(
                    session, persistence, principal.user_id, model_classes(request)
                )
            )

    @router.get("/trends", response_model=InspectionTrends, responses=errors)
    def inspection_trends(
        request: Request,
        bucket: Literal["day", "week", "month"] = "day",
        periods: int = Query(14, ge=1, le=366),
        principal: Principal = Depends(current_principal),
    ):
        """Nombre d'inspections et de régions par période (UTC), périodes vides incluses."""
        persistence = persistence_of(request)
        with persistence.sessions() as session:
            return InspectionTrends(
                **compute_trends(
                    session, principal.user_id, bucket, periods, model_classes(request)
                )
            )

    @router.get("/locations", response_model=InspectionLocations, responses=errors)
    def inspection_locations(
        request: Request,
        limit: int = Query(500, ge=1, le=2000),
        principal: Principal = Depends(current_principal),
    ):
        """Positions GPS RÉELLES (EXIF) des inspections de l'appelant ; aucune estimée."""
        persistence = persistence_of(request)
        with persistence.sessions() as session:
            return InspectionLocations(
                **compute_locations(session, persistence, principal.user_id, limit)
            )

    @router.get("/{inspection_id}", response_model=InspectionDetail, responses=errors)
    def get_inspection(
        request: Request,
        inspection_id: int,
        principal: Principal = Depends(current_principal),
    ):
        persistence = persistence_of(request)
        with persistence.sessions() as session:
            ins = load(session, inspection_id, principal)
            return InspectionDetail(**_detail(session, ins, persistence))

    @router.get(
        "/{inspection_id}/image",
        response_class=Response,
        responses={200: {"content": {"image/*": {}}}, **errors},
        summary="Image d'origine (octets tels qu'envoyés)",
    )
    def get_image(
        request: Request,
        inspection_id: int,
        principal: Principal = Depends(current_principal),
    ):
        persistence = persistence_of(request)
        with persistence.sessions() as session:
            img = load(session, inspection_id, principal).image
            path, sha, mime = img.storage_path, img.sha256, img.mime_type
        data = read_file(persistence, path, sha)
        return Response(
            content=data,
            media_type=mime,
            headers={
                "ETag": f'"{sha}"',
                "Cache-Control": "private, no-store",
                "X-Content-Type-Options": "nosniff",
            },
        )

    @router.get(
        "/{inspection_id}/mask",
        response_class=Response,
        responses={200: {"content": {"image/png": {}}}, **errors},
        summary="Masque de classes (PNG niveaux de gris, valeur = indice de classe)",
    )
    def get_mask(
        request: Request,
        inspection_id: int,
        principal: Principal = Depends(current_principal),
    ):
        persistence = persistence_of(request)
        with persistence.sessions() as session:
            ins = load(session, inspection_id, principal)
            path, sha = ins.mask_path, ins.mask_sha256
            classes = ",".join(ins.model_version.classes)
        data = read_file(persistence, path, sha)
        return Response(
            content=data,
            media_type="image/png",
            headers={
                "ETag": f'"{sha}"',
                "Cache-Control": "private, no-store",
                "X-Mask-Classes": classes,
                "X-Content-Type-Options": "nosniff",
            },
        )

    @router.get(
        "/{inspection_id}/annotated",
        response_class=Response,
        responses={200: {"content": {"image/png": {}}}, **errors},
        summary="Image annotée (image et masque enregistrés, aucune nouvelle inférence)",
    )
    def get_annotated(
        request: Request,
        inspection_id: int,
        principal: Principal = Depends(current_principal),
    ):
        persistence = persistence_of(request)
        with persistence.sessions() as session:
            ins = load(session, inspection_id, principal)
            img_path, img_sha = ins.image.storage_path, ins.image.sha256
            mask_path, mask_sha = ins.mask_path, ins.mask_sha256
            classes = list(ins.model_version.classes)
        if annotate is None:
            raise api_error(
                503, "ANNOTATION_UNAVAILABLE", "Rendu annoté indisponible.", None
            )
        image = read_file(persistence, img_path, img_sha)
        mask = read_file(persistence, mask_path, mask_sha)
        try:
            png = annotate(request, image, mask, classes)
        except AnnotationUnavailable as e:
            raise api_error(
                503,
                "ANNOTATION_UNAVAILABLE",
                "Rendu annoté indisponible.",
                {"reason": str(e)},
            )
        except AnnotationMismatch as e:
            raise api_error(
                500,
                "ANNOTATION_MISMATCH",
                "L'image et le masque enregistrés ne correspondent pas.",
                {"reason": str(e)},
            )
        return Response(
            content=png,
            media_type="image/png",
            headers={
                "Cache-Control": "private, no-store",
                "X-Mask-Classes": ",".join(classes),
                "X-Content-Type-Options": "nosniff",
            },
        )

    @router.patch("/{inspection_id}", response_model=InspectionDetail, responses=errors)
    def update_inspection(
        request: Request,
        inspection_id: int,
        update: InspectionUpdate,
        principal: Principal = Depends(current_principal),
    ):
        persistence = persistence_of(request)
        fields = update.model_fields_set
        with persistence.sessions() as session:
            ins = load(session, inspection_id, principal)
            changes = []
            if "status" in fields and update.status != ins.status:
                changes.append(("status", ins.status, update.status))
                ins.status = update.status
            if "severity" in fields and update.severity != ins.severity:
                changes.append(("severity", ins.severity, update.severity))
                ins.severity = update.severity
                ins.severity_source = "manual" if update.severity else None
            if "notes" in fields and (update.notes or None) != ins.notes:
                changes.append(("notes", ins.notes, update.notes or None))
                ins.notes = update.notes or None
            for field, old, new in changes:
                ins.history.append(
                    StatusChange(
                        field=field,
                        old_value=old,
                        new_value=new,
                        comment=update.comment,
                        changed_by=principal.user_id,
                    )
                )
            if changes:
                session.commit()
                session.refresh(ins)
            return InspectionDetail(**_detail(session, ins, persistence))

    return router
