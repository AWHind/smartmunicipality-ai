"""Flows Prefect : orchestration des scripts existants. Aucune logique ML ici.

Toutes les sorties vont dans ``orchestration/`` (créé à la demande, ignoré par Git) : data/,
models/, runs/, mlflow/ et mlruns/ ne sont jamais des dossiers de sortie des flows.

  incoming/<lot>/<source>/{images,masks}   nouveaux lots + fichier READY une fois la copie finie
  processed/<lot>/                         masques convertis des lots acceptés
  reports/ingestion/<lot>.json             verdict du contrôle de chaque lot
  reports/pipeline.json                    dernier passage du pipeline DVC
  reports/drift/                           rapports de drift (latest.json : le dernier)
  requests/<id>.json                       demandes de réentraînement, en attente d'une décision
  candidates/<id>/                         modèle candidat d'un réentraînement autorisé
  failures/                                un fichier par exécution en échec
"""

import json
import os
import subprocess
from pathlib import Path

import psutil

# Aucune télémétrie ; à définir avant l'import de prefect.
os.environ.setdefault("DO_NOT_TRACK", "1")
os.environ.setdefault("PREFECT_SERVER_ANALYTICS_ENABLED", "false")

ROOT = Path("orchestration")
PROTECTED = ("data", "artifacts", "models", "runs", "mlflow", "mlruns", "reports")


def check_root(root=ROOT):
    """Crée le dossier de travail ; refuse qu'il recouvre un dossier protégé du projet."""
    root = Path(root)
    for name in PROTECTED:
        a, b = root.resolve(), Path(name).resolve()
        if a.is_relative_to(b) or b.is_relative_to(a):
            raise ValueError(f"Dossier d'orchestration interdit : {root} ({name}/)")
    (root / "incoming").mkdir(parents=True, exist_ok=True)
    ignore = root / ".gitignore"
    if not ignore.exists():  # images sous licence : jamais dans Git
        ignore.write_text("*\n", encoding="utf-8")
    return root


def write_json(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def run_command(cmd, timeout, **kwargs):
    """Exécute cmd -> sortie standard. Échec ou délai dépassé : RuntimeError.

    Au délai, les processus enfants sont arrêtés aussi : DVC lance les stages dans un
    sous-processus, qui continuerait sinon à écrire en arrière-plan.
    """
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        **kwargs,
    )
    try:
        output, _ = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        for child in psutil.Process(proc.pid).children(recursive=True):
            child.kill()
        proc.kill()
        proc.communicate()
        raise RuntimeError(f"Délai de {timeout} s dépassé : {cmd}") from None
    if proc.returncode != 0:
        raise RuntimeError(f"Code {proc.returncode} : {cmd}\n{output[-3000:]}")
    return output


def report_failure(flow, flow_run, state):
    """Crochet on_failure / on_crashed : trace locale, en plus de l'interface Prefect."""
    root = Path(flow_run.parameters.get("root", ROOT))
    write_json(
        root / "failures" / f"{flow.name}_{flow_run.id}.json",
        {"flow": flow.name, "run": flow_run.name, "state": state.name}
        | {"message": state.message, "date": state.timestamp.isoformat()},
    )
