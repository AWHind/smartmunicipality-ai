"""Flow de drift : lit le journal de l'API, compare à la référence, publie, et alerte.

Un drift déclenche aussitôt le flow ``retraining``, qui n'écrit qu'une DEMANDE, et seulement si de
nouvelles images étiquetées ont été acceptées : sans elles, réentraîner redonnerait le même modèle.
Aucun entraînement ne part d'ici (voir retraining.py).

Variables d'environnement :
  API_CONTAINER    conteneur dont le journal est lu (défaut : smartmunicipality-backend-1)
  PUSHGATEWAY_URL  destination des métriques (ex. 127.0.0.1:9091) ; absente : rien n'est publié
  EVIDENTLY_PYTHON Python de l'environnement Evidently (requirements-evidently.txt) ; absent : pas
                   de rapport visuel

Usage : python -m src.flows.drift [--log api.log]
"""

import argparse
import os
from pathlib import Path

import pandas as pd
from prefect import flow, get_run_logger, task
from prometheus_client import CollectorRegistry, Gauge, push_to_gateway

from src.flows import ROOT, check_root, report_failure, run_command, write_json
from src.flows.retraining import retraining
from src.monitoring.drift import GROUPS, MIN_SAMPLES, detect, latest, read_log

REFERENCE = "monitoring/drift/reference.csv"
CONTAINER = "smartmunicipality-backend-1"
LEVELS = {"insufficient_data": -1, "stable": 0, "warning": 1, "drift": 2}


@task(retries=2, retry_delay_seconds=30)
def collect_log(root):
    """Journal du conteneur de l'API (lecture seule) -> chemin du fichier."""
    container = os.environ.get("API_CONTAINER") or CONTAINER
    text = run_command(["docker", "logs", container], timeout=300)
    path = Path(root, "drift", "api.log")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path.as_posix()


@task
def html_report(root, log, reference):
    """Rapport visuel Evidently. Le verdict reste celui de ``compare``, qui déclenche l'alerte."""
    folder = Path(root, "drift")
    folder.mkdir(parents=True, exist_ok=True)
    version = pd.read_csv(reference, nrows=1)["model_version"].iloc[0]
    current = folder / "predictions.csv"
    latest(read_log(log), version).to_csv(current, index=False)
    out = Path(root, "reports/drift/latest.html")
    python = Path(os.environ["EVIDENTLY_PYTHON"]).absolute()  # Windows l'exige
    cmd = [str(python), "src/monitoring/evidently_report.py"]
    run_command([*cmd, str(reference), str(current), str(out)], timeout=600)
    return out.as_posix()


@task
def compare(root, log, reference):
    report = detect(pd.read_csv(reference), read_log(log))
    stamp = report["generated_at"].replace(":", "").replace("+0000", "Z")
    for name in (stamp, "latest"):
        write_json(Path(root, "reports/drift", f"{name}.json"), report)
    return report


def metrics(report):
    """Rapport -> registre Prometheus (mêmes noms dans le tableau de bord et les alertes)."""
    registry = CollectorRegistry()
    status = Gauge(
        "sm_drift_status",
        "-1 données insuffisantes, 0 stable, 1 avertissement, 2 drift",
        ["group"],
        registry=registry,
    )
    effect = Gauge(
        "sm_drift_ks_statistic",
        "Écart à la référence, de 0 (identique) à 1",
        ["group", "measure"],
        registry=registry,
    )
    Gauge("sm_drift_predictions", "Prédictions comparées", registry=registry).set(
        report["predictions"]
    )
    for group in GROUPS:
        name = group.removesuffix("_drift")
        status.labels(name).set(LEVELS[report[group]["status"]])
        for measure, result in report[group].get("measures", {}).items():
            if "ks_statistic" in result:
                effect.labels(name, measure).set(result["ks_statistic"])
    return registry


@task(retries=2, retry_delay_seconds=30)
def publish(report):
    url = os.environ.get("PUSHGATEWAY_URL")
    if url:
        push_to_gateway(url, job="smartmunicipality-drift", registry=metrics(report))
    return bool(url)


@flow(name="drift", on_failure=[report_failure], on_crashed=[report_failure])
def drift(root: str = str(ROOT), log: str | None = None, reference: str = REFERENCE):
    logger = get_run_logger()
    root = check_root(root).as_posix()
    log = log or collect_log(root)
    report = compare(root, log, reference)
    logger.info("Drift : %s", {g: report[g]["status"] for g in GROUPS})
    publish(report)
    if os.environ.get("EVIDENTLY_PYTHON") and report["predictions"] >= MIN_SAMPLES:
        state = html_report(root, log, reference, return_state=True)
        if not state.is_completed():  # le rapport visuel ne conditionne pas l'alerte
            logger.error("Rapport Evidently non produit : %s", state.message)
    if any(report[g]["status"] == "drift" for g in GROUPS):
        state = retraining(root=root, return_state=True)
        logger.warning("Drift détecté. Réentraînement : %s", state.name)
    return report


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", help="journal à lire au lieu de celui du conteneur")
    drift(log=ap.parse_args().log)
