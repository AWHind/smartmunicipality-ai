"""Stage DVC « evaluate » : métriques du checkpoint sur la VALIDATION, jamais sur le test.

Appelle src/models/evaluate.py (sans MLflow) dans un dossier temporaire, puis ne garde que
les valeurs stables d'une exécution à l'autre (ni date, ni latence, ni commit).
"""

import argparse
import json
import math
import tempfile
from pathlib import Path

from src.pipeline import check_output, load_verified_checkpoint, write_json
from src.utils.config import load_yaml

SPLIT = "val"  # en dur : le test final est à usage unique (src/models/test.py)
KEPT = (
    "split",
    "model",
    "image_size",
    "checkpoint_sha256",
    "best_epoch",
    "val_miou_fg_at_selection",
    "global",
    "by_source",
)


def stable(value):
    """Retire les matrices de confusion et remplace NaN (classe absente) par null."""
    if isinstance(value, dict):
        return {k: stable(v) for k, v in value.items() if k != "confusion"}
    return None if isinstance(value, float) and math.isnan(value) else value


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--params", default="params.yaml")
    ap.add_argument("--checkpoint", default="models/pipeline/best.pt")
    ap.add_argument("--out", default="reports/pipeline/metrics.json")
    args = ap.parse_args(argv)

    out, params = check_output(args.out), load_yaml(args.params)
    sha, _ = load_verified_checkpoint(args.checkpoint, params)

    from src.models import evaluate

    with tempfile.TemporaryDirectory(prefix="dvc_eval_") as tmp:
        folder = evaluate.main(
            ["--checkpoint", args.checkpoint, "--split", SPLIT, "--latency-n", "1"]
            + ["--manifest", params["data"]["manifest"], "--out-root", tmp]
        )
        report = json.loads((Path(folder) / "metrics.json").read_text(encoding="utf-8"))
    if report["split"] != SPLIT or report["checkpoint_sha256"] != sha:
        raise SystemExit("Rapport d'évaluation inattendu : arrêt.")
    write_json(out, {k: stable(report[k]) for k in KEPT})
    print(f"{out} : mIoU_fg validation = {report['global']['miou_fg']:.4f}")


if __name__ == "__main__":
    main()
