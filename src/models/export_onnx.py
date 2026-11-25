"""Export ONNX d'un checkpoint, parité PyTorch / ONNX Runtime et benchmark CPU.

Règles (étape 3 MLOps) :
- Lecture seule du checkpoint (SHA256 vérifié avant et après) ; aucun entraînement.
- Parité sur entrées SYNTHÉTIQUES et sur un petit échantillon de VALIDATION uniquement :
  le split « test » n'est jamais instancié (garde-fou explicite sur les chemins).
- Seuils de tolérance FIXÉS dans ce fichier (TOL) avant toute exécution.
- Aucun fichier existant n'est écrasé ; le rapport est écrit dans <dir>.partial puis
  renommé ; le modèle ONNX est écrit sous un nom temporaire puis renommé.

Exemple :
  python -m src.models.export_onnx --checkpoint <run>/best.pt --sha256 <sha> --model-id R1
"""

import argparse
import datetime
import hashlib
import json
import os
import platform
import subprocess
import time
from pathlib import Path

import cv2
import numpy as np
import torch
from PIL import Image

from src.data.dataset import MEAN, STD, SegDataset
from src.models.evaluate import OPSET, load_checkpoint

# Seuils définis AVANT l'exécution (FP32 des deux côtés ; seuls l'ordre des opérations et
# les noyaux de calcul diffèrent : écarts attendus ~1e-6 à 1e-4 sur des logits d'ordre 10).
TOL = {
    "max_abs_logit_diff": 1e-3,  # aucun logit ne s'écarte de plus de 1e-3
    "mean_abs_logit_diff": 1e-4,
    "max_rel_diff_where_abs_ge_1": 1e-3,  # erreur relative, logits |x| >= 1 seulement
    "normalized_max_error": 1e-4,  # max|diff| / max|logit PyTorch|
    "cosine_similarity_min": 0.999999,
    "pixel_agreement_min_per_image": 0.995,  # cible du guide (§ 18.2) : accord >= 99,5 %
    "preprocessing_max_abs_diff": 1e-4,  # recette numpy de référence vs SegDataset
}
VAL_PER_SOURCE = 2  # règle FIXE : 2 premières images de validation par source


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def git_state():
    def run(*a):
        try:
            return subprocess.check_output(["git", *a], text=True).strip()
        except Exception:
            return "unknown"

    return {
        "commit": run("rev-parse", "--short", "HEAD"),
        "worktree_clean": run("status", "--porcelain") == "",
    }


def reference_preprocess(path, size):
    """Recette numpy de référence (à reproduire côté backend) — sans correction EXIF."""
    with Image.open(path) as im:
        img = np.array(im.convert("RGB"))
    img = cv2.resize(img, (size, size), interpolation=cv2.INTER_LINEAR)
    x = (img.astype(np.float32) / 255.0 - np.array(MEAN, np.float32)) / np.array(
        STD, np.float32
    )
    return x.transpose(2, 0, 1)[None].astype(np.float32)


def compare(t, o):
    """Écarts entre logits PyTorch t et ONNX o (numpy, même forme)."""
    d = np.abs(t - o)
    big = np.abs(t) >= 1
    pt, po = t.argmax(1), o.argmax(1)
    agree = pt == po
    srt = np.sort(t, axis=1)
    margin = srt[:, -1] - srt[:, -2]  # écart top1 - top2 (PyTorch)
    tf, of = t.ravel().astype(np.float64), o.ravel().astype(np.float64)
    return {
        "max_abs_logit_diff": float(d.max()),
        "mean_abs_logit_diff": float(d.mean()),
        "max_rel_diff_where_abs_ge_1": (
            float((d[big] / np.abs(t[big])).max()) if big.any() else 0.0
        ),
        "normalized_max_error": float(d.max() / np.abs(t).max()),
        "cosine_similarity": float(tf @ of / (np.linalg.norm(tf) * np.linalg.norm(of))),
        "pixel_agreement": float(agree.mean()),
        "n_pixels_different": int((~agree).sum()),
        "max_margin_at_disagreement": (
            float(margin[~agree].max()) if (~agree).any() else None
        ),
        "logit_abs_max": float(np.abs(t).max()),
    }


def passes(c):
    return {
        "max_abs_logit_diff": c["max_abs_logit_diff"] <= TOL["max_abs_logit_diff"],
        "mean_abs_logit_diff": c["mean_abs_logit_diff"] <= TOL["mean_abs_logit_diff"],
        "max_rel_diff_where_abs_ge_1": c["max_rel_diff_where_abs_ge_1"]
        <= TOL["max_rel_diff_where_abs_ge_1"],
        "normalized_max_error": c["normalized_max_error"]
        <= TOL["normalized_max_error"],
        "cosine_similarity": c["cosine_similarity"] >= TOL["cosine_similarity_min"],
        "pixel_agreement": c["pixel_agreement"] >= TOL["pixel_agreement_min_per_image"],
    }


def bench(fn, x, n, warmup):
    for _ in range(warmup):
        fn(x)
    t = []
    for _ in range(n):
        t0 = time.perf_counter()
        fn(x)
        t.append((time.perf_counter() - t0) * 1000)
    return t


def stats(t):
    t = np.array(t)
    return {
        "n_measures": len(t),
        "latency_ms_mean": float(t.mean()),
        "latency_ms_median": float(np.median(t)),
        "latency_ms_p95": float(np.percentile(t, 95)),
        "latency_ms_min": float(t.min()),
        "latency_ms_std": float(t.std()),
        "fps_from_mean": float(1000 / t.mean()),
    }


def figures(rows, palette, out_dir):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    pal = np.array(palette, np.uint8)
    sel = [r for r in rows if r["first_of_source"]]
    fig, ax = plt.subplots(len(sel), 3, figsize=(9, 3 * len(sel)))
    for i, r in enumerate(sel):
        diff = (r["mask_t"] != r["mask_o"]).astype(np.uint8) * 255
        for j, (img, title) in enumerate(
            [
                (pal[r["mask_t"]], "PyTorch"),
                (pal[r["mask_o"]], "ONNX Runtime"),
                (diff, f"pixels différents : {r['cmp']['n_pixels_different']}"),
            ]
        ):
            ax[i, j].imshow(img, cmap="gray" if j == 2 else None, vmin=0, vmax=255)
            ax[i, j].set_title(
                f"{r['source']}\n{title}" if j == 0 else title, fontsize=8
            )
            ax[i, j].axis("off")
    fig.suptitle(
        "Masques prédits (argmax) — validation, 1re image par source", fontsize=10
    )
    fig.tight_layout()
    fig.savefig(out_dir / "masks_pytorch_vs_onnx_val.png", dpi=80)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(6, 3.5))
    d = np.concatenate([r["absdiff"] for r in rows])
    ax.hist(np.log10(d + 1e-12), bins=80)
    ax.set_xlabel("log10 |logit PyTorch − logit ONNX|")
    ax.set_ylabel("nombre de logits")
    ax.set_title(f"Écarts de logits — {len(rows)} images de validation")
    fig.tight_layout()
    fig.savefig(out_dir / "logit_absdiff_hist_val.png", dpi=100)
    plt.close(fig)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--checkpoint", required=True)
    ap.add_argument("--sha256", required=True, help="SHA256 attendu du checkpoint")
    ap.add_argument("--model-id", default="R1")
    ap.add_argument("--onnx-name", default="R1_unet_resnet34")
    ap.add_argument("--out-dir", default="models/onnx")
    ap.add_argument("--report-dir", default="reports/onnx_r1")
    ap.add_argument("--manifest", default="data/processed/manifest.csv")
    ap.add_argument("--bench-n", type=int, default=100)
    ap.add_argument("--warmup", type=int, default=20)
    ap.add_argument("--threads", type=int, default=torch.get_num_threads())
    args = ap.parse_args(argv)

    import onnx
    import onnxruntime as ort
    import segmentation_models_pytorch as smp

    ckpt_path = Path(args.checkpoint)
    out_dir, rep = Path(args.out_dir), Path(args.report_dir)
    onnx_path = out_dir / f"{args.onnx_name}.onnx"
    meta_path = out_dir / f"{args.model_id}_onnx_metadata.json"
    partial = rep.with_name(rep.name + ".partial")
    for p in (
        onnx_path,
        meta_path,
        rep,
        partial,
        onnx_path.with_suffix(".onnx.partial"),
    ):
        if p.exists():
            raise SystemExit(f"{p} existe déjà : écrasement refusé.")

    sha_before = sha256(ckpt_path)
    if sha_before != args.sha256:
        raise SystemExit(f"SHA256 du checkpoint inattendu : {sha_before}")
    torch.set_num_threads(args.threads)
    model, ckpt = load_checkpoint(ckpt_path, torch.device("cpu"))
    cfg, ds_cfg = ckpt["cfg"], ckpt["ds_cfg"]
    size, classes = cfg["data"]["image_size"], ds_cfg["classes"]
    n_params = sum(p.numel() for p in model.parameters())

    # ---- 1. export
    out_dir.mkdir(parents=True, exist_ok=True)
    tmp_onnx = onnx_path.with_suffix(".onnx.partial")
    dummy = torch.randn(1, 3, size, size)
    with torch.no_grad():
        torch.onnx.export(
            model,
            dummy,
            str(tmp_onnx),
            dynamo=False,
            opset_version=OPSET,
            input_names=["input"],
            output_names=["logits"],
            dynamic_axes={"input": {0: "batch"}, "logits": {0: "batch"}},
        )
    onnx.checker.check_model(str(tmp_onnx), full_check=True)
    m = onnx.load(str(tmp_onnx))
    io = {
        "inputs": [
            (i.name, [d.dim_param or d.dim_value for d in i.type.tensor_type.shape.dim])
            for i in m.graph.input
        ],
        "outputs": [
            (o.name, [d.dim_param or d.dim_value for d in o.type.tensor_type.shape.dim])
            for o in m.graph.output
        ],
    }
    so = ort.SessionOptions()
    so.intra_op_num_threads = args.threads
    so.inter_op_num_threads = 1
    so.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    sess = ort.InferenceSession(str(tmp_onnx), so, providers=["CPUExecutionProvider"])
    iname = sess.get_inputs()[0].name

    def run_t(x):
        with torch.no_grad():
            return model(torch.from_numpy(x)).numpy()

    def run_o(x):
        return sess.run(None, {iname: x})[0]

    # ---- 2. parité : synthétique
    rng = np.random.default_rng(0)
    synth = []
    for k, x in enumerate(
        [rng.standard_normal((1, 3, size, size), dtype=np.float32) for _ in range(4)]
        + [
            np.zeros((1, 3, size, size), np.float32),
            rng.standard_normal((2, 3, size, size), dtype=np.float32),
        ]
    ):
        c = compare(run_t(x), run_o(x))
        synth.append(
            {
                "input": (
                    "zeros"
                    if k == 4
                    else ("normal_batch2" if k == 5 else f"normal_seed0_{k}")
                ),
                "shape": list(x.shape),
                **c,
            }
        )

    # ---- 3. parité : validation UNIQUEMENT (le split test n'est jamais instancié)
    ds = SegDataset(args.manifest, "val", size)
    if not all(
        str(p).replace("\\", "/").startswith("data/validation/") for p in ds.df["image"]
    ):
        raise SystemExit("Échantillon non issu de data/validation : arrêt.")
    idx = ds.df.groupby("source", sort=True).head(VAL_PER_SOURCE).index.tolist()
    rows, seen = [], set()
    for i in idx:
        r = ds.df.iloc[i]
        x = ds[i][0][None].numpy()
        ref = reference_preprocess(r["image"], size)
        t, o = run_t(x), run_o(x)
        c = compare(t, o)
        rows.append(
            {
                "image": r["image"],
                "source": r["source"],
                "first_of_source": r["source"] not in seen,
                "preprocessing_max_abs_diff": float(np.abs(ref - x).max()),
                "cmp": c,
                "pass": passes(c),
                "mask_t": t.argmax(1)[0],
                "mask_o": o.argmax(1)[0],
                "absdiff": np.abs(t - o).ravel()[::97],
            }
        )
        seen.add(r["source"])
    all_t = [passes(s) for s in synth]
    val_ok = all(all(r["pass"].values()) for r in rows)
    syn_ok = all(all(p.values()) for p in all_t)
    pre_ok = all(
        r["preprocessing_max_abs_diff"] <= TOL["preprocessing_max_abs_diff"]
        for r in rows
    )
    agg = {
        k: f([r["cmp"][k] for r in rows])
        for k, f in [
            ("max_abs_logit_diff", max),
            ("mean_abs_logit_diff", np.mean),
            ("normalized_max_error", max),
            ("max_rel_diff_where_abs_ge_1", max),
            ("cosine_similarity", min),
            ("pixel_agreement", np.mean),
        ]
    }
    agg = {k: float(v) for k, v in agg.items()}
    agg["pixel_agreement_min"] = float(min(r["cmp"]["pixel_agreement"] for r in rows))
    agg["n_pixels_different_total"] = int(
        sum(r["cmp"]["n_pixels_different"] for r in rows)
    )
    agg["n_pixels_total"] = int(len(rows) * size * size)
    parity = {
        "tolerances": TOL,
        "tolerance_rationale": (
            "FP32 dans les deux moteurs : seuls l'ordre des accumulations et les noyaux "
            "(oneDNN pour PyTorch, MLAS pour ONNX Runtime) diffèrent ; écarts attendus "
            "1e-6 à 1e-4 sur des logits de l'ordre de 10. Les seuils laissent 1 à 2 ordres "
            "de grandeur de marge tout en restant très inférieurs aux écarts qui changeraient "
            "une décision (marges top1-top2 typiquement > 0,1). Accord des masques >= 99,5 % : "
            "cible du guide (§ 18.2). Seuils fixés avant l'exécution, jamais ajustés."
        ),
        "validation_sample_rule": f"{VAL_PER_SOURCE} premières images de chaque source du split "
        "val, ordre du manifeste (règle fixée à l'avance)",
        "synthetic": [{**s, "pass": p} for s, p in zip(synth, all_t)],
        "validation_per_image": [
            {
                k: r[k]
                for k in (
                    "image",
                    "source",
                    "preprocessing_max_abs_diff",
                    "cmp",
                    "pass",
                )
            }
            for r in rows
        ],
        "validation_aggregate": agg,
        "verdict": {
            "synthetic_pass": syn_ok,
            "validation_pass": val_ok,
            "preprocessing_pass": pre_ok,
            "overall": syn_ok and val_ok and pre_ok,
        },
        "test_split_accessed": False,
    }
    if not parity["verdict"]["overall"]:
        partial.mkdir(parents=True)
        (partial / "parity_metrics.json").write_text(
            json.dumps(parity, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        raise SystemExit(
            f"Parité NON conforme : voir {partial} (modèle laissé en .partial)"
        )

    # ---- 4. benchmark CPU (même entrée : 1re image de validation, batch 1)
    xb = ds[idx[0]][0][None].numpy()
    rounds = {"pytorch": [], "onnxruntime": []}
    for _ in range(2):  # 2 tours alternés pour limiter la dérive thermique / de charge
        rounds["pytorch"].append(bench(run_t, xb, args.bench_n // 2, args.warmup))
        rounds["onnxruntime"].append(bench(run_o, xb, args.bench_n // 2, args.warmup))
    benchmark = {
        "conditions": {
            "device": "CPU",
            "cpu": platform.processor(),
            "logical_cpus": os.cpu_count(),
            "torch_threads": torch.get_num_threads(),
            "ort_intra_op_threads": args.threads,
            "ort_inter_op_threads": 1,
            "ort_graph_optimization": "ORT_ENABLE_ALL",
            "ort_provider": "CPUExecutionProvider",
            "batch_size": 1,
            "input": f"1re image de validation ({ds.df.iloc[idx[0]]['image']}), "
            f"[1,3,{size},{size}] "
            "float32, prétraitement identique",
            "scope": "modèle seul (sans lecture d'image, prétraitement ni argmax)",
            "warmup_per_round": args.warmup,
            "rounds": 2,
            "measures_per_round": args.bench_n // 2,
            "order": "PyTorch puis ORT, deux fois",
            "torch_mode": "eval + no_grad, FP32",
            "platform": platform.platform(),
            "python": platform.python_version(),
        },
        "pytorch": {
            **stats(sum(rounds["pytorch"], [])),
            "per_round_mean_ms": [float(np.mean(r)) for r in rounds["pytorch"]],
        },
        "onnxruntime": {
            **stats(sum(rounds["onnxruntime"], [])),
            "per_round_mean_ms": [float(np.mean(r)) for r in rounds["onnxruntime"]],
        },
        "model_size": {
            "checkpoint_best_pt_bytes": ckpt_path.stat().st_size,
            "onnx_bytes": tmp_onnx.stat().st_size,
            "n_parameters": n_params,
        },
    }
    benchmark["speedup_mean_pytorch_over_ort"] = (
        benchmark["pytorch"]["latency_ms_mean"]
        / benchmark["onnxruntime"]["latency_ms_mean"]
    )

    # ---- 5. métadonnées, rapport, renommages
    sha_after = sha256(ckpt_path)
    if sha_after != sha_before:
        raise SystemExit("Le checkpoint a changé pendant l'export : arrêt.")
    os.replace(tmp_onnx, onnx_path)
    onnx_sha = sha256(onnx_path)
    gs = git_state()
    meta = {
        "model_id": args.model_id,
        "onnx_file": onnx_path.as_posix(),
        "onnx_sha256": onnx_sha,
        "onnx_bytes": onnx_path.stat().st_size,
        "opset": OPSET,
        "exporter": "torch.onnx.export(dynamo=False) — exporteur historique (TorchScript)",
        "source_checkpoint": ckpt_path.as_posix(),
        "source_checkpoint_sha256": sha_before,
        "run_dir": ckpt.get("run_dir"),
        "mlflow_run_id": ckpt.get("mlflow_run_id"),
        "best_epoch": ckpt.get("epoch"),
        "val_miou_fg": ckpt.get("val_miou_fg"),
        "training_git_commit": ckpt.get("git_commit"),
        "data_dvc_md5": ckpt.get("dvc_data_md5"),
        "export_git_commit": gs["commit"],
        "export_git_worktree_clean": gs["worktree_clean"],
        "registry_reference": "smartmunicipality-roads v1 (alias candidate) — non modifié",
        "architecture": f"{cfg['model']['arch']}+{cfg['model']['encoder']}",
        "loss": cfg["train"]["loss"],
        "n_parameters": n_params,
        "input": {
            "name": "input",
            "dtype": "float32",
            "shape": ["batch", 3, size, size],
            "layout": "NCHW",
            "channels": "RGB",
        },
        "output": {
            "name": "logits",
            "dtype": "float32",
            "shape": ["batch", len(classes), size, size],
            "postprocess": "argmax sur l'axe 1 -> indice de classe",
        },
        "onnx_graph_io": io,
        "preprocessing": {
            "read": "PIL Image.open(...).convert('RGB') — SANS correction d'orientation EXIF",
            "resize": f"cv2.resize -> {size}x{size}, INTER_LINEAR (albumentations A.Resize)",
            "scale": "x / 255.0",
            "normalize_mean": list(MEAN),
            "normalize_std": list(STD),
            "transpose": "HWC -> CHW, ajout de l'axe batch",
            "note": "masque produit en 512x512 (pas de remise à la taille d'origine ici)",
        },
        "classes": [
            {"id": i, "name": c, "color": ds_cfg["viz_colors"][c]}
            for i, c in enumerate(classes)
        ],
        "parity_verdict": parity["verdict"],
        "parity_report": f"{rep.as_posix()}/parity_metrics.json",
        "exported_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "versions": {
            "python": platform.python_version(),
            "torch": torch.__version__,
            "onnx": onnx.__version__,
            "onnxruntime": ort.__version__,
            "segmentation_models_pytorch": smp.__version__,
            "numpy": np.__version__,
            "opencv": cv2.__version__,
        },
        "dataset": "Pothole Mix v2, DOI 10.17632/kfth5g2xk3.2 "
        "(licence non commerciale : data/SOURCE.md)",
    }
    meta_path.write_text(
        json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    partial.mkdir(parents=True)
    (partial / "parity_metrics.json").write_text(
        json.dumps(parity, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (partial / "benchmark.json").write_text(
        json.dumps(benchmark, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (partial / "figures").mkdir()
    palette = [ds_cfg["viz_colors"][c] for c in classes]
    figures(rows, palette, partial / "figures")
    (partial / "export_report.md").write_text(
        report_md(meta, parity, benchmark), encoding="utf-8"
    )
    files = sorted(p for p in partial.rglob("*") if p.is_file())
    (partial / "SHA256SUMS.json").write_text(
        json.dumps(
            {p.relative_to(partial).as_posix(): sha256(p) for p in files}
            | {
                f"../../{onnx_path.as_posix()}": onnx_sha,
                f"../../{meta_path.as_posix()}": sha256(meta_path),
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    os.replace(partial, rep)
    print(
        json.dumps(
            {
                "onnx": onnx_path.as_posix(),
                "sha256": onnx_sha,
                "verdict": parity["verdict"],
                "agg": agg,
                "pytorch_ms": benchmark["pytorch"]["latency_ms_mean"],
                "ort_ms": benchmark["onnxruntime"]["latency_ms_mean"],
            },
            indent=2,
        )
    )


def report_md(meta, parity, b):
    a, v = parity["validation_aggregate"], parity["verdict"]
    f = lambda x: f"{x:.3e}"  # noqa: E731
    lines = [
        f"# Export ONNX et parité — {meta['model_id']} ({meta['architecture']}, {meta['loss']})",
        "",
        f"- Checkpoint source : `{meta['source_checkpoint']}` "
        f"(SHA256 `{meta['source_checkpoint_sha256']}`)",
        f"- Run MLflow `{meta['mlflow_run_id']}` · époque {meta['best_epoch']} · "
        f"mIoU val (fond exclu) {meta['val_miou_fg']:.4f} · données `{meta['data_dvc_md5']}`",
        f"- ONNX : `{meta['onnx_file']}` (opset {meta['opset']}, {meta['onnx_bytes']:,} octets, "
        f"SHA256 `{meta['onnx_sha256']}`)",
        f"- Exporté le {meta['exported_at_utc']} · commit `{meta['export_git_commit']}` "
        f"(worktree propre : {meta['export_git_worktree_clean']})",
        f"- Versions : torch {meta['versions']['torch']}, onnx {meta['versions']['onnx']}, "
        f"onnxruntime {meta['versions']['onnxruntime']}, smp "
        f"{meta['versions']['segmentation_models_pytorch']}",
        "- `onnx.checker.check_model(full_check=True)` : OK ; chargement ONNX Runtime (CPU) : OK",
        "",
        "## Entrée / sortie",
        "",
        f"- Entrée `input` float32 {meta['onnx_graph_io']['inputs'][0][1]} (NCHW, RGB) ; "
        f"sortie `logits` {meta['onnx_graph_io']['outputs'][0][1]} ; masque = argmax(axe 1)",
        "- Prétraitement : PIL sans EXIF → resize 512×512 bilinéaire (OpenCV) → /255 → "
        "normalisation ImageNet → CHW",
        "",
        "## Parité PyTorch / ONNX Runtime",
        "",
        "Seuils fixés avant l'exécution : "
        + ", ".join(f"`{k}` {x}" for k, x in parity["tolerances"].items()),
        "",
        parity["tolerance_rationale"],
        "",
        "| Jeu | max abs | moyenne abs | max relative (\\|x\\|≥1) | similarité cosinus "
        "| accord pixels |",
        "|---|---|---|---|---|---|",
    ]
    for s in parity["synthetic"]:
        lines.append(
            f"| synthétique `{s['input']}` {s['shape']} | {f(s['max_abs_logit_diff'])} | "
            f"{f(s['mean_abs_logit_diff'])} | {f(s['max_rel_diff_where_abs_ge_1'])} | "
            f"{s['cosine_similarity']:.9f} | {s['pixel_agreement']*100:.4f} % |"
        )
    for r in parity["validation_per_image"]:
        c = r["cmp"]
        lines.append(
            f"| val `{r['source']}/{Path(r['image']).name}` | {f(c['max_abs_logit_diff'])} | "
            f"{f(c['mean_abs_logit_diff'])} | {f(c['max_rel_diff_where_abs_ge_1'])} | "
            f"{c['cosine_similarity']:.9f} | {c['pixel_agreement']*100:.4f} % "
            f"({c['n_pixels_different']} px) |"
        )
    lines += [
        "",
        f"Validation ({len(parity['validation_per_image'])} images, "
        f"{parity['validation_sample_rule']}) : "
        f"max abs {f(a['max_abs_logit_diff'])}, moyenne abs {f(a['mean_abs_logit_diff'])}, "
        f"cosinus min {a['cosine_similarity']:.9f}, accord moyen {a['pixel_agreement']*100:.5f} % "
        f"(min {a['pixel_agreement_min']*100:.5f} %), "
        f"{a['n_pixels_different_total']} pixels différents "
        f"sur {a['n_pixels_total']:,}.",
        f"Prétraitement de référence (numpy/OpenCV) vs SegDataset : écart max "
        f"{f(max(r['preprocessing_max_abs_diff'] for r in parity['validation_per_image']))}.",
        "",
        f"**Verdict** : synthétique {'✅' if v['synthetic_pass'] else '❌'} · validation "
        f"{'✅' if v['validation_pass'] else '❌'} · prétraitement "
        f"{'✅' if v['preprocessing_pass'] else '❌'}"
        " · aucun accès au split test.",
        "",
        "## Benchmark CPU",
        "",
    ]
    c = b["conditions"]
    lines += [
        f"Conditions : {c['cpu']} ({c['logical_cpus']} CPU logiques), {c['platform']} ; threads "
        f"torch {c['torch_threads']} / ORT intra {c['ort_intra_op_threads']} ; batch 1 ; "
        f"{c['input']} ; {c['scope']} ; {c['rounds']} tours alternés de {c['measures_per_round']} "
        f"mesures après {c['warmup_per_round']} de chauffe.",
        "",
        "| Moteur | moyenne (ms) | médiane | p95 | min | écart-type | FPS (1/moyenne) |",
        "|---|---|---|---|---|---|---|",
    ]
    for k, lab in (("pytorch", "PyTorch FP32"), ("onnxruntime", "ONNX Runtime FP32")):
        s = b[k]
        lines.append(
            f"| {lab} | {s['latency_ms_mean']:.1f} | {s['latency_ms_median']:.1f} | "
            f"{s['latency_ms_p95']:.1f} | {s['latency_ms_min']:.1f} | {s['latency_ms_std']:.1f} | "
            f"{s['fps_from_mean']:.2f} |"
        )
    ms = b["model_size"]
    lines += [
        "",
        f"Rapport des moyennes PyTorch / ORT : {b['speedup_mean_pytorch_over_ort']:.2f}. "
        f"Tailles : best.pt {ms['checkpoint_best_pt_bytes']:,} o ; ONNX {ms['onnx_bytes']:,} o ; "
        f"{ms['n_parameters']:,} paramètres.",
        "",
        "## Limites",
        "",
        "- Parité vérifiée sur 6 entrées synthétiques et 12 images de validation (règle fixe), "
        "pas sur tout le jeu ; aucune métrique de segmentation recalculée.",
        "- Axes spatiaux fixes (512×512) ; seul l'axe batch est dynamique.",
        "- Exporteur historique (dynamo=False) : obsolète dans torch 2.15 mais fonctionnel.",
        "- Latences mesurées sur un seul poste, modèle seul ; la latence de l'API inclura "
        "lecture, prétraitement et post-traitement.",
        "- Pas de quantification INT8 à cette étape.",
        "",
        "Figures : `figures/masks_pytorch_vs_onnx_val.png` (masques seuls, sans image du dataset), "
        "`figures/logit_absdiff_hist_val.png`.",
    ]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    main()
