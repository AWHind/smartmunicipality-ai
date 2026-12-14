"""Promotion d'un modèle ONNX dans le MLflow Model Registry, par alias.

Cycle de vie : candidate -> staging -> production (les « stages » de MLflow sont dépréciés ; un alias
joue le même rôle). Une promotion vers production exige que la version :
  1. porte déjà l'alias staging ;
  2. ait une parité PyTorch / ONNX validée (tag parity_verdict) ;
  3. soit EXACTEMENT le fichier servi par l'API (même SHA-256 que models/onnx/).
L'alias précédent est noté dans le tag ``previous_production`` : ``rollback`` le rétablit.

Aucun modèle, run ou métrique n'est modifié : seuls des alias et des tags de version sont écrits.
Sans --apply, rien n'est écrit. Le déploiement reste une étape distincte (deploy/deploy.py).

Usage : python -m src.models.promote status
        python -m src.models.promote promote --version 1 [--apply]
        python -m src.models.promote rollback [--apply]
"""

import argparse
from pathlib import Path

from mlflow import MlflowClient
from mlflow.exceptions import MlflowException

from src.pipeline import sha256

MODEL = "SmartMunicipality-R1-ONNX-FP32"
SERVED = "models/onnx/R1_unet_resnet34_shapefix.onnx"
STORE = "mlflow/mlflow.db"
PREVIOUS = "previous_production"


def by_alias(client, alias):
    try:
        return client.get_model_version_by_alias(MODEL, alias)
    except MlflowException:
        return None


def problems(client, version, served=SERVED):
    """Raisons de refuser la version en production."""
    tags = client.get_model_version(MODEL, version).tags
    staging, found = by_alias(client, "staging"), []
    if staging is None or str(staging.version) != str(version):
        found.append("la version ne porte pas l'alias staging")
    if tags.get("parity_verdict") != "true":
        found.append("parité PyTorch / ONNX non validée")
    if not Path(served).is_file():
        found.append(f"{served} absent : empreinte invérifiable")
    elif sha256(served) != tags.get("onnx_sha256"):
        found.append("le fichier servi par l'API est différent")
    return found


def promote(client, version, apply=False, served=SERVED):
    refused = problems(client, version, served)
    if refused:
        raise SystemExit(f"Promotion refusée : {' ; '.join(refused)}.")
    current = by_alias(client, "production")
    if current and str(current.version) == str(version):
        return f"{MODEL} v{version} est déjà en production."
    if not apply:
        return f"{MODEL} v{version} peut passer en production (--apply pour l'écrire)."
    previous = current.version if current else "none"
    client.set_model_version_tag(MODEL, version, PREVIOUS, previous)
    client.set_registered_model_alias(MODEL, "production", version)
    return f"{MODEL} v{version} en production (précédente : {previous})."


def rollback(client, apply=False):
    current = by_alias(client, "production")
    if current is None:
        raise SystemExit("Aucune version en production.")
    previous = current.tags.get(PREVIOUS, "none")
    if previous == "none":
        raise SystemExit(f"v{current.version} n'a pas de version précédente.")
    if not apply:
        return f"Retour possible de v{current.version} à v{previous} (--apply)."
    client.set_registered_model_alias(MODEL, "production", previous)
    return f"{MODEL} v{previous} de nouveau en production."


def status(client):
    aliases = client.get_registered_model(MODEL).aliases
    lines = [f"{a} : v{v}" for a, v in sorted(aliases.items())]
    return "\n".join([MODEL, *lines])


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=("status", "promote", "rollback"))
    ap.add_argument("--version")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--store", default=STORE, help="base MLflow (SQLite)")
    args = ap.parse_args(argv)
    if not Path(args.store).is_file():
        raise SystemExit(f"{args.store} absent.")  # sinon MLflow créerait une base vide
    client = MlflowClient(f"sqlite:///{Path(args.store).as_posix()}")
    if args.action == "status":
        print(status(client))
    elif args.action == "promote":
        if not args.version:
            ap.error("promote exige --version")
        print(promote(client, args.version, args.apply))
    else:
        print(rollback(client, args.apply))


if __name__ == "__main__":
    main()
