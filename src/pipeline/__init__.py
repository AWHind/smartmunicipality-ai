"""Adaptateurs entre dvc.yaml et les scripts existants de src/models/.

Ce module contient les contrôles communs aux trois stages. Aucune logique ML ici.
"""

import hashlib
import json
import os
import shutil
from pathlib import Path

import pandas as pd

from src.utils.config import load_yaml

# Sections lues par src/models/train.py ; le reste de params.yaml ne lui est pas transmis.
TRAIN_KEYS = ("run_name", "seed", "data", "model", "train", "mlflow")
# Seuls dossiers où un stage peut écrire : models/onnx (API), models/checkpoints, data/ et
# les rapports existants sont donc inaccessibles.
OUTPUT_DIRS = ("models/pipeline", "reports/pipeline")


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def check_output(path):
    """Refuse un chemin hors des dossiers du pipeline ou un fichier déjà présent."""
    path = Path(path)
    if not any(path.resolve().is_relative_to(Path(d).resolve()) for d in OUTPUT_DIRS):
        raise SystemExit(f"Sortie interdite : {path} (autorisé : {OUTPUT_DIRS}).")
    if path.exists():
        raise SystemExit(f"{path} existe déjà : écrasement refusé.")
    return path


def publish(src, dst):
    """Copie sous un nom temporaire puis renomme : jamais de sortie à moitié écrite."""
    dst = Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(dst.name + ".tmp")
    shutil.copyfile(src, tmp)
    os.replace(tmp, dst)


def write_json(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")


def check_checkpoint_sha(checkpoint, params):
    """DVC accepte sans erreur un best.pt remplacé : l'empreinte est donc exigée ici."""
    checkpoint, expected = Path(checkpoint), params["checkpoint"]["sha256"]
    if not checkpoint.is_file():
        raise SystemExit(f"Checkpoint absent : {checkpoint} (voir `dvc pull`).")
    found = sha256(checkpoint)
    if found != expected:
        raise SystemExit(f"SHA256 du checkpoint {found} ≠ attendu {expected} : arrêt.")
    return found


def config_differences(params, ckpt_cfg):
    """Écarts entre params.yaml et la configuration d'entraînement (hors chemin du manifeste)."""

    def flat(cfg):
        out = {}
        for key in TRAIN_KEYS:
            value = cfg.get(key)
            if isinstance(value, dict):
                out.update({f"{key}.{k}": v for k, v in value.items()})
            else:
                out[key] = value
        out.pop("data.manifest", None)
        return out

    a, b = flat(params), flat(ckpt_cfg)
    return {
        k: (a.get(k), b.get(k))
        for k in sorted(a.keys() | b.keys())
        if a.get(k) != b.get(k)
    }


def check_consistency(params, ckpt):
    diff = config_differences(params, ckpt["cfg"])
    if load_yaml(params["data"]["dataset_config"]) != ckpt["ds_cfg"]:
        diff["dataset_config"] = "différent de celui du checkpoint"
    if diff:
        raise SystemExit(f"params.yaml ne décrit pas ce checkpoint : {diff}")


def check_validation_manifest(manifest, ds_cfg):
    """Les images « val » doivent toutes venir du dossier de validation."""
    df = pd.read_csv(manifest)
    images = df.loc[df["split"] == "val", "image"]
    prefix = Path(ds_cfg["splits"]["val"]).as_posix() + "/"
    if images.empty or not images.str.startswith(prefix).all():
        raise SystemExit(f"Images « val » hors de {prefix} dans {manifest} : arrêt.")


def load_verified_checkpoint(checkpoint, params):
    """SHA256 d'abord, chargement ensuite, puis cohérence avec params.yaml et le manifeste."""
    import torch

    sha = check_checkpoint_sha(checkpoint, params)
    ckpt = torch.load(checkpoint, map_location="cpu", weights_only=False)
    check_consistency(params, ckpt)
    check_validation_manifest(params["data"]["manifest"], ckpt["ds_cfg"])
    return sha, ckpt
