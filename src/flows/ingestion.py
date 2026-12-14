"""Flow d'ingestion : contrôle les nouveaux lots déposés dans orchestration/incoming/.

Un lot n'est lu qu'une fois son fichier READY présent (copie terminée), et une seule fois : le
rapport existant fait foi. Les fichiers reçus ne sont ni déplacés, ni modifiés, ni supprimés, et
rien n'est écrit dans data/ : data.dvc garde son empreinte. Un lot accepté déclenche aussitôt le
flow retraining, qui écrit une DEMANDE et attend une décision : il n'entraîne rien.

Usage : python -m src.flows.ingestion
"""

import hashlib
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image
from prefect import flow, get_run_logger, task

from src.data.prepare import IMG_EXT, build_decoder, load_mask_array
from src.flows import ROOT, check_root, read_json, report_failure, write_json
from src.flows.retraining import retraining
from src.utils.config import load_yaml

DATASET_CONFIG = "configs/dataset.yaml"
MAX_REASONS = 50


def md5(path):
    return hashlib.md5(Path(path).read_bytes()).hexdigest()


def images_by_key(folder, source):
    """{"source/nom": chemin} ; un nom présent deux fois (autre extension) est une erreur."""
    files = [
        p
        for p in sorted(folder.glob("*"))
        if p.is_file() and p.suffix.lower() in IMG_EXT
    ]
    twice = [n for n, k in Counter(p.stem for p in files).items() if k > 1]
    return {f"{source}/{p.stem}": p for p in files}, twice


def check_pair(image, mask, decode, encoding):
    """-> (masque en indices, largeur, hauteur, orientation EXIF) ; ValueError si invalide."""
    try:
        with Image.open(image) as im:
            im.load()
            (w, h), orientation = im.size, int(im.getexif().get(0x0112, 1))
        idx, n_far = decode(load_mask_array(mask, encoding))
    except OSError as e:
        raise ValueError(f"fichier illisible ({e})") from e
    if n_far:
        raise ValueError(f"{n_far} pixel(s) de masque hors palette")
    if idx.shape != (h, w):
        raise ValueError(f"image {(w, h)} et masque {idx.shape[::-1]} différents")
    return idx, w, h, orientation


def add_accepted(known, root, report):
    if report["status"] == "accepted":
        manifest = Path(root, "processed", report["batch"], "manifest.csv")
        for image in pd.read_csv(manifest)["image"]:
            known.setdefault(Path(image).stat().st_size, []).append(image)


@task
def find_batches(root):
    """Lots complets (READY) sans rapport : un lot déjà contrôlé n'est jamais repris."""
    incoming, reports = Path(root, "incoming"), Path(root, "reports/ingestion")
    return [
        d.name
        for d in sorted(incoming.iterdir())
        if (d / "READY").is_file() and not (reports / f"{d.name}.json").exists()
    ]


@task(retries=2, retry_delay_seconds=30)
def index_known_images(root, dataset_config):
    """{taille: [chemins]} des images du jeu (train, val ET test) et des lots déjà acceptés."""
    ds_cfg, known = load_yaml(dataset_config), {}
    for folder in ds_cfg["splits"].values():
        if not Path(folder).is_dir():
            raise FileNotFoundError(f"{folder} absent : doublons invérifiables.")
        for p in Path(folder).glob(f"*/{ds_cfg['layout']['images_dir']}/*"):
            known.setdefault(p.stat().st_size, []).append(p.as_posix())
    for path in sorted(Path(root, "reports/ingestion").glob("*.json")):
        add_accepted(known, root, read_json(path))
    return known


@task(retries=2, retry_delay_seconds=30, task_run_name="check_batch-{name}")
def check_batch(root, name, known, dataset_config):
    """Contrôle un lot, convertit ses masques s'il est valide, puis écrit son rapport."""
    root, ds_cfg = Path(root), load_yaml(dataset_config)
    batch, out = root / "incoming" / name, root / "processed" / name
    layout, classes = ds_cfg["layout"], ds_cfg["classes"]
    decode, encoding = build_decoder(ds_cfg), ds_cfg["mask"]["encoding"]
    reasons, rows, masks_idx, digests, content = [], [], {}, {}, []
    counts = np.zeros(len(classes), dtype=np.int64)

    for folder in sorted(d for d in batch.iterdir() if d.is_dir()):
        source = folder.name
        if source not in ds_cfg["sources"]:
            reasons.append(f"{source} : source non déclarée dans {dataset_config}")
            continue
        images, twice_i = images_by_key(folder / layout["images_dir"], source)
        masks, twice_m = images_by_key(folder / layout["masks_dir"], source)
        reasons += [f"{source}/{n} : nom en double" for n in twice_i + twice_m]
        reasons += [
            f"{k} : image sans masque" for k in sorted(set(images) - set(masks))
        ]
        reasons += [
            f"{k} : masque sans image" for k in sorted(set(masks) - set(images))
        ]
        for key in sorted(set(images) & set(masks)):
            image, digest = images[key], md5(images[key])
            if digest in digests:
                reasons.append(f"{key} : même image que {digests[digest]}")
            digests.setdefault(digest, key)
            content.append(digest + md5(masks[key]))
            same_size = known.get(image.stat().st_size, [])
            if any(md5(p) == digest for p in same_size):
                reasons.append(f"{key} : image déjà présente dans le jeu de données")
            try:
                idx, w, h, orientation = check_pair(image, masks[key], decode, encoding)
            except ValueError as e:
                reasons.append(f"{key} : {e}")
                continue
            counts += np.bincount(idx.ravel(), minlength=len(classes))
            dst = out / "masks" / f"{key}.png"
            masks_idx[dst] = masks[key]
            rows.append(
                {"split": "train", "source": source, "image": image.as_posix()}
                | {"mask": dst.as_posix(), "width": w, "height": h}
                | {"exif_orientation": orientation, "group": source}
            )
    if not rows and not reasons:
        reasons.append("lot vide : <source>/images et <source>/masks attendus")

    if not reasons:
        for dst, mask in masks_idx.items():
            dst.parent.mkdir(parents=True, exist_ok=True)
            idx, _ = decode(load_mask_array(mask, encoding))
            Image.fromarray(idx, mode="L").save(dst)
        pd.DataFrame(rows).to_csv(out / "manifest.csv", index=False)
    report = {
        "batch": name,
        "status": "rejected" if reasons else "accepted",
        "images": len(rows),
        "pixel_counts": counts.tolist(),
        # empreinte du lot : identifie les données d'une demande de réentraînement
        "digest": hashlib.sha256("".join(sorted(content)).encode()).hexdigest(),
        "n_reasons": len(reasons),
        "reasons": reasons[:MAX_REASONS],
    }
    write_json(root / "reports/ingestion" / f"{name}.json", report)  # écrit en dernier
    return report


@flow(name="ingestion", on_failure=[report_failure], on_crashed=[report_failure])
def ingestion(root: str = str(ROOT), dataset_config: str = DATASET_CONFIG):
    """Une erreur technique sur un lot n'empêche pas les autres d'être contrôlés."""
    log = get_run_logger()
    root = check_root(root).as_posix()
    names = find_batches(root)
    if not names:
        log.info("Aucun nouveau lot.")
        return []
    known = index_known_images(root, dataset_config)
    reports, errors = [], []
    for (
        name
    ) in names:  # l'un après l'autre : une image commune à deux lots est détectée
        state = check_batch(root, name, known, dataset_config, return_state=True)
        if not state.is_completed():
            errors.append(name)
            continue
        report = state.result()
        add_accepted(known, root, report)
        reports.append(report)
        level = log.info if report["status"] == "accepted" else log.warning
        level("%s : %s %s", name, report["status"], report["reasons"][:5])
    if errors:  # sans rapport, ces lots seront repris au prochain passage
        raise RuntimeError(f"Contrôle impossible pour les lots : {errors}")
    if any(r["status"] == "accepted" for r in reports):
        state = retraining(root=root, return_state=True)
        log.info("Nouvelles données. Réentraînement : %s", state.name)
    return reports


if __name__ == "__main__":
    ingestion()
