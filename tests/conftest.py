"""Fixtures : mini-projet SYNTHÉTIQUE dans un dossier temporaire.

Aucun test ne lit ni n'écrit dans data/, runs/, mlflow/ ou reports/ du dépôt : chaque
test qui écrit se place (chdir) dans tmp_path.

Aucun test n'entraîne de modèle : un garde-fou global (``forbid_training``) fait échouer tout
pas d'optimiseur réel et tout lancement d'entraînement dans un sous-processus. Les tests de
l'orchestration de train.py utilisent les doublures de ``no_learning``. Les seuls tests avec un
vrai apprentissage portent le marqueur ``real_training`` : ignorés par défaut, et toujours en CI.
"""

import hashlib
import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
import torch
import yaml
from PIL import Image
from torch.optim.optimizer import register_optimizer_step_pre_hook

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ["srcA", "srcB"]
TRAINING_COMMAND = re.compile(r"src\.(models\.(train|run_all)|pipeline\.train_stage)\b")


# --------------------------------------------------------------- aucun entraînement
def training_tests_allowed(env=os.environ):
    """Vrais entraînements synthétiques : jamais en CI, sinon seulement sur demande explicite."""
    in_ci = "true" in (env.get("CI"), env.get("GITHUB_ACTIONS"))
    return not in_ci and env.get("ALLOW_TRAINING_TESTS") == "1"


def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "real_training: entraîne un modèle synthétique (local, ALLOW_TRAINING_TESTS=1)",
    )


def pytest_collection_modifyitems(items):
    if not training_tests_allowed():
        skip = pytest.mark.skip(
            reason="entraînement synthétique réel : local, ALLOW_TRAINING_TESTS=1"
        )
        for item in items:
            if item.get_closest_marker("real_training"):
                item.add_marker(skip)


class FrozenOptimizer(torch.optim.Optimizer):
    """Doublure d'AdamW : compte les pas (état sauvegardé et repris), ne modifie aucun poids."""

    def __init__(self, params, lr, weight_decay=0.0):
        super().__init__(params, {"lr": lr, "weight_decay": weight_decay, "n_steps": 0})

    def step(self, closure=None):
        for group in self.param_groups:
            group["n_steps"] += 1


@pytest.fixture(autouse=True)
def forbid_training(request, monkeypatch):
    """Échec immédiat si un test met à jour des poids ou lance un entraînement."""
    if request.node.get_closest_marker("real_training"):
        yield
        return

    def check_optimizer(optimizer, args, kwargs):
        if type(optimizer) is not FrozenOptimizer:
            raise AssertionError("Entraînement interdit dans les tests")

    popen_init = subprocess.Popen.__init__

    def check_command(self, args, *rest, **kwargs):
        text = args if isinstance(args, str) else " ".join(map(str, args))
        if TRAINING_COMMAND.search(text):
            raise AssertionError(f"Entraînement interdit dans les tests : {text}")
        popen_init(self, args, *rest, **kwargs)

    monkeypatch.setattr(subprocess.Popen, "__init__", check_command)
    handle = register_optimizer_step_pre_hook(check_optimizer)
    yield
    handle.remove()


@pytest.fixture
def no_learning(monkeypatch):
    """Exécute train.main SANS apprentissage : ni gradient, ni mise à jour des poids.

    Restent réels : configuration, données, modèle (poids aléatoires figés), évaluation sur la
    validation, checkpoints, reprise, MLflow, figures et copies. ``batches`` contient l'empreinte
    des masques de chaque lot, dans l'ordre reçu (ordre et augmentation des données).
    """
    from src.models import train

    batches = []

    def frozen_model(*args, **kwargs):
        model = build_model(*args, **kwargs).eval().requires_grad_(False)
        model.train = lambda mode=True: model  # BatchNorm figée aussi
        return model

    class ConstantLoss:
        def __init__(self, kind, weights=None):
            pass

        def __call__(self, logits, target):
            batches.append(hashlib.sha256(target.numpy().tobytes()).hexdigest())
            loss = torch.tensor(1.0)
            loss.backward = lambda: None  # aucun gradient calculé
            return loss

    build_model = train.build_model
    monkeypatch.setattr(train, "build_model", frozen_model)
    monkeypatch.setattr(train, "SegLoss", ConstantLoss)
    monkeypatch.setattr(torch.optim, "AdamW", FrozenOptimizer)
    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)
    return SimpleNamespace(batches=batches)


# --------------------------------------------------------------- mini-projet


def _pair(rng, h, w):
    """Image bruitée + masque cohérent : fissure = ligne sombre, nid-de-poule = disque clair."""
    img = rng.integers(90, 140, size=(h, w, 3), dtype=np.uint8)
    mask = np.zeros((h, w), dtype=np.uint8)
    r = rng.integers(2, h - 2)
    mask[r - 1 : r + 1, :] = 1
    img[mask == 1] = 30
    cy, cx, rad = rng.integers(8, h - 8), rng.integers(8, w - 8), 6
    yy, xx = np.ogrid[:h, :w]
    disk = (yy - cy) ** 2 + (xx - cx) ** 2 <= rad**2
    mask[disk] = 2
    img[disk] = 220
    return img, mask


@pytest.fixture
def project(tmp_path, monkeypatch):
    """Crée data/processed/{manifest.csv,class_stats.json,masks}, images, configs."""
    rng = np.random.default_rng(0)
    rows, counts = [], np.zeros(3, dtype=np.int64)
    sizes = {"train": 16, "val": 8, "test": 8}
    for split, n in sizes.items():
        for i in range(n):
            src = SOURCES[i % 2]
            h, w = (48, 80) if i % 3 == 0 else (64, 64)  # tailles variées, non carrées
            img, mask = _pair(rng, h, w)
            ip = tmp_path / "raw" / split / src / f"img{i:03d}.png"
            mp = tmp_path / "data/processed/masks" / split / src / f"img{i:03d}.png"
            ip.parent.mkdir(parents=True, exist_ok=True)
            mp.parent.mkdir(parents=True, exist_ok=True)
            Image.fromarray(img).save(ip)
            Image.fromarray(mask, mode="L").save(mp)
            if split == "train":
                counts += np.bincount(mask.ravel(), minlength=3)
            rows.append(
                {
                    "split": split,
                    "source": src,
                    "image": ip.relative_to(tmp_path).as_posix(),
                    "mask": mp.relative_to(tmp_path).as_posix(),
                    "width": w,
                    "height": h,
                    "exif_orientation": 6 if (split == "test" and i == 0) else 1,
                    "group": src,
                }
            )
    proc = tmp_path / "data/processed"
    pd.DataFrame(rows).to_csv(proc / "manifest.csv", index=False)
    (proc / "class_stats.json").write_text(
        json.dumps(
            {
                "classes": ["background", "crack", "pothole"],
                "train_pixel_counts": counts.tolist(),
            }
        ),
        encoding="utf-8",
    )
    (tmp_path / "configs").mkdir()
    shutil.copy(ROOT / "configs/dataset.yaml", tmp_path / "configs/dataset.yaml")
    cfg = yaml.safe_load(
        (ROOT / "configs/r1_unet_wce_dice.yaml").read_text(encoding="utf-8")
    )
    cfg["train"].update(batch_size=4, epochs=3, patience=10)
    cfg["mlflow"]["experiment"] = "pytest"
    (tmp_path / "configs/test_run.yaml").write_text(
        yaml.safe_dump(cfg), encoding="utf-8"
    )
    (tmp_path / "reports").mkdir()
    pd.DataFrame(
        [{"image": "srcA/img000", "source": "srcA", "risk_reason": "test"}]
    ).to_csv(tmp_path / "reports/test_risk_flags.csv", index=False)
    monkeypatch.chdir(tmp_path)
    # URI absolue : MLflow garde en cache la connexion d'une URI, commune à tous les tests sinon
    db = (tmp_path / "mlflow/mlflow.db").as_posix()
    monkeypatch.setenv("MLFLOW_TRACKING_URI", f"sqlite:///{db}")
    return tmp_path


TRAIN_ARGS = [
    "--config",
    "configs/test_run.yaml",
    "--no-pretrained",
    "--num-workers",
    "0",
    "--image-size",
    "64",
]
