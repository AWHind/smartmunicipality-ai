"""T3 — Enregistrement des modèles ONNX R1 (FP32, INT8) dans le MLflow Model Registry.

Principes :
- Aucun run existant n'est rouvert ni modifié : chaque variante est journalisée dans un run
  de « packaging » NOUVEAU, dans une expérience dédiée (``smartmunicipality-roads-deployment``).
- Les fichiers ONNX sont vérifiés (SHA256 attendu) avant journalisation, puis la copie
  stockée par MLflow est revérifiée octet pour octet avant l'enregistrement d'une version.
- Idempotent : une version portant déjà le même ``onnx_sha256`` n'est pas réenregistrée.
- Métriques : uniquement des résultats de VALIDATION déjà calculés (rapports existants).
  Aucune métrique du Final Test n'est utilisée. Aucun entraînement ni évaluation n'est lancé,
  aucune donnée n'est lue.
- Alias : uniquement sur les nouveaux modèles ; un alias déjà posé sur une autre version
  n'est jamais déplacé. ``production`` n'est pas posé par ce script (décision à prendre).
- Une empreinte de l'historique (runs, métriques, paramètres, tags, modèle PyTorch
  ``smartmunicipality-roads``) est calculée avant et après : toute différence est signalée.

Utilisation (depuis la racine du dépôt) :
  python -m src.models.register_onnx_mlflow plan     # lecture seule (défaut)
  python -m src.models.register_onnx_mlflow apply    # sauvegarde locale de la DB puis écriture
  python -m src.models.register_onnx_mlflow verify   # contrôles en lecture seule
"""

import argparse
import hashlib
import json
import logging
import os
import shutil
import sqlite3
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
# T3_STORE_DIR : dossier contenant mlflow/mlflow.db et mlruns/ (défaut : le dépôt). Sert à
# répéter l'opération sur une copie de la DB ; les modèles et rapports sont lus dans le dépôt.
STORE_DIR = Path(os.environ.get("T3_STORE_DIR", REPO_ROOT)).resolve()
DB_PATH = STORE_DIR / "mlflow" / "mlflow.db"
TRACKING_URI = "sqlite:///mlflow/mlflow.db"
BACKUP_DIR = STORE_DIR / "mlflow" / "backups"
EXPERIMENT = "smartmunicipality-roads-deployment"
EXPERIMENT_ARTIFACTS = "mlruns/deployment"  # relatif, comme la copie de travail locale
PYTORCH_MODEL = "smartmunicipality-roads"
R1_RUN_ID = "69a484f53cef4da881c2afa05abd6568"
METADATA = "models/onnx/R1_onnx_shapefix_metadata_portable.json"
QUANT_METRICS = "reports/quantization_r1/quantization_metrics.json"
QUANT_DETAILS = "reports/quantization_r1/exp1_attempt2/quantization_details.json"
QUANT_BENCH = "reports/quantization_r1/benchmark.json"
SHAPEFIX_PARITY = "reports/onnx_r1_shapefix/parity_metrics.json"

FP32_SHA = "125c50eeb2cf9bc528a2d4f633f32077ce0c62e093db96321fabc431a5561de7"
INT8_SHA = "a743fe62ae954c026d0ab3492432304baaf1d24eb14b28931f2589d839e4ad5f"

VARIANTS = {
    "fp32": {
        "registered_model": "SmartMunicipality-R1-ONNX-FP32",
        "onnx": "models/onnx/R1_unet_resnet34_shapefix.onnx",
        "sha256": FP32_SHA,
        "dvc": "models/onnx/R1_unet_resnet34_shapefix.onnx.dvc",
        "artifacts": [
            METADATA,
            SHAPEFIX_PARITY,
            "reports/onnx_r1_shapefix/SHA256SUMS.json",
        ],
        "aliases": ["candidate", "staging"],
    },
    "int8": {
        "registered_model": "SmartMunicipality-R1-ONNX-INT8",
        "onnx": "models/onnx/R1_unet_resnet34_int8.onnx",
        "sha256": INT8_SHA,
        "dvc": "models/onnx/R1_unet_resnet34_int8.onnx.dvc",
        "artifacts": [
            METADATA,
            QUANT_METRICS,
            QUANT_DETAILS,
            QUANT_BENCH,
            "reports/quantization_r1/SHA256SUMS.json",
        ],
        "aliases": ["candidate"],
    },
}

log = logging.getLogger("t3")


# ----------------------------------------------------------------------------- utilitaires
def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def read_json(rel):
    return json.loads((REPO_ROOT / rel).read_text(encoding="utf-8"))


def _ro():
    return sqlite3.connect(f"file:{DB_PATH.as_posix()}?mode=ro", uri=True)


def history_fingerprint(run_ids):
    """Empreinte des lignes historiques : runs donnés et modèle PyTorch existant."""
    con = _ro()
    h, counts = hashlib.sha256(), {}
    marks = ",".join("?" * len(run_ids))
    queries = {
        "runs": f"select * from runs where run_uuid in ({marks})",
        "metrics": f"select * from metrics where run_uuid in ({marks})",
        "latest_metrics": f"select * from latest_metrics where run_uuid in ({marks})",
        "params": f"select * from params where run_uuid in ({marks})",
        "tags": f"select * from tags where run_uuid in ({marks})",
    }
    for name, q in queries.items():
        rows = sorted(repr(r) for r in con.execute(q, run_ids))
        counts[name] = len(rows)
        h.update(name.encode() + "\n".join(rows).encode())
    for table in (
        "registered_models",
        "model_versions",
        "registered_model_tags",
        "model_version_tags",
        "registered_model_aliases",
    ):
        rows = sorted(
            repr(r)
            for r in con.execute(
                f"select * from {table} where name = ?", (PYTORCH_MODEL,)
            )
        )
        counts[table] = len(rows)
        h.update(table.encode() + "\n".join(rows).encode())
    exp_rows = sorted(
        repr(r)
        for r in con.execute(
            "select experiment_id, name, artifact_location, lifecycle_stage, creation_time "
            "from experiments where name != ?",
            (EXPERIMENT,),
        )
    )
    counts["experiments"] = len(exp_rows)
    h.update("experiments".encode() + "\n".join(exp_rows).encode())
    integrity = con.execute("pragma integrity_check").fetchone()[0]
    con.close()
    return {"sha256": h.hexdigest(), "counts": counts, "integrity": integrity}


def existing_run_ids(exclude_experiment=EXPERIMENT):
    con = _ro()
    rows = con.execute(
        "select r.run_uuid from runs r join experiments e on r.experiment_id = e.experiment_id "
        "where e.name != ?",
        (exclude_experiment,),
    ).fetchall()
    con.close()
    return sorted(r[0] for r in rows)


def _fmt(v):
    return repr(float(v)) if isinstance(v, float) else str(v)


# ----------------------------------------------------------------------------- contenu
def build_tags(variant):
    """Tags de version : provenance et métriques de validation existantes, avec leur source."""
    meta = read_json(METADATA)
    cfg = VARIANTS[variant]
    pre = meta["preprocessing"]
    q = read_json(QUANT_METRICS)
    bench = read_json(QUANT_BENCH)
    tags = {
        "model_id": meta["model_id"],
        "variant": variant,
        "format": "onnx",
        "architecture": meta["architecture"],
        "loss": "ce_dice (WCE + Dice)",
        "task": "segmentation sémantique",
        "dataset": meta["dataset"],
        "classes": json.dumps([c["name"] for c in meta["classes"]]),
        "input_shape": "[batch, 3, 512, 512] float32 NCHW RGB",
        "output_shape": "[batch, 3, 512, 512] float32 logits (argmax axe 1)",
        "preprocessing": (
            f"resize 512x512 bilinéaire (cv2 INTER_LINEAR), /255, normalisation ImageNet "
            f"mean={pre['normalize_mean']} std={pre['normalize_std']}"
        ),
        "opset": str(meta["opset"]),
        "onnx_file": cfg["onnx"],
        "onnx_sha256": cfg["sha256"],
        "onnx_bytes": str((REPO_ROOT / cfg["onnx"]).stat().st_size),
        "dvc_file": cfg["dvc"] + " (remote 'models')",
        "source_training_run_id": meta["mlflow_run_id"],
        "source_checkpoint_sha256": meta["source_checkpoint_sha256"],
        "source_pytorch_registered_model": f"{PYTORCH_MODEL} v1",
        "training_git_commit": meta["training_git_commit"],
        "data_dvc_md5": meta["data_dvc_md5"],
        "best_epoch": str(meta["best_epoch"]),
        "selected_by": "mIoU validation fond exclu (sélection R1–R4 sur validation)",
        "val_miou_fg_eval431": _fmt(q[variant]["miou_fg"]),
        "val_dice_fg_eval431": _fmt(q[variant]["dice_fg"]),
        "val_iou_crack_eval431": _fmt(q[variant]["iou"]["crack"]),
        "val_iou_pothole_eval431": _fmt(q[variant]["iou"]["pothole"]),
        "val_metrics_eval431_source": (
            f"{QUANT_METRICS} (431 images de validation hors calibration ; split test non lu)"
        ),
        "cpu_latency_ms_median": _fmt(bench[variant]["latency_ms_median"]),
        "cpu_latency_source": (
            f"{QUANT_BENCH} (i7-1255U, secteur, batch 1, 100 mesures ; indicatif)"
        ),
        "test_split_used": "false",
        "registered_by": "src/models/register_onnx_mlflow.py (T3)",
    }
    if variant == "fp32":
        tags.update(
            {
                "val_miou_fg_full_val": _fmt(meta["val_miou_fg"]),
                "val_miou_fg_full_val_source": (
                    "run R1 best_val_miou_fg (496 images de validation, PyTorch) ; "
                    "applicable à l'ONNX FP32 : parité validée (pixels différents = 0)"
                ),
                "parity_report": SHAPEFIX_PARITY,
                "parity_verdict": str(meta["parity_verdict"]["overall"]).lower(),
                "derived_from_onnx_sha256": meta["derived_from"]["sha256"],
                "role": "référence de déploiement (variante par défaut de l'API, T1/T2)",
            }
        )
    else:
        d = read_json(QUANT_DETAILS)["config"]
        tags.update(
            {
                "quantization": (
                    f"ORT statique {d['quant_format']}, activations {d['activation_type']}, "
                    f"poids {d['weight_type']}, per_channel={d['per_channel']}, "
                    f"reduce_range={d['reduce_range']}, calibration {d['calibrate_method']} "
                    "(65 images de validation)"
                ),
                "quantized_from_onnx_sha256": FP32_SHA,
                "delta_val_miou_fg_vs_fp32_eval431": _fmt(
                    q["delta_int8_minus_fp32"]["miou_fg"]
                ),
                "quantization_report": "reports/quantization_r1/quantization_report.md",
                "role": "alternative légère (MODEL_VARIANT=int8), non servie par défaut",
            }
        )
    return tags


def model_description(variant):
    if variant == "fp32":
        return (
            "R1 U-Net/ResNet-34 (WCE+Dice) exporté en ONNX FP32, sortie déclarée corrigée "
            "(shapefix). Variante de référence servie par l'API (ONNX Runtime CPU)."
        )
    return (
        "R1 U-Net/ResNet-34 (WCE+Dice) quantifié en INT8 statique (QDQ) à partir de l'ONNX FP32. "
        "Alternative plus légère ; perte mIoU fg validation -0,0033 (431 images)."
    )


def signature():
    import numpy as np
    from mlflow.models import ModelSignature
    from mlflow.types.schema import Schema, TensorSpec

    return ModelSignature(
        inputs=Schema([TensorSpec(np.dtype("float32"), (-1, 3, 512, 512), "input")]),
        outputs=Schema([TensorSpec(np.dtype("float32"), (-1, 3, 512, 512), "logits")]),
    )


# ----------------------------------------------------------------------------- étapes
def preflight():
    """Contrôles en lecture seule ; retourne la liste des problèmes bloquants."""
    problems = []
    if not DB_PATH.is_file():
        problems.append(f"DB MLflow absente : {DB_PATH}")
        return problems
    meta = read_json(METADATA)
    if meta["onnx_sha256"] != FP32_SHA:
        problems.append("métadonnées : onnx_sha256 différent du FP32 attendu")
    if [c["name"] for c in meta["classes"]] != ["background", "crack", "pothole"]:
        problems.append("métadonnées : classes inattendues")
    if meta["mlflow_run_id"] != R1_RUN_ID:
        problems.append("métadonnées : run source inattendu")
    q = read_json(QUANT_METRICS)
    if q["evaluation_set"].get("test_split_accessed") is not False:
        problems.append("métriques de quantification : accès au test non exclu")
    for variant, cfg in VARIANTS.items():
        path = REPO_ROOT / cfg["onnx"]
        if not path.is_file():
            problems.append(f"{variant} : fichier absent {cfg['onnx']}")
            continue
        digest = sha256_file(path)
        log.info("%s : %s sha256=%s", variant, cfg["onnx"], digest)
        if digest != cfg["sha256"]:
            problems.append(f"{variant} : SHA256 inattendu {digest}")
        for rel in cfg["artifacts"]:
            if not (REPO_ROOT / rel).is_file():
                problems.append(f"{variant} : artefact absent {rel}")
    return problems


def registry_state(client):
    out = {}
    for rm in client.search_registered_models():
        versions = client.search_model_versions(f"name='{rm.name}'")
        out[rm.name] = {
            "aliases": {k: str(v) for k, v in (rm.aliases or {}).items()},
            "versions": {
                v.version: {
                    "source": v.source,
                    "run_id": v.run_id,
                    "status": v.status,
                    "onnx_sha256": (v.tags or {}).get("onnx_sha256"),
                }
                for v in versions
            },
        }
    return out


def check_name_conflicts(state):
    problems = []
    lower = {n.lower(): n for n in state}
    for cfg in VARIANTS.values():
        target = cfg["registered_model"]
        other = lower.get(target.lower())
        if other and other != target:
            problems.append(f"conflit de casse : {target} / {other}")
    return problems


def find_existing_version(state, variant):
    cfg = VARIANTS[variant]
    for version, info in (
        state.get(cfg["registered_model"], {}).get("versions", {}).items()
    ):
        if info["onnx_sha256"] == cfg["sha256"]:
            return version
    return None


def backup_db():
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    dst = BACKUP_DIR / f"mlflow_pre_T3_{stamp}.db"
    if dst.exists():
        raise RuntimeError(f"sauvegarde déjà présente : {dst}")
    shutil.copy2(DB_PATH, dst)
    a, b = sha256_file(DB_PATH), sha256_file(dst)
    if a != b:
        raise RuntimeError("sauvegarde : SHA256 différent")
    log.info("sauvegarde locale de la DB : %s (sha256=%s)", dst, a)
    return dst, a


def register_variant(client, mlflow, variant):
    import onnx
    from mlflow.exceptions import MlflowException

    cfg = VARIANTS[variant]
    name = cfg["registered_model"]
    src = REPO_ROOT / cfg["onnx"]
    tags = build_tags(variant)
    exp = mlflow.get_experiment_by_name(EXPERIMENT)
    exp_id = (
        exp.experiment_id
        if exp
        else mlflow.create_experiment(
            EXPERIMENT,
            artifact_location=EXPERIMENT_ARTIFACTS,
            tags={
                "purpose": "packaging des modèles ONNX pour le Registry (T3)",
                "training": "aucun ; runs d'entraînement : expérience smartmunicipality-roads",
            },
        )
    )
    run_name = f"r1_onnx_{variant}_registry_{datetime.now(timezone.utc):%Y%m%d-%H%M%S}"
    with mlflow.start_run(experiment_id=exp_id, run_name=run_name) as run:
        mlflow.set_tags(
            {
                "purpose": "packaging Registry (aucun entraînement, aucune évaluation)",
                "variant": variant,
                "onnx_sha256": cfg["sha256"],
                "source_training_run_id": R1_RUN_ID,
                "test_split_used": "false",
            }
        )
        for rel in cfg["artifacts"]:
            mlflow.log_artifact(str(REPO_ROOT / rel), artifact_path="provenance")
        info = mlflow.onnx.log_model(
            onnx_model=onnx.load(str(src)),
            name="model",
            signature=signature(),
            save_as_external_data=False,
            metadata={"onnx_sha256": cfg["sha256"], "variant": variant},
        )
        run_id = run.info.run_id
    log.info("%s : run de packaging %s (%s)", variant, run_id, run_name)

    with tempfile.TemporaryDirectory() as tmp:
        local = mlflow.artifacts.download_artifacts(
            artifact_uri=info.model_uri, dst_path=tmp
        )
        stored = sha256_file(Path(local) / "model.onnx")
    if stored != cfg["sha256"]:
        raise RuntimeError(
            f"{variant} : copie MLflow différente ({stored}) ; rien n'est enregistré"
        )
    log.info("%s : copie stockée par MLflow vérifiée (sha256 identique)", variant)

    try:
        client.get_registered_model(name)
    except MlflowException:
        client.create_registered_model(
            name,
            description=model_description(variant),
            tags={
                "task": "segmentation sémantique (background, crack, pothole)",
                "dataset": "Pothole Mix v2",
                "format": "onnx",
                "variant": variant,
                "model_id": "R1",
                "related_pytorch_model": f"{PYTORCH_MODEL} v1 (alias candidate, inchangé)",
                "alias_policy": "candidate = enregistré et vérifié ; staging = validé pour "
                "l'intégration API ; production = décision explicite uniquement",
            },
        )
        log.info("modèle enregistré créé : %s", name)
    mv = client.create_model_version(
        name=name,
        source=info.model_uri,
        run_id=run_id,
        tags=tags,
        description=model_description(variant),
    )
    for _ in range(30):
        mv = client.get_model_version(name, mv.version)
        if mv.status == "READY":
            break
        time.sleep(0.5)
    log.info("%s : version %s (%s)", name, mv.version, mv.status)
    return mv.version


def set_aliases(client, variant, version):
    cfg = VARIANTS[variant]
    name = cfg["registered_model"]
    current = dict(client.get_registered_model(name).aliases or {})
    for alias in cfg["aliases"]:
        if alias in current and str(current[alias]) != str(version):
            log.warning(
                "%s@%s pointe déjà vers v%s : non déplacé", name, alias, current[alias]
            )
            continue
        client.set_registered_model_alias(name, alias, version)
        log.info("%s@%s -> v%s", name, alias, version)


def verify(client, mlflow, before=None):
    """Contrôles en lecture seule. Retourne (ok, rapport)."""
    report, ok = {}, True
    state = registry_state(client)
    for variant, cfg in VARIANTS.items():
        name = cfg["registered_model"]
        version = find_existing_version(state, variant)
        entry = {"registered_model": name, "version": version}
        if version is None:
            entry["error"] = "aucune version avec le SHA256 attendu"
            ok = False
            report[variant] = entry
            continue
        mv = client.get_model_version(name, version)
        with tempfile.TemporaryDirectory() as tmp:
            local = mlflow.artifacts.download_artifacts(
                artifact_uri=f"models:/{name}/{version}", dst_path=tmp
            )
            stored = sha256_file(Path(local) / "model.onnx")
        expected_tags = build_tags(variant)
        stable = {k: v for k, v in expected_tags.items() if k != "onnx_bytes"}
        tag_diff = {
            k: (mv.tags.get(k), v) for k, v in stable.items() if mv.tags.get(k) != v
        }
        aliases = state[name]["aliases"]
        run = client.get_run(mv.run_id)
        entry.update(
            {
                "status": mv.status,
                "source": mv.source,
                "run_id": mv.run_id,
                "run_status": run.info.status,
                "run_experiment": mlflow.get_experiment(run.info.experiment_id).name,
                "stored_sha256": stored,
                "sha256_ok": stored
                == cfg["sha256"]
                == sha256_file(REPO_ROOT / cfg["onnx"]),
                "tag_mismatches": tag_diff,
                "aliases": aliases,
                "aliases_ok": all(
                    str(aliases.get(a)) == str(version) for a in cfg["aliases"]
                ),
                "n_versions": len(state[name]["versions"]),
            }
        )
        ok &= (
            entry["sha256_ok"]
            and not tag_diff
            and entry["aliases_ok"]
            and mv.status == "READY"
            and entry["run_experiment"] == EXPERIMENT
            and "production" not in aliases
        )
        report[variant] = entry
    pt = state.get(PYTORCH_MODEL, {})
    report["pytorch_model"] = {
        "aliases": pt.get("aliases"),
        "versions": sorted(str(v) for v in pt.get("versions", {})),
    }
    ok &= pt.get("aliases") == {"candidate": "1"} and sorted(
        str(v) for v in pt.get("versions", {})
    ) == ["1"]
    if before is not None:
        after = history_fingerprint(before["run_ids"])
        report["history"] = {
            "before": before["fingerprint"],
            "after": after,
            "unchanged": after["sha256"] == before["fingerprint"]["sha256"],
        }
        ok &= report["history"]["unchanged"] and after["integrity"] == "ok"
    return ok, report


# ----------------------------------------------------------------------------- main
def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "mode", nargs="?", default="plan", choices=["plan", "apply", "verify"]
    )
    parser.add_argument(
        "--baseline",
        help="fichier JSON d'empreinte historique produit par apply (pour verify)",
        default=None,
    )
    args = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    os.chdir(STORE_DIR)  # chemins d'artefacts relatifs, comme la copie de travail
    os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")

    import mlflow

    mlflow.set_tracking_uri(TRACKING_URI)
    client = mlflow.MlflowClient()
    log.info("MLflow %s ; tracking %s", mlflow.__version__, mlflow.get_tracking_uri())

    if args.mode == "verify":
        before = None
        if args.baseline:
            data = json.loads(Path(args.baseline).read_text(encoding="utf-8"))
            before = data.get("baseline", data)
        ok, report = verify(client, mlflow, before)
        print(json.dumps(report, indent=2, ensure_ascii=False))
        log.info("vérification : %s", "OK" if ok else "ÉCHEC")
        return 0 if ok else 1

    problems = preflight()
    state = registry_state(client)
    problems += check_name_conflicts(state)
    log.info("Registry actuel : %s", json.dumps(state, ensure_ascii=False))
    plan = {}
    for variant, cfg in VARIANTS.items():
        existing = find_existing_version(state, variant)
        plan[variant] = (
            f"déjà enregistré ({cfg['registered_model']} v{existing}) : ignoré"
            if existing
            else f"enregistrer {cfg['onnx']} -> {cfg['registered_model']}, alias {cfg['aliases']}"
        )
        log.info("plan %s : %s", variant, plan[variant])
    if problems:
        for p in problems:
            log.error("bloquant : %s", p)
        return 2
    if args.mode == "plan":
        log.info("mode plan : aucune écriture")
        return 0

    run_ids = existing_run_ids()
    baseline = {"run_ids": run_ids, "fingerprint": history_fingerprint(run_ids)}
    backup, db_sha = backup_db()
    baseline["db_backup"] = str(backup.relative_to(STORE_DIR))
    baseline["db_sha256_before"] = db_sha
    for variant in VARIANTS:
        version = find_existing_version(registry_state(client), variant)
        if version is None:
            version = register_variant(client, mlflow, variant)
        set_aliases(client, variant, version)
    ok, report = verify(client, mlflow, baseline)
    out = (
        REPO_ROOT
        / "reports"
        / "project_structure_audit"
        / "T3_registry_verification.json"
        if STORE_DIR == REPO_ROOT.resolve()
        else STORE_DIR / "T3_registry_verification.json"
    )
    out.write_text(
        json.dumps(
            {"baseline": baseline, "verification": report, "ok": ok},
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    log.info("vérification : %s (détails : %s)", "OK" if ok else "ÉCHEC", out)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
