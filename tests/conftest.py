"""Fixtures : mini-projet SYNTHÉTIQUE dans un dossier temporaire.

Aucun test ne lit ni n'écrit dans data/, runs/, mlflow/ ou reports/ du dépôt : chaque
test qui écrit se place (chdir) dans tmp_path.
"""

import json
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ["srcA", "srcB"]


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
    monkeypatch.setenv("MLFLOW_TRACKING_URI", "sqlite:///mlflow/mlflow.db")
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
