"""Évaluation FINALE des 4 modèles (R1-R4) sur le Test set — une seule fois, sans MLflow.

Protocole (configs/final_test.yaml) :
  1. Protections : MLflow bloqué à l'import ; sortie obligatoirement sous reports/ du dépôt
     (jamais Google Drive, jamais C:\\content) ; dossier de sortie neuf (refus s'il existe,
     y compris un dossier « .partial » d'une exécution interrompue) ; refus si un des
     checkpoints figure déjà dans un registre d'évaluations du test.
  2. SHA256 des 4 best.pt vérifiés AVANT tout chargement ; version des données (data.dvc)
     = celle des checkpoints.
  3. Les 4 modèles sont reconstruits depuis leur propre configuration ; prétraitement
     identique à la validation (src.data.dataset.SegDataset, augment=False) : PIL sans
     rotation EXIF, Resize 512×512 (image bilinéaire, masque plus proche voisin),
     normalisation ImageNet, float32 sans AMP, argmax (aucun seuil, aucun TTA).
  4. Contrôle préalable SUR LA VALIDATION : le mIoU de validation de chaque best.pt est
     recalculé et comparé à la valeur enregistrée (preuve que le prétraitement est le bon).
  5. Le choix du modèle (selon la VALIDATION) est écrit AVANT l'inférence sur le test.
  6. Inférence unique sur les 504 images ; matrices de confusion PAR IMAGE conservées.
  7. Périmètres : all (504, principal) ; low_risk (387 = sans reports/test_risk_flags.csv) ;
     no_near_dup (353 = low_risk sans les images test de reports/near_duplicates.csv).
  8. Métriques (src.models.metrics.metrics_from_confusion) : matrice cumulée sur les pixels
     du périmètre ; IoU, Dice (= F1 au pixel), précision, rappel par classe ; moyennes
     « fg » = moyenne simple fissure / nid-de-poule (fond exclu) ; mIoU 3 classes ;
     exactitude pixel. Globales, par source, sous-ensemble EXIF, par image.
  9. Bootstrap APPARIÉ sur les images (voir bootstrap_paired) : mêmes tirages pour les
     4 modèles, stratifié par source, IC percentile, différences par paire.
 10. Latence (CPU, batch 1), figures, rapport Markdown, SHA256 des fichiers produits.

Usage :
  python -m src.models.test --dry-run      # contrôles seulement, n'écrit rien, pas d'inférence
  python -m src.models.test                # évaluation finale -> reports/final_test/
"""

import argparse
import csv
import datetime
import hashlib
import importlib.abc
import itertools
import json
import os
import platform
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch

# Aucun de ces modules n'importe mlflow au niveau module (import paresseux, vérifié).
from src.data.dataset import SegDataset
from src.models.compare import fixed_indices
from src.models.evaluate import load_checkpoint, measure_latency
from src.models.metrics import confusion_batch, metrics_from_confusion, run_eval
from src.utils.config import dvc_data_md5, git_commit, load_yaml
from src.utils.visualize import (
    palette_from_cfg,
    save_bar_comparison,
    save_comparison_grid,
    save_confusion,
)


# --------------------------------------------------------------------------- MLflow bloqué
class _BlockMlflow(importlib.abc.MetaPathFinder):
    """Toute tentative d'import de mlflow pendant l'évaluation lève une erreur."""

    def find_spec(self, name, path=None, target=None):
        if name == "mlflow" or name.startswith("mlflow."):
            raise ImportError(
                "MLflow est désactivé pendant l'évaluation finale (test.py)."
            )
        return None


def block_mlflow():
    if "mlflow" in sys.modules:
        raise SystemExit("mlflow est déjà importé : évaluation refusée.")
    if not any(isinstance(f, _BlockMlflow) for f in sys.meta_path):
        sys.meta_path.insert(0, _BlockMlflow())


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = "configs/final_test.yaml"
LEDGERS = ("reports/eval/test_ledger.csv", "reports/final_test_ledger.csv")
OWN_LEDGER = Path("reports/final_test_ledger.csv")
PERIMETERS = ("all", "low_risk", "no_near_dup")
BOOT_METRICS = (
    "miou_fg",
    "dice_fg",
    "precision_fg",
    "recall_fg",
    "miou_all",
    "pixel_acc",
    "iou_crack",
    "iou_pothole",
)


# --------------------------------------------------------------------------- utilitaires
def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def clean(v):
    if isinstance(v, float) and v != v:
        return None
    if isinstance(v, (np.floating,)):
        return None if np.isnan(v) else float(v)
    if isinstance(v, np.integer):
        return int(v)
    return v


def dump_json(obj, path):
    path = Path(path)
    if path.exists():
        raise SystemExit(f"{path} existe déjà : écrasement refusé.")
    path.write_text(
        json.dumps(obj, indent=2, ensure_ascii=False, default=clean), encoding="utf-8"
    )


def write_csv(df, path):
    path = Path(path)
    if path.exists():
        raise SystemExit(f"{path} existe déjà : écrasement refusé.")
    df.to_csv(path, index=False)


def check_output_dir(out):
    """Sortie : sous <dépôt>/reports, ni Drive ni C:\\content, dossier et .partial absents."""
    out = Path(out)
    resolved = out.resolve()
    reports = (Path.cwd() / "reports").resolve()
    if reports not in resolved.parents:
        raise SystemExit(
            f"La sortie doit être un sous-dossier de {reports} : {resolved}"
        )
    low = resolved.as_posix().lower()
    if "mon drive" in low or "my drive" in low or low.startswith("c:/content"):
        raise SystemExit(f"Sortie interdite (Drive ou C:\\content) : {resolved}")
    partial = out.with_name(out.name + ".partial")
    for p in (out, partial):
        if p.exists():
            raise SystemExit(
                f"{p} existe déjà : évaluation refusée (aucun écrasement)."
            )
    return out, partial


def check_ledgers(shas, allow_repeat=False):
    """Refus si un checkpoint a déjà été évalué sur le test (registres du projet)."""
    seen = []
    for name in LEDGERS:
        p = Path(name)
        if p.exists():
            with open(p, encoding="utf-8") as f:
                for row in csv.DictReader(f):
                    if row.get("checkpoint_sha256") in shas:
                        seen.append((name, row.get("run_dir"), row.get("evaluated_at")))
    if seen and not allow_repeat:
        raise SystemExit(f"Checkpoint(s) déjà évalué(s) sur le test : {seen}. Refus.")
    return seen


# --------------------------------------------------------------------------- configuration
def load_config(path):
    cfg = load_yaml(path)
    ids = [m["id"] for m in cfg["models"]]
    if len(set(ids)) != len(ids):
        raise SystemExit("Identifiants de modèles en double dans la configuration.")
    return cfg


def verify_checkpoints(cfg):
    """SHA256 de chaque best.pt == valeur figée dans la configuration (avant chargement)."""
    out = {}
    for m in cfg["models"]:
        p = Path(m["checkpoint"])
        if not p.is_file():
            raise SystemExit(f"{m['id']} : checkpoint introuvable : {p}")
        h = sha256(p)
        if h != m["sha256"]:
            raise SystemExit(f"{m['id']} : SHA256 {h} ≠ attendu {m['sha256']} : arrêt.")
        out[m["id"]] = {"path": p.as_posix(), "sha256": h, "size": p.stat().st_size}
        print(f"  {m['id']} : SHA256 vérifié ({h[:16]}…)")
    return out


def load_models(cfg, device):
    """Modèles reconstruits depuis LEUR configuration ; prétraitement commun vérifié."""
    models, ckpts = {}, {}
    for m in cfg["models"]:
        model, ck = load_checkpoint(m["checkpoint"], device)
        models[m["id"]], ckpts[m["id"]] = model, ck
    first = next(iter(ckpts.values()))
    for mid, ck in ckpts.items():
        same = (
            ck["ds_cfg"]["classes"] == first["ds_cfg"]["classes"]
            and ck["cfg"]["data"]["image_size"] == first["cfg"]["data"]["image_size"]
            and ck["cfg"]["data"]["manifest"] == first["cfg"]["data"]["manifest"]
        )
        if not same:
            raise SystemExit(
                f"{mid} : classes / taille / manifeste différents des autres modèles."
            )
        if cfg.get("data_dvc_md5") and ck.get("dvc_data_md5") != cfg["data_dvc_md5"]:
            raise SystemExit(
                f"{mid} : entraîné sur {ck.get('dvc_data_md5')}, attendu {cfg['data_dvc_md5']}."
            )
    if cfg.get("data_dvc_md5") and dvc_data_md5() != cfg["data_dvc_md5"]:
        raise SystemExit(
            f"data.dvc = {dvc_data_md5()} ≠ {cfg['data_dvc_md5']} : données différentes."
        )
    return models, ckpts


def build_perimeters(manifest, cfg):
    """-> DataFrame des images test (ordre du manifeste) + colonnes des périmètres."""
    df = pd.read_csv(manifest)
    df = df[df["split"] == "test"].reset_index(drop=True)
    df["key"] = df["source"] + "/" + df["image"].map(lambda p: Path(p).stem)
    if not df["key"].is_unique:
        raise SystemExit("Clés d'images test en double.")
    flags = set(pd.read_csv(cfg["risk_flags"])["image"])
    nd = pd.read_csv(cfg["near_duplicates"])
    near = set(nd.loc[nd["split"] == "test", "image"])
    unknown = (flags | near) - set(df["key"])
    if unknown:
        raise SystemExit(f"Images signalées absentes du test : {sorted(unknown)[:5]}")
    df["flagged"] = df["key"].isin(flags)
    df["near_dup"] = df["key"].isin(near)
    df["in_all"] = True
    df["in_low_risk"] = ~df["flagged"]
    df["in_no_near_dup"] = ~df["flagged"] & ~df["near_dup"]
    counts = {p: int(df[f"in_{p}"].sum()) for p in PERIMETERS}
    exp = cfg["expected_counts"]
    if counts != {p: exp[p] for p in PERIMETERS}:
        raise SystemExit(f"Périmètres {counts} ≠ attendus {exp} : arrêt.")
    for _, r in df.iterrows():
        for col in ("image", "mask"):
            if not Path(r[col]).is_file():
                raise SystemExit(f"Fichier test manquant : {r[col]}")
    return df, counts


# --------------------------------------------------------------------------- inférence
def val_check(models, ckpts, cfg, device, batch_size):
    """Recalcule le mIoU de VALIDATION de chaque best.pt (aucune image de test)."""
    first = next(iter(ckpts.values()))
    ds = SegDataset(
        first["cfg"]["data"]["manifest"], "val", first["cfg"]["data"]["image_size"]
    )
    dl = torch.utils.data.DataLoader(
        ds, batch_size=batch_size, shuffle=False, num_workers=0
    )
    classes = first["ds_cfg"]["classes"]
    res = {}
    for mid, model in models.items():
        conf, _ = run_eval(model, dl, device, len(classes))
        got = metrics_from_confusion(conf, classes)["miou_fg"]
        ref = ckpts[mid]["val_miou_fg"]
        res[mid] = {
            "recomputed_val_miou_fg": got,
            "stored_val_miou_fg": ref,
            "abs_diff": abs(got - ref),
        }
        print(
            f"  {mid} : val mIoU_fg recalculé {got:.6f} | enregistré {ref:.6f}"
            f" | écart {abs(got - ref):.2e}"
        )
    tol = cfg["val_check_tolerance"]
    bad = {k: v for k, v in res.items() if v["abs_diff"] > tol}
    return res, bad


def infer_per_image(models, ds, device, batch_size, n_classes):
    """-> tableau int64 [n_images, n_models, C, C] (conf[vrai, prédit]) ; une passe par lot."""
    dl = torch.utils.data.DataLoader(
        ds, batch_size=batch_size, shuffle=False, num_workers=0
    )
    ids = list(models)
    conf = np.zeros((len(ds), len(ids), n_classes, n_classes), dtype=np.int64)
    seen, t0 = 0, time.time()
    with torch.no_grad():
        for x, y in dl:
            x, y = x.to(device), y.to(device)
            for j, mid in enumerate(ids):
                pred = models[mid](x).argmax(1)
                for i in range(x.shape[0]):
                    conf[seen + i, j] = (
                        confusion_batch(y[i], pred[i], n_classes).cpu().numpy()
                    )
            seen += x.shape[0]
            print(f"  {seen}/{len(ds)} images ({time.time() - t0:.0f} s)", flush=True)
    if seen != len(ds):
        raise SystemExit("Nombre d'images traitées incohérent.")
    return conf


# --------------------------------------------------------------------------- métriques
def summarize(conf, df, ids, classes):
    """Métriques par modèle × périmètre (global, par source) + EXIF."""
    out = {}
    for j, mid in enumerate(ids):
        out[mid] = {}
        for p in PERIMETERS:
            sel = df[f"in_{p}"].to_numpy()
            block = {
                "global": metrics_from_confusion(
                    torch.from_numpy(conf[sel, j].sum(0)), classes
                )
            }
            block["global"]["n_images"] = int(sel.sum())
            block["by_source"] = {}
            for src in sorted(df["source"].unique()):
                s = sel & (df["source"] == src).to_numpy()
                if s.any():
                    m = metrics_from_confusion(
                        torch.from_numpy(conf[s, j].sum(0)), classes
                    )
                    m["n_images"] = int(s.sum())
                    block["by_source"][src] = m
            out[mid][p] = block
        rot = (df["exif_orientation"] != 1).to_numpy()
        if rot.any():
            m = metrics_from_confusion(torch.from_numpy(conf[rot, j].sum(0)), classes)
            m["n_images"] = int(rot.sum())
            out[mid]["exif_rotated"] = m
    return out


def flat_row(m, classes):
    row = {
        k: m[k]
        for k in (
            "miou_fg",
            "dice_fg",
            "precision_fg",
            "recall_fg",
            "miou_all",
            "pixel_acc",
            "n_images",
        )
    }
    for c in classes:
        for k in ("iou", "dice", "precision", "recall"):
            row[f"{k}_{c}"] = m[k][c]
    return row


def per_image_tables(conf, df, ids, classes):
    conf_rows, met_rows = [], []
    base_cols = [
        "key",
        "source",
        "flagged",
        "near_dup",
        "in_low_risk",
        "in_no_near_dup",
        "exif_orientation",
    ]
    for j, mid in enumerate(ids):
        for i, r in df.iterrows():
            base = {"model": mid, **{c: r[c] for c in base_cols}}
            c = conf[i, j]
            conf_rows.append(
                {
                    **base,
                    **{
                        f"c_{a}_{b}": int(c[a, b])
                        for a in range(len(classes))
                        for b in range(len(classes))
                    },
                }
            )
            m = metrics_from_confusion(torch.from_numpy(c), classes)
            met_rows.append({**base, **flat_row({**m, "n_images": 1}, classes)})
    return pd.DataFrame(conf_rows), pd.DataFrame(met_rows)


def metrics_vectorized(conf):
    """conf [..., C, C] -> dict de tableaux [...] (mêmes formules que metrics_from_confusion)."""
    conf = conf.astype(np.float64)
    tp = np.diagonal(conf, axis1=-2, axis2=-1)
    fp, fn = conf.sum(-2) - tp, conf.sum(-1) - tp
    present, predicted = conf.sum(-1) > 0, conf.sum(-2) > 0
    with np.errstate(invalid="ignore", divide="ignore"):
        iou = np.where(present, tp / np.maximum(tp + fp + fn, 1), np.nan)
        dice = np.where(present, 2 * tp / np.maximum(2 * tp + fp + fn, 1), np.nan)
        rec = np.where(present, tp / np.maximum(tp + fn, 1), np.nan)
        prec = np.where(
            predicted, tp / np.maximum(tp + fp, 1), np.where(present, 0.0, np.nan)
        )
        out = {
            "miou_fg": np.nanmean(iou[..., 1:], -1),
            "dice_fg": np.nanmean(dice[..., 1:], -1),
            "precision_fg": np.nanmean(prec[..., 1:], -1),
            "recall_fg": np.nanmean(rec[..., 1:], -1),
            "miou_all": np.nanmean(iou, -1),
            "pixel_acc": tp.sum(-1) / np.maximum(conf.sum((-2, -1)), 1),
            "iou_crack": iou[..., 1],
            "iou_pothole": iou[..., 2],
        }
    return out


def bootstrap_paired(conf, strata, ids, n_boot, seed, ci=0.95, chunk=1000):
    """Bootstrap APPARIÉ, stratifié, sur les images.

    Méthode : B tirages ; pour chaque tirage, dans chaque source (strate) de n_s images, on
    tire n_s images avec remise (poids multinomiaux) ; les MÊMES tirages servent aux
    4 modèles (appariement). Pour chaque tirage, les matrices de confusion des images
    tirées sont additionnées (avec leurs poids) puis les métriques sont recalculées
    exactement comme l'estimation ponctuelle (cumul des pixels). IC = percentiles
    (1-ci)/2 et 1-(1-ci)/2 de la distribution bootstrap. Différences par paire A-B
    calculées tirage par tirage ; p_boot = min(1, 2·min(P(d ≤ 0), P(d ≥ 0))) (bilatéral),
    puis correction de Holm sur les paires, métrique par métrique.
    Générateur : numpy PCG64(seed) -> résultats identiques à seed identique.
    """
    rng = np.random.Generator(np.random.PCG64(seed))
    n, m, c, _ = conf.shape
    flat = conf.reshape(n, m * c * c).astype(np.float64)
    groups = [np.flatnonzero(strata == s) for s in sorted(set(strata))]
    samples = {k: np.empty((n_boot, m)) for k in BOOT_METRICS}
    done = 0
    while done < n_boot:
        b = min(chunk, n_boot - done)
        w = np.zeros((b, n))
        for g in groups:
            w[:, g] = rng.multinomial(len(g), np.full(len(g), 1.0 / len(g)), size=b)
        cb = (w @ flat).reshape(b, m, c, c)
        met = metrics_vectorized(cb)
        for k in BOOT_METRICS:
            samples[k][done : done + b] = met[k]
        done += b
    point = metrics_vectorized(conf.sum(0))
    lo, hi = (1 - ci) / 2 * 100, (1 + ci) / 2 * 100
    ci_rows, pair_rows = [], []
    for k in BOOT_METRICS:
        for j, mid in enumerate(ids):
            s = samples[k][:, j]
            ci_rows.append(
                {
                    "model": mid,
                    "metric": k,
                    "estimate": point[k][j],
                    "ci_low": np.nanpercentile(s, lo),
                    "ci_high": np.nanpercentile(s, hi),
                    "boot_sd": np.nanstd(s, ddof=1),
                    "n_boot": n_boot,
                }
            )
        rows = []
        for (a, ma), (b2, mb) in itertools.combinations(enumerate(ids), 2):
            d = samples[k][:, a] - samples[k][:, b2]
            d = d[~np.isnan(d)]
            p = min(1.0, 2 * min((d <= 0).mean(), (d >= 0).mean()))
            rows.append(
                {
                    "metric": k,
                    "model_a": ma,
                    "model_b": mb,
                    "diff_a_minus_b": point[k][a] - point[k][b2],
                    "ci_low": np.percentile(d, lo),
                    "ci_high": np.percentile(d, hi),
                    "p_boot": p,
                    "n_valid": len(d),
                }
            )
        order = np.argsort([r["p_boot"] for r in rows])  # Holm
        running = 0.0
        for rank, idx in enumerate(order):
            running = max(running, min(1.0, (len(rows) - rank) * rows[idx]["p_boot"]))
            rows[idx]["p_holm"] = running
        pair_rows += rows
    return pd.DataFrame(ci_rows), pd.DataFrame(pair_rows), samples


# --------------------------------------------------------------------------- figures
def save_heatmap(table, rows, cols, path, title):
    import matplotlib.pyplot as plt

    arr = np.array([[table[r].get(c, np.nan) for c in cols] for r in rows], dtype=float)
    fig, ax = plt.subplots(figsize=(1.4 * len(cols) + 2, 0.6 * len(rows) + 1.8))
    ax.imshow(np.nan_to_num(arr, nan=0), vmin=0, vmax=1, cmap="viridis")
    ax.set_xticks(range(len(cols)), cols, rotation=30, ha="right")
    ax.set_yticks(range(len(rows)), rows)
    for i in range(len(rows)):
        for j in range(len(cols)):
            v = arr[i, j]
            ax.text(
                j,
                i,
                "—" if np.isnan(v) else f"{v:.3f}",
                ha="center",
                va="center",
                color="white" if (np.isnan(v) or v < 0.5) else "black",
                fontsize=8,
            )
    ax.set_title(title, fontsize=9)
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)


def save_forest(ci_df, metric, labels, path, title):
    import matplotlib.pyplot as plt

    d = ci_df[ci_df["metric"] == metric].reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(6, 0.5 * len(d) + 1.5))
    y = np.arange(len(d))[::-1]
    ax.errorbar(
        d["estimate"],
        y,
        xerr=[d["estimate"] - d["ci_low"], d["ci_high"] - d["estimate"]],
        fmt="o",
        capsize=4,
    )
    ax.set_yticks(y, [labels[m] for m in d["model"]])
    ax.set_xlabel(f"{metric} (IC bootstrap)")
    ax.set_title(title, fontsize=9)
    ax.grid(axis="x", alpha=0.3)
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)


def save_boxplot(per_img, ids, labels, path):
    import matplotlib.pyplot as plt

    data = [
        per_img.loc[per_img["model"] == m, "miou_fg"].dropna().to_numpy() for m in ids
    ]
    fig, ax = plt.subplots(figsize=(1.6 * len(ids) + 2, 3.8))
    ax.boxplot(data, showmeans=True)
    ax.set_xticks(
        range(1, len(ids) + 1), [labels[m] for m in ids], rotation=20, ha="right"
    )
    ax.set_ylabel("mIoU fond exclu, par image")
    ax.set_ylim(0, 1)
    ax.set_title("Distribution par image (504 images)", fontsize=9)
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)


def save_val_vs_test(rows, path):
    import matplotlib.pyplot as plt

    labels = [r["label"] for r in rows]
    x = np.arange(len(rows))
    fig, ax = plt.subplots(figsize=(1.6 * len(rows) + 2, 3.8))
    ax.bar(x - 0.2, [r["val_miou_fg"] for r in rows], 0.4, label="validation (best.pt)")
    ax.bar(x + 0.2, [r["test_miou_fg"] for r in rows], 0.4, label="test (504)")
    ax.set_xticks(x, labels, rotation=20, ha="right")
    ax.set_ylim(0, 1)
    ax.set_ylabel("mIoU fond exclu")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)


# --------------------------------------------------------------------------- rapport
def fmt(v, nd=4):
    return "—" if v is None or (isinstance(v, float) and v != v) else f"{v:.{nd}f}"


def build_report(ctx):
    ids, labels, res, ci, pairs = (
        ctx["ids"],
        ctx["labels"],
        ctx["results"],
        ctx["ci"],
        ctx["pairs"],
    )
    sel = ctx["selection"]
    best = sel["best_by_validation"]
    cnt = ctx["counts"]
    L = [
        "# Évaluation finale sur le Test set — R1, R2, R3, R4",
        "",
        f"- Date (UTC) : {ctx['evaluated_at']} · commit `{ctx['git_commit']}`"
        f" · données `{ctx['data_md5']}`",
        f"- Machine : {ctx['device']} · torch {torch.__version__}"
        f" · {torch.get_num_threads()} threads",
        f"- Périmètres : all = {cnt['all']} (principal), low_risk = {cnt['low_risk']},"
        f" no_near_dup = {cnt['no_near_dup']} (secondaires)",
        f"- Bootstrap apparié stratifié par source : B = {ctx['n_boot']},"
        f" graine {ctx['seed']}, IC {int(ctx['ci_level'] * 100)} %",
        "",
        "## 1. Choix du modèle (fait sur la VALIDATION, avant le test)",
        "",
        f"Meilleur selon la validation : **{labels[best]}** "
        f"(mIoU val {fmt(sel['val_miou_fg'][best])}). Le test ne modifie pas ce choix.",
        "",
    ]
    if ctx.get("val_check"):
        L += [
            "Contrôle du prétraitement (mIoU de validation recalculé / enregistré) :",
            "",
        ]
        L += ["| Modèle | recalculé | enregistré | écart |", "|---|---|---|---|"]
        for mid in ids:
            v = ctx["val_check"][mid]
            L.append(
                f"| {labels[mid]} | {fmt(v['recomputed_val_miou_fg'], 6)}"
                f" | {fmt(v['stored_val_miou_fg'], 6)} | {v['abs_diff']:.1e} |"
            )
        L.append("")
    for p in PERIMETERS:
        L += [f"## 2. Résultats — périmètre `{p}` ({ctx['counts'][p]} images)", ""]
        L += [
            "| Modèle | mIoU fg | Dice fg (=F1) | Précision fg | Rappel fg | mIoU 3 cl."
            " | Exactitude | IoU fissure | IoU nid |",
            "|---|---|---|---|---|---|---|---|---|",
        ]
        for mid in ids:
            g = res[mid][p]["global"]
            L.append(
                f"| {labels[mid]} | {fmt(g['miou_fg'])} | {fmt(g['dice_fg'])}"
                f" | {fmt(g['precision_fg'])} | {fmt(g['recall_fg'])} | {fmt(g['miou_all'])}"
                f" | {fmt(g['pixel_acc'])} | {fmt(g['iou']['crack'])}"
                f" | {fmt(g['iou']['pothole'])} |"
            )
        L.append("")
        c = ci[(ci["perimeter"] == p) & (ci["metric"] == "miou_fg")]
        L += ["IC bootstrap du mIoU fg :", ""]
        L += [
            f"- {labels[r.model]} : {fmt(r.estimate)} [{fmt(r.ci_low)} ; {fmt(r.ci_high)}]"
            for r in c.itertuples()
        ]
        L.append("")
    L += ["## 3. Par source (mIoU fond exclu, périmètre all)", ""]
    srcs = sorted(res[ids[0]]["all"]["by_source"])
    L += [
        "| Source (n) | " + " | ".join(labels[m] for m in ids) + " |",
        "|---" * (len(ids) + 1) + "|",
    ]
    for s in srcs:
        n = res[ids[0]]["all"]["by_source"][s]["n_images"]
        L.append(
            f"| {s} ({n}) | "
            + " | ".join(fmt(res[m]["all"]["by_source"][s]["miou_fg"]) for m in ids)
            + " |"
        )
    L += ["", "## 4. Différences appariées (mIoU fg, périmètre all)", ""]
    L += ["| A − B | différence | IC | p bootstrap | p Holm |", "|---|---|---|---|---|"]
    pp = pairs[(pairs["perimeter"] == "all") & (pairs["metric"] == "miou_fg")]
    for r in pp.itertuples():
        L.append(
            f"| {labels[r.model_a]} − {labels[r.model_b]} | {fmt(r.diff_a_minus_b)} | "
            f"[{fmt(r.ci_low)} ; {fmt(r.ci_high)}] | {fmt(r.p_boot, 4)} | {fmt(r.p_holm, 4)} |"
        )
    L += ["", "## 5. Analyse (générée à partir des chiffres ci-dessus)", ""]
    g_all = {m: res[m]["all"]["global"]["miou_fg"] for m in ids}
    rank = sorted(ids, key=lambda m: -g_all[m])
    L.append(
        "- Classement test (all, mIoU fg) : "
        + " > ".join(f"{labels[m]} ({fmt(g_all[m])})" for m in rank)
        + "."
    )
    L.append(
        "- Classement validation : "
        + " > ".join(
            f"{labels[m]} ({fmt(sel['val_miou_fg'][m])})"
            for m in sorted(ids, key=lambda m: -sel["val_miou_fg"][m])
        )
        + "."
    )
    for r in pp.itertuples():
        overlap = r.ci_low <= 0 <= r.ci_high
        L.append(
            f"- {labels[r.model_a]} vs {labels[r.model_b]} : écart {fmt(r.diff_a_minus_b)} ; "
            + (
                "l'IC contient 0 : différence non établie."
                if overlap
                else "l'IC exclut 0."
            )
        )
    for p in ("low_risk", "no_near_dup"):
        rk = sorted(ids, key=lambda m: -res[m][p]["global"]["miou_fg"])
        same = rk == rank
        L.append(
            f"- Périmètre {p} : classement {'identique' if same else 'DIFFÉRENT'} "
            f"({' > '.join(labels[m] for m in rk)})."
        )
    L += [
        "",
        "## 6. Limites",
        "",
        "- R1 et R2 diffèrent par l'architecture ET l'encodeur (ResNet-34 / ResNet-50) :"
        " la comparaison porte sur des configurations complètes.",
        "- Environnements d'entraînement différents : R1, R2 et R3 (ép. 1-20) sur Colab ;"
        " R3 (ép. 21-30) et R4 sur Kaggle (versions de torch / cuDNN différentes).",
        "- Métriques calculées à 512×512 (images redimensionnées sans conserver le format) :"
        " chaque image pèse le même nombre de pixels, quelle que soit sa taille d'origine.",
        "- La classe nid-de-poule du test provient presque entièrement de pothole600"
        " (180 images) ; cnr-road-dataset n'a qu'une image (score par source non"
        " interprétable).",
        "- Deux paires d'images pothole600 identiques comptent double dans le test.",
        "- Bootstrap : les images ne sont pas indépendantes (scènes proches, quasi-doublons) ;"
        " les IC sont probablement trop étroits. Les p-valeurs sont descriptives (correction"
        " de Holm par métrique).",
        "- Les sous-ensembles low_risk / no_near_dup reposent sur des heuristiques (temps de"
        " prise de vue, dHash ≤ 4) : ils réduisent le risque de fuite sans le supprimer.",
        "- Latence mesurée sur CPU (batch 1, modèle seul, sans prétraitement ni E/S).",
        "",
    ]
    return "\n".join(L)


# --------------------------------------------------------------------------- programme
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--config", default=DEFAULT_CONFIG)
    ap.add_argument("--out", default="reports/final_test")
    ap.add_argument("--device", default="cpu", choices=["cpu", "cuda"])
    ap.add_argument(
        "--dry-run",
        action="store_true",
        help="contrôles uniquement : n'écrit rien, pas d'inférence",
    )
    ap.add_argument(
        "--skip-val-check",
        action="store_true",
        help="ne pas recalculer le mIoU de validation",
    )
    ap.add_argument(
        "--allow-repeat",
        action="store_true",
        help="autoriser un checkpoint déjà évalué (déconseillé)",
    )
    args = ap.parse_args(argv)

    block_mlflow()
    cfg = load_config(args.config)
    ids = [m["id"] for m in cfg["models"]]
    labels = {m["id"]: m["label"] for m in cfg["models"]}
    print("1) Sortie et registres")
    out, partial = check_output_dir(args.out)
    print("2) SHA256 des checkpoints")
    verified = verify_checkpoints(cfg)
    check_ledgers({v["sha256"] for v in verified.values()}, args.allow_repeat)
    device = torch.device(args.device)
    print("3) Chargement des modèles")
    models, ckpts = load_models(cfg, device)
    classes = ckpts[ids[0]]["ds_cfg"]["classes"]
    size = ckpts[ids[0]]["cfg"]["data"]["image_size"]
    manifest = cfg.get("manifest") or ckpts[ids[0]]["cfg"]["data"]["manifest"]
    print("4) Périmètres")
    df, counts = build_perimeters(manifest, cfg)
    print(f"  {counts}")
    selection = {
        "critere": "mIoU de validation (fond exclu) enregistré dans chaque best.pt",
        "val_miou_fg": {mid: ckpts[mid]["val_miou_fg"] for mid in ids},
        "best_by_validation": max(ids, key=lambda m: ckpts[m]["val_miou_fg"]),
        "written_before_test_inference": True,
    }
    if args.dry_run:
        print("DRY-RUN : contrôles réussis ; aucune inférence, aucun fichier écrit.")
        print(f"  choix selon la validation : {selection['best_by_validation']}")
        return None

    partial.mkdir(parents=True)
    started = datetime.datetime.now(datetime.timezone.utc).isoformat()
    git_dirty = subprocess.run(
        ["git", "status", "--porcelain"], capture_output=True, text=True
    ).stdout.strip()
    run_info = {
        "command": [
            sys.executable,
            "-m",
            "src.models.test",
            *(argv if argv is not None else sys.argv[1:]),
        ],
        "config": cfg,
        "checkpoints": verified,
        "git_commit": git_commit(),
        "git_worktree_clean": git_dirty == "",
        "data_dvc_md5": dvc_data_md5(),
        "device": str(device),
        "torch": torch.__version__,
        "torch_threads": torch.get_num_threads(),
        "python": platform.python_version(),
        "platform": platform.platform(),
        "started_at_utc": started,
        "counts": counts,
        "mlflow_blocked": True,
    }
    dump_json(run_info, partial / "run_info.json")
    dump_json(selection, partial / "selection_by_validation.json")
    write_csv(df, partial / "test_images_perimeters.csv")

    val_res = None
    if not args.skip_val_check:
        print("5) Contrôle du prétraitement sur la VALIDATION")
        val_res, bad = val_check(models, ckpts, cfg, device, cfg["batch_size"])
        dump_json(val_res, partial / "val_check.json")
        if bad:
            raise SystemExit(
                f"Écart de validation > {cfg['val_check_tolerance']} : {bad}. Test NON évalué."
            )

    print("6) Inférence sur le Test set (une passe)")
    ds = SegDataset(manifest, "test", size, augment=False)
    if [f"{r['source']}/{Path(r['image']).stem}" for _, r in ds.df.iterrows()] != df[
        "key"
    ].tolist():
        raise SystemExit(
            "Ordre des images différent entre le dataset et les périmètres."
        )
    conf = infer_per_image(models, ds, device, cfg["batch_size"], len(classes))
    evaluated_at = datetime.datetime.now(datetime.timezone.utc).isoformat()
    np.savez_compressed(
        partial / "per_image_confusion.npz",
        conf=conf,
        keys=np.array(df["key"]),
        models=np.array(ids),
    )
    OWN_LEDGER.parent.mkdir(parents=True, exist_ok=True)
    new = not OWN_LEDGER.exists()
    with open(OWN_LEDGER, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(
            f,
            fieldnames=[
                "evaluated_at",
                "run_dir",
                "model",
                "checkpoint_sha256",
                "output",
            ],
        )
        if new:
            w.writeheader()
        for mid in ids:
            w.writerow(
                {
                    "evaluated_at": evaluated_at,
                    "run_dir": ckpts[mid].get("run_dir"),
                    "model": mid,
                    "checkpoint_sha256": verified[mid]["sha256"],
                    "output": out.as_posix(),
                }
            )

    print("7) Métriques")
    results = summarize(conf, df, ids, classes)
    for mid in ids:
        dump_json(results[mid], partial / f"metrics_{mid}.json")
    conf_df, img_df = per_image_tables(conf, df, ids, classes)
    write_csv(conf_df, partial / "per_image_confusion.csv")
    write_csv(img_df, partial / "per_image_metrics.csv")
    g_rows, s_rows = [], []
    for mid in ids:
        for p in PERIMETERS:
            g_rows.append(
                {
                    "model": mid,
                    "label": labels[mid],
                    "perimeter": p,
                    **flat_row(results[mid][p]["global"], classes),
                }
            )
            for src, m in results[mid][p]["by_source"].items():
                s_rows.append(
                    {
                        "model": mid,
                        "perimeter": p,
                        "source": src,
                        **flat_row(m, classes),
                    }
                )
    write_csv(pd.DataFrame(g_rows), partial / "summary_global.csv")
    write_csv(pd.DataFrame(s_rows), partial / "summary_by_source.csv")

    print("8) Bootstrap apparié")
    bcfg = cfg["bootstrap"]
    ci_all, pair_all = [], []
    for p in PERIMETERS:
        sel = df[f"in_{p}"].to_numpy()
        ci_df, pair_df, samples = bootstrap_paired(
            conf[sel],
            df.loc[sel, "source"].to_numpy(),
            ids,
            bcfg["n"],
            bcfg["seed"],
            bcfg["ci"],
        )
        ci_all.append(ci_df.assign(perimeter=p))
        pair_all.append(pair_df.assign(perimeter=p))
        if p == "all":
            np.savez_compressed(partial / "bootstrap_samples_all.npz", **samples)
    ci = pd.concat(ci_all, ignore_index=True)
    pairs = pd.concat(pair_all, ignore_index=True)
    write_csv(ci, partial / "bootstrap_ci.csv")
    write_csv(pairs, partial / "bootstrap_paired_differences.csv")
    dump_json(
        {"method": bootstrap_paired.__doc__, **bcfg}, partial / "bootstrap_method.json"
    )

    print("9) Latence (CPU, batch 1)")
    lat = {
        mid: measure_latency(
            models[mid],
            ds,
            device,
            n=cfg["latency"]["n"],
            warmup=cfg["latency"]["warmup"],
        )
        for mid in ids
    }
    dump_json(lat, partial / "latency.json")

    print("10) Figures")
    figs = partial / "figures"
    figs.mkdir()
    for j, mid in enumerate(ids):
        save_confusion(
            torch.from_numpy(conf[:, j].sum(0)), classes, figs / f"confusion_{mid}.png"
        )
    keys = ["miou_fg", "dice_fg", "precision_fg", "recall_fg", "miou_all", "pixel_acc"]
    for p in PERIMETERS:
        save_bar_comparison(
            {labels[m]: {k: results[m][p]["global"][k] for k in keys} for m in ids},
            keys,
            figs / f"global_metrics_{p}.png",
            f"Test — {p} ({counts[p]} images)",
        )
        save_forest(
            ci[ci["perimeter"] == p],
            "miou_fg",
            labels,
            figs / f"bootstrap_miou_fg_{p}.png",
            f"mIoU fg — IC bootstrap {int(bcfg['ci'] * 100)} % ({p})",
        )
    save_bar_comparison(
        {
            labels[m]: {
                f"IoU {c}": results[m]["all"]["global"]["iou"][c] for c in classes
            }
            for m in ids
        },
        [f"IoU {c}" for c in classes],
        figs / "iou_per_class_all.png",
        "IoU par classe (504)",
    )
    srcs = sorted(results[ids[0]]["all"]["by_source"])
    save_heatmap(
        {
            labels[m]: {s: results[m]["all"]["by_source"][s]["miou_fg"] for s in srcs}
            for m in ids
        },
        [labels[m] for m in ids],
        srcs,
        figs / "by_source_miou_fg_all.png",
        "mIoU fg par source (504)",
    )
    save_boxplot(img_df, ids, labels, figs / "per_image_miou_fg_boxplot.png")
    vt = [
        {
            "label": labels[m],
            "val_miou_fg": ckpts[m]["val_miou_fg"],
            "test_miou_fg": results[m]["all"]["global"]["miou_fg"],
        }
        for m in ids
    ]
    save_val_vs_test(vt, figs / "val_vs_test_miou_fg.png")
    idx = fixed_indices(ds, cfg["qualitative_per_source"])
    palette = palette_from_cfg(
        load_yaml(ckpts[ids[0]]["cfg"]["data"]["dataset_config"])
    )
    save_comparison_grid(
        {labels[m]: models[m] for m in ids},
        ds,
        device,
        palette,
        figs / "qualitative_fixed_rule.png",
        idx,
        [ds.keys[i] for i in idx],
    )

    print("11) Rapport")
    ctx = {
        "ids": ids,
        "labels": labels,
        "results": results,
        "ci": ci,
        "pairs": pairs,
        "selection": selection,
        "val_check": val_res,
        "counts": counts,
        "n_boot": bcfg["n"],
        "seed": bcfg["seed"],
        "ci_level": bcfg["ci"],
        "evaluated_at": evaluated_at,
        "git_commit": run_info["git_commit"],
        "data_md5": run_info["data_dvc_md5"],
        "device": str(device),
    }
    rep = partial / "report.md"
    rep.write_text(build_report(ctx), encoding="utf-8")
    if "mlflow" in sys.modules:
        raise SystemExit(
            "mlflow a été chargé pendant l'évaluation : résultats laissés dans .partial."
        )
    sums = {
        p.relative_to(partial).as_posix(): sha256(p)
        for p in sorted(partial.rglob("*"))
        if p.is_file()
    }
    dump_json(sums, partial / "SHA256SUMS.json")
    os.replace(partial, out)
    print(f"Évaluation finale écrite dans {out}")
    return out


if __name__ == "__main__":
    main()
