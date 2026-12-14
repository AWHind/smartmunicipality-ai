"""Flows Prefect (src/flows/) : données synthétiques, dossiers temporaires, serveur Prefect de test.

Aucun entraînement : DVC et train.py sont remplacés par des doublures. Le seul test qui traverse
train.main utilise ``no_learning`` (poids figés) ; le garde-fou de conftest.py reste actif.
"""

import json
import os
import re
import shutil
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import psutil
import pytest
import yaml
from PIL import Image
from prefect.testing.utilities import prefect_test_harness

from src import flows
from src.flows import drift as dri
from src.flows import ingestion as ing
from src.flows import pipeline as pipe
from src.flows import retraining as retr
from src.flows import serve as srv
from src.monitoring.drift import read_log
from src.pipeline import sha256
from src.utils.config import load_yaml

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module", autouse=True)
def prefect_server():
    with prefect_test_harness(server_startup_timeout=120):
        yield


def _pair(folder, name, seed, size=(64, 64), color=(0, 255, 0)):
    """Image bruitée + masque RGB aux couleurs de configs/dataset.yaml (fissure = vert)."""
    rng = np.random.default_rng(seed)
    for sub in ("images", "masks"):
        (folder / sub).mkdir(parents=True, exist_ok=True)
    image = rng.integers(0, 255, (*size, 3), dtype=np.uint8)
    mask = np.zeros((*size, 3), dtype=np.uint8)
    mask[:8], mask[20:24] = color, (255, 0, 0)
    Image.fromarray(image).save(folder / "images" / f"{name}.png")
    Image.fromarray(mask).save(folder / "masks" / f"{name}.png")


def _batch(name, ready=True, **kwargs):
    folder = Path("orchestration/incoming", name)
    _pair(folder / "crack500", "a", **({"seed": 100} | kwargs))
    if ready:
        (folder / "READY").touch()
    return folder


def _tree(*names):
    """Empreinte de chaque fichier des dossiers donnés."""
    return {
        p.as_posix(): sha256(p)
        for n in names
        for p in Path(n).rglob("*")
        if p.is_file()
    }


@pytest.fixture
def repo(tmp_path, monkeypatch):
    """Mini-dépôt : data/, checkpoint factice, dvc.yaml réel, params.yaml réduit."""
    monkeypatch.chdir(tmp_path)
    for name in ("ALLOW_TRAINING", "MLFLOW_TRACKING_URI"):
        monkeypatch.delenv(name, raising=False)
    Path("configs").mkdir()
    shutil.copy(ROOT / "configs/dataset.yaml", "configs/dataset.yaml")
    shutil.copy(ROOT / "dvc.yaml", "dvc.yaml")
    rows = []
    for i, split in enumerate(("training", "validation", "testing")):
        for j in range(4):
            _pair(Path("data", split, "crack500"), f"i{j}", seed=10 * i + j)
            image = f"data/{split}/crack500/images/i{j}.png"
            mask = Path("artifacts/processed/masks", split, f"i{j}.png")
            mask.parent.mkdir(parents=True, exist_ok=True)
            idx = np.zeros((64, 64), dtype=np.uint8)
            idx[:8], idx[20:24] = 1, 2
            Image.fromarray(idx).save(mask)
            rows.append(
                {"split": {"training": "train", "validation": "val"}.get(split, "test")}
                | {"source": "crack500", "image": image, "mask": mask.as_posix()}
                | {"width": 64, "height": 64, "exif_orientation": 1}
                | {"group": "crack500"}
            )
    pd.DataFrame(rows).to_csv("artifacts/processed/manifest.csv", index=False)
    flows.write_json(
        "artifacts/processed/class_stats.json",
        {"train_pixel_counts": [13000, 2000, 1000]},
    )
    Path(pipe.CHECKPOINT).parent.mkdir(parents=True)
    Path(pipe.CHECKPOINT).write_bytes(b"checkpoint factice")
    params = load_yaml(ROOT / "params.yaml")
    params["checkpoint"]["sha256"] = sha256(pipe.CHECKPOINT)
    params["data"].update(image_size=64, num_workers=0)
    params["model"]["pretrained"] = False
    params["train"].update(epochs=1, batch_size=2)
    Path("params.yaml").write_text(yaml.safe_dump(params), encoding="utf-8")
    return tmp_path


@pytest.fixture
def no_delay(monkeypatch):
    for task, module in ((ing.check_batch, ing), (pipe.outdated_stages, pipe)):
        fast = task.with_options(retry_delay_seconds=0)
        monkeypatch.setattr(module, task.fn.__name__, fast)


@pytest.fixture
def dvc(monkeypatch):
    """Doublure de DVC : enregistre les commandes ; ``status`` est modifiable par le test."""

    class Dvc:
        calls, status, fail = [], "{}", None

    Dvc.calls = []

    def run(cmd, timeout, **kwargs):
        assert cmd[:3] == [sys.executable, "-m", "dvc"]
        Dvc.calls.append(cmd[3:])
        if Dvc.fail and Dvc.fail(cmd[3:]):
            raise RuntimeError("échec simulé")
        return Dvc.status if cmd[3] == "status" else ""

    monkeypatch.setattr(pipe, "run_command", run)
    return Dvc


# --------------------------------------------------------------- outils communs


def test_root_never_overlaps_project_folders(repo):
    for bad in (".", "data", "data/new", "models", "runs/x", "mlflow", "reports"):
        with pytest.raises(ValueError, match="interdit"):
            flows.check_root(bad)
    assert not Path("data/new").exists()
    assert (flows.check_root() / ".gitignore").read_text(encoding="utf-8") == "*\n"


def test_run_command_reports_failure_and_kills_children(tmp_path):
    assert flows.run_command([sys.executable, "-c", "print('ok')"], 60).strip() == "ok"
    with pytest.raises(RuntimeError, match="Code 3"):
        flows.run_command([sys.executable, "-c", "raise SystemExit(3)"], 60)
    pid = tmp_path / "pid"
    child = f"import os,time; open({str(pid)!r},'w').write(str(os.getpid()))"
    child += "; time.sleep(120)"
    parent = f"import subprocess,sys; subprocess.run([sys.executable,'-c',{child!r}])"
    with pytest.raises(RuntimeError, match="Délai"):
        flows.run_command([sys.executable, "-c", parent], 10)
    time.sleep(0.5)
    assert not psutil.pid_exists(int(pid.read_text()))


# --------------------------------------------------------------- ingestion


def test_ingestion_accepts_valid_batch_once_and_leaves_data_untouched(repo):
    _batch("lot1")
    _batch("incomplet", ready=False, seed=200)
    before = _tree("data", "artifacts", "models", "orchestration/incoming")
    (report,) = ing.ingestion()
    assert report["batch"] == "lot1" and report["status"] == "accepted"
    assert report["pixel_counts"] == [64 * 52, 64 * 8, 64 * 4]
    df = pd.read_csv("orchestration/processed/lot1/manifest.csv")
    assert list(df["split"]) == ["train"]
    with Image.open(df["mask"][0]) as im:
        assert np.unique(np.array(im)).tolist() == [0, 1, 2]
    assert _tree("data", "artifacts", "models", "orchestration/incoming") == before
    assert ing.ingestion() == []  # déjà contrôlé ; « incomplet » n'est pas READY


def test_ingestion_rejects_invalid_batches(repo):
    _batch("couleur", color=(10, 20, 200))
    known = _batch("connue", seed=1)
    shutil.copy("data/testing/crack500/images/i0.png", known / "crack500/images/a.png")
    source = _batch("source", seed=2)
    (source / "crack500").rename(source / "inconnue")
    (_batch("sans_masque", seed=3) / "crack500/masks/a.png").unlink()
    (_batch("illisible", seed=4) / "crack500/images/a.png").write_bytes(b"xx")
    other = _batch("taille", seed=5)
    Image.new("RGB", (32, 32)).save(other / "crack500/masks/a.png")
    Path("orchestration/incoming/vide").mkdir()
    Path("orchestration/incoming/vide/READY").touch()
    expected = {
        "couleur": "hors palette",
        "connue": "déjà présente",
        "source": "non déclarée",
        "sans_masque": "sans masque",
        "illisible": "illisible",
        "taille": "différents",
        "vide": "lot vide",
    }
    reports = {r["batch"]: r for r in ing.ingestion()}
    assert reports.keys() == expected.keys()
    for name, text in expected.items():
        assert reports[name]["status"] == "rejected"
        assert text in " ".join(reports[name]["reasons"]), name
    assert not Path("orchestration/processed").exists()


def test_same_image_in_two_batches_is_rejected(repo):
    _batch("lot1")
    _batch("lot2")
    assert [r["status"] for r in ing.ingestion()] == ["accepted", "rejected"]
    _batch("lot3")  # et aussi lors d'un passage ultérieur
    assert [r["status"] for r in ing.ingestion()] == ["rejected"]


def test_ingestion_retries_then_isolates_a_failing_batch(repo, monkeypatch, no_delay):
    _batch("lot1")
    _batch("lot2", seed=200)
    attempts, real = [], ing.build_decoder

    def unstable(ds_cfg):
        attempts.append(1)
        if len(attempts) <= 3:  # lot1 : 1 essai + 2 nouvelles tentatives
            raise PermissionError("disque occupé")
        return real(ds_cfg)

    monkeypatch.setattr(ing, "build_decoder", unstable)
    with pytest.raises(RuntimeError, match="lot1"):
        ing.ingestion()
    assert len(attempts) == 4  # lot2 a été contrôlé malgré l'échec de lot1
    assert [p.stem for p in Path("orchestration/reports/ingestion").iterdir()] == [
        "lot2"
    ]
    (failure,) = Path("orchestration/failures").glob("ingestion_*.json")
    assert "lot1" in flows.read_json(failure)["message"]
    assert [r["batch"] for r in ing.ingestion()] == ["lot1"]  # repris ensuite


# --------------------------------------------------------------- pipeline DVC


def test_pipeline_runs_only_outdated_stages_in_order(repo, dvc):
    assert pipe.pipeline()["outdated"] == []
    assert dvc.calls == [["status", "--json", "evaluate", "export_onnx"]]
    dvc.status = 'avertissement\n{"export_onnx": [], "evaluate": []}'
    assert pipe.pipeline(check_only=True)["outdated"] == ["evaluate", "export_onnx"]
    assert len(dvc.calls) == 2  # check_only : aucun repro
    pipe.pipeline()
    assert dvc.calls[3:] == [
        ["repro", "--single-item", "evaluate"],
        ["repro", "--single-item", "export_onnx"],
    ]


def test_pipeline_retries_status_but_not_a_failed_stage(repo, dvc, no_delay):
    failures = iter([True, True])
    dvc.fail = lambda cmd: cmd[0] == "status" and next(failures, False)
    pipe.pipeline()
    assert len(dvc.calls) == 3  # verrou DVC : 2 échecs puis succès
    dvc.calls.clear()
    dvc.status, dvc.fail = '{"export_onnx": [], "evaluate": []}', lambda c: "repro" in c
    with pytest.raises(RuntimeError, match="échec simulé"):
        pipe.pipeline()
    assert [c[-1] for c in dvc.calls if c[0] == "repro"] == ["evaluate"]
    assert list(Path("orchestration/failures").glob("pipeline_*.json"))


def test_pipeline_never_touches_train_or_prepare(repo, dvc):
    for stage in ("train", "prepare"):
        with pytest.raises(ValueError, match="interdit"):
            pipe.run_stage.fn(stage)
    stages = load_yaml("dvc.yaml")
    stages["stages"]["train"]["frozen"] = False
    Path("dvc.yaml").write_text(yaml.safe_dump(stages), encoding="utf-8")
    with pytest.raises(RuntimeError, match="dégelés"):
        pipe.pipeline()
    assert not dvc.calls


def test_pipeline_stops_if_checkpoint_changed(repo, dvc):
    Path(pipe.CHECKPOINT).write_bytes(b"autre")
    with pytest.raises(RuntimeError, match="SHA256"):
        pipe.pipeline()
    assert not dvc.calls


# --------------------------------------------------------------- réentraînement


@pytest.fixture
def training(monkeypatch):
    """Doublure : compte les lancements d'entraînement ; aucun ne doit avoir lieu par défaut."""
    calls = []
    monkeypatch.setattr(retr, "run_command", lambda *a, **k: calls.append((a, k)))
    return calls


def _request_id():
    (path,) = Path("orchestration/requests").iterdir()
    return path.stem


def test_nothing_to_do_without_new_data(repo, training):
    state = retr.retraining(return_state=True)
    assert state.name == "RienAFaire" and not training
    assert not Path("orchestration/requests").exists()


@pytest.mark.parametrize("allow", [None, "1"])
@pytest.mark.parametrize("approve", [None, "", "000000000000"])
def test_blocked_without_explicit_approval(repo, training, monkeypatch, allow, approve):
    """ALLOW_TRAINING=1 seul ne suffit JAMAIS."""
    if allow:
        monkeypatch.setenv("ALLOW_TRAINING", allow)
    _batch("lot1")
    ing.ingestion()
    state = retr.retraining(approve=approve, return_state=True)
    assert state.name == "AttenteAutorisation" and not training
    assert not Path("orchestration/candidates").exists()
    first = _request_id()
    retr.retraining()
    assert _request_id() == first  # pas de demande en double


def test_blocked_with_approval_but_without_variable(repo, training):
    _batch("lot1")
    ing.ingestion()
    retr.retraining()
    state = retr.retraining(approve=_request_id(), return_state=True)
    assert state.name == "AttenteAutorisation" and "ALLOW_TRAINING" in state.message
    assert not training and not Path("orchestration/candidates").exists()


def test_refused_without_gpu(repo, training, monkeypatch):
    monkeypatch.setenv("ALLOW_TRAINING", "1")
    monkeypatch.setattr("torch.cuda.is_available", lambda: False)
    _batch("lot1")
    ing.ingestion()
    retr.retraining()
    with pytest.raises(RuntimeError, match="GPU"):
        retr.retraining(approve=_request_id())
    assert not training and not Path("orchestration/candidates").exists()


def test_approved_candidate_is_isolated(repo, monkeypatch, no_learning):
    """Parcours autorisé, avec les doublures de train.py : tout reste dans le candidat."""
    from src.models import train

    commands = []

    def fake_command(cmd, timeout, cwd, env):
        commands.append(cmd[1:])
        with monkeypatch.context() as m:  # même dossier et même environnement, sans processus
            m.chdir(cwd)
            m.setenv("MLFLOW_TRACKING_URI", env["MLFLOW_TRACKING_URI"])
            train.main(cmd[3:])

    monkeypatch.setattr(retr, "run_command", fake_command)
    monkeypatch.setattr(retr, "check_resources", lambda root: None)
    monkeypatch.setenv("ALLOW_TRAINING", "1")
    _batch("lot1")
    ing.ingestion()
    retr.retraining()
    request, before = _request_id(), _tree("data", "artifacts", "models")
    top = {p.name for p in Path().iterdir()}
    candidate = retr.retraining(approve=request)

    assert commands == [["-m", "src.models.train", "--config", "config.yaml"]]
    assert candidate["promoted"] is False
    folder = Path("orchestration/candidates", request)
    best = folder / "runs" / candidate["run"] / "best.pt"
    assert sha256(best) == candidate["sha256"]
    assert (folder / "mlflow/mlflow.db").is_file() and (folder / "mlruns").is_dir()
    assert _tree("data", "artifacts", "models") == before
    assert {p.name for p in Path().iterdir()} == top  # ni runs/, ni mlflow/, ni mlruns/
    df = pd.read_csv(folder / "manifest.csv")
    assert df["split"].value_counts().to_dict() == {"train": 5, "val": 4, "test": 4}
    stats = flows.read_json(folder / "class_stats.json")
    assert stats["train_pixel_counts"] == [13000 + 64 * 52, 2000 + 64 * 8, 1000 + 256]
    # lot consommé : plus rien à demander ; le candidat n'est jamais écrasé
    assert retr.retraining(return_state=True).name == "RienAFaire"
    with pytest.raises(FileExistsError):
        retr.prepare_candidate.fn("orchestration", candidate["request"])


# --------------------------------------------------------------- déclenchement et drift


def test_accepted_batch_triggers_a_request_not_a_training(repo, training, monkeypatch):
    monkeypatch.setenv("ALLOW_TRAINING", "1")
    _batch("refuse", color=(10, 20, 200))
    ing.ingestion()
    assert not Path("orchestration/requests").exists()
    _batch("lot1")
    ing.ingestion()
    assert _request_id() and not training
    assert not Path("orchestration/candidates").exists()


def _predictions(brightness, n=80, confidence=0.9):
    rng = np.random.default_rng(int(brightness))
    rows = []
    for i in range(n):
        crack = {"pixel_ratio": float(rng.uniform(0.01, 0.1)), "regions": 2}
        crack["mean_confidence"] = confidence * float(rng.uniform(0.9, 1))
        rows.append(
            {"event": "prediction", "timestamp": f"2026-12-14T00:{i:03d}"}
            | {"model_version": "R1", "image_width": 640, "image_height": 480}
            | {"brightness": float(rng.normal(brightness, 10))}
            | {"contrast": float(rng.normal(brightness / 3, 3))}
            | {"classes": {"crack": crack}}
        )
    return "\n".join(["INFO: Started", *map(json.dumps, rows)])


@pytest.fixture
def api(monkeypatch):
    """Doublures de ``docker logs`` et de Pushgateway."""
    sent = SimpleNamespace(log=_predictions(120), commands=[], pushed=[])

    def run(cmd, timeout):
        sent.commands.append(cmd)
        return sent.log

    monkeypatch.setattr(dri, "run_command", run)
    monkeypatch.setattr(
        dri, "push_to_gateway", lambda url, job, registry: sent.pushed.append(registry)
    )
    monkeypatch.setenv("PUSHGATEWAY_URL", "127.0.0.1:9091")
    Path("api.log").write_text(_predictions(121, n=300), encoding="utf-8")
    rows = read_log("api.log").drop(columns="timestamp")
    rows.to_csv("reference.csv", index=False)
    return sent


def test_drift_is_reported_and_published(repo, training, api):
    report = dri.drift(reference="reference.csv")
    assert api.commands == [["docker", "logs", "smartmunicipality-backend-1"]]
    assert report["data_drift"]["status"] == "stable"
    (registry,) = api.pushed
    assert registry.get_sample_value("sm_drift_status", {"group": "data"}) == 0
    assert registry.get_sample_value("sm_drift_predictions") == 80
    assert flows.read_json("orchestration/reports/drift/latest.json") == report
    assert not Path("orchestration/requests").exists()


def test_drift_metrics_are_those_of_the_alerts_and_dashboard(repo, api):
    dri.drift(reference="reference.csv")
    published = {m.name for m in api.pushed[0].collect()}
    for path in ("prometheus/alerts.yml", "grafana/dashboards/smartmunicipality.json"):
        text = (ROOT / "monitoring" / path).read_text(encoding="utf-8")
        used = set(re.findall(r"\bsm_drift_\w+", text))
        assert used and used <= published, path


def test_drift_triggers_a_request_only_with_new_data(repo, training, api, monkeypatch):
    """ALLOW_TRAINING=1 compris : un drift n'entraîne jamais."""
    monkeypatch.setenv("ALLOW_TRAINING", "1")
    api.log = _predictions(40)
    assert dri.drift(reference="reference.csv")["data_drift"]["status"] == "drift"
    assert api.pushed[0].get_sample_value("sm_drift_status", {"group": "data"}) == 2
    assert not Path("orchestration/requests").exists()  # rien de nouveau à apprendre
    calls = []
    monkeypatch.setattr(ing, "retraining", lambda **k: SimpleNamespace(name="-"))
    _batch("lot1")
    ing.ingestion()
    monkeypatch.setattr(
        dri, "retraining", lambda **k: calls.append(k) or retr.retraining(**k)
    )
    dri.drift(reference="reference.csv")
    assert _request_id() and not training
    assert calls == [{"root": "orchestration", "return_state": True}]


def test_visual_report_never_prevents_the_alert(repo, training, api, monkeypatch):
    """Evidently tourne à part : ses données sont celles du verdict, son échec est sans effet."""
    run, seen = dri.run_command, []

    def evidently(cmd, timeout):
        if Path(cmd[0]).name != "python-evidently":
            return run(cmd, timeout)
        assert Path(cmd[0]).is_absolute()  # sous Windows, un chemin relatif échoue
        seen.append(pd.read_csv(cmd[3]))
        raise RuntimeError("échec simulé")

    monkeypatch.setattr(dri, "run_command", evidently)
    monkeypatch.setenv("EVIDENTLY_PYTHON", "python-evidently")
    api.log = _predictions(40)
    report = dri.drift(reference="reference.csv")
    assert report["data_drift"]["status"] == "drift" and len(api.pushed) == 1
    assert len(seen[0]) == report["predictions"]


def test_drift_without_gateway_or_enough_predictions(repo, api, monkeypatch):
    monkeypatch.delenv("PUSHGATEWAY_URL")
    api.log = _predictions(40, n=10)
    report = dri.drift(reference="reference.csv")
    assert report["data_drift"]["status"] == "insufficient_data" and not api.pushed


# --------------------------------------------------------------- planification


def test_schedules_never_carry_an_approval(monkeypatch):
    found = {}
    for d in srv.deployments():
        (schedule,) = d.schedules
        found[d.flow_name] = schedule.schedule.cron
        assert not d.parameters, d.flow_name  # en particulier : jamais « approve »
    assert found == {
        "ingestion": "0 2 * * *",
        "drift": "0 5 * * *",
        "pipeline": "0 3 * * 1",
        "retraining": "0 4 1 * *",
    }
    monkeypatch.delenv("PREFECT_API_URL", raising=False)
    with pytest.raises(SystemExit, match="PREFECT_API_URL"):
        srv.main()
    assert os.environ["DO_NOT_TRACK"] == "1"
