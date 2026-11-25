"""Conversion des masques bruts en indices de classe + manifeste.

Usage : python -m src.data.prepare --config configs/dataset.yaml
"""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image
from tqdm import tqdm

from src.utils.config import load_yaml

IMG_EXT = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff"}


def list_pairs(ds_cfg, split):
    """Associe images et masques de <split>/<source>/{images,masks} par 'source/nom'.

    Structure réelle du dataset reçu (mesurée). Échoue explicitement si une source
    est absente, non déclarée, ou si deux fichiers ont le même nom sans extension.
    """
    split_dir = Path(ds_cfg["splits"][split])
    lay, sources = ds_cfg["layout"], ds_cfg["sources"]
    found = sorted(p.name for p in split_dir.iterdir() if p.is_dir())
    if found != sorted(sources):
        raise SystemExit(
            f"[{split}] sources trouvées {found} != sources configurées {sorted(sources)}"
        )
    images, masks = {}, {}
    for source in sources:
        for sub, store in ((lay["images_dir"], images), (lay["masks_dir"], masks)):
            d = split_dir / source / sub
            if not d.is_dir():
                raise SystemExit(f"Dossier manquant : {d}")
            for p in sorted(d.iterdir()):
                if p.is_file() and p.suffix.lower() in IMG_EXT:
                    key = f"{source}/{p.stem}"
                    if key in store:
                        raise SystemExit(
                            f"Nom en double (extensions différentes ?) : {key}"
                        )
                    store[key] = p
    return images, masks, sorted(set(images) & set(masks))


def load_mask_array(path, encoding):
    with Image.open(path) as im:
        if encoding == "rgb":
            return np.array(im.convert("RGB"))
        return np.array(im if im.mode in ("L", "P", "I;16", "I") else im.convert("L"))


def build_decoder(ds_cfg):
    """Retourne decode(arr) -> (indices uint8, nb de pixels hors tolérance)."""
    m, classes = ds_cfg["mask"], ds_cfg["classes"]
    tol = int(m.get("tolerance", 0))
    if m["encoding"] == "rgb":
        ref = np.array([m["palette"][c] for c in classes], dtype=np.int32)

        def decode(arr):
            if arr.ndim == 2:
                arr = np.stack([arr] * 3, axis=-1)
            d = ((arr[..., :3].astype(np.int32)[:, :, None, :] - ref) ** 2).sum(-1)
            return d.argmin(-1).astype(np.uint8), int((d.min(-1) > tol**2).sum())

    else:
        ref = np.array([m["gray_values"][c] for c in classes], dtype=np.int32)

        def decode(arr):
            if arr.ndim == 3:
                arr = arr[..., 0]
            d = np.abs(arr.astype(np.int32)[..., None] - ref)
            return d.argmin(-1).astype(np.uint8), int((d.min(-1) > tol).sum())

    return decode


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="configs/dataset.yaml")
    ap.add_argument("--out", default="data/processed")
    args = ap.parse_args()

    ds_cfg = load_yaml(args.config)
    classes, enc = ds_cfg["classes"], ds_cfg["mask"]["encoding"]
    if ds_cfg.get("exif", {}).get("apply_orientation", False):
        raise SystemExit("exif.apply_orientation=true non pris en charge (voir M11).")
    decode = build_decoder(ds_cfg)
    out = Path(args.out)
    rows, stats = [], {"classes": classes}

    for split in ("train", "val", "test"):
        images, masks, common = list_pairs(ds_cfg, split)
        if set(images) != set(masks):
            raise SystemExit(
                f"[{split}] images sans masque : {sorted(set(images) - set(masks))[:5]} ; "
                f"masques sans image : {sorted(set(masks) - set(images))[:5]}"
            )
        counts = np.zeros(len(classes), dtype=np.int64)
        for key in tqdm(common, desc=split):
            with Image.open(images[key]) as im:
                w, h = im.size  # dimensions BRUTES : aucune correction EXIF (M11)
                orientation = int(im.getexif().get(0x0112, 1))
            idx, n_far = decode(load_mask_array(masks[key], enc))
            if n_far:
                raise SystemExit(
                    f"{key} : {n_far} pixel(s) hors palette — relancer `audit check` (M2)."
                )
            if idx.shape != (h, w):
                raise SystemExit(
                    f"Taille image/masque différente : {key} {(w, h)} vs {idx.shape[::-1]}"
                )
            dst = out / "masks" / split / f"{key}.png"
            dst.parent.mkdir(parents=True, exist_ok=True)
            Image.fromarray(idx, mode="L").save(dst)
            counts += np.bincount(idx.ravel(), minlength=len(classes))
            source = key.split("/")[0]
            rows.append(
                {
                    "split": split,
                    "source": source,
                    "image": images[key].as_posix(),
                    "mask": dst.as_posix(),
                    "width": w,
                    "height": h,
                    "exif_orientation": orientation,
                    "group": source,  # identifiant de source réel (§ 3.3)
                }
            )
        stats[f"{split}_pixel_counts"] = counts.tolist()

    pd.DataFrame(rows).to_csv(out / "manifest.csv", index=False)
    (out / "class_stats.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    print(f"{len(rows)} paires écrites dans {out}/manifest.csv")


if __name__ == "__main__":
    main()
