"""Benchmark CPU FP32 : PyTorch vs ONNX Runtime, mêmes conditions, sur secteur uniquement.

Règles :
- Refuse de démarrer si l'alimentation secteur n'est pas détectée (API Windows
  GetSystemPowerStatus) ; la vérifie avant CHAQUE tour et s'arrête si elle disparaît.
- Ne modifie aucun réglage Windows ; relève le plan d'alimentation et l'état de la batterie.
- Même entrée pour les deux moteurs : une image de VALIDATION prétraitée (jamais le test).
- Mêmes threads pour les deux moteurs ; tours alternés, ordre inversé à chaque tour.
- Écrit dans un NOUVEAU dossier de rapport (<dir>.partial puis renommé) ; rien n'est écrasé.

Exemple :
  python -m src.models.benchmark --checkpoint <run>/best.pt --sha256 <sha> \
      --onnx models/onnx/R1_unet_resnet34_shapefix.onnx --onnx-sha256 <sha>
"""

import argparse
import ctypes
import datetime
import json
import os
import platform
import subprocess
import time
from pathlib import Path

import numpy as np
import torch

from src.data.dataset import SegDataset
from src.models.evaluate import load_checkpoint
from src.models.export_onnx import sha256


class _PowerStatus(ctypes.Structure):
    _fields_ = [
        ("ACLineStatus", ctypes.c_ubyte),
        ("BatteryFlag", ctypes.c_ubyte),
        ("BatteryLifePercent", ctypes.c_ubyte),
        ("SystemStatusFlag", ctypes.c_ubyte),
        ("BatteryLifeTime", ctypes.c_ulong),
        ("BatteryFullLifeTime", ctypes.c_ulong),
    ]


def power_status():
    """État d'alimentation via l'API Windows (lecture seule)."""
    s = _PowerStatus()
    if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(s)):
        return {"ac_online": None}
    return {
        "ac_online": s.ACLineStatus == 1,
        "battery_percent": s.BatteryLifePercent,
        "battery_charging": bool(s.BatteryFlag & 8),
        "battery_saver_on": bool(s.SystemStatusFlag & 1),
        "time_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    }


def system_conditions():
    def run(cmd):
        try:
            return subprocess.check_output(cmd, text=True, errors="replace").strip()
        except Exception as e:  # relevé informatif seulement
            return f"indisponible ({e})"

    cpu = "inconnu"
    try:
        import winreg

        k = winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0"
        )
        cpu = winreg.QueryValueEx(k, "ProcessorNameString")[0].strip()
    except Exception:
        pass
    return {
        "cpu": cpu,
        "logical_cpus": os.cpu_count(),
        "power_plan": run(["powercfg", "/getactivescheme"]),
        "platform": platform.platform(),
        "python": platform.python_version(),
    }


def timed(fn, x, n):
    t = []
    for _ in range(n):
        t0 = time.perf_counter()
        fn(x)
        t.append((time.perf_counter() - t0) * 1000)
    return t


def stats(t):
    t = np.array(t)
    return {
        "n_measures": int(len(t)),
        "latency_ms_mean": float(t.mean()),
        "latency_ms_median": float(np.median(t)),
        "latency_ms_p95": float(np.percentile(t, 95)),
        "latency_ms_min": float(t.min()),
        "latency_ms_max": float(t.max()),
        "latency_ms_std": float(t.std(ddof=1)),
        "fps_from_mean": float(1000 / t.mean()),
        "fps_from_median": float(1000 / np.median(t)),
    }


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--checkpoint", required=True)
    ap.add_argument("--sha256", required=True)
    ap.add_argument("--onnx", required=True)
    ap.add_argument("--onnx-sha256", required=True)
    ap.add_argument("--report-dir", default="reports/onnx_r1_benchmark_ac")
    ap.add_argument("--manifest", default="data/processed/manifest.csv")
    ap.add_argument("--threads", type=int, default=10)
    ap.add_argument("--warmup", type=int, default=20)
    ap.add_argument("--rounds", type=int, default=5)
    ap.add_argument("--per-round", type=int, default=20)
    args = ap.parse_args(argv)

    import onnxruntime as ort

    rep = Path(args.report_dir)
    partial = rep.with_name(rep.name + ".partial")
    for p in (rep, partial):
        if p.exists():
            raise SystemExit(f"{p} existe déjà : écrasement refusé.")
    p0 = power_status()
    if p0["ac_online"] is not True:
        raise SystemExit(
            f"Alimentation secteur non détectée ({p0}) : benchmark non lancé."
        )
    ckpt_path, onnx_path = Path(args.checkpoint), Path(args.onnx)
    if sha256(ckpt_path) != args.sha256 or sha256(onnx_path) != args.onnx_sha256:
        raise SystemExit("SHA256 du checkpoint ou du modèle ONNX inattendu : arrêt.")

    torch.set_num_threads(args.threads)
    model, ckpt = load_checkpoint(ckpt_path, torch.device("cpu"))
    size = ckpt["cfg"]["data"]["image_size"]
    so = ort.SessionOptions()
    so.intra_op_num_threads = args.threads
    so.inter_op_num_threads = 1
    so.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    sess = ort.InferenceSession(str(onnx_path), so, providers=["CPUExecutionProvider"])
    iname = sess.get_inputs()[0].name

    ds = SegDataset(args.manifest, "val", size)
    img = str(ds.df.iloc[0]["image"]).replace("\\", "/")
    if not img.startswith("data/validation/"):
        raise SystemExit("Entrée non issue de data/validation : arrêt.")
    x = ds[0][0][None].numpy()

    def run_t(a):
        with torch.no_grad():
            return model(torch.from_numpy(a))

    def run_o(a):
        return sess.run(None, {iname: a})[0]

    same_mask = bool(np.array_equal(run_t(x).numpy().argmax(1), run_o(x).argmax(1)))
    if not same_mask:
        raise SystemExit(
            "Masques PyTorch / ONNX différents sur l'entrée de benchmark : arrêt."
        )

    for _ in range(args.warmup):  # chauffe
        run_t(x)
    for _ in range(args.warmup):
        run_o(x)

    engines = {"pytorch": run_t, "onnxruntime": run_o}
    times = {k: [] for k in engines}
    per_round, power_log = [], [p0]
    for r in range(args.rounds):
        ps = power_status()
        power_log.append(ps)
        if ps["ac_online"] is not True:
            raise SystemExit(
                f"Secteur perdu avant le tour {r + 1} : benchmark interrompu."
            )
        order = ["pytorch", "onnxruntime"] if r % 2 == 0 else ["onnxruntime", "pytorch"]
        rr = {"round": r + 1, "order": order}
        for k in order:
            t = timed(engines[k], x, args.per_round)
            times[k] += t
            rr[f"{k}_mean_ms"] = float(np.mean(t))
        per_round.append(rr)
    p_end = power_status()
    power_log.append(p_end)
    if p_end["ac_online"] is not True:
        raise SystemExit("Secteur perdu pendant le dernier tour : benchmark invalide.")

    res = {
        "created_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "model_id": "R1",
        "conditions": {
            **system_conditions(),
            "power_checks": power_log,
            "power_settings_modified": False,
            "background_processes": "non fermés (Chrome, Google Drive, VS Code actifs)",
            "torch": torch.__version__,
            "onnxruntime": ort.__version__,
            "torch_threads": torch.get_num_threads(),
            "ort_intra_op_threads": args.threads,
            "ort_inter_op_threads": 1,
            "ort_execution_mode": "ORT_SEQUENTIAL",
            "ort_graph_optimization": "ORT_ENABLE_ALL",
            "ort_provider": "CPUExecutionProvider",
            "precision": "FP32 pour les deux moteurs",
            "batch_size": 1,
            "input": f"{img} prétraitée (SegDataset val) -> [1,3,{size},{size}] float32",
            "scope": "modèle seul : sans lecture d'image, prétraitement ni argmax",
            "warmup_per_engine": args.warmup,
            "rounds": args.rounds,
            "measures_per_round_per_engine": args.per_round,
            "order": "alterné ; ordre des moteurs inversé à chaque tour",
            "same_mask_on_bench_input": same_mask,
        },
        "checkpoint": {
            "path": ckpt_path.as_posix(),
            "sha256": args.sha256,
            "bytes": ckpt_path.stat().st_size,
        },
        "onnx": {
            "path": onnx_path.as_posix(),
            "sha256": args.onnx_sha256,
            "bytes": onnx_path.stat().st_size,
        },
        "n_parameters": int(sum(p.numel() for p in model.parameters())),
        "pytorch": stats(times["pytorch"]),
        "onnxruntime": stats(times["onnxruntime"]),
        "per_round": per_round,
    }
    res["ratio_mean_pytorch_over_ort"] = (
        res["pytorch"]["latency_ms_mean"] / res["onnxruntime"]["latency_ms_mean"]
    )
    res["ratio_median_pytorch_over_ort"] = (
        res["pytorch"]["latency_ms_median"] / res["onnxruntime"]["latency_ms_median"]
    )

    partial.mkdir(parents=True)
    (partial / "benchmark.json").write_text(
        json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (partial / "raw_latencies_ms.json").write_text(json.dumps(times), encoding="utf-8")
    figure(times, partial / "latency_boxplot.png")
    (partial / "benchmark_report.md").write_text(report_md(res), encoding="utf-8")
    files = sorted(p for p in partial.rglob("*") if p.is_file())
    (partial / "SHA256SUMS.json").write_text(
        json.dumps(
            {p.relative_to(partial).as_posix(): sha256(p) for p in files}, indent=2
        ),
        encoding="utf-8",
    )
    partial.replace(rep)
    print(
        json.dumps(
            {
                k: res[k]
                for k in (
                    "pytorch",
                    "onnxruntime",
                    "per_round",
                    "ratio_mean_pytorch_over_ort",
                )
            },
            indent=2,
        )
    )


def figure(times, path):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(6, 3.5))
    ax.boxplot([times["pytorch"], times["onnxruntime"]])
    ax.set_xticks([1, 2], ["PyTorch FP32", "ONNX Runtime FP32"])
    ax.set_ylabel("latence (ms), batch 1, 512×512")
    ax.set_title("R1 — latence CPU sur secteur (modèle seul)")
    fig.tight_layout()
    fig.savefig(path, dpi=100)
    plt.close(fig)


def report_md(r):
    c = r["conditions"]
    ps = c["power_checks"]
    lines = [
        "# Benchmark CPU sur secteur — R1 (PyTorch FP32 vs ONNX Runtime FP32)",
        "",
        f"- Date : {r['created_utc']}",
        f"- CPU : {c['cpu']} ({c['logical_cpus']} CPU logiques) · {c['platform']}",
        f"- Plan d'alimentation : {c['power_plan']} (non modifié)",
        f"- Secteur vérifié {len(ps)} fois (avant, avant chaque tour, à la fin) : "
        f"{'toujours connecté' if all(p['ac_online'] for p in ps) else 'PERDU'} ; batterie "
        f"{ps[0]['battery_percent']} % → {ps[-1]['battery_percent']} %",
        f"- Processus d'arrière-plan : {c['background_processes']}",
        f"- torch {c['torch']} ({c['torch_threads']} threads) · onnxruntime {c['onnxruntime']} "
        f"({c['ort_intra_op_threads']} threads intra-op, {c['ort_execution_mode']}, "
        f"{c['ort_graph_optimization']}) · {c['precision']}",
        f"- Entrée : {c['input']} ; {c['scope']} ; masques identiques sur cette entrée : "
        f"{c['same_mask_on_bench_input']}",
        f"- Protocole : chauffe {c['warmup_per_engine']} passes par moteur, "
        f"puis {c['rounds']} tours "
        f"× {c['measures_per_round_per_engine']} mesures par moteur, {c['order']}",
        "",
        "| Moteur | moyenne (ms) | médiane | p95 | min | max | écart-type | FPS (moyenne) "
        "| FPS (médiane) |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for k, lab in (("pytorch", "PyTorch FP32"), ("onnxruntime", "ONNX Runtime FP32")):
        s = r[k]
        lines.append(
            f"| {lab} | {s['latency_ms_mean']:.1f} | {s['latency_ms_median']:.1f} | "
            f"{s['latency_ms_p95']:.1f} | {s['latency_ms_min']:.1f} | {s['latency_ms_max']:.1f} | "
            f"{s['latency_ms_std']:.1f} | {s['fps_from_mean']:.2f} | {s['fps_from_median']:.2f} |"
        )
    lines += [
        "",
        f"Rapport PyTorch / ORT : {r['ratio_mean_pytorch_over_ort']:.2f} (moyennes), "
        f"{r['ratio_median_pytorch_over_ort']:.2f} (médianes).",
        "",
        "Moyennes par tour (ms) : "
        + " ; ".join(
            f"tour {p['round']} PyTorch {p['pytorch_mean_ms']:.0f} / "
            f"ORT {p['onnxruntime_mean_ms']:.0f}"
            for p in r["per_round"]
        ),
        "",
        f"Tailles : best.pt {r['checkpoint']['bytes']:,} o · ONNX {r['onnx']['bytes']:,} o · "
        f"{r['n_parameters']:,} paramètres.",
        "",
        "Limites : un seul poste (portable), processus d'arrière-plan actifs, plan "
        "« Utilisation normale » ; modèle seul (la latence d'une API ajoutera lecture, "
        "prétraitement et post-traitement). Remplace, pour les valeurs absolues, le benchmark de "
        "reports/onnx_r1/ mesuré sur batterie.",
    ]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    main()
