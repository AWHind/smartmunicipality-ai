"""Comparaison de runs déjà évalués (lit reports/eval/<run>/<split>/metrics.json).

N'évalue rien : agrège des résultats existants en tableaux et figures. Option
--qualitative : grille image / vérité / prédictions sur des images choisies par une règle
FIXE (les 2 premières images de chaque source, ordre du manifeste) — pas de sélection
des « beaux » exemples.

Usage :
  python -m src.models.compare --split test --name r1_vs_r2 \
      --eval reports/eval/<run_R1>/test reports/eval/<run_R2>/test \
      --labels "R1 U-Net/R34" "R2 DeepLabV3+/R50" [--qualitative]
Sorties : reports/comparison/<name>/ (refus si le dossier existe).
"""

import argparse
import json
from pathlib import Path

import pandas as pd
import torch

from src.data.dataset import SegDataset
from src.models.evaluate import load_checkpoint
from src.utils.config import load_yaml
from src.utils.visualize import (
    palette_from_cfg,
    save_bar_comparison,
    save_comparison_grid,
)

GLOBAL_KEYS = [
    "miou_fg",
    "dice_fg",
    "precision_fg",
    "recall_fg",
    "pixel_acc",
    "miou_all",
]
NOTE = (
    "R1 et R2 diffèrent par l'architecture ET par l'encodeur (ResNet-34 vs ResNet-50) : "
    "la comparaison porte sur des configurations complètes et n'isole pas l'effet de "
    "l'architecture seule."
)


def load_report(d):
    return json.loads((Path(d) / "metrics.json").read_text(encoding="utf-8"))


def fmt(v):
    return "—" if v is None else f"{v:.4f}"


def tables(reports, labels, classes):
    rows = []
    for lab, r in zip(labels, reports):
        g = r["global"]
        row = {
            "run": lab,
            "run_dir": r["run_dir"],
            "model": r["model"],
            "loss": r["loss"],
        }
        row.update({k: g.get(k) for k in GLOBAL_KEYS})
        for c in classes:
            for m in ("iou", "dice", "precision", "recall"):
                row[f"{m}_{c}"] = g[m].get(c)
        if "low_risk" in r:
            row["low_risk_miou_fg"] = r["low_risk"]["miou_fg"]
            row["low_risk_n_images"] = r["low_risk"]["n_images"]
        row["latency_ms_mean"] = r["latency"]["latency_ms_mean"]
        row["latency_device"] = r["latency"]["device_name"]
        rows.append(row)
    by_src = []
    for lab, r in zip(labels, reports):
        for src, m in r["by_source"].items():
            lr = r.get("low_risk_by_source", {}).get(src)
            by_src.append(
                {
                    "run": lab,
                    "source": src,
                    "n_images": m["n_images"],
                    "miou_fg": m["miou_fg"],
                    "dice_fg": m["dice_fg"],
                    "low_risk_n_images": lr["n_images"] if lr else None,
                    "low_risk_miou_fg": lr["miou_fg"] if lr else None,
                }
            )
    return pd.DataFrame(rows), pd.DataFrame(by_src)


def markdown(df_global, df_src, split, classes):
    lines = [f"# Comparaison sur le split `{split}`", "", f"> {NOTE}", ""]
    cols = ["run", "model", "loss", *GLOBAL_KEYS]
    if "low_risk_miou_fg" in df_global:
        cols += ["low_risk_miou_fg", "low_risk_n_images"]
    cols += ["latency_ms_mean", "latency_device"]
    lines += ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for _, r in df_global.iterrows():
        lines.append(
            "| "
            + " | ".join(
                fmt(r[c]) if isinstance(r[c], float) else str(r[c]) for c in cols
            )
            + " |"
        )
    lines += ["", "## Par classe (IoU / Dice=F1 / précision / rappel)", ""]
    pc = ["run"] + [
        f"{m}_{c}" for c in classes[1:] for m in ("iou", "dice", "precision", "recall")
    ]
    lines += ["| " + " | ".join(pc) + " |", "|" + "---|" * len(pc)]
    for _, r in df_global.iterrows():
        lines.append(
            "| " + " | ".join(str(r[c]) if c == "run" else fmt(r[c]) for c in pc) + " |"
        )
    lines += ["", "## Par source (mIoU fond exclu)", ""]
    sc = list(df_src.columns)
    lines += ["| " + " | ".join(sc) + " |", "|" + "---|" * len(sc)]
    for _, r in df_src.iterrows():
        vals = [fmt(r[c]) if isinstance(r[c], float) else str(r[c]) for c in sc]
        lines.append("| " + " | ".join(vals) + " |")
    return "\n".join(lines) + "\n"


def fixed_indices(ds, per_source=2):
    idx = []
    for _, g in ds.df.groupby("source", sort=True):
        idx += g.index[:per_source].tolist()
    return idx


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--eval", nargs="+", required=True, help="dossiers reports/eval/<run>/<split>"
    )
    ap.add_argument("--labels", nargs="+")
    ap.add_argument("--split", required=True, choices=["val", "test"])
    ap.add_argument("--name", required=True)
    ap.add_argument("--out-root", default="reports/comparison")
    ap.add_argument("--qualitative", action="store_true")
    ap.add_argument(
        "--runs-root", default="runs", help="pour retrouver best.pt (--qualitative)"
    )
    ap.add_argument("--manifest")
    args = ap.parse_args(argv)
    labels = args.labels or [Path(e).parent.name for e in args.eval]
    if len(labels) != len(args.eval):
        raise SystemExit("--labels doit avoir autant d'éléments que --eval")
    reports = [load_report(e) for e in args.eval]
    if any(r["split"] != args.split for r in reports):
        raise SystemExit("Tous les rapports doivent porter sur le même split.")
    out = Path(args.out_root) / args.name
    if out.exists():
        raise SystemExit(f"{out} existe déjà : écrasement refusé.")
    classes = list(reports[0]["global"]["iou"])
    df_g, df_s = tables(reports, labels, classes)
    out.mkdir(parents=True)
    df_g.to_csv(out / "global.csv", index=False)
    df_s.to_csv(out / "by_source.csv", index=False)
    (out / "comparison.md").write_text(
        markdown(df_g, df_s, args.split, classes), encoding="utf-8"
    )
    table = {
        lab: {k: r["global"][k] for k in GLOBAL_KEYS} for lab, r in zip(labels, reports)
    }
    save_bar_comparison(
        table, GLOBAL_KEYS, out / "global_metrics.png", f"Split {args.split}"
    )
    per_class = {
        lab: {f"IoU {c}": r["global"]["iou"][c] for c in classes}
        for lab, r in zip(labels, reports)
    }
    save_bar_comparison(
        per_class,
        [f"IoU {c}" for c in classes],
        out / "iou_per_class.png",
        "IoU par classe",
    )
    if args.qualitative:
        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        models, ckpt = {}, None
        for lab, r in zip(labels, reports):
            m, ckpt = load_checkpoint(
                Path(args.runs_root) / r["run_dir"] / "best.pt", device
            )
            models[lab] = m
        ds = SegDataset(
            args.manifest or ckpt["cfg"]["data"]["manifest"],
            args.split,
            ckpt["cfg"]["data"]["image_size"],
            augment=False,
        )
        idx = fixed_indices(ds)
        keys = ds.keys
        titles = [keys[i] for i in idx]
        palette = palette_from_cfg(load_yaml(ckpt["cfg"]["data"]["dataset_config"]))
        save_comparison_grid(
            models, ds, device, palette, out / "qualitative.png", idx, titles
        )
    print(f"Comparaison écrite dans {out}")
    return out


if __name__ == "__main__":
    main()
