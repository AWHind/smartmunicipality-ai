"""Stage DVC « export_onnx » : export FP32, correction de forme et parité sur la validation.

Enchaîne src/models/export_onnx.py et src/models/onnx_fix_output_shape.py dans un dossier
temporaire (tous les chemins sont passés explicitement : leurs valeurs par défaut visent
models/onnx/, utilisé par l'API), puis copie le modèle vers models/pipeline/.
"""

import argparse
import json
import tempfile
from pathlib import Path

from src.pipeline import (
    check_output,
    load_verified_checkpoint,
    publish,
    sha256,
    write_json,
)
from src.utils.config import load_yaml


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--params", default="params.yaml")
    ap.add_argument("--checkpoint", default="models/pipeline/best.pt")
    ap.add_argument("--out", default="models/pipeline/model.onnx")
    ap.add_argument("--report", default="reports/pipeline/parity.json")
    args = ap.parse_args(argv)

    out, report = check_output(args.out), check_output(args.report)
    params = load_yaml(args.params)
    sha, _ = load_verified_checkpoint(args.checkpoint, params)
    manifest = params["data"]["manifest"]

    from src.models import export_onnx, onnx_fix_output_shape

    with tempfile.TemporaryDirectory(
        prefix="dvc_onnx_", ignore_cleanup_errors=True
    ) as name:
        tmp = Path(name)
        raw, fixed = tmp / "onnx" / "raw.onnx", tmp / "onnx" / "fixed.onnx"
        # Mesure de latence réduite au minimum : le benchmark officiel est benchmark.py.
        export_onnx.main(
            ["--checkpoint", args.checkpoint, "--sha256", sha, "--model-id", "pipeline"]
            + ["--onnx-name", "raw", "--out-dir", str(raw.parent)]
            + ["--report-dir", str(tmp / "export"), "--manifest", manifest]
            + ["--bench-n", "2", "--warmup", "0"]
        )
        onnx_fix_output_shape.main(
            ["--src", str(raw), "--sha256", sha256(raw)]
            + ["--src-meta", str(raw.parent / "pipeline_onnx_metadata.json")]
            + ["--dst", str(fixed), "--dst-meta", str(tmp / "onnx" / "fixed.json")]
            + ["--report-dir", str(tmp / "shapefix"), "--manifest", manifest]
        )
        parity = json.loads(
            (tmp / "shapefix" / "parity_metrics.json").read_text(encoding="utf-8")
        )
        if not parity["verdict"]["overall"] or parity["test_split_accessed"]:
            raise SystemExit(f"Parité non conforme : {parity['verdict']}")
        onnx_sha = sha256(fixed)
        publish(fixed, out)
    # Ni date ni chemin temporaire : le rapport reste comparable d'une exécution à l'autre.
    write_json(
        report,
        {
            "checkpoint_sha256": sha,
            "onnx_sha256": onnx_sha,
            "output_shape": parity["declared_output_after"],
            "tolerances": parity["tolerances"],
            "validation": parity["validation_aggregate"],
            "verdict": parity["verdict"],
        },
    )
    print(f"{out} (SHA256 {onnx_sha}) : parité conforme")


if __name__ == "__main__":
    main()
