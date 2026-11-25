"""Configuration du moteur d'inférence (variables d'environnement, valeurs par défaut sûres).

Le modèle servi par défaut est l'ONNX FP32 de référence (R1 U-Net/ResNet-34, sortie déclarée
corrigée). La variante INT8 est sélectionnable par ``MODEL_VARIANT=int8`` sans modifier le FP32.
Chaque variante a une empreinte SHA256 attendue : un fichier différent est refusé au chargement.

Variables reconnues :
  MODEL_VARIANT          fp32 (défaut) | int8
  MODEL_PATH             chemin explicite du fichier ONNX (remplace la variante)
  MODEL_SHA256           empreinte attendue si MODEL_PATH est fourni ("" = pas de vérification)
  METADATA_PATH          métadonnées portables du modèle (classes, couleurs, prétraitement)
  ORT_INTRA_OP_THREADS   threads ONNX Runtime (0 = choix d'ONNX Runtime)
  MIN_REGION_PIXELS      surface minimale d'une zone, en pixels de la grille du modèle
  MAX_REGIONS_PER_CLASS  nombre maximal de zones renvoyées par classe
  POLYGON_EPSILON        tolérance de simplification des contours (pixels de la grille)
"""

import os
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

# Empreintes mesurées lors de l'export et de la quantification (reports/onnx_r1_shapefix,
# reports/quantization_r1) ; les modèles sont versionnés par DVC (models/onnx/*.dvc).
VARIANTS = {
    "fp32": (
        "models/onnx/R1_unet_resnet34_shapefix.onnx",
        "125c50eeb2cf9bc528a2d4f633f32077ce0c62e093db96321fabc431a5561de7",
    ),
    "int8": (
        "models/onnx/R1_unet_resnet34_int8.onnx",
        "a743fe62ae954c026d0ab3492432304baaf1d24eb14b28931f2589d839e4ad5f",
    ),
}
DEFAULT_METADATA = "models/onnx/R1_onnx_shapefix_metadata_portable.json"


def _resolve(path):
    p = Path(path)
    return p if p.is_absolute() else REPO_ROOT / p


@dataclass(frozen=True)
class Settings:
    model_variant: str
    model_path: Path
    model_sha256: str
    metadata_path: Path
    ort_intra_op_threads: int
    min_region_pixels: int
    max_regions_per_class: int
    polygon_epsilon: float


def get_settings(env=None):
    """Construit la configuration à partir de l'environnement (ou d'un dictionnaire de test)."""
    env = os.environ if env is None else env
    variant = env.get("MODEL_VARIANT", "fp32").strip().lower()
    if variant not in VARIANTS:
        raise ValueError(
            f"MODEL_VARIANT inconnu : {variant!r} (attendu : {sorted(VARIANTS)})"
        )
    default_path, default_sha = VARIANTS[variant]
    if env.get("MODEL_PATH"):
        model_path, sha = env["MODEL_PATH"], env.get("MODEL_SHA256", "")
    else:
        model_path, sha = default_path, default_sha
    return Settings(
        model_variant=variant,
        model_path=_resolve(model_path),
        model_sha256=sha.strip().lower(),
        metadata_path=_resolve(env.get("METADATA_PATH", DEFAULT_METADATA)),
        ort_intra_op_threads=int(env.get("ORT_INTRA_OP_THREADS", "0")),
        min_region_pixels=int(env.get("MIN_REGION_PIXELS", "16")),
        max_regions_per_class=int(env.get("MAX_REGIONS_PER_CLASS", "100")),
        polygon_epsilon=float(env.get("POLYGON_EPSILON", "1.0")),
    )
