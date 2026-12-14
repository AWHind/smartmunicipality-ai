"""Référence du drift : mesures de l'API sur les images de validation (inférence seule).

Le code de l'API est réutilisé tel quel (décodage, modèle ONNX servi, événement ``prediction``) :
la référence et la production sont mesurées exactement de la même façon. Le split Test n'est
jamais lu. La sortie ne contient ni image ni nom de fichier.

Usage : python -m src.monitoring.reference --out reference.csv
"""

import argparse
import logging
import tempfile
from pathlib import Path

import pandas as pd

from src.monitoring.drift import read_log


def build(images, engine):
    """Images -> une ligne de mesures par image."""
    from backend.app.main import _infer, _model_version
    from backend.app.monitoring import JsonFormatter, Monitoring, logger

    with tempfile.TemporaryDirectory() as folder:
        log = Path(folder, "reference.log")
        monitoring = Monitoring()
        handler = logging.FileHandler(log, encoding="utf-8")
        handler.setFormatter(JsonFormatter())
        previous, logger.handlers = logger.handlers, [handler]  # rien à l'écran
        try:
            for path in images:
                pred = _infer(engine, Path(path).read_bytes())
                version = _model_version(pred.result.model)
                monitoring.prediction(pred.rgb, pred.result, version)
        finally:
            logger.handlers = previous
            handler.close()
        rows = read_log(log)
    if len(rows) != len(images):
        raise RuntimeError(f"{len(rows)} mesures pour {len(images)} images.")
    return rows.drop(columns="timestamp")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", default="data/processed/manifest.csv")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    if Path(args.out).exists():
        raise SystemExit(f"{args.out} existe déjà : référence non remplacée.")

    from backend.app.config import get_settings
    from backend.app.inference import SegmentationEngine

    df = pd.read_csv(args.manifest)
    images = df.loc[df["split"] == "val", "image"].tolist()
    engine = SegmentationEngine(get_settings())
    engine.load()
    build(images, engine).to_csv(args.out, index=False)
    print(f"{len(images)} images de validation -> {args.out}")


if __name__ == "__main__":
    main()
