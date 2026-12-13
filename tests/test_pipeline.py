"""Bout en bout sur données synthétiques (CPU) : runs, reprise, évaluation, comparaison, export.

train.main est exécuté avec les doublures de ``no_learning`` (conftest.py) : aucun modèle n'est
entraîné. Seul ``test_resume_with_real_training`` entraîne réellement ; il est ignoré par défaut.
"""

import json
import time

import pytest
import torch

from src.models import compare, evaluate, train
from tests.conftest import TRAIN_ARGS


def _state(run_dir):
    return torch.load(run_dir / "last.pt", map_location="cpu", weights_only=False)


def test_train_creates_unique_run_dir_and_files(project, no_learning):
    run_dir = train.main(TRAIN_ARGS + ["--epochs", "2", "--sync-dir", "drive"])
    assert run_dir.parent.name == "runs" and run_dir.name.startswith("r1_unet_resnet34")
    for f in (
        "config.yaml",
        "env.json",
        "last.pt",
        "best.pt",
        "history.json",
        "summary.json",
    ):
        assert (run_dir / f).exists(), f
    assert (run_dir / "figures/curves.png").exists()
    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    assert summary["status"] == "completed" and summary["epochs_done"] == 2
    hist = json.loads((run_dir / "history.json").read_text(encoding="utf-8"))
    assert set(hist[0]["val_per_source_miou_fg"]) == {"srcA", "srcB"}
    # copie de sauvegarde (Drive simulé) : run + store MLflow
    assert (project / "drive/runs" / run_dir.name / "best.pt").exists()
    assert (project / "drive/mlflow/mlflow.db").exists()
    assert not list(run_dir.rglob("*.tmp"))
    # un second run ne réutilise jamais le dossier du premier
    time.sleep(1.1)
    run2 = train.main(TRAIN_ARGS + ["--epochs", "1"])
    assert run2 != run_dir and (run_dir / "best.pt").exists()
    # un run terminé ne peut pas être « repris »
    with pytest.raises(SystemExit):
        train.main(["--resume", str(run_dir)])


def _full_and_resumed(project):
    """Même run, d'une traite puis interrompu et repris -> (état complet, état repris)."""
    full = train.main(TRAIN_ARGS + ["--epochs", "3"])
    time.sleep(1.1)
    part = train.main(TRAIN_ARGS + ["--epochs", "3", "--stop-after", "1"])
    assert _state(part)["epoch"] == 1 and not (part / "summary.json").exists()
    # simulation d'une session Colab neuve : le dossier local a disparu, seule la copie reste
    backup = project / "backup" / part.name
    backup.parent.mkdir()
    part.rename(backup)
    resumed = train.main(["--resume", str(backup)])
    assert resumed.name == part.name
    a, b = _state(full), _state(resumed)
    assert b["epoch"] == 3 and b["finished"]
    assert [h["epoch"] for h in b["history"]] == [1, 2, 3]
    assert a["scheduler_state"] == b["scheduler_state"]
    for k in a["model_state"]:
        assert torch.allclose(
            a["model_state"][k].float(), b["model_state"][k].float()
        ), k
    import mlflow

    run = mlflow.get_run(b["mlflow_run_id"])  # même run MLflow avant et après reprise
    hist = mlflow.MlflowClient().get_metric_history(run.info.run_id, "val_miou_fg")
    assert sorted(m.step for m in hist) == [1, 2, 3]
    return a, b


def test_resume_gives_same_result_as_uninterrupted(project, no_learning):
    a, b = _full_and_resumed(project)
    # état de l'optimiseur repris, et non réinitialisé : 3 époques de 4 lots
    steps = [s["optimizer_state"]["param_groups"][0]["n_steps"] for s in (a, b)]
    assert steps == [12, 12]
    # mêmes lots, dans le même ordre et avec la même augmentation, malgré l'interruption
    full, resumed = no_learning.batches[:12], no_learning.batches[12:]
    assert full == resumed and len(set(full)) == 12


@pytest.mark.real_training
def test_resume_with_real_training(project):
    """Égalité des poids APPRIS après reprise : invérifiable sans entraîner."""
    _full_and_resumed(project)


def test_class_weights_and_loss_guard(project):
    w = train.class_weights("data/processed/manifest.csv", 3)
    assert abs(sum(w) / 3 - 1) < 1e-9 and w[0] < w[1] and w[0] < w[2]
    cfg = (project / "configs/test_run.yaml").read_text(encoding="utf-8")
    (project / "configs/bad.yaml").write_text(
        cfg.replace("loss: ce_dice", "loss: dice"), encoding="utf-8"
    )
    with pytest.raises(SystemExit):
        train.main(["--config", "configs/bad.yaml", "--no-pretrained"])


def test_evaluate_rules_and_compare(project, no_learning):
    r1 = train.main(TRAIN_ARGS + ["--epochs", "1"])
    time.sleep(1.1)
    r2 = train.main(TRAIN_ARGS + ["--epochs", "1"])
    # le test exige --final
    with pytest.raises(SystemExit):
        evaluate.main(["--run-dir", str(r1), "--split", "test", "--latency-n", "3"])
    out_val = evaluate.main(
        ["--run-dir", str(r1), "--split", "val", "--latency-n", "3"]
    )
    rep = json.loads((out_val / "metrics.json").read_text(encoding="utf-8"))
    assert {"global", "by_source", "latency"} <= set(rep) and "low_risk" not in rep
    assert not (project / "reports/eval/test_ledger.csv").exists()
    # jamais d'écrasement d'un résultat existant
    with pytest.raises(SystemExit):
        evaluate.main(["--run-dir", str(r1), "--split", "val", "--latency-n", "3"])
    outs = []
    for r in (r1, r2):
        outs.append(
            evaluate.main(
                [
                    "--run-dir",
                    str(r),
                    "--split",
                    "test",
                    "--final",
                    "--latency-n",
                    "3",
                    "--mlflow",
                ]
            )
        )
    rep = json.loads((outs[0] / "metrics.json").read_text(encoding="utf-8"))
    assert rep["global"]["n_images"] == 8 and rep["low_risk"]["n_images"] == 7
    assert rep["exif_rotated"]["n_images"] == 1
    assert sum(m["n_images"] for m in rep["by_source"].values()) == 8
    ledger = (
        (project / "reports/eval/test_ledger.csv")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    assert len(ledger) == 3  # en-tête + 2 évaluations
    cmp_dir = compare.main(
        [
            "--split",
            "test",
            "--name",
            "t",
            "--eval",
            *map(str, outs),
            "--labels",
            "A",
            "B",
            "--qualitative",
        ]
    )
    for f in ("comparison.md", "global.csv", "by_source.csv", "qualitative.png"):
        assert (cmp_dir / f).exists(), f
    assert "n'isole pas" in (cmp_dir / "comparison.md").read_text(encoding="utf-8")
    with pytest.raises(SystemExit):
        compare.main(["--split", "test", "--name", "t", "--eval", *map(str, outs)])


def test_export_reuses_existing_test_evaluation(project, no_learning):
    run = train.main(TRAIN_ARGS + ["--epochs", "1"])
    args = ["--run-dir", str(run), "--split", "test", "--final", "--latency-n", "3"]
    with pytest.raises(SystemExit):  # pas encore évalué sur le test
        evaluate.main(args + ["--export"])
    evaluate.main(args)
    target = evaluate.main(args + ["--export"])
    meta = json.loads((target / "metadata.json").read_text(encoding="utf-8"))
    assert meta["parity"]["mask_agreement"] > 0.99 and meta["version"] == "1"
    ledger = (project / "reports/eval/test_ledger.csv").read_text(encoding="utf-8")
    assert len(ledger.splitlines()) == 2  # l'export n'a pas réévalué le test
    with pytest.raises(SystemExit):  # jamais d'écrasement du modèle exporté
        evaluate.main(args + ["--export"])
