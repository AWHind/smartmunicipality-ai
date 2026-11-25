"""Schémas Pydantic des routes persistantes ``/inspections`` (P1).

Réutilise les types de ``schemas.py`` (T2) pour les régions, statistiques et temps : une
inspection renvoie exactement les mêmes valeurs que ``POST /predict`` pour la même image.
"""

from datetime import datetime
from typing import Literal, Optional

from pydantic import Field, model_validator

from .db_models import SEVERITIES, STATUSES
from .schemas import (
    BBox,
    ClassStat,
    NonNegative,
    Point,
    Probability,
    StrictModel,
    Timing,
)

Status = Literal[STATUSES]
Severity = Literal[SEVERITIES]


class ImageInfo(StrictModel):
    sha256: str
    mime_type: str
    size_bytes: int = Field(ge=0)
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    original_filename: Optional[str] = None


class ModelInfo(StrictModel):
    version: str
    onnx_sha256: str
    model_id: Optional[str] = None
    architecture: Optional[str] = None
    variant: Optional[str] = None
    opset: Optional[int] = None
    val_miou_fg: Optional[float] = None
    mlflow_run_id: Optional[str] = None


class RegionOut(StrictModel):
    id: int
    class_id: int
    class_name: str
    confidence: Probability
    bbox: BBox
    mask: list[Point] = Field(description="Contour [[x, y], ...] en pixels de l'image")
    area_ratio: Probability
    area_pixels: Optional[int] = Field(
        default=None, description="Surface en pixels de la grille du modèle (512×512)"
    )


class StatusChangeOut(StrictModel):
    field: Literal["status", "severity", "notes"]
    old_value: Optional[str] = None
    new_value: Optional[str] = None
    comment: Optional[str] = None
    changed_by: Optional[str] = None
    changed_at: datetime


class InspectionSummary(StrictModel):
    id: int
    task: Literal["road"]
    status: Status
    severity: Optional[Severity] = None
    severity_source: Optional[Literal["manual"]] = None
    region_count: int = Field(ge=0)
    regions_by_class: dict[str, int]
    image_width: int = Field(gt=0)
    image_height: int = Field(gt=0)
    original_filename: Optional[str] = None
    image_sha256: str
    model_version: str
    inference_ms: NonNegative
    created_at: datetime
    updated_at: datetime
    has_location: bool = Field(
        default=False, description="Une position GPS réelle est enregistrée"
    )
    suggested_severity: Optional[Severity] = Field(
        default=None,
        description="Sévérité SUGGÉRÉE par une règle explicable (non validée, non enregistrée)",
    )
    assigned_team: Optional[str] = Field(
        default=None, description="Équipe actuellement affectée (schéma v4)"
    )


class SeveritySuggestion(StrictModel):
    """Suggestion explicable, distincte de la sévérité validée manuellement."""

    level: Optional[Severity] = None
    rule_version: str
    reasons: list[str]
    factors: dict[str, Optional[float]]


class LocationOut(StrictModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    source: Literal["exif"]
    recorded_at: datetime


class CurrentAssignment(StrictModel):
    team_id: int
    team_name: str
    assigned_at: datetime


class InspectionDetail(InspectionSummary):
    suggested_severity_detail: SeveritySuggestion
    assignment: Optional[CurrentAssignment] = None
    location: Optional[LocationOut] = Field(
        default=None, description="Position GPS EXIF réelle, si enregistrée"
    )
    notes: Optional[str] = None
    created_by: Optional[str] = None
    params: dict
    timing_ms: Timing
    server_ms: NonNegative
    image: ImageInfo
    model: ModelInfo
    class_stats: list[ClassStat]
    regions: list[RegionOut]
    history: list[StatusChangeOut]
    image_url: str
    mask_url: str
    mask_sha256: str


class InspectionCreated(InspectionDetail):
    deduplicated: bool = Field(
        description="True si cette image avait déjà été analysée par ce modèle avec ces "
        "paramètres : l'inspection existante est renvoyée, rien n'est recréé ni modifié"
    )
    gps_status: Literal[
        "not_requested", "stored", "not_in_image", "storage_unavailable", "existing"
    ] = Field(
        description="Sort de la position GPS demandée (store_gps) : jamais estimée"
    )


class InspectionPage(StrictModel):
    items: list[InspectionSummary]
    total: int = Field(ge=0)
    page: int = Field(ge=1)
    page_size: int = Field(ge=1)


class InspectionUpdate(StrictModel):
    """Mise à jour MANUELLE. ``severity: null`` efface la sévérité ; ``notes: null`` les notes."""

    status: Optional[Status] = None
    severity: Optional[Severity] = None
    notes: Optional[str] = Field(default=None, max_length=5000)
    comment: Optional[str] = Field(
        default=None, max_length=1000, description="Commentaire joint à l'historique"
    )

    @model_validator(mode="after")
    def _at_least_one_field(self):
        if not ({"status", "severity", "notes"} & self.model_fields_set):
            raise ValueError(
                "au moins un champ parmi status, severity, notes est requis"
            )
        if "status" in self.model_fields_set and self.status is None:
            raise ValueError("status ne peut pas être null")
        return self


class InferenceStats(StrictModel):
    count: int = Field(ge=1)
    mean: NonNegative
    median: NonNegative
    p95: NonNegative
    min: NonNegative
    max: NonNegative


class InspectionStats(StrictModel):
    """Indicateurs calculés sur les inspections de l'appelant uniquement."""

    total_inspections: int = Field(ge=0)
    distinct_images: int = Field(ge=0)
    inspections_with_regions: int = Field(ge=0)
    regions_total: int = Field(ge=0)
    regions_by_class: dict[str, int]
    inspections_by_class: dict[str, int]
    status_counts: dict[str, int]
    severity_counts: dict[str, int] = Field(
        description="Sévérité MANUELLE ; 'unset' = non renseignée"
    )
    suggested_severity_counts: dict[str, int] = Field(
        description="Sévérité SUGGÉRÉE (règle explicable) ; 'none' = aucune région"
    )
    inference_ms: Optional[InferenceStats] = None
    first_inspection_at: Optional[datetime] = None
    last_inspection_at: Optional[datetime] = None
    location_storage: bool
    located_inspections: Optional[int] = None


class TrendPoint(StrictModel):
    start: datetime
    end: datetime
    inspections: int = Field(ge=0)
    regions: int = Field(ge=0)
    regions_by_class: dict[str, int]


class InspectionTrends(StrictModel):
    bucket: Literal["day", "week", "month"]
    timezone: Literal["UTC"]
    points: list[TrendPoint]


class LocationPoint(StrictModel):
    inspection_id: int
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    source: Literal["exif"]
    status: Status
    severity: Optional[Severity] = None
    region_count: int = Field(ge=0)
    regions_by_class: dict[str, int]
    original_filename: Optional[str] = None
    created_at: datetime


class InspectionLocations(StrictModel):
    location_storage: bool
    reason: Optional[str] = None
    total_inspections: int = Field(ge=0)
    located_inspections: int = Field(ge=0)
    points: list[LocationPoint]
