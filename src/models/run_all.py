"""Enchaîne les runs R1–R4 sur Colab : ne reprend QUE ce qui est incomplet.

Pour chaque configuration, d'après les copies de sauvegarde (<backup>/runs/) :
  terminé (summary.json présent)   -> ignoré ;
  interrompu (last.pt non terminé) -> repris (le plus récent) ;
  sinon                            -> nouveau run (nouveau dossier).
Un dossier ne compte pour une configuration que s'il a été créé depuis CE fichier de
config, sans option de test (cli_overrides vide) : tests de fumée, mesures de budget et
contrôles de reprise ne sont jamais confondus avec un vrai run. Aucun dossier existant
n'est supprimé ni réutilisé par un autre run.

Les runs sont lancés un par un, chacun dans un processus séparé (mémoire GPU libérée
entre deux runs). Avant chaque run, l'espace libre de la sauvegarde est vérifié.

Usage :
  python -m src.models.run_all --backup <Drive>/smartmunicipality-runs            # entraîner
  python -m src.models.run_all --backup <Drive>/smartmunicipality-runs --status   # état
  python -m src.models.run_all --backup <Drive>/smartmunicipality-runs --evaluate # test final
"""

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

import torch
import yaml

CONFIGS = {
    "R1": "configs/r1_unet_wce_dice.yaml",
    "R2": "configs/r2_deeplabv3plus_wce_dice.yaml",
    "R3": "configs/r3_unet_wce.yaml",
    "R4": "configs/r4_unet_dice.yaml",
}
COMPARISONS = {
    "r1_vs_r2": ["R1", "R2"],
    "loss_study": ["R1", "R3", "R4"],
}
LABELS = {
    "R1": "R1 U-Net/R34 WCE+Dice",
    "R2": "R2 DeepLabV3+/R50 WCE+Dice",
    "R3": "R3 U-Net/R34 WCE",
    "R4": "R4 U-Net/R34 Dice",
}
MIN_FREE_GB = 2.0


def run_dirs_for(config, runs_dir):
    """Dossiers de vrais runs (sans option de test) créés depuis ce fichier de config."""
    out = []
    for d in sorted(Path(runs_dir).glob("*")):
        cfg_file = d / "config.yaml"
        if not cfg_file.is_file():
            continue
        cfg = yaml.safe_load(cfg_file.read_text(encoding="utf-8"))
        if cfg.get("source_config") == config and not cfg.get("cli_overrides"):
            out.append(d)
    return out


def run_state(d):
    if (d / "summary.json").is_file():
        return "done"
    last = d / "last.pt"
    if last.is_file():
        st = torch.load(last, map_location="cpu", weights_only=False)
        return "done_no_summary" if st.get("finished") else "interrupted"
    return "empty"  # coupé avant la fin de la 1re époque : rien à reprendre


def plan(runs_dir):
    """-> {run_id: (action, dossier ou None, détail)} ; action : skip | resume | new."""
    out = {}
    for rid, config in CONFIGS.items():
        dirs = run_dirs_for(config, runs_dir)
        states = {d: run_state(d) for d in dirs}
        done = [d for d, s in states.items() if s == "done"]
        inter = [d for d, s in states.items() if s == "interrupted"]
        partial = [d for d, s in states.items() if s == "done_no_summary"]
        if done:
            out[rid] = ("skip", done[-1], f"terminé ({len(done)} run(s) terminé(s))")
        elif (
            partial
        ):  # dernière époque sauvegardée, résumé non écrit : rien à reprendre
            out[rid] = ("skip", partial[-1], "époques terminées, summary.json absent")
        elif inter:
            out[rid] = ("resume", inter[-1], f"interrompu ({len(inter)} dossier(s))")
        else:
            n_empty = sum(s == "empty" for s in states.values())
            out[rid] = (
                "new",
                None,
                f"aucun run exploitable ({n_empty} dossier(s) vide(s))",
            )
    return out


def free_gb(path):
    p = Path(path)
    while not p.exists():
        p = p.parent
    return shutil.disk_usage(p).free / 1e9


def print_status(backup):
    runs_dir = Path(backup) / "runs"
    for rid, (action, d, detail) in plan(runs_dir).items():
        line = f"{rid} | {action:6s} | {detail}"
        if d is not None:
            line += f" | {d.name}"
            s = d / "summary.json"
            if s.is_file():
                j = json.loads(s.read_text(encoding="utf-8"))
                line += (
                    f" | {j['status']} | best val mIoU_fg={j['best_val_miou_fg']:.4f}"
                    f" (ép. {j['best_epoch']}/{j['epochs_done']})"
                )
        print(line)


def train_all(backup, only=None, python=sys.executable):
    runs_dir = Path(backup) / "runs"
    for rid, config in CONFIGS.items():
        if only and rid not in only:
            continue
        action, d, detail = plan(runs_dir)[rid]
        print(f"=== {rid} ({config}) : {action} — {detail}", flush=True)
        if action == "skip":
            continue
        free = free_gb(backup)
        if free < MIN_FREE_GB:
            raise SystemExit(
                f"Espace insuffisant sur la sauvegarde ({free:.1f} Go) : arrêt."
            )
        if torch.cuda.is_available():
            free_b, total_b = torch.cuda.mem_get_info()
            print(
                f"GPU : {free_b / 1e9:.1f} / {total_b / 1e9:.1f} Go libres", flush=True
            )
        cmd = [python, "-m", "src.models.train", "--sync-dir", str(backup)]
        cmd += ["--resume", str(d)] if action == "resume" else ["--config", config]
        code = subprocess.call(cmd)
        if code != 0:
            raise SystemExit(
                f"{rid} : échec (code {code}). Les runs suivants ne sont pas lancés."
            )
    print_status(backup)


def evaluate_all(backup, python=sys.executable, reports="reports"):
    """Test final : uniquement si R1–R4 sont TOUS terminés. Rien n'est réévalué."""
    from src.models.train import sync_mlflow
    from src.utils.config import setup_mlflow

    runs_dir = Path(backup) / "runs"
    p = plan(runs_dir)
    missing = [rid for rid, (a, _, _) in p.items() if a != "skip"]
    if missing:
        raise SystemExit(
            f"Runs non terminés : {missing}. Pas d'évaluation sur le test."
        )
    if not Path(reports, "test_risk_flags.csv").is_file():  # produit AVANT le test
        raise SystemExit("reports/test_risk_flags.csv absent (src.data.leakage).")
    eval_dirs = {}
    for rid, (_, d, _) in p.items():
        out = Path(reports, "eval", d.name, "test")
        if not (out / "metrics.json").is_file():
            cmd = [python, "-m", "src.models.evaluate", "--run-dir", str(d)]
            cmd += ["--split", "test", "--final", "--mlflow"]
            if subprocess.call(cmd) != 0:
                raise SystemExit(f"Évaluation de {rid} en échec.")
        else:
            print(f"{rid} : déjà évalué sur le test ({out}) — non réévalué")
        eval_dirs[rid] = out
    for name, rids in COMPARISONS.items():
        if Path(reports, "comparison", name).exists():
            print(f"comparaison {name} : déjà faite — non refaite")
            continue
        cmd = [python, "-m", "src.models.compare", "--split", "test", "--name", name]
        cmd += ["--runs-root", str(runs_dir), "--qualitative", "--eval"]
        cmd += (
            [str(eval_dirs[r]) for r in rids] + ["--labels"] + [LABELS[r] for r in rids]
        )
        if subprocess.call(cmd) != 0:
            raise SystemExit(f"Comparaison {name} en échec.")
    no_summary = [
        rid for rid, (_, d, _) in p.items() if not (d / "summary.json").is_file()
    ]
    if no_summary:
        raise SystemExit(
            f"summary.json absent pour {no_summary} : sélection impossible."
        )
    selection = {
        rid: json.loads((d / "summary.json").read_text(encoding="utf-8"))[
            "best_val_miou_fg"
        ]
        for rid, (_, d, _) in p.items()
    }
    best = max(selection, key=selection.get)
    sel_path = Path(reports, "comparison", "selection_by_validation.json")
    if sel_path.exists():
        raise SystemExit(f"{sel_path} existe déjà : écrasement refusé.")
    sel_path.parent.mkdir(parents=True, exist_ok=True)
    sel_path.write_text(
        json.dumps(
            {
                "critere": "mIoU de validation (fond exclu) du checkpoint retenu",
                "val_miou_fg": selection,
                "meilleur_selon_validation": best,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    print(f"Meilleur run selon la VALIDATION : {best} ({selection[best]:.4f})")
    copy_missing(Path(reports), Path(backup) / "reports")
    setup_mlflow()
    sync_mlflow(backup)
    print(f"Rapports copiés dans {Path(backup) / 'reports'}")


def copy_missing(src, dst):
    """Copie les fichiers absents de dst ; n'écrase jamais un fichier existant."""
    n = 0
    for f in Path(src).rglob("*"):
        if f.is_file():
            t = Path(dst) / f.relative_to(src)
            if not t.exists():
                t.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(f, t)
                n += 1
    return n


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--backup", required=True, help="dossier de sauvegarde (Drive)")
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--evaluate", action="store_true")
    ap.add_argument("--only", nargs="+", choices=list(CONFIGS))
    args = ap.parse_args(argv)
    if args.status:
        print_status(args.backup)
    elif args.evaluate:
        evaluate_all(args.backup)
    else:
        train_all(args.backup, only=args.only)


if __name__ == "__main__":
    main()
