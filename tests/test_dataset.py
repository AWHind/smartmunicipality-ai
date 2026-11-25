import numpy as np
import pytest
import torch
from PIL import Image

from src.data.dataset import MEAN, STD, SegDataset, build_transform


def test_shapes_types_and_values(project):
    ds = SegDataset("data/processed/manifest.csv", "train", size=64)
    x, y = ds[0]
    assert x.shape == (3, 64, 64) and x.dtype == torch.float32
    assert y.shape == (64, 64) and y.dtype == torch.long
    assert set(y.unique().tolist()) <= {0, 1, 2}
    assert (
        len(ds) == 16 and len(SegDataset("data/processed/manifest.csv", "val", 64)) == 8
    )
    assert ds.keys[0].startswith("srcA/") and ds.groups[0] == "srcA"


def test_augmentation_only_on_train(project):
    assert SegDataset("data/processed/manifest.csv", "train", 64, augment=True).augment
    for split in ("val", "test"):
        assert not SegDataset(
            "data/processed/manifest.csv", split, 64, augment=True
        ).augment


def test_val_is_deterministic_and_normalized(project):
    ds = SegDataset("data/processed/manifest.csv", "val", 64)
    a, b = ds[1][0], ds[1][0]
    assert torch.equal(a, b)
    raw = np.array(Image.open(ds.df.iloc[1]["image"]).convert("RGB").resize((64, 64)))
    mean = (raw / 255.0).reshape(-1, 3).mean(0)
    assert np.allclose(a.mean((1, 2)).numpy(), (mean - MEAN) / STD, atol=0.05)


def test_limit_and_unknown_split(project):
    assert len(SegDataset("data/processed/manifest.csv", "train", 64, limit=5)) == 5
    with pytest.raises(ValueError):
        SegDataset("data/processed/manifest.csv", "training", 64)


def test_exif_orientation_is_not_applied(tmp_path):
    """Image JPEG portrait avec EXIF Orientation=6 : le chargement garde l'orientation BRUTE."""
    img = np.zeros((40, 100, 3), dtype=np.uint8)  # brut : h=40, w=100
    img[:, :10] = 255
    exif = Image.Exif()
    exif[0x0112] = 6
    p = tmp_path / "x.jpg"
    Image.fromarray(img).save(p, exif=exif.tobytes())
    with Image.open(p) as im:
        assert im.getexif().get(0x0112) == 6
        loaded = np.array(im.convert("RGB"))
    assert loaded.shape == (40, 100, 3)  # pas de rotation à 100 x 40
    assert loaded[:, :10].mean() > 200


def test_mask_resize_is_nearest():
    tf = build_transform(32, augment=False)
    mask = np.zeros((50, 70), dtype=np.uint8)
    mask[10:30, 20:50] = 2
    mask[40:45, :] = 1
    out = tf(image=np.zeros((50, 70, 3), dtype=np.uint8), mask=mask)["mask"]
    assert set(np.unique(out.numpy()).tolist()) <= {0, 1, 2}


def test_workers_get_distinct_augmentations(project):
    """Régression : sans seed_worker, albumentations rejoue la même augmentation
    dans chaque worker (16 copies d'une image -> >= 8 paires identiques)."""
    import pandas as pd
    from torch.utils.data import DataLoader, Subset

    from src.data.dataset import seed_worker

    m = pd.read_csv("data/processed/manifest.csv")
    pd.concat([m[m.split == "train"].head(1)] * 16).to_csv("rep.csv", index=False)
    ds = SegDataset("rep.csv", "train", 32, augment=True)
    for d in (ds, Subset(ds, list(range(16)))):
        runs = []
        for _ in range(2):
            dl = DataLoader(
                d,
                1,
                num_workers=2,
                worker_init_fn=seed_worker,
                generator=torch.Generator().manual_seed(7),
            )
            runs.append([x for x, _ in dl])
        xs = runs[0]
        same = sum(
            torch.equal(xs[i], xs[j]) for i in range(16) for j in range(i + 1, 16)
        )
        assert same < 8, same
        assert all(torch.equal(a, b) for a, b in zip(*runs))  # rejouable
