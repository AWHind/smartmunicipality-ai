"""Évaluation d'un run entraîné, export ONNX, enregistrement dans le Model Registry MLflow.

Règles :
- Le TEST n'est évalué qu'avec --final, une fois les choix d'entraînement figés ; chaque
  évaluation sur le test est inscrite dans reports/eval/test_ledger.csv (traçabilité).
- Les résultats vont dans reports/eval/<run>/<split>/ ; un dossier existant n'est jamais
  écrasé (relance refusée).
- Métriques globales, par source, par image, et (test) sur le « test à faible risque »
  défini par reports/test_risk_flags.csv (src/data/leakage.py, produit AVANT l'évaluation).
- Les métriques sont calculées à la résolution d'entraînement (image_size × image_size),
  masque redimensionné au plus proche voisin.

Exemples :
  python -m src.models.evaluate --run-dir runs/<run> --split val
  python -m src.models.evaluate --run-dir runs/<run> --split test --final
  python -m src.models.evaluate --run-dir runs/<run> --split test --final --export --alias staging
  python -m src.models.evaluate --promote 1
"""

import argparse
import csv
import datetime
import hashlib
import json
import shutil
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from torch.utils.data import DataLoader

from src.data.dataset import SegDataset
from src.models.architecture import build_model
from src.models.metrics import flat_metrics, metrics_from_confusion, run_eval
from src.utils.config import git_commit, setup_mlflow
from src.utils.visualize import save_confusion

REGISTERED_NAME = "smartmunicipality-roads"
OPSET = 17
LEDGER = Path("reports/eval/test_ledger.csv")


def load_checkpoint(path, device):
    ckpt = torch.load(path, map_location=device, weights_only=False)
    cfg = ckpt["cfg"]
    model = build_model(
        num_classes=len(ckpt["ds_cfg"]["classes"]),
        arch=cfg["model"]["arch"],
        encoder=cfg["model"]["encoder"],
        pretrained=False,
    )
    model.load_state_dict(ckpt["model_state"])
    return model.to(device).eval(), ckpt


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _clean(v):
    return None if isinstance(v, float) and np.isnan(v) else v


def sum_conf(per_image, keys, num_classes):
    total = torch.zeros(num_classes, num_classes, dtype=torch.long)
    for k in keys:
        total += per_image[k]
    return total


def evaluate_split(
    model, ckpt, split, device, manifest=None, risk_flags=None, batch_size=8
):
    """-> rapport (dict), matrice globale, dataset, tableau par image."""
    classes = ckpt["ds_cfg"]["classes"]
    size = ckpt["cfg"]["data"]["image_size"]
    manifest = manifest or ckpt["cfg"]["data"]["manifest"]
    ds = SegDataset(manifest, split, size, augment=False)
    dl = DataLoader(ds, batch_size=batch_size, shuffle=False, num_workers=0)
    keys = ds.keys
    _, per_image = run_eval(model, dl, device, len(classes), groups=keys)
    nc = len(classes)
    conf = sum_conf(per_image, keys, nc)
    df = ds.df.assign(key=keys)

    def block(subset_keys):
        m = metrics_from_confusion(sum_conf(per_image, subset_keys, nc), classes)
        m["n_images"] = len(subset_keys)
        return m

    report = {"global": block(keys), "by_source": {}}
    for src, g in df.groupby("source"):
        report["by_source"][src] = block(g["key"].tolist())
    rot = df[df["exif_orientation"] != 1]
    if len(rot):
        report["exif_rotated"] = block(rot["key"].tolist())
    if risk_flags is not None:
        flagged = set(risk_flags["image"])
        unknown = flagged - set(keys)
        if unknown:
            raise SystemExit(f"Drapeaux inconnus dans ce split : {sorted(unknown)[:5]}")
        low = [k for k in keys if k not in flagged]
        report["low_risk"] = block(low)
        report["low_risk"]["n_flagged"] = len(flagged)
        report["low_risk_by_source"] = {
            src: block([k for k in g["key"] if k not in flagged])
            for src, g in df.groupby("source")
            if any(k not in flagged for k in g["key"])
        }
    rows = []
    for k, src in zip(keys, df["source"]):
        m = metrics_from_confusion(per_image[k], classes)
        rows.append(
            {
                "image": k,
                "source": src,
                "flagged": bool(
                    risk_flags is not None and k in set(risk_flags["image"])
                ),
                **{f"iou_{c}": m["iou"][c] for c in classes},
                "miou_fg": m["miou_fg"],
            }
        )
    return report, conf, ds, pd.DataFrame(rows)


def measure_latency(model, ds, device, n=50, warmup=10):
    """Latence du modèle seul (batch 1, sans prétraitement ni E/S disque)."""
    model.eval()
    xs = [ds[i][0][None].to(device) for i in range(min(n, len(ds)))]
    times = []
    with torch.no_grad():
        for i in range(warmup + len(xs)):
            x = xs[i % len(xs)]
            if device.type == "cuda":
                torch.cuda.synchronize()
            t0 = time.perf_counter()
            model(x)
            if device.type == "cuda":
                torch.cuda.synchronize()
            if i >= warmup:
                times.append((time.perf_counter() - t0) * 1000)
    t = np.array(times)
    return {
        "device": device.type,
        "device_name": (
            torch.cuda.get_device_name(0) if device.type == "cuda" else "cpu"
        ),
        "torch_threads": torch.get_num_threads(),
        "batch_size": 1,
        "n_measures": len(t),
        "warmup": warmup,
        "input_size": list(xs[0].shape),
        "latency_ms_mean": float(t.mean()),
        "latency_ms_median": float(np.median(t)),
        "latency_ms_p95": float(np.percentile(t, 95)),
    }


def export_onnx(model, size, out_path):
    import onnx

    model = model.cpu().eval()
    dummy = torch.randn(1, 3, size, size)
    kwargs = dict(
        input_names=["input"],
        output_names=["logits"],
        dynamic_axes={"input": {0: "batch"}, "logits": {0: "batch"}},
        opset_version=OPSET,
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    try:  # exporteur « legacy » (stable) ; l'argument dynamo n'existe pas sur les anciens torch
        torch.onnx.export(model, dummy, str(out_path), dynamo=False, **kwargs)
    except TypeError:
        torch.onnx.export(model, dummy, str(out_path), **kwargs)
    onnx.checker.check_model(onnx.load(str(out_path)))


def parity_check(model, onnx_path, ds, n=16):
    """Compare logits et masques PyTorch vs ONNX Runtime sur n images."""
    import onnxruntime as ort

    sess = ort.InferenceSession(str(onnx_path), providers=["CPUExecutionProvider"])
    name = sess.get_inputs()[0].name
    model = model.cpu().eval()
    diffs, agree = [], []
    for i in range(min(n, len(ds))):
        x = ds[i][0][None]
        with torch.no_grad():
            t = model(x).numpy()
        o = sess.run(None, {name: x.numpy()})[0]
        diffs.append(float(np.abs(t - o).max()))
        agree.append(float((t.argmax(1) == o.argmax(1)).mean()))
    return {"max_abs_logit_diff": max(diffs), "mask_agreement": float(np.mean(agree))}


def register(run_id, onnx_path, alias, metrics):
    import mlflow
    import onnx
    from mlflow.tracking import MlflowClient

    client = MlflowClient()
    with mlflow.start_run(run_id=run_id):
        mlflow.onnx.log_model(
            onnx.load(str(onnx_path)),
            name="onnx_model",
            registered_model_name=REGISTERED_NAME,
        )
        mlflow.log_metrics(metrics)
    version = max(
        int(v.version)
        for v in client.search_model_versions(f"name='{REGISTERED_NAME}'")
    )
    client.set_registered_model_alias(REGISTERED_NAME, alias, str(version))
    client.set_model_version_tag(
        REGISTERED_NAME, str(version), "stage", alias.capitalize()
    )
    return version


def promote(version):
    """Staging -> Production : alias MLflow + copie dans models/production (servie par Docker)."""
    from mlflow.tracking import MlflowClient

    src, dst = Path("models/staging"), Path("models/production")
    meta = json.loads((src / "metadata.json").read_text(encoding="utf-8"))
    if str(meta["version"]) != str(version):
        raise SystemExit(
            f"models/staging contient la version {meta['version']}, pas {version}."
        )
    client = MlflowClient()
    client.set_registered_model_alias(REGISTERED_NAME, "production", str(version))
    client.set_model_version_tag(REGISTERED_NAME, str(version), "stage", "Production")
    dst.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src / "model.onnx", dst / "model.onnx")
    shutil.copy2(src / "metadata.json", dst / "metadata.json")
    print(f"Version {version} promue en Production -> {dst}")


def append_ledger(row):
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    new = not LEDGER.exists()
    with open(LEDGER, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(row))
        if new:
            w.writeheader()
        w.writerow(row)


def export_and_register(model, ckpt, report, ds, alias):
    """ONNX + parité + Model Registry, à partir d'une évaluation du test existante."""
    ds_cfg, cfg = ckpt["ds_cfg"], ckpt["cfg"]
    classes, size = ds_cfg["classes"], cfg["data"]["image_size"]
    g = report["global"]
    target = Path("models") / alias
    onnx_path = target / "model.onnx"
    if onnx_path.exists():
        raise SystemExit(f"{onnx_path} existe déjà : écrasement refusé.")
    export_onnx(model, size, onnx_path)
    parity = parity_check(model, onnx_path, ds)
    print("Parité PyTorch / ONNX :", parity)
    flat = flat_metrics(g, "final_test_")
    version = register(
        ckpt["mlflow_run_id"],
        onnx_path,
        alias,
        {f"onnx_{k}": v for k, v in parity.items()},
    )
    metadata = {
        "name": REGISTERED_NAME,
        "architecture": report["model"],
        "version": str(version),
        "input_size": size,
        "classes": [
            {"id": i, "name": c, "color": ds_cfg["viz_colors"][c]}
            for i, c in enumerate(classes)
        ],
        "metrics": flat,
        "parity": parity,
        "mlflow_run_id": ckpt["mlflow_run_id"],
        "git_commit": git_commit(),
        "dataset": "Pothole Mix v2, DOI 10.17632/kfth5g2xk3.2 (licence : voir data/SOURCE.md)",
        "onnx_opset": OPSET,
        "exported_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    }
    (target / "metadata.json").write_text(
        json.dumps(metadata, indent=2), encoding="utf-8"
    )
    print(f"Exporté : {onnx_path} | version registre {version} | alias {alias}")
    return target


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", help="dossier du run (utilise best.pt)")
    ap.add_argument("--checkpoint", help="chemin explicite d'un checkpoint best.pt")
    ap.add_argument("--split", default="val", choices=["val", "test"])
    ap.add_argument(
        "--final", action="store_true", help="obligatoire pour --split test"
    )
    ap.add_argument("--manifest", help="remplace le manifeste du checkpoint (tests)")
    ap.add_argument("--risk-flags", default="reports/test_risk_flags.csv")
    ap.add_argument("--out-root", default="reports/eval")
    ap.add_argument("--latency-n", type=int, default=50)
    ap.add_argument(
        "--mlflow", action="store_true", help="journaliser dans le run d'origine"
    )
    ap.add_argument("--export", action="store_true")
    ap.add_argument("--alias", default="staging", choices=["staging"])
    ap.add_argument(
        "--promote", type=int, help="numéro de version à passer en Production"
    )
    args = ap.parse_args(argv)

    if args.promote:
        setup_mlflow()
        promote(args.promote)
        return None
    if bool(args.run_dir) == bool(args.checkpoint):
        ap.error("donner --run-dir OU --checkpoint")
    if args.split == "test" and not args.final:
        raise SystemExit(
            "Le test n'est évalué qu'une fois les choix d'entraînement figés : ajouter --final."
        )
    ckpt_path = (
        Path(args.checkpoint) if args.checkpoint else Path(args.run_dir) / "best.pt"
    )
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model, ckpt = load_checkpoint(ckpt_path, device)
    ds_cfg, cfg = ckpt["ds_cfg"], ckpt["cfg"]
    classes, size = ds_cfg["classes"], cfg["data"]["image_size"]
    name = ckpt.get("run_dir") or ckpt_path.parent.name

    out = Path(args.out_root) / name / args.split
    if args.export:
        # L'export réutilise l'évaluation finale déjà faite : pas de nouvelle évaluation
        # du test, pas de nouvelle ligne au registre.
        if args.split != "test" or not (out / "metrics.json").exists():
            raise SystemExit(
                "Exporter uniquement un run déjà évalué sur le test (--split test --final)."
            )
        report = json.loads((out / "metrics.json").read_text(encoding="utf-8"))
        if report["checkpoint_sha256"] != sha256(ckpt_path):
            raise SystemExit(
                "Le checkpoint a changé depuis son évaluation : export refusé."
            )
        ds = SegDataset(args.manifest or cfg["data"]["manifest"], "test", size)
        return export_and_register(model, ckpt, report, ds, args.alias)
    if out.exists():
        raise SystemExit(f"{out} existe déjà : résultat existant, écrasement refusé.")
    flags = None
    if args.split == "test":
        fp = Path(args.risk_flags)
        if not fp.exists():
            raise SystemExit(
                f"{fp} absent : lancer `python -m src.data.leakage` AVANT le test."
            )
        flags = pd.read_csv(fp)

    t0 = time.time()
    report, conf, ds, per_image = evaluate_split(
        model, ckpt, args.split, device, manifest=args.manifest, risk_flags=flags
    )
    latency = measure_latency(model, ds, device, n=args.latency_n)
    ckpt_sha = sha256(ckpt_path)
    report.update(
        {
            "run_dir": name,
            "split": args.split,
            "checkpoint": ckpt_path.as_posix(),
            "checkpoint_sha256": ckpt_sha,
            "best_epoch": ckpt.get("epoch"),
            "val_miou_fg_at_selection": ckpt.get("val_miou_fg"),
            "model": f"{cfg['model']['arch']}+{cfg['model']['encoder']}",
            "loss": cfg["train"]["loss"],
            "class_weights": cfg["train"]["class_weights"],
            "image_size": size,
            "latency": latency,
            "eval_seconds": time.time() - t0,
            "git_commit": git_commit(),
            "evaluated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        }
    )
    out.mkdir(parents=True)
    (out / "metrics.json").write_text(
        json.dumps(report, indent=2, default=_clean, ensure_ascii=False),
        encoding="utf-8",
    )
    per_image.to_csv(out / "per_image.csv", index=False)
    save_confusion(conf, classes, out / "confusion.png")
    g = report["global"]
    print(
        f"{name} [{args.split}] mIoU_fg={g['miou_fg']:.4f} dice_fg={g['dice_fg']:.4f} "
        f"pixel_acc={g['pixel_acc']:.4f} | latence {latency['latency_ms_mean']:.1f} ms"
    )
    if "low_risk" in report:
        lr = report["low_risk"]
        print(
            f"  test à faible risque ({lr['n_images']} images) : mIoU_fg={lr['miou_fg']:.4f}"
        )
    if args.split == "test":
        append_ledger(
            {
                "evaluated_at": report["evaluated_at"],
                "run_dir": name,
                "checkpoint_sha256": ckpt_sha,
                "miou_fg": g["miou_fg"],
                "git_commit": report["git_commit"],
                "output": out.as_posix(),
            }
        )

    if args.mlflow:
        import mlflow

        setup_mlflow()
        with mlflow.start_run(run_id=ckpt["mlflow_run_id"]):
            mlflow.log_metrics(flat_metrics(g, f"final_{args.split}_"))
            mlflow.log_artifact(str(out / "metrics.json"), f"eval_{args.split}")

    return out


if __name__ == "__main__":
    main()
