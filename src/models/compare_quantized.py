"""Comparaison ONNX FP32 vs ONNX INT8 (R1) sur l'ensemble d'ÉVALUATION issu de la validation.

Règles :
- Ensemble d'évaluation lu dans reports/quantization_r1/evaluation_images.csv (disjoint de la
  calibration) ; chaque image est revérifiée comme appartenant à data/validation/. Le split
  test n'est jamais instancié.
- Mêmes images, même prétraitement (SegDataset 'val'), mêmes options ONNX Runtime pour les deux
  modèles ; métriques du projet (src/models/metrics.py).
- Critères d'acceptation d'INT8 comme candidat FIXÉS ci-dessous avant l'exécution.
- Benchmark de latence uniquement sur secteur (sinon suspendu et documenté).
- Nouveaux fichiers uniquement (refus d'écraser).

Exemple :
  python -m src.models.compare_quantized --fp32-sha256 <sha> --int8-sha256 <sha>
"""

import argparse
import datetime
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch

from src.data.dataset import SegDataset
from src.models.benchmark import power_status, stats, system_conditions, timed
from src.models.export_onnx import sha256
from src.models.metrics import confusion_batch, metrics_from_confusion

CLASSES = ["background", "crack", "pothole"]
# Critères décidés AVANT l'exécution
ACCEPT = {
    "max_drop_miou_fg": 0.01,  # perte absolue de mIoU fg tolérée (FP32 - INT8)
    "min_pixel_agreement": 0.99,  # pixels de même classe FP32 / INT8
    "min_speedup_mean_latency": 1.10,  # gain de latence moyen minimal (FP32 / INT8)
}
MEM_CODE = r"""
import json, sys, numpy as np, onnxruntime as ort, psutil
p = psutil.Process(); m0 = p.memory_info()
so = ort.SessionOptions(); so.intra_op_num_threads = int(sys.argv[2])
so.inter_op_num_threads = 1; so.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
s = ort.InferenceSession(sys.argv[1], so, providers=["CPUExecutionProvider"])
m1 = p.memory_info()
x = np.random.default_rng(0).standard_normal((1, 3, 512, 512), dtype=np.float32)
for _ in range(10):
    s.run(None, {s.get_inputs()[0].name: x})
m2 = p.memory_info()
mb = lambda v: v / 2**20
print(json.dumps({"rss_mb_before_load": mb(m0.rss), "rss_mb_after_load": mb(m1.rss),
                  "rss_mb_after_10_inferences": mb(m2.rss),
                  "peak_working_set_mb": mb(getattr(m2, "peak_wset", float("nan")))}))
"""


def session(path, threads):
    import onnxruntime as ort

    so = ort.SessionOptions()
    so.intra_op_num_threads = threads
    so.inter_op_num_threads = 1
    so.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    return ort.InferenceSession(str(path), so, providers=["CPUExecutionProvider"])


def clean(m):
    return {k: v for k, v in m.items() if k not in ("confusion",)}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--fp32", default="models/onnx/R1_unet_resnet34_shapefix.onnx")
    ap.add_argument("--fp32-sha256", required=True)
    ap.add_argument("--int8", default="models/onnx/R1_unet_resnet34_int8.onnx")
    ap.add_argument("--int8-sha256", required=True)
    ap.add_argument("--report-dir", default="reports/quantization_r1")
    ap.add_argument("--manifest", default="data/processed/manifest.csv")
    ap.add_argument("--threads", type=int, default=10)
    ap.add_argument("--warmup", type=int, default=20)
    ap.add_argument("--rounds", type=int, default=5)
    ap.add_argument("--per-round", type=int, default=20)
    args = ap.parse_args(argv)

    import onnxruntime as ort

    rep = Path(args.report_dir)
    outs = [
        "quantization_metrics.json",
        "benchmark.json",
        "quantization_report.md",
        "SHA256SUMS.json",
        "per_image_comparison.csv",
        "figures",
    ]
    for o in outs:
        if (rep / o).exists():
            raise SystemExit(f"{rep / o} existe déjà : écrasement refusé.")
    fp32, int8 = Path(args.fp32), Path(args.int8)
    if sha256(fp32) != args.fp32_sha256 or sha256(int8) != args.int8_sha256:
        raise SystemExit("SHA256 d'un modèle inattendu : arrêt.")
    torch.set_num_threads(args.threads)
    s32, s8 = session(fp32, args.threads), session(int8, args.threads)
    iname = s32.get_inputs()[0].name

    # ---- 1. ensemble d'évaluation (validation uniquement, disjoint de la calibration)
    ds = SegDataset(args.manifest, "val", 512)
    ev = pd.read_csv(rep / "evaluation_images.csv")
    cal = pd.read_csv(rep / "calibration_images.csv")
    if set(ev["val_index"]) & set(cal["val_index"]):
        raise SystemExit("Évaluation et calibration se recouvrent : arrêt.")
    for _, r in ev.iterrows():
        img = str(ds.df.loc[r["val_index"], "image"]).replace("\\", "/")
        if img != str(r["image"]).replace("\\", "/") or not img.startswith(
            "data/validation/"
        ):
            raise SystemExit(f"Image d'évaluation incohérente : {img}")

    # ---- 2. métriques FP32 vs INT8 sur les mêmes images
    conf = {
        "fp32": torch.zeros(3, 3, dtype=torch.long),
        "int8": torch.zeros(3, 3, dtype=torch.long),
    }
    conf_src = {}
    transition = np.zeros((3, 3), dtype=np.int64)  # classe FP32 (ligne) -> classe INT8
    rows, examples, seen = [], [], set()
    for _, r in ev.iterrows():
        i = int(r["val_index"])
        x, y = ds[i]
        xb = x[None].numpy()
        l32 = s32.run(None, {iname: xb})[0]
        l8 = s8.run(None, {iname: xb})[0]
        p32, p8 = torch.from_numpy(l32.argmax(1)[0]), torch.from_numpy(l8.argmax(1)[0])
        c32, c8 = confusion_batch(y, p32, 3), confusion_batch(y, p8, 3)
        conf["fp32"] += c32
        conf["int8"] += c8
        cs = conf_src.setdefault(
            r["source"],
            {
                "fp32": torch.zeros(3, 3, dtype=torch.long),
                "int8": torch.zeros(3, 3, dtype=torch.long),
            },
        )
        cs["fp32"] += c32
        cs["int8"] += c8
        transition += confusion_batch(p32, p8, 3).numpy()
        d = np.abs(l32 - l8)
        changed = int((p32 != p8).sum())
        m32, m8 = metrics_from_confusion(c32, CLASSES), metrics_from_confusion(
            c8, CLASSES
        )
        rows.append(
            {
                "val_index": i,
                "source": r["source"],
                "image": r["image"],
                "pixels_changed": changed,
                "pixel_agreement": 1 - changed / p32.numel(),
                "logit_max_abs_diff": float(d.max()),
                "logit_mean_abs_diff": float(d.mean()),
                "miou_fg_fp32": m32["miou_fg"],
                "miou_fg_int8": m8["miou_fg"],
            }
        )
        if r["source"] not in seen:
            examples.append((r["source"], p32.numpy(), p8.numpy()))
            seen.add(r["source"])
    per_img = pd.DataFrame(rows)
    g32 = metrics_from_confusion(conf["fp32"], CLASSES)
    g8 = metrics_from_confusion(conf["int8"], CLASSES)
    keys = ["miou_fg", "dice_fg", "precision_fg", "recall_fg", "miou_all", "pixel_acc"]
    delta = {k: g8[k] - g32[k] for k in keys}
    delta.update({f"iou_{c}": g8["iou"][c] - g32["iou"][c] for c in CLASSES})
    n_pix = int(transition.sum())
    n_changed = int(n_pix - np.trace(transition))
    by_source = {
        s: {
            "n_images": int((per_img["source"] == s).sum()),
            "miou_fg_fp32": metrics_from_confusion(c["fp32"], CLASSES)["miou_fg"],
            "miou_fg_int8": metrics_from_confusion(c["int8"], CLASSES)["miou_fg"],
        }
        for s, c in sorted(conf_src.items())
    }
    metrics = {
        "created_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "evaluation_set": {
            "file": (rep / "evaluation_images.csv").as_posix(),
            "n_images": len(ev),
            "split": "validation (hors calibration)",
            "test_split_accessed": False,
        },
        "preprocessing": "SegDataset('val') : PIL RGB sans EXIF -> resize 512×512 bilinéaire "
        "-> /255 -> normalisation ImageNet -> NCHW float32 ; masque au plus "
        "proche voisin",
        "metric_definition": "src/models/metrics.py : matrice de confusion cumulée sur tous "
        "les pixels ; fg = moyenne crack/pothole",
        "fp32": clean(g32),
        "int8": clean(g8),
        "delta_int8_minus_fp32": delta,
        "confusion_fp32": conf["fp32"].tolist(),
        "confusion_int8": conf["int8"].tolist(),
        "prediction_change": {
            "pixels_total": n_pix,
            "pixels_changed": n_changed,
            "pixel_agreement": 1 - n_changed / n_pix,
            "transition_fp32_to_int8": {
                "classes": CLASSES,
                "matrix": transition.tolist(),
            },
            "images_with_any_change": int((per_img["pixels_changed"] > 0).sum()),
            "max_pixels_changed_in_one_image": int(per_img["pixels_changed"].max()),
            "logit_max_abs_diff": float(per_img["logit_max_abs_diff"].max()),
            "logit_mean_abs_diff_mean": float(per_img["logit_mean_abs_diff"].mean()),
        },
        "by_source_miou_fg": by_source,
        "acceptance_criteria": ACCEPT,
    }

    # ---- 3. taille et mémoire (processus séparés, même options)
    size = {"fp32_bytes": fp32.stat().st_size, "int8_bytes": int8.stat().st_size}
    size["ratio_fp32_over_int8"] = size["fp32_bytes"] / size["int8_bytes"]
    memory = {}
    for name, path in (("fp32", fp32), ("int8", int8)):
        outp = subprocess.check_output(
            [
                sys.executable,
                "-I",
                "-c",
                MEM_CODE,
                str(path.resolve()),
                str(args.threads),
            ],
            text=True,
        )
        memory[name] = json.loads(outp.strip().splitlines()[-1])

    # ---- 4. benchmark de latence (secteur obligatoire)
    p0 = power_status()
    bench = {"status": "suspended", "reason": None}
    if p0["ac_online"] is not True:
        bench["reason"] = f"alimentation secteur non détectée : {p0}"
    else:
        xb = ds[int(ev.iloc[0]["val_index"])][0][None].numpy()
        runs = {
            "fp32": lambda a: s32.run(None, {iname: a}),
            "int8": lambda a: s8.run(None, {iname: a}),
        }
        for _ in range(args.warmup):
            runs["fp32"](xb)
        for _ in range(args.warmup):
            runs["int8"](xb)
        times, per_round, plog = {"fp32": [], "int8": []}, [], [p0]
        lost = False
        for r in range(args.rounds):
            ps = power_status()
            plog.append(ps)
            if ps["ac_online"] is not True:
                lost = True
                break
            order = ["fp32", "int8"] if r % 2 == 0 else ["int8", "fp32"]
            rr = {"round": r + 1, "order": order}
            for k in order:
                t = timed(runs[k], xb, args.per_round)
                times[k] += t
                rr[f"{k}_mean_ms"] = float(np.mean(t))
            per_round.append(rr)
        plog.append(power_status())
        if lost or plog[-1]["ac_online"] is not True:
            bench["reason"] = "secteur perdu pendant la mesure : résultats invalidés"
        else:
            bench = {
                "status": "done",
                "conditions": {
                    **system_conditions(),
                    "power_checks": plog,
                    "power_settings_modified": False,
                    "onnxruntime": ort.__version__,
                    "intra_op_threads": args.threads,
                    "inter_op_threads": 1,
                    "execution_mode": "ORT_SEQUENTIAL",
                    "graph_optimization": "ORT_ENABLE_ALL",
                    "provider": "CPUExecutionProvider",
                    "batch_size": 1,
                    "input": f"{ev.iloc[0]['image']} prétraitée, [1,3,512,512]",
                    "scope": "modèle seul (sans lecture, prétraitement ni argmax)",
                    "warmup_per_model": args.warmup,
                    "rounds": args.rounds,
                    "measures_per_round_per_model": args.per_round,
                    "order": "alterné, ordre inversé à chaque tour",
                    "background_processes": "non fermés (Chrome, Google Drive, VS Code)",
                },
                "fp32": stats(times["fp32"]),
                "int8": stats(times["int8"]),
                "per_round": per_round,
            }
            bench["speedup_mean"] = (
                bench["fp32"]["latency_ms_mean"] / bench["int8"]["latency_ms_mean"]
            )
            bench["speedup_median"] = (
                bench["fp32"]["latency_ms_median"] / bench["int8"]["latency_ms_median"]
            )
            bench["raw_latencies_ms"] = times
    bench["model_size"] = size
    bench["memory_separate_process"] = memory

    # ---- 5. verdict selon les critères fixés à l'avance
    checks = {
        "miou_fg_drop_ok": (g32["miou_fg"] - g8["miou_fg"])
        <= ACCEPT["max_drop_miou_fg"],
        "pixel_agreement_ok": metrics["prediction_change"]["pixel_agreement"]
        >= ACCEPT["min_pixel_agreement"],
        "speedup_ok": (
            (bench.get("speedup_mean") or 0) >= ACCEPT["min_speedup_mean_latency"]
            if bench["status"] == "done"
            else None
        ),
    }
    metrics["acceptance_checks"] = checks
    metrics["candidate_for_next_step"] = (
        all(v is True for v in checks.values())
        if checks["speedup_ok"] is not None
        else None
    )

    # ---- 6. écriture
    fig_dir = rep / "figures"
    fig_dir.mkdir()
    figures(g32, g8, keys, bench, per_img, examples, fig_dir)
    per_img.to_csv(rep / "per_image_comparison.csv", index=False)
    (rep / "quantization_metrics.json").write_text(
        json.dumps(metrics, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (rep / "benchmark.json").write_text(
        json.dumps(bench, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    details = json.loads(
        (rep / "exp1_attempt2" / "quantization_details.json").read_text(
            encoding="utf-8"
        )
    )
    (rep / "quantization_report.md").write_text(
        report_md(details, metrics, bench), encoding="utf-8"
    )
    files = sorted(p for p in rep.rglob("*") if p.is_file())
    sums = {p.relative_to(rep).as_posix(): sha256(p) for p in files}
    for mp in (int8, Path(details["preprocessed_fp32"]["file"]), fp32):
        sums[f"../../{mp.as_posix()}"] = sha256(mp)
    (rep / "SHA256SUMS.json").write_text(json.dumps(sums, indent=2), encoding="utf-8")
    print(
        json.dumps(
            {
                "fp32": {k: g32[k] for k in keys},
                "int8": {k: g8[k] for k in keys},
                "pixel_agreement": metrics["prediction_change"]["pixel_agreement"],
                "bench": {
                    k: bench.get(k) for k in ("status", "reason", "speedup_mean")
                },
                "checks": checks,
                "candidate": metrics["candidate_for_next_step"],
            },
            indent=2,
        )
    )


def figures(g32, g8, keys, bench, per_img, examples, out):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(8, 3.8))
    xs = np.arange(len(keys))
    ax.bar(xs - 0.2, [g32[k] for k in keys], 0.4, label="ONNX FP32")
    ax.bar(xs + 0.2, [g8[k] for k in keys], 0.4, label="ONNX INT8")
    ax.set_xticks(xs, keys, rotation=20)
    ax.set_ylim(0, 1)
    ax.legend()
    ax.set_title(
        "R1 — métriques sur l'ensemble d'évaluation (validation, hors calibration)"
    )
    fig.tight_layout()
    fig.savefig(out / "metrics_fp32_vs_int8.png", dpi=100)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(6, 3.5))
    ax.hist(per_img["pixels_changed"] / (512 * 512) * 100, bins=50)
    ax.set_xlabel("% de pixels dont la classe change (FP32 → INT8)")
    ax.set_ylabel("nombre d'images")
    fig.tight_layout()
    fig.savefig(out / "pixels_changed_per_image.png", dpi=100)
    plt.close(fig)

    if bench["status"] == "done":
        fig, ax = plt.subplots(figsize=(6, 3.5))
        ax.boxplot(
            [bench["raw_latencies_ms"]["fp32"], bench["raw_latencies_ms"]["int8"]]
        )
        ax.set_xticks([1, 2], ["ONNX FP32", "ONNX INT8"])
        ax.set_ylabel("latence (ms), batch 1, 512×512")
        fig.tight_layout()
        fig.savefig(out / "latency_fp32_vs_int8.png", dpi=100)
        plt.close(fig)

    pal = np.array([[0, 0, 0], [255, 200, 0], [255, 0, 0]], np.uint8)
    fig, axs = plt.subplots(len(examples), 3, figsize=(9, 3 * len(examples)))
    for i, (src, a, b) in enumerate(examples):
        for j, (img, t) in enumerate(
            [
                (pal[a], "FP32"),
                (pal[b], "INT8"),
                (
                    (a != b).astype(np.uint8) * 255,
                    f"différences : {int((a != b).sum())} px",
                ),
            ]
        ):
            axs[i, j].imshow(img, cmap="gray" if j == 2 else None, vmin=0, vmax=255)
            axs[i, j].set_title(f"{src}\n{t}" if j == 0 else t, fontsize=8)
            axs[i, j].axis("off")
    fig.suptitle(
        "Masques prédits — 1re image d'évaluation par source (masques seuls)",
        fontsize=10,
    )
    fig.tight_layout()
    fig.savefig(out / "masks_fp32_vs_int8.png", dpi=80)
    plt.close(fig)


def report_md(d, m, b):
    g32, g8, dl, pc = (
        m["fp32"],
        m["int8"],
        m["delta_int8_minus_fp32"],
        m["prediction_change"],
    )
    cfg, sp, q8 = d["config"], d["split"], d["int8"]
    L = [
        "# Quantification INT8 de R1 (ONNX Runtime, statique QDQ) — expérience 1",
        "",
        "## Méthode",
        "",
        f"- Source : `{d['source_fp32']['file']}` (FP32, SHA256 `{d['source_fp32']['sha256']}`)",
        f"- Pré-traitement du graphe : {cfg['preprocess']} → `{d['preprocessed_fp32']['file']}` "
        f"(écart de sortie vs source : {d['preprocessed_fp32']['diff_vs_source'][0]['max_abs']})",
        f"- Quantification statique {cfg['quant_format']} : activations {cfg['activation_type']}, "
        f"poids {cfg['weight_type']}, per_channel={cfg['per_channel']}, "
        f"reduce_range={cfg['reduce_range']}, calibration {cfg['calibrate_method']}, "
        f"opérateurs : {cfg['op_types_to_quantize']}, exclusions : {cfg['nodes_to_exclude']}",
        "- reduce_range=True : la présence de VNNI n'a pas pu être vérifiée avec les outils "
        "disponibles ; choix prudent recommandé par la documentation ORT (poids sur 7 bits).",
        f"- Tentatives : {json.dumps(d['attempt_history'], ensure_ascii=False)}",
        f"- Modèle INT8 : `{q8['file']}` (SHA256 `{q8['sha256']}`), `check_model(full_check)` OK, "
        f"chargement ORT OK, formes déclarées {q8['declared_shapes']['input']} → "
        f"{q8['declared_shapes']['output']}, réelles batch 1 {q8['real_output_shapes']['batch1']}"
        f", batch 2 {q8['real_output_shapes']['batch2']}",
        "",
        "## Données (validation uniquement)",
        "",
        f"- Séparation : {sp['method']} ; graine {sp['seed']}, "
        f"fraction {sp['calibration_fraction']}",
        f"- Calibration : {sp['n_calibration']} images · Évaluation : {sp['n_evaluation']} images "
        f"(listes : `calibration_images.csv`, `evaluation_images.csv`)",
        "- Par source (validation / calibration / évaluation) : "
        + " ; ".join(
            f"{s} {v['validation']}/{v['calibration']}/{v['evaluation']}"
            for s, v in sp["per_source"].items()
        ),
        "- Prétraitement : " + m["preprocessing"],
        "",
        "## Opérateurs",
        "",
        f"- Graphe QDQ : {d['graph_ops']['op_counts']}",
        f"- Graphe exécuté par ORT (fusions) : {d['ort_optimized_graph_ops']}",
        "",
        "## Résultats FP32 vs INT8 (mêmes images, mêmes options ORT)",
        "",
        "| Mesure | ONNX FP32 | ONNX INT8 | Δ (INT8 − FP32) |",
        "|---|---|---|---|",
    ]
    for k in [
        "miou_fg",
        "dice_fg",
        "precision_fg",
        "recall_fg",
        "miou_all",
        "pixel_acc",
    ]:
        L.append(f"| {k} | {g32[k]:.4f} | {g8[k]:.4f} | {dl[k]:+.4f} |")
    for c in CLASSES:
        L.append(
            f"| iou_{c} | {g32['iou'][c]:.4f} | {g8['iou'][c]:.4f} | {dl['iou_' + c]:+.4f} |"
        )
    sz = b["model_size"]
    L.append(
        f"| taille (Mo) | {sz['fp32_bytes'] / 1e6:.1f} | {sz['int8_bytes'] / 1e6:.1f} | "
        f"÷{sz['ratio_fp32_over_int8']:.2f} |"
    )
    mem = b["memory_separate_process"]
    L.append(
        f"| mémoire de travail max (Mo, processus seul) | "
        f"{mem['fp32']['peak_working_set_mb']:.0f} | {mem['int8']['peak_working_set_mb']:.0f} | "
        f"{mem['int8']['peak_working_set_mb'] - mem['fp32']['peak_working_set_mb']:+.0f} |"
    )
    if b["status"] == "done":
        for k, lab in (
            ("latency_ms_mean", "latence moyenne (ms)"),
            ("latency_ms_median", "latence médiane (ms)"),
            ("latency_ms_p95", "latence p95 (ms)"),
            ("latency_ms_std", "écart-type (ms)"),
            ("fps_from_mean", "FPS (1/moyenne)"),
        ):
            L.append(
                f"| {lab} | {b['fp32'][k]:.1f} | {b['int8'][k]:.1f} | "
                f"{b['int8'][k] - b['fp32'][k]:+.1f} |"
            )
    L += [
        "",
        f"Pixels dont la classe change : {pc['pixels_changed']:,} / {pc['pixels_total']:,} "
        f"(accord {pc['pixel_agreement'] * 100:.3f} %) ; images touchées "
        f"{pc['images_with_any_change']} / {m['evaluation_set']['n_images']} ; "
        f"matrice FP32→INT8 {pc['transition_fp32_to_int8']['matrix']} "
        "(lignes FP32, colonnes INT8 ; background, crack, pothole).",
        "",
        "mIoU fg par source (FP32 → INT8) : "
        + " ; ".join(
            f"{s} (n={v['n_images']}) {v['miou_fg_fp32']:.4f} → {v['miou_fg_int8']:.4f}"
            for s, v in m["by_source_miou_fg"].items()
        ),
        "",
    ]
    if b["status"] == "done":
        c = b["conditions"]
        L += [
            f"Benchmark : {c['cpu']}, {c['power_plan']}, secteur vérifié "
            f"{len(c['power_checks'])} fois ; ORT {c['onnxruntime']}, {c['intra_op_threads']} "
            f"threads, {c['execution_mode']}, {c['graph_optimization']} ; batch 1 ; {c['scope']} ;"
            f" chauffe {c['warmup_per_model']}, {c['rounds']} tours × "
            f"{c['measures_per_round_per_model']} mesures, {c['order']}. Gain de latence "
            f"FP32/INT8 : ×{b['speedup_mean']:.2f} (moyennes), "
            f"×{b['speedup_median']:.2f} (médianes).",
        ]
    else:
        L.append(f"Benchmark de latence SUSPENDU : {b['reason']}")
    ch = m["acceptance_checks"]
    L += [
        "",
        "## Verdict (critères fixés avant l'exécution)",
        "",
        f"- Perte de mIoU fg ≤ {ACCEPT['max_drop_miou_fg']} : {ch['miou_fg_drop_ok']}",
        f"- Accord des pixels ≥ {ACCEPT['min_pixel_agreement']} : {ch['pixel_agreement_ok']}",
        f"- Gain de latence moyen ≥ ×{ACCEPT['min_speedup_mean_latency']} : {ch['speedup_ok']}",
        f"- **Candidat pour l'étape suivante : {m['candidate_for_next_step']}**",
        "",
        "## Limites",
        "",
        "- L'ensemble d'évaluation fait partie de la validation, déjà utilisée pour la sélection "
        "de R1 et l'arrêt anticipé : les valeurs absolues sont optimistes ; seule la comparaison "
        "FP32 / INT8 (mêmes images) est interprétable ici. Aucune donnée de test utilisée.",
        "- Une seule configuration évaluée (pas d'ajustement sur l'évaluation) ; calibration sur "
        f"{sp['n_calibration']} images.",
        "- Benchmark sur un seul portable, processus d'arrière-plan actifs ; modèle seul.",
        "- Mémoire : working set maximal d'un processus Python isolé (inclut l'interpréteur et "
        "ORT), mesure indicative.",
        "- Opérateurs restés en FP32 : voir la ligne « Graphe exécuté par ORT » (Resize, "
        "opérations de forme, Concat de forme).",
    ]
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    main()
