"""Flow du pipeline : relance evaluate et export_onnx (DVC) seulement si nécessaire.

DVC reste la source des dépendances entre stages (dvc.yaml). ``--single-item`` limite chaque
appel au stage demandé : ni prepare ni train ne peuvent être exécutés. Le SHA-256 du checkpoint
est contrôlé avant et après.

Usage : python -m src.flows.pipeline [--check-only]
"""

import argparse
import json
import sys

from prefect import flow, get_run_logger, task

from src.flows import ROOT, check_root, report_failure, run_command, write_json
from src.pipeline import check_checkpoint_sha
from src.utils.config import load_yaml

STAGES = ("evaluate", "export_onnx")  # jamais prepare ni train
CHECKPOINT = "models/pipeline/best.pt"
DVC = [sys.executable, "-m", "dvc"]


@task
def check_protections():
    """Refuse de continuer si train ou prepare n'est plus gelé, ou si le checkpoint a changé."""
    stages = load_yaml("dvc.yaml")["stages"]
    thawed = [s for s in ("prepare", "train") if stages[s].get("frozen") is not True]
    if thawed:
        raise RuntimeError(f"Stages dégelés dans dvc.yaml : {thawed}. Arrêt.")
    try:
        return check_checkpoint_sha(CHECKPOINT, load_yaml("params.yaml"))
    except SystemExit as e:  # SystemExit arrêterait tout le processus Prefect
        raise RuntimeError(str(e)) from e


@task(retries=2, retry_delay_seconds=60)
def outdated_stages():
    """Lecture seule. Nouvelles tentatives : le dépôt DVC peut être verrouillé un moment."""
    output = run_command(DVC + ["status", "--json", *STAGES], timeout=900)
    status = json.loads(output[output.index("{") :])
    return [s for s in STAGES if s in status]


@task(task_run_name="run_stage-{stage}")
def run_stage(stage):
    """Pas de nouvelle tentative : un stage qui échoue est déterministe (contrôle refusé)."""
    if stage not in STAGES:
        raise ValueError(f"Stage interdit : {stage} (autorisés : {STAGES})")
    run_command(DVC + ["repro", "--single-item", stage], timeout=3600)


@flow(name="pipeline", on_failure=[report_failure], on_crashed=[report_failure])
def pipeline(root: str = str(ROOT), check_only: bool = False):
    log = get_run_logger()
    root = check_root(root)
    sha = check_protections()
    outdated = outdated_stages()
    log.info("Stages à relancer : %s", outdated or "aucun")
    if not check_only:
        for stage in outdated:  # un échec arrête le flow : les suivants ne partent pas
            run_stage(stage)
        if outdated:
            check_protections()
    report = {"checkpoint_sha256": sha, "outdated": outdated, "check_only": check_only}
    write_json(root / "reports/pipeline.json", report)
    return report


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--check-only", action="store_true", help="ne relance rien")
    pipeline(check_only=ap.parse_args().check_only)
