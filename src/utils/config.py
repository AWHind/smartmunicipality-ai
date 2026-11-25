"""Fonctions utilitaires de configuration et de traçabilité."""

import os
import subprocess
from pathlib import Path

import yaml


def load_yaml(path):
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def flatten(d, prefix=""):
    """Aplatit un dict imbriqué en clés 'a.b.c' (pour mlflow.log_params)."""
    out = {}
    for key, value in d.items():
        name = f"{prefix}{key}"
        if isinstance(value, dict):
            out.update(flatten(value, prefix=f"{name}."))
        else:
            out[name] = value
    return out


def git_commit():
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
    except Exception:
        return "unknown"


def dvc_data_md5(path="data.dvc"):
    """Hash DVC du dossier data/ (version des données utilisée)."""
    p = Path(path)
    if not p.exists():
        return "untracked"
    return load_yaml(p)["outs"][0]["md5"]


def setup_mlflow():
    """Store MLflow local (SQLite) partagé par train.py et evaluate.py."""
    import mlflow  # import local : audit.py et prepare.py n'en ont pas besoin

    Path("mlflow").mkdir(exist_ok=True)
    mlflow.set_tracking_uri(
        os.getenv("MLFLOW_TRACKING_URI", "sqlite:///mlflow/mlflow.db")
    )
