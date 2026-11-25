"""src/models/test.py (évaluation finale) sur données SYNTHÉTIQUES uniquement.

Aucun test ne lit le vrai Test set, ni Google Drive, ni le store MLflow : tout se passe dans
le mini-projet temporaire de conftest.py. Les exécutions complètes de test.py sont lancées
dans un processus séparé (comme en vrai), ce qui permet de vérifier que mlflow n'est jamais
importé.
"""

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import torch
import yaml

from src.data.dataset import SegDataset
from src.models import evaluate
from src.models import test as final
from src.models.architecture import build_model
from src.models.metrics import metrics_from_confusion, run_eval

ROOT = Path(__file__).resolve().parents[1]
SPECS = [
    ("R1", "unet", "resnet34", 0),
    ("R2", "deeplabv3plus", "resnet18", 1),
    ("R3", "unet", "resnet34", 2),
]


def _sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def _val_miou(model, cfg, ds_cfg):
    ds = SegDataset("data/processed/manifest.csv", "val", cfg["data"]["image_size"])
    dl = torch.utils.data.DataLoader(ds, batch_size=8)
    conf, _ = run_eval(model, dl, torch.device("cpu"), 3)
    return metrics_from_confusion(conf, ds_cfg["classes"])["miou_fg"]


@pytest.fixture
def final_project(project):
    """3 checkpoints synthétiques (poids aléatoires) + quasi-doublons + configuration."""
    ds_cfg = yaml.safe_load(Path("configs/dataset.yaml").read_text(encoding="utf-8"))
    base = yaml.safe_load(Path("configs/test_run.yaml").read_text(encoding="utf-8"))
    base["data"].update(
        image_size=64, num_workers=0, manifest="data/processed/manifest.csv"
    )
    models = []
    for mid, arch, enc, seed in SPECS:
        torch.manual_seed(seed)
        cfg = json.loads(json.dumps(base))
        cfg["model"] = {"arch": arch, "encoder": enc, "pretrained": False}
        model = build_model(
            arch=arch, encoder=enc, num_classes=3, pretrained=False
        ).eval()
        ck = {
            "model_state": model.state_dict(),
            "cfg": cfg,
            "ds_cfg": ds_cfg,
            "epoch": 1,
            "val_miou_fg": _val_miou(model, cfg, ds_cfg),
            "mlflow_run_id": f"id{mid}",
            "run_dir": f"run_{mid}",
            "git_commit": "x",
            "dvc_data_md5": "untracked",
        }
        p = project / "ckpts" / mid / "best.pt"
        p.parent.mkdir(parents=True)
        torch.save(ck, p)
        models.append(
            {
                "id": mid,
                "label": f"{mid} {arch}",
                "checkpoint": p.as_posix(),
                "sha256": _sha(p),
            }
        )
    pd.DataFrame(
        [
            {"split": "test", "image": "srcB/img001", "train_image": "srcB/img003"},
            {"split": "val", "image": "srcA/img002", "train_image": "srcA/img004"},
        ]
    ).to_csv(project / "reports/near_duplicates.csv", index=False)
    cfg = {
        "manifest": "data/processed/manifest.csv",
        "risk_flags": "reports/test_risk_flags.csv",
        "near_duplicates": "reports/near_duplicates.csv",
        "expected_counts": {"all": 8, "low_risk": 7, "no_near_dup": 6},
        "models": models,
        "batch_size": 4,
        "val_check_tolerance": 1e-6,
        "bootstrap": {"n": 300, "seed": 7, "ci": 0.95, "stratify": "source"},
        "latency": {"n": 2, "warmup": 1},
        "qualitative_per_source": 1,
    }
    Path("configs/final_test.yaml").write_text(
        yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8"
    )
    return project


def _run(*args):
    env = {**os.environ, "PYTHONPATH": str(ROOT)}
    env.pop("MLFLOW_TRACKING_URI", None)
    return (
        subprocess.run(  # -X utf8 : même mode que la commande réelle (console Windows)
            [sys.executable, "-X", "utf8", "-m", "src.models.test", *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
        )
    )


def _snapshot(root):
    return {
        p.relative_to(root).as_posix(): p.stat().st_mtime_ns
        for p in Path(root).rglob("*")
        if p.is_file()
    }


def test_dry_run_checks_everything_and_writes_nothing(final_project):
    before = _snapshot(final_project)
    r = _run("--dry-run")
    assert r.returncode == 0, r.stdout + r.stderr
    assert (
        "SHA256 vérifié" in r.stdout
        and "'all': 8, 'low_risk': 7, 'no_near_dup': 6" in r.stdout
    )
    assert _snapshot(final_project) == before  # aucun fichier créé ni modifié


def test_wrong_sha_or_counts_abort_before_anything(final_project):
    cfg = yaml.safe_load(Path("configs/final_test.yaml").read_text(encoding="utf-8"))
    cfg["models"][1]["sha256"] = "0" * 64
    Path("configs/bad.yaml").write_text(yaml.safe_dump(cfg), encoding="utf-8")
    r = _run("--config", "configs/bad.yaml")
    assert r.returncode != 0 and "SHA256" in r.stdout + r.stderr
    cfg = yaml.safe_load(Path("configs/final_test.yaml").read_text(encoding="utf-8"))
    cfg["expected_counts"]["no_near_dup"] = 5
    Path("configs/bad2.yaml").write_text(yaml.safe_dump(cfg), encoding="utf-8")
    r = _run("--config", "configs/bad2.yaml")
    assert r.returncode != 0 and "Périmètres" in r.stdout + r.stderr
    assert (
        not Path("reports/final_test").exists()
        and not Path("reports/final_test.partial").exists()
    )
    assert not Path("reports/final_test_ledger.csv").exists()


def test_output_guards():
    with pytest.raises(SystemExit):
        final.check_output_dir("elsewhere/final")  # hors de reports/
    with pytest.raises(SystemExit):
        final.check_output_dir("H:/Mon Drive/smartmunicipality-runs/reports/x")


def test_val_check_mismatch_stops_before_test(final_project):
    cfg = yaml.safe_load(Path("configs/final_test.yaml").read_text(encoding="utf-8"))
    ck = torch.load(cfg["models"][0]["checkpoint"], weights_only=False)
    ck["val_miou_fg"] += 0.05  # prétraitement « faux » simulé
    p = Path("ckpts/R1b/best.pt")
    p.parent.mkdir()
    torch.save(ck, p)
    cfg["models"][0].update(checkpoint=p.as_posix(), sha256=_sha(p))
    Path("configs/bad.yaml").write_text(yaml.safe_dump(cfg), encoding="utf-8")
    r = _run("--config", "configs/bad.yaml")
    assert r.returncode != 0 and "Test NON évalué" in r.stdout + r.stderr
    part = Path("reports/final_test.partial")
    assert (part / "val_check.json").exists() and not (
        part / "per_image_confusion.npz"
    ).exists()
    assert not Path(
        "reports/final_test_ledger.csv"
    ).exists()  # le test n'a pas été évalué
    r = _run()  # le .partial laissé bloque toute relance silencieuse
    assert r.returncode != 0 and "existe déjà" in r.stdout + r.stderr


def test_full_run_outputs_metrics_and_protections(final_project):
    r = _run()
    assert r.returncode == 0, r.stdout + r.stderr
    out = Path("reports/final_test")
    assert out.is_dir() and not Path("reports/final_test.partial").exists()
    for f in (
        "run_info.json",
        "selection_by_validation.json",
        "val_check.json",
        "metrics_R1.json",
        "per_image_confusion.csv",
        "per_image_metrics.csv",
        "per_image_confusion.npz",
        "summary_global.csv",
        "summary_by_source.csv",
        "bootstrap_ci.csv",
        "bootstrap_paired_differences.csv",
        "bootstrap_method.json",
        "latency.json",
        "report.md",
        "SHA256SUMS.json",
        "figures/qualitative_fixed_rule.png",
        "figures/confusion_R2.png",
        "figures/bootstrap_miou_fg_no_near_dup.png",
        "figures/val_vs_test_miou_fg.png",
        "figures/by_source_miou_fg_all.png",
        "figures/per_image_miou_fg_boxplot.png",
    ):
        assert (out / f).exists(), f
    info = json.loads((out / "run_info.json").read_text(encoding="utf-8"))
    assert info["mlflow_blocked"] and info["counts"] == {
        "all": 8,
        "low_risk": 7,
        "no_near_dup": 6,
    }
    assert (
        not Path("mlflow").exists() and not Path("mlruns").exists()
    )  # aucun store créé
    # périmètres : définis à partir des drapeaux et des quasi-doublons (split test seulement)
    per = pd.read_csv(out / "test_images_perimeters.csv")
    assert not per.loc[
        per["key"] == "srcA/img000", "in_low_risk"
    ].item()  # image signalée
    assert not per.loc[per["key"] == "srcB/img001", "in_no_near_dup"].item()
    assert per.loc[per["key"] == "srcB/img001", "in_low_risk"].item()
    # mêmes résultats que l'évaluation existante (evaluate.py) pour chaque modèle
    conf = np.load(out / "per_image_confusion.npz")["conf"]
    for j, mid in enumerate(["R1", "R2", "R3"]):
        model, ck = evaluate.load_checkpoint(
            f"ckpts/{mid}/best.pt", torch.device("cpu")
        )
        rep, gconf, _, _ = evaluate.evaluate_split(
            model, ck, "test", torch.device("cpu")
        )
        assert np.array_equal(conf[:, j].sum(0), gconf.numpy())
        mine = json.loads((out / f"metrics_{mid}.json").read_text(encoding="utf-8"))
        assert mine["all"]["global"]["confusion"] == rep["global"]["confusion"]
        assert abs(mine["all"]["global"]["miou_fg"] - rep["global"]["miou_fg"]) < 1e-12
        assert (
            mine["all"]["global"]["n_images"] == 8
            and mine["low_risk"]["global"]["n_images"] == 7
        )
        assert mine["no_near_dup"]["global"]["n_images"] == 6
    sel = json.loads((out / "selection_by_validation.json").read_text(encoding="utf-8"))
    assert sel["written_before_test_inference"]
    ledger = pd.read_csv("reports/final_test_ledger.csv")
    assert len(ledger) == 3
    sums = json.loads((out / "SHA256SUMS.json").read_text(encoding="utf-8"))
    assert all(_sha(out / k) == v for k, v in sums.items())
    # relance : refusée (dossier existant), puis refusée (checkpoints déjà au registre)
    r = _run()
    assert r.returncode != 0 and "existe déjà" in r.stdout + r.stderr
    r = _run("--out", "reports/final_test_2")
    assert r.returncode != 0 and "déjà évalué" in r.stdout + r.stderr
    assert (
        not Path("reports/final_test_2").exists()
        and len(pd.read_csv("reports/final_test_ledger.csv")) == 3
    )


def test_vectorized_metrics_match_reference():
    rng = np.random.default_rng(0)
    for _ in range(50):
        c = rng.integers(0, 50, size=(3, 3))
        c[rng.integers(0, 3), :] = (
            0 if rng.random() < 0.3 else c[0, :]
        )  # classes parfois absentes
        ref = metrics_from_confusion(
            torch.from_numpy(c), ["background", "crack", "pothole"]
        )
        got = final.metrics_vectorized(c)
        for k in (
            "miou_fg",
            "dice_fg",
            "precision_fg",
            "recall_fg",
            "miou_all",
            "pixel_acc",
        ):
            assert np.allclose(got[k], ref[k], equal_nan=True), k
        assert np.allclose(got["iou_crack"], ref["iou"]["crack"], equal_nan=True)


def test_bootstrap_reproducible_and_paired():
    rng = np.random.default_rng(1)
    conf = rng.integers(0, 100, size=(40, 3, 3, 3))
    strata = np.array(["a"] * 25 + ["b"] * 14 + ["c"])
    ids = ["M1", "M2", "M3"]
    c1, p1, s1 = final.bootstrap_paired(conf, strata, ids, 500, seed=11)
    c2, p2, s2 = final.bootstrap_paired(conf, strata, ids, 500, seed=11)
    assert c1.equals(c2) and p1.equals(p2)  # même graine -> résultats identiques
    assert all(np.array_equal(s1[k], s2[k], equal_nan=True) for k in s1)
    c3, _, _ = final.bootstrap_paired(conf, strata, ids, 500, seed=12)
    assert not c1.equals(c3)
    # appariement : deux modèles identiques -> différence nulle à chaque tirage
    same = conf.copy()
    same[:, 1] = same[:, 0]
    _, pairs, s = final.bootstrap_paired(same, strata, ids, 200, seed=3)
    assert np.array_equal(s["miou_fg"][:, 0], s["miou_fg"][:, 1])
    row = pairs[
        (pairs.metric == "miou_fg") & (pairs.model_a == "M1") & (pairs.model_b == "M2")
    ].iloc[0]
    assert (
        row.diff_a_minus_b == 0
        and row.ci_low == 0
        and row.ci_high == 0
        and row.p_boot == 1
    )
    # estimation ponctuelle = métrique sur le cumul de toutes les images
    est = c1[(c1.metric == "miou_fg") & (c1.model == "M1")].estimate.item()
    ref = metrics_from_confusion(torch.from_numpy(conf[:, 0].sum(0)), ["b", "c", "p"])[
        "miou_fg"
    ]
    assert abs(est - ref) < 1e-12
    assert (pairs.p_holm >= pairs.p_boot - 1e-12).all()
