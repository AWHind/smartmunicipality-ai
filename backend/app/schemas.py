"""Schémas Pydantic stricts des réponses de l'API (champs inconnus refusés).

Le format de ``PredictResponse`` reprend celui attendu par le frontend
(``frontend/.../lib/api/types.ts`` : ``detections[{class_name, confidence, bbox, mask}]``,
``image_width``, ``image_height``, ``inference_ms``, ``model_version``) et l'étend avec le masque
complet encodé, les statistiques par classe et le détail des temps (décision du 24/11/2026).
"""

from typing import Annotated, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

Probability = Annotated[float, Field(ge=0.0, le=1.0)]
NonNegative = Annotated[float, Field(ge=0.0)]
BBox = Annotated[list[float], Field(min_length=4, max_length=4)]
Point = Annotated[list[float], Field(min_length=2, max_length=2)]
Color = Annotated[list[int], Field(min_length=3, max_length=3)]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ErrorResponse(StrictModel):
    code: str = Field(description="Identifiant stable de l'erreur")
    message: str
    detail: Optional[dict] = None


class HealthResponse(StrictModel):
    status: Literal["ok", "degraded"]
    model_loaded: bool
    gpu_available: bool
    execution_provider: Optional[str] = None
    version: str = Field(description="Version de l'API")
    model_version: Optional[str] = None
    uptime_seconds: NonNegative
    load_error: Optional[str] = None
    environment: Optional[Literal["development", "test", "production"]] = None
    auth_mode: Optional[Literal["supabase", "local"]] = Field(
        default=None,
        description="Mode d'authentification réellement appliqué par l'API",
    )
    public_predict: Optional[bool] = Field(
        default=None, description="/predict* accessibles sans jeton"
    )
    persistence: Optional[Literal["enabled", "disabled", "unavailable"]] = None
    schema_version: Optional[int] = None
    features: Optional[dict[str, bool]] = Field(
        default=None, description="Fonctionnalités réellement disponibles"
    )


class ModelMetadataResponse(StrictModel):
    name: str
    version: str
    framework: Literal["onnxruntime"]
    task: Literal["road"]
    segmentation: Literal["semantic"]
    architecture: Optional[str] = None
    variant: str
    classes: list[str]
    colors: dict[str, Color]
    input_size: int
    metrics: dict[str, float]
    onnx_file: str
    onnx_sha256: str
    opset: Optional[int] = None
    mlflow_run_id: Optional[str] = None
    execution_provider: Optional[str] = None


class Detection(StrictModel):
    """Zone segmentée (composante connexe d'une classe d'intérêt)."""

    class_id: int
    class_name: str
    confidence: Probability
    bbox: BBox = Field(description="[x1, y1, x2, y2] en pixels de l'image d'origine")
    mask: list[Point] = Field(description="Contour [[x, y], ...] en pixels de l'image")
    area_ratio: Probability


class ClassStat(StrictModel):
    class_id: int
    class_name: str
    pixel_count: int = Field(ge=0)
    pixel_ratio: Probability
    mean_confidence: Probability


class EncodedMask(StrictModel):
    encoding: Literal["png_base64"]
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    data: str = Field(description="PNG en niveaux de gris, valeur = indice de classe")
    classes: list[str]


class Timing(StrictModel):
    decode_ms: NonNegative
    preprocess_ms: NonNegative
    inference_ms: NonNegative
    postprocess_ms: NonNegative
    total_ms: NonNegative


class PredictResponse(StrictModel):
    task: Literal["road"]
    detections: list[Detection]
    image_width: int = Field(gt=0)
    image_height: int = Field(gt=0)
    inference_ms: NonNegative = Field(
        description="Durée d'inférence côté serveur (modèle seul)"
    )
    server_ms: NonNegative = Field(description="Durée totale côté serveur")
    model_version: str
    class_stats: list[ClassStat]
    mask: EncodedMask
    timing_ms: Timing


class PredictVisualizeResponse(PredictResponse):
    annotated_image: str = Field(description="PNG base64 de l'image annotée")
