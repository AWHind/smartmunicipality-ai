"""Inventaire et audit de Pothole Mix.

Usage :
  python -m src.data.audit inventory --root data
  python -m src.data.audit masks --dir data/training/crack500/masks --limit 300
  python -m src.data.audit check --config configs/dataset.yaml
  python -m src.data.audit overlays --config configs/dataset.yaml --per-source 4
  python -m src.data.audit duplicates --config configs/dataset.yaml --thr 4

Aucune commande n'écrit dans les dossiers de données : sorties dans reports/ uniquement.
"""

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image, ImageDraw

from src.data.prepare import IMG_EXT, build_decoder, list_pairs, load_mask_array
from src.utils.config import load_yaml


def inventory(root, max_depth=5):
    root = Path(root)
    if not root.exists():
        raise SystemExit(f"Introuvable : {root}")
    per_dir, samples = defaultdict(Counter), defaultdict(list)
    for p in sorted(root.rglob("*")):
        if p.is_file():
            per_dir[p.parent][p.suffix.lower() or "(sans ext.)"] += 1
            if len(samples[p.parent]) < 3:
                samples[p.parent].append(p.name)
    for d in sorted(per_dir):
        rel = d.relative_to(root)
        if len(rel.parts) <= max_depth:
            print(f"\n[{rel.as_posix() or '.'}]  {dict(per_dir[d])}")
            print("   exemples :", ", ".join(samples[d]))
    nested = [p for p in root.rglob("*.zip")]
    if nested:
        print("\nARCHIVES IMBRIQUÉES (à extraire aussi) :", *nested, sep="\n  ")
    for p in sorted(root.rglob("*")):
        if p.is_file() and p.name.lower().startswith("readme"):
            print(f"\n===== {p.relative_to(root)} (80 premières lignes) =====")
            lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
            print("\n".join(lines[:80]))


def inspect_masks(directory, limit=300):
    """Valeurs/couleurs réellement présentes dans les masques (tranche M2)."""
    files = [
        p for p in sorted(Path(directory).rglob("*")) if p.suffix.lower() in IMG_EXT
    ][:limit]
    modes, values = Counter(), Counter()
    for p in files:
        with Image.open(p) as im:
            modes[im.mode] += 1
            if im.mode in ("L", "P", "I;16", "I", "1"):
                arr = np.array(im).astype(np.int64)
                codes, counts = np.unique(arr, return_counts=True)
                for c, n in zip(codes, counts):
                    values[f"gris/indice {int(c)}"] += int(n)
            else:
                arr = np.array(im.convert("RGB")).astype(np.int64)
                code = (arr[..., 0] << 16) | (arr[..., 1] << 8) | arr[..., 2]
                codes, counts = np.unique(code, return_counts=True)
                for c, n in zip(codes, counts):
                    rgb = (int(c) >> 16, (int(c) >> 8) & 255, int(c) & 255)
                    values[f"RGB {rgb}"] += int(n)
    print(f"{len(files)} masques inspectés. Modes PIL : {dict(modes)}")
    print("Valeurs les plus fréquentes (pixels) :")
    for k, n in values.most_common(15):
        print(f"  {k:<28} {n}")
    if len(values) > 15:
        print(f"  ... {len(values)} valeurs distinctes au total.")
        print(
            "  ⚠️ Beaucoup de valeurs = compression JPEG ou anti-aliasing dans les masques."
        )


def dhash(path):
    with Image.open(path) as im:
        im.draft("L", (128, 128))
        g = np.asarray(im.convert("L").resize((9, 8), Image.BILINEAR), dtype=np.int16)
    return np.packbits((g[:, 1:] > g[:, :-1]).flatten())


def near_duplicates(h_ref, h_query, thr=4):
    n = 0
    for q in h_query:
        if np.unpackbits(h_ref ^ q, axis=1).sum(1).min() <= thr:
            n += 1
    return n


def exif_orientation(im):
    """Orientation EXIF (tag 0x0112) ; 1 = aucune rotation. Lue, jamais appliquée (M11)."""
    try:
        return int(im.getexif().get(0x0112, 1))
    except Exception:
        return 1


def check(config_path, limit=None):
    ds_cfg = load_yaml(config_path)
    classes = ds_cfg["classes"]
    decode = build_decoder(ds_cfg)
    enc = ds_cfg["mask"]["encoding"]
    report, hashes = {}, {}
    for split in ("train", "val", "test"):
        images, masks, common = list_pairs(ds_cfg, split)
        common = common[:limit] if limit else common
        info = {
            "images": len(images),
            "masks": len(masks),
            "paires": len(common),
            "images_sans_masque": len(set(images) - set(masks)),
            "masques_sans_image": len(set(masks) - set(images)),
        }
        sizes, pix, empty, far, size_mismatch, gray = (
            Counter(),
            np.zeros(len(classes)),
            0,
            0,
            [],
            0,
        )
        per_source = defaultdict(
            lambda: {"paires": 0, "exif_rotation": 0, "pixels": None}
        )
        for key in common:
            src = key.split("/")[0]
            with Image.open(images[key]) as im:
                w, h = im.size  # dimensions BRUTES (sans correction EXIF)
                gray += im.mode == "L"
                rotated = exif_orientation(im) != 1
            idx, n_far = decode(load_mask_array(masks[key], enc))
            if idx.shape != (h, w):
                size_mismatch.append(key)
            sizes[f"{w}x{h}"] += 1
            counts = np.bincount(idx.ravel(), minlength=len(classes))
            pix += counts
            empty += int(counts[1:].sum() == 0)
            far += n_far
            s = per_source[src]
            s["paires"] += 1
            s["exif_rotation"] += int(rotated)
            s["pixels"] = counts if s["pixels"] is None else s["pixels"] + counts
        info.update(
            {
                "tailles": dict(sizes.most_common(10)),
                "images_niveaux_de_gris": int(gray),
                "masques_sans_premier_plan": empty,
                "pixels_hors_tolerance": int(far),
                "masque_taille_differente_image": size_mismatch[:10],
                "proportion_pixels_par_classe": dict(
                    zip(classes, (pix / max(pix.sum(), 1)).round(5).tolist())
                ),
                "par_source": {
                    src: {
                        "paires": s["paires"],
                        "images_avec_rotation_exif": s["exif_rotation"],
                        "pixels_par_classe": dict(zip(classes, s["pixels"].tolist())),
                    }
                    for src, s in sorted(per_source.items())
                },
            }
        )
        hashes[split] = np.stack([dhash(images[k]) for k in common])
        report[split] = info
        print(f"\n== {split} ==")
        print(json.dumps(info, indent=2, ensure_ascii=False))
    report["quasi_doublons_val_vs_train"] = near_duplicates(
        hashes["train"], hashes["val"]
    )
    report["quasi_doublons_test_vs_train"] = near_duplicates(
        hashes["train"], hashes["test"]
    )
    print("\nQuasi-doublons (hash perceptuel, distance <= 4/64) :")
    print("  val  vs train :", report["quasi_doublons_val_vs_train"])
    print("  test vs train :", report["quasi_doublons_test_vs_train"])
    print("  (indication à vérifier visuellement, pas une preuve de fuite)")
    Path("reports").mkdir(exist_ok=True)
    Path("reports/data_audit.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )


def small_gray(path, side=64):
    """Vignette 64x64 en niveaux de gris (comparaison pixel à pixel des quasi-doublons)."""
    with Image.open(path) as im:
        im.draft("L", (256, 256))
        return np.asarray(
            im.convert("L").resize((side, side), Image.BILINEAR), dtype=np.float32
        )


def file_md5(path):
    return hashlib.md5(Path(path).read_bytes()).hexdigest()


def plate(paths, captions, height=360):
    """Planche côte à côte avec une légende au-dessus de chaque image."""
    tiles = []
    for p, cap in zip(paths, captions):
        with Image.open(p) as im:
            im = im.convert("RGB")
            im = im.resize((max(1, round(im.width * height / im.height)), height))
        tile = Image.new("RGB", (im.width, height + 22), "white")
        tile.paste(im, (0, 22))
        ImageDraw.Draw(tile).text((4, 4), cap, fill="black")
        tiles.append(tile)
    out = Image.new("RGB", (sum(t.width for t in tiles) + 8, height + 22), "white")
    x = 0
    for t in tiles:
        out.paste(t, (x, 0))
        x += t.width + 8
    return out


def duplicates(config_path, thr=4, max_plates=60, out="reports"):
    """Analyse détaillée des quasi-doublons val/test vs train (lecture seule).

    Pour chaque image val/test : image train la plus proche (dhash, distance de Hamming
    sur 64 bits). Si distance <= thr : paire candidate, complétée par l'écart moyen
    pixel à pixel (vignettes 64x64 gris, 0 = identique, 1 = opposé) et l'égalité
    exacte des fichiers (MD5). Ne modifie aucune donnée et ne change aucun split.
    """
    ds_cfg = load_yaml(config_path)
    keys, paths, bits = {}, {}, {}
    for split in ("train", "val", "test"):
        images, _, common = list_pairs(ds_cfg, split)
        keys[split] = common
        paths[split] = [images[k] for k in common]
        bits[split] = np.unpackbits(np.stack([dhash(p) for p in paths[split]]), axis=1)
    rows = []
    for split in ("val", "test"):
        for i, qb in enumerate(bits[split]):
            d = (bits["train"] != qb).sum(1)
            j = int(d.argmin())
            if int(d[j]) > thr:
                continue
            q_path, t_path = paths[split][i], paths["train"][j]
            mad = float(np.abs(small_gray(q_path) - small_gray(t_path)).mean() / 255)
            rows.append(
                {
                    "split": split,
                    "image": keys[split][i],
                    "train_image": keys["train"][j],
                    "source": keys[split][i].split("/")[0],
                    "train_source": keys["train"][j].split("/")[0],
                    "dhash_distance": int(d[j]),
                    "n_train_within_thr": int((d <= thr).sum()),
                    "pixel_mad_64": round(mad, 4),
                    "identical_file_md5": file_md5(q_path) == file_md5(t_path),
                    "image_path": q_path.as_posix(),
                    "train_path": t_path.as_posix(),
                }
            )
    rows.sort(key=lambda r: (r["dhash_distance"], r["pixel_mad_64"]))
    out = Path(out)
    fig_dir = out / "figures" / "near_duplicates"
    fig_dir.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(out / "near_duplicates.csv", index=False)
    summary = {"seuil_dhash": thr, "n_paires": len(rows)}
    for split in ("val", "test"):
        sub = [r for r in rows if r["split"] == split]
        summary[split] = {
            "paires": len(sub),
            "sur_total_split": len(keys[split]),
            "par_source": dict(Counter(r["source"] for r in sub)),
            "meme_source": sum(r["source"] == r["train_source"] for r in sub),
            "fichiers_identiques_md5": sum(r["identical_file_md5"] for r in sub),
            "par_distance": dict(
                sorted(Counter(r["dhash_distance"] for r in sub).items())
            ),
            "pixel_mad_64_quantiles": (
                np.quantile([r["pixel_mad_64"] for r in sub], [0, 0.5, 0.9, 1])
                .round(4)
                .tolist()
                if sub
                else []
            ),
        }
    (out / "near_duplicates_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    for r in rows[:max_plates]:
        caption = f"{r['split']} {r['image']}"
        ref = (
            f"train {r['train_image']}  d={r['dhash_distance']} mad={r['pixel_mad_64']}"
        )
        name = (
            f"{r['split']}__{r['image'].replace('/', '__')}__d{r['dhash_distance']}.jpg"
        )
        plate([r["image_path"], r["train_path"]], [caption, ref]).save(
            fig_dir / name, quality=85
        )
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print(
        f"{min(len(rows), max_plates)} planches dans {fig_dir} ; détail : {out}/near_duplicates.csv"
    )


def overlays(
    config_path,
    per_source=4,
    exif_per_orientation=4,
    out="reports/figures/audit_overlays",
):
    """Vérification VISUELLE de l'alignement image/masque (M2, M11).

    Pour chaque split et chaque source : image brute | image + masque décodé.
    Images AVEC rotation EXIF en priorité : jusqu'à `exif_per_orientation` images
    pour CHAQUE valeur d'orientation présente (3, 6, 8...), puis `per_source` sans
    rotation. L'image est lue SANS correction EXIF, exactement comme à l'entraînement.
    """
    ds_cfg = load_yaml(config_path)
    decode = build_decoder(ds_cfg)
    enc = ds_cfg["mask"]["encoding"]
    pal = np.array(
        [ds_cfg["viz_colors"][c] for c in ds_cfg["classes"]], dtype=np.float32
    )
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    n = 0
    for split in ("train", "val", "test"):
        images, masks, common = list_pairs(ds_cfg, split)
        by_src = defaultdict(list)
        for key in common:
            by_src[key.split("/")[0]].append(key)
        for src, keys in sorted(by_src.items()):
            orient = {}
            for key in keys:
                with Image.open(images[key]) as im:
                    orient[key] = exif_orientation(im)
            chosen = []
            for o in sorted({v for v in orient.values() if v != 1}):  # EXIF d'abord
                chosen += [k for k in keys if orient[k] == o][:exif_per_orientation]
            chosen += [k for k in keys if orient[k] == 1][:per_source]
            for key in chosen:
                with Image.open(images[key]) as im:
                    rgb = np.asarray(im.convert("RGB"), dtype=np.float32)
                idx, _ = decode(load_mask_array(masks[key], enc))
                ov = rgb.copy()
                fg = idx > 0
                ov[fg] = 0.45 * ov[fg] + 0.55 * pal[idx[fg]]
                side = Image.fromarray(
                    np.concatenate([rgb, ov], axis=1).astype(np.uint8)
                )
                side.thumbnail((1600, 1600))
                name = f"{split}__{src}__{Path(key).name}__exif{orient[key]}.jpg"
                side.save(out / name, quality=85)
                n += 1
    print(f"{n} planches écrites dans {out}. À ouvrir et vérifier UNE PAR UNE :")
    print(
        "  1) le masque recouvre exactement le défaut (pas de décalage ni de rotation) ;"
    )
    print("  2) fissures et nids-de-poule ont la couleur attendue (viz_colors) ;")
    print("  3) planches 'exif6' / 'exif8' de crack500 : alignement correct ?")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("inventory")
    a.add_argument("--root", required=True)
    b = sub.add_parser("masks")
    b.add_argument("--dir", required=True)
    b.add_argument("--limit", type=int, default=300)
    c = sub.add_parser("check")
    c.add_argument("--config", default="configs/dataset.yaml")
    c.add_argument("--limit", type=int, default=None)
    d = sub.add_parser("overlays")
    d.add_argument("--config", default="configs/dataset.yaml")
    d.add_argument("--per-source", type=int, default=4)
    d.add_argument("--exif-per-orientation", type=int, default=4)
    e = sub.add_parser("duplicates")
    e.add_argument("--config", default="configs/dataset.yaml")
    e.add_argument("--thr", type=int, default=4)
    e.add_argument("--max-plates", type=int, default=60)
    args = ap.parse_args()
    if args.cmd == "inventory":
        inventory(args.root)
    elif args.cmd == "masks":
        inspect_masks(args.dir, args.limit)
    elif args.cmd == "overlays":
        overlays(args.config, args.per_source, args.exif_per_orientation)
    elif args.cmd == "duplicates":
        duplicates(args.config, args.thr, args.max_plates)
    else:
        check(args.config, args.limit)


if __name__ == "__main__":
    main()
