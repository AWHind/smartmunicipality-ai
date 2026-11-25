"""Quantification statique INT8 (ONNX Runtime, format QDQ) du modèle R1 — expérience 1.

Règles :
- Source : ONNX FP32 corrigé (SHA256 vérifié), jamais modifié ni écrasé.
- Données : split VALIDATION uniquement, séparé de façon reproductible (graine documentée)
  en un ensemble de CALIBRATION et un ensemble d'ÉVALUATION disjoints. Le split test n'est
  jamais instancié.
- Configuration FIXÉE ci-dessous avant toute exécution (pas d'ajustement sur l'évaluation).
- Nouveaux fichiers uniquement ; le rapport est écrit dans reports/quantization_r1/.

Exemple :
  python -m src.models.quantize_onnx --src-sha256 <sha de l'ONNX FP32 corrigé>
"""

import argparse
import collections
import datetime
import json
import logging
import tempfile
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

from src.data.dataset import SegDataset
from src.models.export_onnx import sha256

# Configuration de l'expérience 1 (décidée AVANT l'exécution)
CONFIG = {
    "experiment": "exp1_static_qdq_minmax_perchannel",
    "quant_format": "QDQ",  # recommandé par ORT pour le CPU depuis la 1.11
    "activation_type": "QUInt8",  # x86 : activations uint8 (doc ORT)
    "weight_type": "QInt8",  # x86 : poids int8 (doc ORT)
    "per_channel": True,  # convolutions de type ResNet : meilleure précision
    "reduce_range": True,  # VNNI non vérifiable ici -> poids 7 bits (prudence, doc ORT)
    "calibrate_method": "MinMax",
    # Tentative 1 : {"CalibMaxIntermediateOutputs": 1} -> échec « No data is collected » :
    # dans ORT 1.32, collect_data() vide les sorties collectées SANS calculer leurs plages
    # quand cette limite est atteinte. L'option est inutile ici (le calibrateur MinMax ne
    # conserve que des ReduceMin/ReduceMax par image) : retirée en tentative 2, méthode
    # inchangée (MinMax sur TOUTES les images de calibration).
    "extra_options": {},
    "op_types_to_quantize": "défaut ORT (tous les opérateurs supportés)",
    "nodes_to_exclude": [],
    "preprocess": "onnxruntime.quantization.shape_inference.quant_pre_process (défauts)",
    "attempt": 2,
}
SPLIT = {"seed": 20261125, "calibration_fraction": 0.13, "stratify": "source"}


def split_validation(ds, seed, frac):
    """Calibration / évaluation disjointes, stratifiées par source, reproductibles."""
    rng = np.random.default_rng(seed)
    cal, ev = [], []
    for src in sorted(ds.df["source"].unique()):
        idx = ds.df.index[ds.df["source"] == src].to_numpy()
        perm = rng.permutation(idx)
        n_cal = max(1, int(round(frac * len(idx))))
        n_cal = min(n_cal, len(idx) - 1)  # au moins une image d'évaluation par source
        cal += sorted(perm[:n_cal].tolist())
        ev += sorted(perm[n_cal:].tolist())
    return sorted(cal), sorted(ev)


class ValReader:
    """CalibrationDataReader : images de CALIBRATION prétraitées comme à l'entraînement."""

    def __init__(self, ds, indices, input_name):
        self.ds, self.it, self.name = ds, iter(indices), input_name
        self.n = 0

    def get_next(self):
        i = next(self.it, None)
        if i is None:
            return None
        self.n += 1
        return {self.name: self.ds[i][0][None].numpy()}


def op_analysis(model):
    """Opérateurs du graphe QDQ : calculs encadrés par (Dé)Quantize = exécutés en INT8."""
    nodes = list(model.graph.node)
    producer = {o: n for n in nodes for o in n.output}
    counts = collections.Counter(n.op_type for n in nodes)
    compute = [
        n for n in nodes if n.op_type not in ("QuantizeLinear", "DequantizeLinear")
    ]
    quantized, fp32 = collections.Counter(), collections.Counter()
    fp32_nodes = []
    for n in compute:
        ins = [producer.get(i) for i in n.input if i]
        fed_by_dq = any(p is not None and p.op_type == "DequantizeLinear" for p in ins)
        (quantized if fed_by_dq else fp32)[n.op_type] += 1
        if not fed_by_dq and n.op_type not in ("Constant",):
            fp32_nodes.append(f"{n.op_type}:{n.name}")
    return {
        "op_counts": dict(counts),
        "compute_ops_with_dq_inputs": dict(quantized),
        "compute_ops_without_dq_inputs": dict(fp32),
        "fp32_nodes": fp32_nodes,
    }


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="models/onnx/R1_unet_resnet34_shapefix.onnx")
    ap.add_argument("--src-sha256", required=True)
    ap.add_argument(
        "--preproc-out", default="models/onnx/R1_unet_resnet34_fp32_qpreproc.onnx"
    )
    ap.add_argument("--out", default="models/onnx/R1_unet_resnet34_int8.onnx")
    ap.add_argument("--report-dir", default="reports/quantization_r1")
    ap.add_argument("--attempt-dir", default="exp1_attempt2")
    ap.add_argument("--manifest", default="data/processed/manifest.csv")
    args = ap.parse_args(argv)

    import onnx
    import onnxruntime as ort
    from onnxruntime.quantization import (
        CalibrationMethod,
        QuantFormat,
        QuantType,
        quantize_static,
    )
    from onnxruntime.quantization.shape_inference import quant_pre_process

    src, pre, out, root = (
        Path(args.src),
        Path(args.preproc_out),
        Path(args.out),
        Path(args.report_dir),
    )
    rep = root / args.attempt_dir  # dossier propre à cette tentative
    for p in (out, rep, out.with_suffix(".onnx.partial")):
        if p.exists():
            raise SystemExit(f"{p} existe déjà : écrasement refusé.")
    if sha256(src) != args.src_sha256:
        raise SystemExit("SHA256 de l'ONNX FP32 source inattendu : arrêt.")
    rep.mkdir(parents=True)
    log_path = rep / "quantize.log"
    logging.basicConfig(
        filename=log_path,
        level=logging.INFO,
        encoding="utf-8",
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        force=True,
    )
    logging.captureWarnings(True)
    warnings.simplefilter("always")
    log = logging.getLogger("quantize_onnx")
    log.info("CONFIG %s SPLIT %s", CONFIG, SPLIT)

    # ---- 1. séparation calibration / évaluation (validation uniquement)
    ds = SegDataset(args.manifest, "val", 512)
    paths = ds.df["image"].astype(str).str.replace("\\", "/", regex=False)
    if not paths.str.startswith("data/validation/").all():
        raise SystemExit("Images hors data/validation : arrêt.")
    cal, ev = split_validation(ds, SPLIT["seed"], SPLIT["calibration_fraction"])
    if set(cal) & set(ev) or len(cal) + len(ev) != len(ds):
        raise SystemExit("Séparation calibration / évaluation incorrecte : arrêt.")
    cols = ["source", "image", "mask"]
    split_files = {
        "calibration_images.csv": ds.df.loc[cal, cols].rename_axis("val_index"),
        "evaluation_images.csv": ds.df.loc[ev, cols].rename_axis("val_index"),
    }
    split_reused = {}
    for name, frame in split_files.items():
        f = root / name
        text = frame.to_csv(lineterminator="\n")
        if f.exists():  # écrit par une tentative précédente : doit être IDENTIQUE
            if f.read_text(encoding="utf-8").replace("\r\n", "\n") != text:
                raise SystemExit(f"{f} diffère de la séparation recalculée : arrêt.")
            split_reused[name] = True
        else:
            f.write_text(text, encoding="utf-8")
            split_reused[name] = False
    per_src = {
        s: {
            "validation": int((ds.df["source"] == s).sum()),
            "calibration": int((ds.df.loc[cal, "source"] == s).sum()),
            "evaluation": int((ds.df.loc[ev, "source"] == s).sum()),
        }
        for s in sorted(ds.df["source"].unique())
    }
    log.info("split calibration=%d evaluation=%d", len(cal), len(ev))

    # ---- 2. pré-traitement du graphe pour la quantification (inférence de formes, fusions)
    t0 = time.time()
    if pre.exists():  # tentative précédente : on régénère à part et on exige l'identité
        regen = Path(tempfile.mkdtemp(prefix="qpre_")) / pre.name
        quant_pre_process(str(src), str(regen))
        if sha256(regen) != sha256(pre):
            raise SystemExit(f"{pre} diffère d'un pré-traitement régénéré : arrêt.")
        pre_reused = True
    else:
        quant_pre_process(str(src), str(pre))
        pre_reused = False
    onnx.checker.check_model(str(pre), full_check=True)
    s_src = ort.InferenceSession(str(src), providers=["CPUExecutionProvider"])
    s_pre = ort.InferenceSession(str(pre), providers=["CPUExecutionProvider"])
    iname = s_src.get_inputs()[0].name
    rng = np.random.default_rng(0)
    pre_diff = []
    for _ in range(2):
        x = rng.standard_normal((1, 3, 512, 512), dtype=np.float32)
        a, b = s_src.run(None, {iname: x})[0], s_pre.run(None, {iname: x})[0]
        pre_diff.append(
            {
                "max_abs": float(np.abs(a - b).max()),
                "same_argmax": bool(np.array_equal(a.argmax(1), b.argmax(1))),
            }
        )
    log.info("preprocess done in %.1fs, diff vs source %s", time.time() - t0, pre_diff)

    # ---- 3. quantification statique (calibration sur l'ensemble CALIBRATION seulement)
    reader = ValReader(ds, cal, iname)
    tmp = out.with_suffix(".onnx.partial")
    t0 = time.time()
    quantize_static(
        str(pre),
        str(tmp),
        reader,
        quant_format=QuantFormat.QDQ,
        per_channel=CONFIG["per_channel"],
        reduce_range=CONFIG["reduce_range"],
        activation_type=QuantType.QUInt8,
        weight_type=QuantType.QInt8,
        calibrate_method=CalibrationMethod.MinMax,
        extra_options=CONFIG["extra_options"],
    )
    t_quant = time.time() - t0
    log.info(
        "quantize_static done in %.1fs, %d calibration images read", t_quant, reader.n
    )
    if reader.n != len(cal):
        raise SystemExit(f"Calibration incomplète ({reader.n}/{len(cal)}) : arrêt.")

    # ---- 4. validation technique du modèle INT8
    onnx.checker.check_model(str(tmp), full_check=True)
    mq = onnx.load(str(tmp))
    ops = op_analysis(mq)
    s_q = ort.InferenceSession(str(tmp), providers=["CPUExecutionProvider"])
    shapes = {
        "input": s_q.get_inputs()[0].shape,
        "output": s_q.get_outputs()[0].shape,
        "input_type": s_q.get_inputs()[0].type,
        "output_type": s_q.get_outputs()[0].type,
    }
    runs = {}
    for bsz in (1, 2):
        x = rng.standard_normal((bsz, 3, 512, 512), dtype=np.float32)
        runs[f"batch{bsz}"] = list(s_q.run(None, {iname: x})[0].shape)
    # graphe tel qu'exécuté par ORT (fusions QDQ -> noyaux entiers), fichier temporaire
    so = ort.SessionOptions()
    so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    opt_path = Path(tempfile.mkdtemp(prefix="ort_opt_")) / "int8_optimized.onnx"
    so.optimized_model_filepath = str(opt_path)
    ort.InferenceSession(str(tmp), so, providers=["CPUExecutionProvider"])
    opt_ops = collections.Counter(
        n.op_type for n in onnx.load(str(opt_path)).graph.node
    )
    tmp.replace(out)

    details = {
        "created_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "config": CONFIG,
        "split": {
            **SPLIT,
            "n_validation": len(ds),
            "n_calibration": len(cal),
            "n_evaluation": len(ev),
            "per_source": per_src,
            "files": [f"{root.as_posix()}/{n}" for n in split_files],
            "files_reused_identical_from_previous_attempt": split_reused,
            "method": "par source : permutation numpy default_rng(seed) ; "
            "n_cal = max(1, round(fraction × n_source)), au moins 1 image "
            "d'évaluation par source ; ensembles disjoints",
            "test_split_accessed": False,
        },
        "preprocessing_images": "SegDataset('val') : PIL RGB sans EXIF -> resize 512×512 "
        "bilinéaire -> /255 -> normalisation ImageNet -> NCHW float32",
        "source_fp32": {
            "file": src.as_posix(),
            "sha256": sha256(src),
            "bytes": src.stat().st_size,
        },
        "preprocessed_fp32": {
            "file": pre.as_posix(),
            "sha256": sha256(pre),
            "bytes": pre.stat().st_size,
            "diff_vs_source": pre_diff,
            "reused_identical_from_previous_attempt": pre_reused,
        },
        "attempt_history": [
            {
                "attempt": 1,
                "extra_options": {"CalibMaxIntermediateOutputs": 1},
                "result": "échec : ValueError('No data is collected.') dans "
                "MinMaxCalibrater.collect_data (ORT 1.32 vide les sorties sans calculer "
                "les plages) ; aucun modèle INT8 produit ; journal "
                f"{root.as_posix()}/quantize.log",
            },
            {"attempt": 2, "extra_options": {}, "result": "voir ce fichier"},
        ],
        "int8": {
            "file": out.as_posix(),
            "sha256": sha256(out),
            "bytes": out.stat().st_size,
            "checker_full_check": True,
            "ort_load": True,
            "declared_shapes": shapes,
            "real_output_shapes": runs,
        },
        "quantize_seconds": t_quant,
        "graph_ops": ops,
        "ort_optimized_graph_ops": dict(opt_ops),
        "ort_optimized_graph_file": str(opt_path) + " (temporaire, hors projet)",
        "versions": {
            "onnx": onnx.__version__,
            "onnxruntime": ort.__version__,
            "numpy": np.__version__,
            "pandas": pd.__version__,
        },
    }
    (rep / "quantization_details.json").write_text(
        json.dumps(details, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    logging.shutdown()
    print(
        json.dumps(
            {k: details[k] for k in ("split", "int8", "quantize_seconds")},
            indent=2,
            ensure_ascii=False,
        )[:3000]
    )
    print("ops INT8:", ops["op_counts"])
    print("ORT optimisé:", dict(opt_ops))


if __name__ == "__main__":
    main()
