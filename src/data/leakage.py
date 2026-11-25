"""Drapeaux de risque de fuite train -> val/test, d'après les NOMS de fichiers (§ 3.6, M14).

Lecture seule des données brutes. Ne modifie ni les splits ni les fichiers : produit des
filtres utilisés uniquement au calcul des métriques (« test à faible risque »).

Règles (seuils fixés le 22/11/2026, AVANT toute évaluation sur le test) :
  edmcrack600  : nom = numéro d'image ; à risque si un numéro train est à <= 3.
  crack500     : nom = AAAAMMJJ_HHMMSS ; à risque si une image train est prise à <= 60 s.
                 Les noms IMG_xxxx (sans horodatage) ne sont pas évaluables : non signalés,
                 comptés à part dans le résumé.
  cracks-and-potholes-in-road : <id>_RS_<route>_<segment>_<frame> ; à risque si même
                 segment de route dans train à <= 10 frames.
  confirmés    : paires dHash confirmées VISUELLEMENT par l'équipe (fichier optionnel
                 --confirmed, colonnes split,image ; image = 'source/nom').
gaps384, pothole600, cnr-road-dataset : pas de règle (voir § 3.6).

Usage : python -m src.data.leakage --config configs/dataset.yaml
Sorties : reports/test_risk_flags.csv, reports/val_risk_flags.csv, reports/leakage_summary.json
"""

import argparse
import json
import re
from datetime import datetime
from pathlib import Path

import pandas as pd

from src.data.prepare import list_pairs
from src.utils.config import load_yaml

EDM_MAX_GAP = 3
CRACK500_MAX_SECONDS = 60
CPR_MAX_FRAMES = 10
CPR = re.compile(r"^\d+_([A-Z]+_\d+_\w+?)_(\d+)$")
COLUMNS = ["image", "source", "risk_reason"]


def stems(keys, source):
    return [k.split("/", 1)[1] for k in keys if k.split("/", 1)[0] == source]


def edm_flags(train, query):
    t = {int(s) for s in train if s.isdigit()}
    out = {}
    for s in query:
        if s.isdigit() and t:
            gap = min(abs(int(s) - x) for x in t)
            if gap <= EDM_MAX_GAP:
                out[s] = (
                    f"edmcrack600: image train à {gap} numéro(s) (seuil {EDM_MAX_GAP})"
                )
    return out


def crack500_time(s):
    try:
        return datetime.strptime(s[:15], "%Y%m%d_%H%M%S")
    except ValueError:
        return None


def crack500_flags(train, query):
    t = [x for x in map(crack500_time, train) if x]
    out, unparsed = {}, []
    for s in query:
        q = crack500_time(s)
        if q is None:
            unparsed.append(s)
            continue
        if t:
            gap = min(abs((q - x).total_seconds()) for x in t)
            if gap <= CRACK500_MAX_SECONDS:
                out[s] = (
                    f"crack500: image train prise à {gap:.0f} s (seuil {CRACK500_MAX_SECONDS} s)"
                )
    return out, unparsed


def cpr_flags(train, query):
    by_seg = {}
    for s in train:
        m = CPR.match(s)
        if m:
            by_seg.setdefault(m.group(1), []).append(int(m.group(2)))
    out = {}
    for s in query:
        m = CPR.match(s)
        if m and m.group(1) in by_seg:
            gap = min(abs(int(m.group(2)) - f) for f in by_seg[m.group(1)])
            if gap <= CPR_MAX_FRAMES:
                out[s] = (
                    f"cracks-and-potholes: même segment de route, {gap} frame(s) "
                    f"(seuil {CPR_MAX_FRAMES})"
                )
    return out


def compute_flags(ds_cfg, confirmed=None):
    """-> ({split: DataFrame des images signalées}, résumé)."""
    keys = {s: list_pairs(ds_cfg, s)[2] for s in ("train", "val", "test")}
    confirmed = (
        confirmed if confirmed is not None else pd.DataFrame(columns=["split", "image"])
    )
    flags, summary = {}, {
        "seuils": {
            "edmcrack600_max_gap": EDM_MAX_GAP,
            "crack500_max_seconds": CRACK500_MAX_SECONDS,
            "cracks_and_potholes_max_frames": CPR_MAX_FRAMES,
        }
    }
    for split in ("val", "test"):
        rows = {}

        def add(source, found):
            for stem, reason in found.items():
                rows.setdefault(f"{source}/{stem}", []).append(reason)

        add(
            "edmcrack600",
            edm_flags(
                stems(keys["train"], "edmcrack600"), stems(keys[split], "edmcrack600")
            ),
        )
        c5, unparsed = crack500_flags(
            stems(keys["train"], "crack500"), stems(keys[split], "crack500")
        )
        add("crack500", c5)
        src = "cracks-and-potholes-in-road"
        add(src, cpr_flags(stems(keys["train"], src), stems(keys[split], src)))
        valid = set(keys[split])
        for img in confirmed.loc[confirmed["split"] == split, "image"]:
            if img not in valid:
                raise SystemExit(f"--confirmed : image inconnue dans {split} : {img}")
            rows.setdefault(img, []).append("quasi-doublon confirmé visuellement")
        df = pd.DataFrame(
            [
                {"image": k, "source": k.split("/")[0], "risk_reason": " | ".join(v)}
                for k, v in sorted(rows.items())
            ],
            columns=COLUMNS,
        )
        flags[split] = df
        per_source_total = pd.Series(
            [k.split("/")[0] for k in keys[split]]
        ).value_counts()
        summary[split] = {
            "images": len(keys[split]),
            "signalees": len(df),
            "faible_risque": len(keys[split]) - len(df),
            "signalees_par_source": df["source"].value_counts().to_dict(),
            "images_par_source": per_source_total.to_dict(),
            "crack500_sans_horodatage_non_evaluables": len(unparsed),
        }
    return flags, summary


def write_once(path, text):
    """Écrit un résultat ; refuse d'écraser un fichier existant au contenu différent."""
    if path.exists():
        if path.read_text(encoding="utf-8") == text:
            print(f"{path} : déjà à jour (identique)")
            return
        raise SystemExit(
            f"{path} existe avec un contenu différent : écrasement refusé."
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    print(f"{path} écrit")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="configs/dataset.yaml")
    ap.add_argument(
        "--confirmed", help="CSV des quasi-doublons confirmés (split,image)"
    )
    ap.add_argument("--out", default="reports")
    args = ap.parse_args()
    confirmed = pd.read_csv(args.confirmed) if args.confirmed else None
    flags, summary = compute_flags(load_yaml(args.config), confirmed)
    out = Path(args.out)
    for split, df in flags.items():
        write_once(
            out / f"{split}_risk_flags.csv", df.to_csv(index=False, lineterminator="\n")
        )
    write_once(
        out / "leakage_summary.json",
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
    )
    print(
        json.dumps(
            {s: summary[s] for s in ("val", "test")}, indent=2, ensure_ascii=False
        )
    )


if __name__ == "__main__":
    main()
