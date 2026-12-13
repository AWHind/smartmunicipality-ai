"""Stage DVC « train » (gelé) : appelle src/models/train.py et copie best.pt à un chemin fixe.

Le pipeline utilise le checkpoint R1 déjà entraîné : ce script n'est normalement jamais
exécuté. Il refuse de démarrer sans ALLOW_TRAINING=1, ou si le checkpoint existe déjà.
Un entraînement autorisé crée un nouveau dossier dans runs/ et un nouveau run MLflow.
"""

import argparse
import os
import tempfile
from pathlib import Path

import yaml

from src.pipeline import TRAIN_KEYS, check_output, publish, sha256
from src.utils.config import load_yaml


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--params", default="params.yaml")
    ap.add_argument("--out", default="models/pipeline/best.pt")
    args = ap.parse_args(argv)

    if os.environ.get("ALLOW_TRAINING") != "1":
        raise SystemExit("Entraînement refusé : définir ALLOW_TRAINING=1 (GPU requis).")
    out = check_output(args.out)
    params = load_yaml(args.params)

    from src.models import train  # import tardif : rien n'est chargé en cas de refus

    with tempfile.TemporaryDirectory(prefix="dvc_train_") as tmp:
        config = Path(tmp) / "params_train.yaml"
        cfg = {k: params[k] for k in TRAIN_KEYS}
        config.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")
        run_dir = train.main(["--config", str(config)])
    publish(Path(run_dir) / "best.pt", out)
    print(f"{out} <- {run_dir}/best.pt")
    print(
        f"Reporter cette empreinte dans params.yaml (checkpoint.sha256) : {sha256(out)}"
    )


if __name__ == "__main__":
    main()
