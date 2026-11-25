"""Entraînement + suivi MLflow, avec reprise après interruption (sessions Colab).

Chaque run écrit dans un dossier UNIQUE : <runs-root>/<run_name>_<AAAAMMJJ-HHMMSS>/
  config.yaml   configuration effectivement utilisée (overrides de la ligne de commande inclus)
  env.json      versions Python / torch / CUDA / GPU
  last.pt       état complet (modèle, optimiseur, scheduler, scaler, époque) : réécrit à
                chaque époque, UNIQUEMENT pour la reprise
  best.pt       poids du meilleur mIoU de validation (fond exclu) : réécrit quand il progresse
  history.json  métriques par époque
  summary.json  écrit à la fin (statut, meilleure époque, durée)
  figures/      courbes et grille de prédictions de validation
Aucun fichier n'est écrit hors de ce dossier, sauf le store MLflow. Le dossier n'est
jamais réutilisé par un nouveau run (création refusée s'il existe déjà).

Usage :
  python -m src.models.train --config configs/r1_unet_wce_dice.yaml --smoke   # test rapide
  python -m src.models.train --config configs/r1_unet_wce_dice.yaml --sync-dir <Drive>
  python -m src.models.train --resume runs/<dossier_du_run> --sync-dir <Drive>
Le jeu de TEST n'est jamais chargé ici.
"""

import argparse
import copy
import datetime
import json
import os
import platform
import random
import shutil
import sqlite3
import time
from pathlib import Path

import mlflow
import numpy as np
import segmentation_models_pytorch as smp
import torch
import yaml
from torch.utils.data import DataLoader
from tqdm import tqdm

from src.data.dataset import SegDataset, seed_worker
from src.models.architecture import build_model
from src.models.metrics import flat_metrics, metrics_from_confusion, run_eval
from src.utils.config import dvc_data_md5, flatten, git_commit, load_yaml, setup_mlflow
from src.utils.visualize import palette_from_cfg, save_curves, save_prediction_grid

LOSSES = ("ce_dice", "ce", "dice")
SMOKE_LIMIT = {"train": 64, "val": 32}


def set_seed(seed):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)


class SegLoss(torch.nn.Module):
    """ce_dice = CE (pondérée si weight) + Dice ; ce = CE seule ; dice = Dice seule."""

    def __init__(self, kind, weight=None):
        super().__init__()
        if kind not in LOSSES:
            raise ValueError(f"Perte inconnue : {kind} (attendu : {LOSSES})")
        self.ce = torch.nn.CrossEntropyLoss(weight=weight) if kind != "dice" else None
        self.dice = smp.losses.DiceLoss("multiclass") if kind != "ce" else None

    def forward(self, logits, target):
        logits = logits.float()  # perte calculée en float32, même sous AMP
        loss = 0.0
        if self.ce is not None:
            loss = loss + self.ce(logits, target)
        if self.dice is not None:
            loss = loss + self.dice(logits, target)
        return loss


def class_weights(manifest, num_classes):
    """Poids 1/sqrt(fréquence) normalisés (moyenne 1), calculés sur le TRAIN uniquement."""
    stats_path = Path(manifest).parent / "class_stats.json"
    stats = json.loads(stats_path.read_text(encoding="utf-8"))
    freq = np.array(stats["train_pixel_counts"], dtype=np.float64)
    if len(freq) != num_classes or (freq <= 0).any():
        raise SystemExit(f"Comptes de pixels invalides dans {stats_path} : {freq}")
    freq /= freq.sum()
    w = 1.0 / np.sqrt(freq)
    return (w / w.mean()).tolist()


def save_atomic(obj, path):
    """Écrit dans un fichier temporaire puis renomme : jamais de checkpoint à moitié écrit."""
    tmp = path.with_name(path.name + ".tmp")
    torch.save(obj, tmp)
    os.replace(tmp, path)


def write_json(path, obj):
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def environment():
    env = {
        "python": platform.python_version(),
        "torch": torch.__version__,
        "smp": smp.__version__,
        "cuda": torch.version.cuda,
        "cudnn": torch.backends.cudnn.version() if torch.cuda.is_available() else None,
        "gpu": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
        "platform": platform.platform(),
    }
    return env


def sqlite_path():
    """Chemin du fichier SQLite : sqlite:///relatif ou sqlite:////absolu (SQLAlchemy)."""
    uri = mlflow.get_tracking_uri()
    prefix = "sqlite:///"
    return Path(uri[len(prefix) :]) if uri.startswith(prefix) else None


def sync(run_dir, sync_dir):
    """Copie le dossier du run et le store MLflow vers sync_dir (ex. Google Drive).

    Fichier par fichier via un nom temporaire, pour qu'une coupure pendant la copie ne
    laisse jamais un fichier partiel sous son vrai nom. Le .db est copié avec l'API de
    sauvegarde SQLite (copie cohérente même si la base est ouverte).
    """
    if not sync_dir:
        return
    sync_dir = Path(sync_dir)
    dest = sync_dir / "runs" / run_dir.name
    for f in run_dir.rglob("*"):
        if f.is_file() and not f.name.endswith(".tmp"):
            target = dest / f.relative_to(run_dir)
            target.parent.mkdir(parents=True, exist_ok=True)
            if (
                target.exists()
                and target.stat().st_size == f.stat().st_size
                and (target.stat().st_mtime >= f.stat().st_mtime)
            ):
                continue
            tmp = target.with_name(target.name + ".tmp")
            shutil.copyfile(f, tmp)
            os.replace(tmp, target)
    sync_mlflow(sync_dir)


def sync_mlflow(sync_dir):
    """Copie cohérente du store MLflow (SQLite + mlruns/) vers sync_dir."""
    sync_dir = Path(sync_dir)
    db = sqlite_path()
    if db is not None and db.exists():
        (sync_dir / "mlflow").mkdir(parents=True, exist_ok=True)
        tmp = sync_dir / "mlflow" / "mlflow.db.tmp"
        src_con, dst_con = sqlite3.connect(db), sqlite3.connect(tmp)
        with dst_con:
            src_con.backup(dst_con)
        src_con.close()
        dst_con.close()
        os.replace(tmp, sync_dir / "mlflow" / "mlflow.db")
    if Path("mlruns").is_dir():
        shutil.copytree("mlruns", sync_dir / "mlruns", dirs_exist_ok=True)


def prepare_run(args):
    """Nouveau run (dossier unique) ou reprise d'un run existant -> (cfg, run_dir, state)."""
    if args.resume:
        src = Path(args.resume)
        run_dir = Path(args.runs_root) / src.name
        if not run_dir.exists():  # session Colab neuve : on repart de la copie Drive
            shutil.copytree(src, run_dir)
            print(f"Run restauré depuis {src} -> {run_dir}")
        cfg = load_yaml(run_dir / "config.yaml")
        last = run_dir / "last.pt"
        if not last.exists():
            raise SystemExit(f"Pas de last.pt dans {run_dir} : rien à reprendre.")
        state = torch.load(last, map_location="cpu", weights_only=False)
        if state.get("finished"):
            raise SystemExit(
                f"Le run {run_dir.name} est déjà terminé : reprise refusée."
            )
        return cfg, run_dir, state

    cfg = copy.deepcopy(load_yaml(args.config))
    tcfg, overrides = cfg["train"], {}
    if args.smoke:
        tcfg["epochs"] = 1
        cfg["run_name"] += "_smoke"
        cfg["mlflow"]["experiment"] = "smoke-tests"
        cfg["data"]["limit"] = dict(SMOKE_LIMIT)
        overrides["smoke"] = True
    if args.epochs:
        tcfg["epochs"] = overrides["epochs"] = args.epochs
    if args.limit:
        cfg["data"]["limit"] = overrides["limit"] = {
            "train": args.limit,
            "val": args.limit,
        }
    if args.num_workers is not None:
        cfg["data"]["num_workers"] = overrides["num_workers"] = args.num_workers
    if args.image_size:
        cfg["data"]["image_size"] = overrides["image_size"] = args.image_size
    if args.no_pretrained:
        cfg["model"]["pretrained"] = overrides["pretrained"] = False
    if args.experiment:
        cfg["mlflow"]["experiment"] = overrides["experiment"] = args.experiment
    cfg["cli_overrides"] = overrides
    cfg["source_config"] = Path(args.config).as_posix()
    if tcfg["loss"] not in LOSSES:
        raise SystemExit(f"train.loss inconnue : {tcfg['loss']}")
    if tcfg["loss"] == "dice" and tcfg["class_weights"]:
        raise SystemExit(
            "class_weights ne s'applique qu'à la CE : mettre false pour 'dice'."
        )

    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    run_dir = Path(args.runs_root) / f"{cfg['run_name']}_{stamp}"
    run_dir.mkdir(parents=True, exist_ok=False)  # jamais de réutilisation d'un dossier
    (run_dir / "config.yaml").write_text(
        yaml.safe_dump(cfg, sort_keys=False, allow_unicode=True), encoding="utf-8"
    )
    return cfg, run_dir, None


def start_mlflow_run(cfg, state, run_dir):
    setup_mlflow()
    mlflow.set_experiment(cfg["mlflow"]["experiment"])
    if state and state.get("mlflow_run_id"):
        try:
            return mlflow.start_run(run_id=state["mlflow_run_id"]), True
        except Exception as e:  # store MLflow perdu : nouveau run, rattaché par un tag
            print(
                f"Run MLflow {state['mlflow_run_id']} introuvable ({e}) : nouveau run."
            )
            run = mlflow.start_run(run_name=run_dir.name)
            mlflow.set_tag("resumed_from_mlflow_run", state["mlflow_run_id"])
            return run, False
    return mlflow.start_run(run_name=run_dir.name), False


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", help="config d'expérience (nouveau run)")
    ap.add_argument(
        "--resume", help="dossier d'un run interrompu (local ou copie Drive)"
    )
    ap.add_argument("--runs-root", default="runs")
    ap.add_argument(
        "--sync-dir", help="copie du run + MLflow après chaque époque (Drive)"
    )
    ap.add_argument("--smoke", action="store_true", help="1 époque sur 64 / 32 images")
    ap.add_argument("--epochs", type=int)
    ap.add_argument("--limit", type=int, help="nb max d'images par split (tests)")
    ap.add_argument("--num-workers", type=int)
    ap.add_argument("--image-size", type=int, help="tests CPU uniquement")
    ap.add_argument("--no-pretrained", action="store_true", help="tests hors ligne")
    ap.add_argument("--experiment")
    ap.add_argument("--stop-after", type=int, help="tests : s'arrête après N époques")
    args = ap.parse_args(argv)
    if bool(args.config) == bool(args.resume):
        ap.error("donner --config (nouveau run) OU --resume (reprise)")

    cfg, run_dir, state = prepare_run(args)
    ds_cfg = load_yaml(cfg["data"]["dataset_config"])
    classes, tcfg, dcfg = ds_cfg["classes"], cfg["train"], cfg["data"]
    limit = dcfg.get("limit") or {}
    seed = cfg["seed"]
    set_seed(seed)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    size, manifest = dcfg["image_size"], dcfg["manifest"]
    train_ds = SegDataset(
        manifest, "train", size, augment=tcfg["augment"], limit=limit.get("train")
    )
    val_ds = SegDataset(manifest, "val", size, augment=False, limit=limit.get("val"))
    nw = dcfg["num_workers"]
    gen = torch.Generator()
    train_dl = DataLoader(
        train_ds,
        tcfg["batch_size"],
        shuffle=True,
        num_workers=nw,
        drop_last=True,
        generator=gen,
        worker_init_fn=seed_worker,
        pin_memory=device.type == "cuda",
    )
    val_dl = DataLoader(val_ds, tcfg["batch_size"], shuffle=False, num_workers=nw)
    if len(train_dl) == 0:
        raise SystemExit("batch_size > nombre d'images d'entraînement.")

    model = build_model(num_classes=len(classes), **cfg["model"]).to(device)
    weights = class_weights(manifest, len(classes)) if tcfg["class_weights"] else None
    w_t = torch.tensor(weights, dtype=torch.float32, device=device) if weights else None
    criterion = SegLoss(tcfg["loss"], w_t)
    opt = torch.optim.AdamW(
        model.parameters(), lr=tcfg["lr"], weight_decay=tcfg["weight_decay"]
    )
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=tcfg["epochs"])
    use_amp = tcfg["amp"] and device.type == "cuda"
    scaler = torch.amp.GradScaler("cuda", enabled=use_amp)

    start_epoch, best, best_epoch, bad, history = 1, -1.0, 0, 0, []
    if state:
        model.load_state_dict(state["model_state"])
        opt.load_state_dict(state["optimizer_state"])
        sched.load_state_dict(state["scheduler_state"])
        scaler.load_state_dict(state["scaler_state"])
        start_epoch = state["epoch"] + 1
        best, best_epoch, bad = state["best"], state["best_epoch"], state["bad"]
        history = state["history"]
        print(f"Reprise de {run_dir.name} à l'époque {start_epoch}/{tcfg['epochs']}")

    env = environment()
    write_json(run_dir / "env.json" if not state else run_dir / "env_resume.json", env)
    figs = run_dir / "figures"
    figs.mkdir(exist_ok=True)
    val_groups = val_ds.groups
    run, resumed = start_mlflow_run(cfg, state, run_dir)
    with run:
        if not resumed:
            mlflow.log_params(
                flatten({k: v for k, v in cfg.items() if k != "cli_overrides"})
            )
            mlflow.log_params(
                {
                    "cli_overrides": json.dumps(cfg.get("cli_overrides", {})),
                    "n_train": len(train_ds),
                    "n_val": len(val_ds),
                    "n_params": sum(p.numel() for p in model.parameters()),
                    "device": device.type,
                    "class_weights_values": json.dumps(weights),
                }
            )
            mlflow.set_tags(
                {
                    "git_commit": git_commit(),
                    "dvc_data_md5": dvc_data_md5(),
                    "run_dir": run_dir.name,
                    **{f"env.{k}": str(v) for k, v in env.items()},
                }
            )
            mlflow.log_artifact(str(run_dir / "config.yaml"), "config")
            mlflow.log_artifact(cfg["data"]["dataset_config"], "config")
        else:
            mlflow.set_tag(f"resumed_at_epoch_{start_epoch}", git_commit())

        status, t_run = "running", time.time()
        for epoch in range(start_epoch, tcfg["epochs"] + 1):
            t0 = time.time()
            gen.manual_seed(
                seed + epoch
            )  # ordre + augmentation reproductibles, même après reprise
            if nw == 0 and hasattr(train_ds.tf, "set_random_seed"):
                train_ds.tf.set_random_seed(seed + epoch)
            model.train()
            running, n_batches = 0.0, 0
            for x, y in tqdm(
                train_dl, desc=f"epoch {epoch}", leave=False, mininterval=10
            ):
                x = x.to(device, non_blocking=True)
                y = y.to(device, non_blocking=True)
                opt.zero_grad(set_to_none=True)
                with torch.autocast(device_type=device.type, enabled=use_amp):
                    logits = model(x)
                loss = criterion(logits, y)
                if not torch.isfinite(loss):
                    raise SystemExit(
                        f"Perte non finie à l'époque {epoch} : {loss.item()}"
                    )
                scaler.scale(loss).backward()
                scaler.step(opt)
                scaler.update()
                running += loss.item()
                n_batches += 1
            sched.step()
            t_train = time.time() - t0

            conf, by_group = run_eval(
                model, val_dl, device, len(classes), groups=val_groups
            )
            m = metrics_from_confusion(conf, classes)
            per_source = {
                g: metrics_from_confusion(c, classes)["miou_fg"]
                for g, c in by_group.items()
            }
            row = {
                "epoch": epoch,
                "train_loss": running / max(n_batches, 1),
                "val_miou_fg": m["miou_fg"],
                "val_dice_fg": m["dice_fg"],
                "val_per_source_miou_fg": per_source,
                "lr": sched.get_last_lr()[0],
                "time_train_s": t_train,
                "time_epoch_s": time.time() - t0,
            }
            history.append(row)
            log = {k: v for k, v in row.items() if isinstance(v, (int, float))}
            log.update(flat_metrics(m, "val_"))
            log.update(
                {f"val_src_miou_fg_{g}": v for g, v in per_source.items() if v == v}
            )
            if device.type == "cuda":
                log["gpu_max_mem_gb"] = torch.cuda.max_memory_allocated() / 1e9
            mlflow.log_metrics(log, step=epoch)
            print(
                f"epoch {epoch}/{tcfg['epochs']}: loss={row['train_loss']:.4f} "
                f"val_mIoU_fg={m['miou_fg']:.4f} ({row['time_epoch_s']:.0f} s)",
                flush=True,
            )

            # mIoU NaN (aucun défaut dans la validation réduite) : best.pt est quand même créé
            improved = m["miou_fg"] > best or not (run_dir / "best.pt").exists()
            if improved:
                best, best_epoch, bad = m["miou_fg"], epoch, 0
                save_atomic(
                    {
                        "model_state": model.state_dict(),
                        "cfg": cfg,
                        "ds_cfg": ds_cfg,
                        "epoch": epoch,
                        "val_miou_fg": best,
                        "mlflow_run_id": run.info.run_id,
                        "run_dir": run_dir.name,
                        "git_commit": git_commit(),
                        "dvc_data_md5": dvc_data_md5(),
                    },
                    run_dir / "best.pt",
                )
            else:
                bad += 1
            stop_early = bad >= tcfg["patience"]
            finished = stop_early or epoch == tcfg["epochs"]
            save_atomic(
                {
                    "model_state": model.state_dict(),
                    "optimizer_state": opt.state_dict(),
                    "scheduler_state": sched.state_dict(),
                    "scaler_state": scaler.state_dict(),
                    "epoch": epoch,
                    "best": best,
                    "best_epoch": best_epoch,
                    "bad": bad,
                    "history": history,
                    "mlflow_run_id": run.info.run_id,
                    "finished": finished,
                },
                run_dir / "last.pt",
            )
            write_json(run_dir / "history.json", history)
            sync(run_dir, args.sync_dir)
            if stop_early:
                print(f"Arrêt anticipé : {bad} époques sans amélioration.")
                status = "early_stopped"
                break
            if args.stop_after and epoch - start_epoch + 1 >= args.stop_after:
                print(f"Interruption volontaire après l'époque {epoch} (--stop-after).")
                return run_dir
        else:
            status = "completed"

        ckpt = torch.load(run_dir / "best.pt", map_location=device, weights_only=False)
        model.load_state_dict(ckpt["model_state"])
        mlflow.log_metrics({"best_val_miou_fg": best, "best_epoch": best_epoch})
        curves, grid = figs / "curves.png", figs / "val_grid.png"
        save_curves(history, curves)
        save_prediction_grid(
            model, val_ds, device, palette_from_cfg(ds_cfg), grid, n=min(8, len(val_ds))
        )
        for f in (curves, grid):
            mlflow.log_artifact(str(f), "figures")
        mlflow.log_artifact(str(run_dir / "history.json"), "history")
        mlflow.set_tag("status", status)
        summary = {
            "run_dir": run_dir.name,
            "status": status,
            "epochs_done": history[-1]["epoch"],
            "best_epoch": best_epoch,
            "best_val_miou_fg": best,
            "mlflow_run_id": run.info.run_id,
            "time_this_session_s": time.time() - t_run,
            "time_total_epochs_s": sum(h["time_epoch_s"] for h in history),
        }
        write_json(run_dir / "summary.json", summary)
        sync(run_dir, args.sync_dir)
        print(
            f"Run {run_dir.name} ({status}) | meilleur mIoU val : {best:.4f} (ép. {best_epoch})"
        )
    return run_dir


if __name__ == "__main__":
    main()
