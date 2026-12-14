"""Flow de réentraînement : prépare une DEMANDE ; n'entraîne jamais de lui-même.

Passage planifié : s'il existe des lots acceptés non encore utilisés, une demande est écrite dans
orchestration/requests/<id>.json, puis le flow s'arrête dans l'état « AttenteAutorisation ».

Un entraînement exige les DEUX conditions suivantes, vérifiées avant toute écriture :
  1. ALLOW_TRAINING=1 dans l'environnement ;
  2. l'identifiant exact de la demande, saisi par une personne : --approve <id>.
La planification (serve.py) ne fournit jamais d'identifiant : elle ne peut donc pas entraîner,
même avec ALLOW_TRAINING=1.

Le candidat est isolé dans orchestration/candidates/<id>/ (checkpoints, MLflow, mlruns) : R1–R4,
models/, runs/ et la base MLflow du projet ne sont pas concernés. Le stage DVC train n'est jamais
utilisé. Aucune promotion automatique.

Usage : python -m src.flows.retraining [--approve <id>]
"""

import argparse
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

import pandas as pd
import yaml
from prefect import flow, get_run_logger, task
from prefect.states import Completed

from src.flows import (
    ROOT,
    check_root,
    read_json,
    report_failure,
    run_command,
    write_json,
)
from src.flows.pipeline import check_protections
from src.pipeline import TRAIN_KEYS, sha256
from src.utils.config import dvc_data_md5, load_yaml

MIN_FREE_GB = 5
TRAINING_TIMEOUT = 24 * 3600


@task
def unused_batches(root):
    """Lots acceptés qui ne figurent dans aucun candidat déjà entraîné."""
    root, used = Path(root), set()
    for done in sorted(root.glob("candidates/*/candidate.json")):
        used |= {b["digest"] for b in read_json(done)["request"]["batches"]}
    reports = [read_json(p) for p in sorted(root.glob("reports/ingestion/*.json"))]
    return [
        {k: r[k] for k in ("batch", "digest", "images", "pixel_counts")}
        for r in reports
        if r["status"] == "accepted" and r["digest"] not in used
    ]


@task
def write_request(root, batches):
    """Même données et même configuration -> même identifiant : pas de demande en double."""
    params = load_yaml("params.yaml")
    content = {
        "config": {k: params[k] for k in TRAIN_KEYS},
        "base_data_md5": dvc_data_md5(),
        "batches": batches,
    }
    text = json.dumps(content, sort_keys=True, ensure_ascii=False)
    request = {"id": hashlib.sha256(text.encode()).hexdigest()[:12]} | content
    write_json(Path(root, "requests", f"{request['id']}.json"), request)
    return request


def refusal(request_id, approve, env=os.environ):
    """Raison de ne pas entraîner, ou None si les deux conditions sont réunies."""
    if approve is None:
        return f"demande {request_id} en attente d'une autorisation explicite"
    if approve != request_id:
        return f"l'autorisation {approve} ne correspond pas à la demande {request_id}"
    if env.get("ALLOW_TRAINING") != "1":
        return "ALLOW_TRAINING=1 absent"
    return None


@task
def check_resources(root):
    import torch

    if not torch.cuda.is_available():
        raise RuntimeError("Aucun GPU : réentraînement refusé.")
    free = shutil.disk_usage(root).free / 1e9
    if free < MIN_FREE_GB:
        raise RuntimeError(f"Espace disque insuffisant : {free:.1f} Go.")


@task
def prepare_candidate(root, request):
    """Manifeste = jeu existant + nouveaux lots (train uniquement) ; chemins absolus."""
    folder = Path(root, "candidates", request["id"]).resolve()
    folder.mkdir(parents=True)  # un candidat existant n'est jamais réutilisé ni écrasé
    cfg = json.loads(json.dumps(request["config"]))
    base = Path(cfg["data"]["manifest"])
    frames = [pd.read_csv(base)]
    stats = read_json(base.parent / "class_stats.json")
    for b in request["batches"]:
        extra = pd.read_csv(Path(root, "processed", b["batch"], "manifest.csv"))
        if set(extra["split"]) != {"train"}:
            raise ValueError(f"{b['batch']} : seules des images train sont admises.")
        frames.append(extra)
        stats["train_pixel_counts"] = [
            x + y for x, y in zip(stats["train_pixel_counts"], b["pixel_counts"])
        ]
    df = pd.concat(frames, ignore_index=True)
    for col in ("image", "mask"):
        df[col] = [Path(p).resolve().as_posix() for p in df[col]]
    df.to_csv(folder / "manifest.csv", index=False)
    write_json(folder / "class_stats.json", stats)

    cfg["run_name"] = f"candidate_{request['id']}"
    cfg["data"]["manifest"] = (folder / "manifest.csv").as_posix()
    dataset_config = Path(cfg["data"]["dataset_config"]).resolve()
    cfg["data"]["dataset_config"] = dataset_config.as_posix()
    cfg["mlflow"]["experiment"] = "retraining-candidates"
    (folder / "config.yaml").write_text(
        yaml.safe_dump(cfg, sort_keys=False, allow_unicode=True), encoding="utf-8"
    )
    return folder.as_posix()


@task
def run_training(folder):
    """train.py dans le dossier du candidat : tous ses chemins relatifs y restent confinés.

    Aucune nouvelle tentative automatique : un échec exige une décision humaine.
    """
    db = Path(folder, "mlflow/mlflow.db").as_posix()
    env = os.environ | {
        "PYTHONPATH": str(Path.cwd()),
        "MLFLOW_TRACKING_URI": f"sqlite:///{db}",
    }
    cmd = [sys.executable, "-m", "src.models.train", "--config", "config.yaml"]
    run_command(cmd, timeout=TRAINING_TIMEOUT, cwd=folder, env=env)


@task
def describe_candidate(folder, request):
    runs = list(Path(folder, "runs").glob("*/summary.json"))
    if len(runs) != 1:
        raise RuntimeError(f"Un seul run terminé attendu dans {folder} : {runs}")
    summary = read_json(runs[0])
    candidate = {
        "request": request,
        "run": runs[0].parent.name,
        "sha256": sha256(runs[0].parent / "best.pt"),
        "best_val_miou_fg": summary["best_val_miou_fg"],
        "promoted": False,  # la promotion reste une décision humaine
    }
    write_json(Path(folder, "candidate.json"), candidate)
    return candidate


@flow(name="retraining", on_failure=[report_failure], on_crashed=[report_failure])
def retraining(root: str = str(ROOT), approve: str | None = None):
    log = get_run_logger()
    root = check_root(root).as_posix()
    check_protections()
    batches = unused_batches(root)
    if not batches:
        return Completed(name="RienAFaire", message="Aucune nouvelle donnée acceptée.")
    request = write_request(root, batches)
    reason = refusal(request["id"], approve)
    if reason:
        log.warning("Aucun entraînement : %s", reason)
        return Completed(name="AttenteAutorisation", message=reason)

    check_resources(root)
    folder = prepare_candidate(root, request)
    run_training(folder)
    candidate = describe_candidate(folder, request)
    check_protections()  # R1 toujours identique
    return candidate


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--approve", metavar="ID", help="identifiant de la demande")
    retraining(approve=ap.parse_args().approve)
