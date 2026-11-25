"""run_all : ne reprend que l'incomplet, ignore les runs de test, protège le test set."""

import os

import pytest
import yaml

from src.models import run_all, train
from tests.conftest import ROOT


def _cfg(project, name, run_name):
    cfg = yaml.safe_load(
        (project / "configs/test_run.yaml").read_text(encoding="utf-8")
    )
    cfg["run_name"] = run_name
    cfg["data"].update(image_size=64, num_workers=0)
    cfg["model"]["pretrained"] = False
    cfg["train"]["epochs"] = 2
    path = f"configs/{name}.yaml"
    (project / path).write_text(yaml.safe_dump(cfg), encoding="utf-8")
    return path


def test_plan_resume_and_skip(project, monkeypatch):
    monkeypatch.setenv(
        "PYTHONPATH", str(ROOT) + os.pathsep + os.getenv("PYTHONPATH", "")
    )
    a, b = _cfg(project, "a", "runa"), _cfg(project, "b", "runb")
    monkeypatch.setattr(run_all, "CONFIGS", {"R1": a, "R2": b})
    runs = project / "drive/runs"
    # run de test (option --limit) : jamais compté comme un vrai run
    train.main(["--config", a, "--limit", "8", "--sync-dir", "drive"])
    # R2 interrompu après 1 époque
    interrupted = train.main(
        ["--config", b, "--stop-after", "1", "--sync-dir", "drive"]
    )
    p = run_all.plan(runs)
    assert p["R1"][0] == "new" and p["R2"][0] == "resume"
    assert p["R2"][1].name == interrupted.name
    with pytest.raises(SystemExit):  # test set interdit tant que tout n'est pas terminé
        run_all.evaluate_all("drive")
    run_all.train_all("drive")
    p = run_all.plan(runs)
    assert p["R1"][0] == "skip" and p["R2"][0] == "skip"
    assert p["R2"][1].name == interrupted.name  # repris dans le MÊME dossier
    assert len(run_all.run_dirs_for(b, runs)) == 1
    assert len(run_all.run_dirs_for(a, runs)) == 1  # le run --limit est ignoré
    n_dirs = len(list(runs.iterdir()))
    run_all.train_all("drive")  # tout est terminé : aucun nouveau run
    assert len(list(runs.iterdir())) == n_dirs
