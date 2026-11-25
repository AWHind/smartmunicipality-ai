"""Corrige UNIQUEMENT l'annotation de forme de la sortie d'un modèle ONNX exporté.

L'exporteur historique de torch 2.15 a déclaré la sortie `logits` avec la forme
['batch', 3, 'batch', 'Convlogits_dim_3'] alors que la forme réelle est [batch, 3, 512, 512].
Ce script :
- lit le fichier ONNX d'origine (SHA256 vérifié) sans le modifier ;
- écrit un NOUVEAU fichier dont seule la déclaration de sortie change ; il prouve que tout
  le reste (nœuds, poids, entrée, opset) est octet pour octet identique ;
- revérifie le graphe, le chargement ONNX Runtime, les batchs 1 et 2, l'égalité exacte avec
  l'original, et la parité PyTorch / ONNX sur la VALIDATION uniquement (mêmes seuils et
  même échantillon qu'à l'export, définis dans src/models/export_onnx.py).

Exemple :
  python -m src.models.onnx_fix_output_shape --sha256 <sha du fichier d'origine>
"""

import argparse
import copy
import datetime
import json
from pathlib import Path

import numpy as np
import torch

from src.data.dataset import SegDataset
from src.models.evaluate import load_checkpoint
from src.models.export_onnx import TOL, VAL_PER_SOURCE, compare, passes, sha256


def dims(v):
    return [d.dim_param or d.dim_value for d in v.type.tensor_type.shape.dim]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="models/onnx/R1_unet_resnet34.onnx")
    ap.add_argument(
        "--sha256", required=True, help="SHA256 attendu du fichier d'origine"
    )
    ap.add_argument("--src-meta", default="models/onnx/R1_onnx_metadata.json")
    ap.add_argument("--dst", default="models/onnx/R1_unet_resnet34_shapefix.onnx")
    ap.add_argument("--dst-meta", default="models/onnx/R1_onnx_shapefix_metadata.json")
    ap.add_argument("--report-dir", default="reports/onnx_r1_shapefix")
    ap.add_argument("--manifest", default="data/processed/manifest.csv")
    args = ap.parse_args(argv)

    import onnx
    import onnxruntime as ort

    src, dst, dst_meta = Path(args.src), Path(args.dst), Path(args.dst_meta)
    rep = Path(args.report_dir)
    for p in (dst, dst_meta, rep, dst.with_suffix(".onnx.partial")):
        if p.exists():
            raise SystemExit(f"{p} existe déjà : écrasement refusé.")
    src_sha = sha256(src)
    if src_sha != args.sha256:
        raise SystemExit(f"SHA256 du fichier d'origine inattendu : {src_sha}")
    meta0 = json.loads(Path(args.src_meta).read_text(encoding="utf-8"))
    ckpt_path = Path(meta0["source_checkpoint"])
    if sha256(ckpt_path) != meta0["source_checkpoint_sha256"]:
        raise SystemExit("Checkpoint source différent de celui de l'export : arrêt.")

    # ---- 1. correction de la seule déclaration de sortie
    m0 = onnx.load(str(src))
    in_dims = dims(m0.graph.input[0])
    if len(m0.graph.output) != 1 or len(m0.graph.value_info) != 0:
        raise SystemExit("Graphe inattendu (sorties multiples ou value_info) : arrêt.")
    size = in_dims[2]
    n_classes = len(meta0["classes"])
    target = ["batch", n_classes, size, size]
    m1 = copy.deepcopy(m0)
    shape = m1.graph.output[0].type.tensor_type.shape
    old_out = dims(m1.graph.output[0])
    del shape.dim[:]
    for d in target:
        nd = shape.dim.add()
        if isinstance(d, str):
            nd.dim_param = d
        else:
            nd.dim_value = d
    # preuve : en remettant l'ancienne sortie, on retrouve EXACTEMENT le modèle d'origine
    probe = copy.deepcopy(m1)
    probe.graph.output[0].CopyFrom(m0.graph.output[0])
    identical_except_output = probe.SerializeToString() == m0.SerializeToString()
    same_nodes = [n.SerializeToString() for n in m0.graph.node] == [
        n.SerializeToString() for n in m1.graph.node
    ]
    same_init = [t.SerializeToString() for t in m0.graph.initializer] == [
        t.SerializeToString() for t in m1.graph.initializer
    ]
    if not (identical_except_output and same_nodes and same_init):
        raise SystemExit("La correction a modifié autre chose que la sortie : arrêt.")

    tmp = dst.with_suffix(".onnx.partial")
    onnx.save(m1, str(tmp))
    onnx.checker.check_model(str(tmp), full_check=True)
    inferred = onnx.shape_inference.infer_shapes(onnx.load(str(tmp)), strict_mode=True)
    inferred_out = dims(inferred.graph.output[0])

    # ---- 2. ONNX Runtime : chargement, formes déclarées et réelles, égalité avec l'original
    s0 = ort.InferenceSession(str(src), providers=["CPUExecutionProvider"])
    s1 = ort.InferenceSession(str(tmp), providers=["CPUExecutionProvider"])
    decl_in, decl_out = s1.get_inputs()[0].shape, s1.get_outputs()[0].shape
    rng = np.random.default_rng(0)
    batches = {}
    for b in (1, 2):
        x = rng.standard_normal((b, 3, size, size), dtype=np.float32)
        y0 = s0.run(None, {"input": x})[0]
        y1 = s1.run(None, {"input": x})[0]
        batches[f"batch{b}"] = {
            "real_output_shape": list(y1.shape),
            "matches_declared": len(y1.shape) == len(decl_out)
            and all(isinstance(d, str) or d == r for d, r in zip(decl_out, y1.shape)),
            "bit_identical_to_original": bool(np.array_equal(y0, y1)),
        }

    # ---- 3. parité PyTorch / ONNX corrigé — VALIDATION uniquement, même règle qu'à l'export
    model, ckpt = load_checkpoint(ckpt_path, torch.device("cpu"))
    ds = SegDataset(args.manifest, "val", size)
    if not all(
        str(p).replace("\\", "/").startswith("data/validation/") for p in ds.df["image"]
    ):
        raise SystemExit("Échantillon non issu de data/validation : arrêt.")
    idx = ds.df.groupby("source", sort=True).head(VAL_PER_SOURCE).index.tolist()
    rows = []
    for i in idx:
        x = ds[i][0][None].numpy()
        with torch.no_grad():
            t = model(torch.from_numpy(x)).numpy()
        o1 = s1.run(None, {"input": x})[0]
        o0 = s0.run(None, {"input": x})[0]
        c = compare(t, o1)
        rows.append(
            {
                "image": ds.df.iloc[i]["image"],
                "cmp_pytorch_vs_fixed": c,
                "pass": passes(c),
                "fixed_vs_original_bit_identical": bool(np.array_equal(o0, o1)),
                "fixed_vs_original_masks_identical": bool(
                    np.array_equal(o0.argmax(1), o1.argmax(1))
                ),
            }
        )
    val_ok = all(all(r["pass"].values()) for r in rows)
    eq_ok = all(r["fixed_vs_original_bit_identical"] for r in rows)
    shape_ok = (
        decl_out == target
        and decl_in == in_dims
        and all(b["matches_declared"] for b in batches.values())
    )
    agg = {
        "max_abs_logit_diff": max(
            r["cmp_pytorch_vs_fixed"]["max_abs_logit_diff"] for r in rows
        ),
        "mean_abs_logit_diff": float(
            np.mean([r["cmp_pytorch_vs_fixed"]["mean_abs_logit_diff"] for r in rows])
        ),
        "cosine_similarity_min": min(
            r["cmp_pytorch_vs_fixed"]["cosine_similarity"] for r in rows
        ),
        "pixel_agreement_min": min(
            r["cmp_pytorch_vs_fixed"]["pixel_agreement"] for r in rows
        ),
        "n_pixels_different_total": sum(
            r["cmp_pytorch_vs_fixed"]["n_pixels_different"] for r in rows
        ),
    }
    verdict = {
        "structure_identical_except_output": identical_except_output,
        "nodes_identical": same_nodes,
        "initializers_identical": same_init,
        "checker_full_check": True,
        "declared_shapes_coherent": shape_ok,
        "outputs_bit_identical_to_original": eq_ok
        and all(b["bit_identical_to_original"] for b in batches.values()),
        "parity_validation_pass": val_ok,
    }
    verdict["overall"] = all(verdict.values())
    if not verdict["overall"]:
        raise SystemExit(f"Vérification échouée : {verdict} (fichier laissé en {tmp})")
    tmp.replace(dst)
    dst_sha = sha256(dst)

    # ---- 4. métadonnées et rapport
    meta = dict(meta0)
    meta.update(
        {
            "onnx_file": dst.as_posix(),
            "onnx_sha256": dst_sha,
            "onnx_bytes": dst.stat().st_size,
            "onnx_graph_io": {
                "inputs": [["input", decl_in]],
                "outputs": [["logits", decl_out]],
            },
            "derived_from": {
                "file": src.as_posix(),
                "sha256": src_sha,
                "change": f"déclaration de la sortie 'logits' : {old_out} -> {target} "
                "(annotation seule ; nœuds, poids, entrée et opset inchangés)",
                "script": "src/models/onnx_fix_output_shape.py",
                "fixed_at_utc": datetime.datetime.now(
                    datetime.timezone.utc
                ).isoformat(),
            },
            "parity_report": f"{rep.as_posix()}/parity_metrics.json",
            "parity_verdict": verdict,
        }
    )
    dst_meta.write_text(
        json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    partial = rep.with_name(rep.name + ".partial")
    partial.mkdir(parents=True)
    result = {
        "source_onnx": {"file": src.as_posix(), "sha256": src_sha},
        "fixed_onnx": {"file": dst.as_posix(), "sha256": dst_sha},
        "declared_output_before": old_out,
        "declared_output_after": decl_out,
        "declared_input": decl_in,
        "onnx_strict_shape_inference_output": inferred_out,
        "batches": batches,
        "tolerances": TOL,
        "validation_sample_rule": f"{VAL_PER_SOURCE} premières images de chaque source du split "
        "val, ordre du manifeste (identique à l'export)",
        "validation_per_image": rows,
        "validation_aggregate": agg,
        "verdict": verdict,
        "test_split_accessed": False,
    }
    (partial / "parity_metrics.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (partial / "shapefix_report.md").write_text(report_md(result), encoding="utf-8")
    files = sorted(p for p in partial.rglob("*") if p.is_file())
    sums = {p.relative_to(partial).as_posix(): sha256(p) for p in files}
    sums[f"../../{dst.as_posix()}"] = dst_sha
    sums[f"../../{dst_meta.as_posix()}"] = sha256(dst_meta)
    sums[f"../../{src.as_posix()}"] = src_sha
    (partial / "SHA256SUMS.json").write_text(
        json.dumps(sums, indent=2), encoding="utf-8"
    )
    partial.replace(rep)
    print(
        json.dumps(
            {
                k: result[k]
                for k in (
                    "fixed_onnx",
                    "declared_output_after",
                    "batches",
                    "validation_aggregate",
                    "verdict",
                )
            },
            indent=2,
        )
    )


def report_md(r):
    v, a = r["verdict"], r["validation_aggregate"]
    ok = lambda b: "✅" if b else "❌"  # noqa: E731
    lines = [
        "# Correction de l'annotation de sortie ONNX — R1",
        "",
        f"- Fichier d'origine (conservé intact) : `{r['source_onnx']['file']}` "
        f"(SHA256 `{r['source_onnx']['sha256']}`)",
        f"- Fichier corrigé : `{r['fixed_onnx']['file']}` (SHA256 `{r['fixed_onnx']['sha256']}`)",
        f"- Sortie déclarée : `{r['declared_output_before']}` → `{r['declared_output_after']}`",
        f"- Entrée déclarée (inchangée) : `{r['declared_input']}`",
        f"- Inférence de formes ONNX stricte, sortie : `{r['onnx_strict_shape_inference_output']}`",
        "",
        "## Vérifications",
        "",
        f"- {ok(v['structure_identical_except_output'])} Modèle identique octet pour octet à "
        "l'original une fois l'ancienne déclaration de sortie remise (seule l'annotation change)",
        f"- {ok(v['nodes_identical'])} Nœuds identiques · {ok(v['initializers_identical'])} "
        "poids (initializers) identiques",
        f"- {ok(v['checker_full_check'])} `onnx.checker.check_model(full_check=True)`",
        f"- {ok(v['declared_shapes_coherent'])} Formes déclarées cohérentes avec "
        "les formes réelles "
        f"(batch 1 : {r['batches']['batch1']['real_output_shape']}, "
        f"batch 2 : {r['batches']['batch2']['real_output_shape']})",
        f"- {ok(v['outputs_bit_identical_to_original'])} Sorties strictement identiques "
        "(bit à bit) à celles du fichier d'origine : entrées synthétiques batch 1 et 2, "
        "12 images de validation",
        f"- {ok(v['parity_validation_pass'])} Parité PyTorch / ONNX corrigé (12 images de "
        f"validation, mêmes seuils qu'à l'export) : max abs {a['max_abs_logit_diff']:.3e}, "
        f"moyenne abs {a['mean_abs_logit_diff']:.3e}, cosinus min "
        f"{a['cosine_similarity_min']:.9f}, accord min {a['pixel_agreement_min'] * 100:.4f} %, "
        f"{a['n_pixels_different_total']} pixel(s) différent(s)",
        "- Aucun accès au split test.",
        "",
        f"**Verdict global : {ok(v['overall'])}**",
    ]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    main()
