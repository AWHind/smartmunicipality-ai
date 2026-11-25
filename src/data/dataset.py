"""Dataset PyTorch de segmentation (lit data/processed/manifest.csv)."""

from pathlib import Path

import albumentations as A
import numpy as np
import pandas as pd
import torch
from albumentations.pytorch import ToTensorV2
from PIL import Image
from torch.utils.data import Dataset

MEAN = (
    0.485,
    0.456,
    0.406,
)  # statistiques ImageNet FIXES : jamais calculées sur val/test
STD = (0.229, 0.224, 0.225)
SPLITS = ("train", "val", "test")


def build_transform(size, augment):
    steps = [A.Resize(size, size)]  # OpenCV INTER_LINEAR (identique au backend)
    if augment:  # augmentation UNIQUEMENT sur train
        steps += [
            A.HorizontalFlip(p=0.5),
            A.Affine(scale=(0.85, 1.15), rotate=(-10, 10), p=0.5),
            A.RandomBrightnessContrast(p=0.5),
        ]
    steps += [A.Normalize(mean=MEAN, std=STD), ToTensorV2()]
    return A.Compose(steps)


def image_key(row):
    """Identifiant stable d'une paire : 'source/nom' (même clé que prepare.py)."""
    return f"{row['source']}/{Path(row['image']).stem}"


class SegDataset(Dataset):
    def __init__(self, manifest, split, size=512, augment=False, limit=None):
        if split not in SPLITS:
            raise ValueError(f"split inconnu : {split}")
        df = pd.read_csv(manifest)
        df = df[df["split"] == split].reset_index(drop=True)
        if df.empty:
            raise SystemExit(f"Aucune ligne '{split}' dans {manifest}")
        self.df = df.head(limit).reset_index(drop=True) if limit else df
        self.split = split
        self.augment = bool(augment and split == "train")
        self.tf = build_transform(size, self.augment)

    def __len__(self):
        return len(self.df)

    @property
    def groups(self):
        return self.df["group"].tolist()

    @property
    def keys(self):
        return [image_key(r) for _, r in self.df.iterrows()]

    def __getitem__(self, i):
        row = self.df.iloc[i]
        # PIL n'applique PAS l'orientation EXIF : image et masque restent alignés (M11).
        # Ne pas remplacer par cv2.imread (qui applique l'EXIF par défaut) ni exif_transpose.
        with Image.open(row["image"]) as im:
            image = np.array(im.convert("RGB"))
        with Image.open(row["mask"]) as im:
            mask = np.array(im)
        out = self.tf(image=image, mask=mask)
        return out["image"], out["mask"].long()


def seed_worker(worker_id):
    """Graine distincte par worker (et par époque) pour l'augmentation albumentations.

    torch.initial_seed() vaut base_seed + worker_id, base_seed étant tiré du générateur
    du DataLoader : avec un générateur re-semé à chaque époque, l'augmentation est
    reproductible et différente d'un worker à l'autre.
    Indispensable : sans lui, albumentations (2.0.8) copie le même générateur dans
    chaque worker -> augmentations identiques d'un worker à l'autre (mesuré).
    """
    seed = torch.initial_seed() % 2**32
    np.random.seed(seed)
    info = torch.utils.data.get_worker_info()
    ds = info.dataset if info else None
    while ds is not None and not hasattr(ds, "tf"):  # Subset, ConcatDataset… -> dataset
        ds = getattr(ds, "dataset", None)
    tf = getattr(ds, "tf", None)
    if tf is not None and hasattr(tf, "set_random_seed"):
        tf.set_random_seed(seed)
