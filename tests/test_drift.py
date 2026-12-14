"""Tests du drift : journaux et distributions SIMULÉS, moteur factice, aucun modèle réel."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from PIL import Image

from src.monitoring import drift

VERSION = "R1-fp32-test"


def _event(rng, i, brightness=120, ratio=0.03, version=VERSION):
    """Même structure que l'événement ``prediction`` de l'API."""
    crack = bool(rng.random() < 0.8)
    classes = {
        "background": {"pixel_ratio": 0.9, "mean_confidence": 0.9, "regions": 0},
        "crack": {
            "pixel_ratio": float(rng.gamma(2, ratio / 2)) if crack else 0.0,
            "mean_confidence": float(rng.uniform(0.7, 0.95)) if crack else 0.0,
            "regions": int(rng.integers(1, 6)) if crack else 0,
        },
    }
    return {
        "timestamp": f"2026-12-14T{i // 60:02d}:{i % 60:02d}:00.000+00:00",
        "event": "prediction",
        "model_version": version,
        "image_width": int(rng.choice([640, 1280])),
        "image_height": 480,
        "brightness": float(rng.normal(brightness, 20)),
        "contrast": float(rng.normal(40, 8)),
        "classes": classes,
    }


def _frame(n, seed, **kwargs):
    rng = np.random.default_rng(seed)
    return pd.DataFrame([drift.features(_event(rng, i, **kwargs)) for i in range(n)])


def _log(tmp_path, events):
    path = tmp_path / "api.log"
    lines = ["INFO:     Started server process", json.dumps({"event": "error"}), "12"]
    lines += [json.dumps(e) for e in events]
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def test_log_reading_keeps_only_predictions(tmp_path):
    rng = np.random.default_rng(0)
    rows = drift.read_log(_log(tmp_path, [_event(rng, i) for i in range(5)]))
    assert len(rows) == 5
    assert set(drift.DATA) <= set(rows)
    assert not [c for c in rows if "background" in c]


def test_absent_class_has_no_confidence():
    rows = _frame(100, seed=1)
    absent = rows["crack_pixel_ratio"] == 0
    assert absent.any() and rows.loc[absent, "crack_confidence"].isna().all()
    assert rows.loc[~absent, "crack_confidence"].notna().all()


def test_same_distribution_is_stable():
    """Fausses alertes : 40 fenêtres tirées de la même distribution que la référence."""
    reference = _frame(500, seed=2)
    for seed in range(100, 140):
        report = drift.detect(reference, _frame(200, seed=seed))
        assert report["data_drift"]["status"] == "stable"
        assert report["prediction_drift"]["status"] == "stable"


def test_prediction_drift_is_separate_from_data_drift():
    current = _frame(200, seed=4, ratio=0.12)
    current["crack_confidence"] -= 0.2
    report = drift.detect(_frame(500, seed=2), current)
    assert report["prediction_drift"]["status"] == "drift"
    assert report["data_drift"]["status"] == "stable"


def test_data_drift_needs_half_of_the_measures():
    """Une seule mesure sur quatre : avertissement (cas d'images surexposées) ; deux : drift."""
    reference, current = _frame(500, seed=2), _frame(200, seed=5, brightness=60)
    report = drift.detect(reference, current)["data_drift"]
    assert report["measures"]["brightness"]["status"] == "drift"
    assert (report["status"], report["drift_share"]) == ("warning", 0.25)
    current["contrast"] *= 0.5
    assert drift.detect(reference, current)["data_drift"]["status"] == "drift"


def test_only_the_latest_predictions_count():
    reference = _frame(500, seed=2)
    old = _frame(200, seed=6, brightness=60)
    old["timestamp"] = "2026-12-13T00:00:00.000+00:00"
    current = pd.concat([_frame(200, seed=7), old])  # ordre du journal sans importance
    report = drift.detect(reference, current)
    assert report["predictions"] == 200
    assert report["data_drift"]["measures"]["brightness"]["status"] == "stable"


@pytest.mark.parametrize("n", [0, drift.MIN_SAMPLES - 1])
def test_no_conclusion_without_enough_predictions(n):
    report = drift.detect(_frame(500, seed=2), _frame(n, seed=8, brightness=10))
    assert report["data_drift"]["status"] == "insufficient_data"
    assert report["prediction_drift"]["status"] == "insufficient_data"


def test_other_model_versions_are_excluded():
    other = _frame(300, seed=9, brightness=10, version="R2-fp32-test")
    report = drift.detect(_frame(500, seed=2), other)
    assert report["other_model_predictions"] == 300
    assert report["data_drift"]["status"] == "insufficient_data"
    mixed = pd.concat([_frame(500, seed=2), other])
    with pytest.raises(ValueError, match="un seul modèle"):
        drift.detect(mixed, other)


def test_command_line_report(tmp_path, monkeypatch, capsys):
    reference, out = tmp_path / "reference.csv", tmp_path / "new" / "report.json"
    _frame(500, seed=2).drop(columns="timestamp").to_csv(reference, index=False)
    rng = np.random.default_rng(10)
    log = _log(tmp_path, [_event(rng, i) for i in range(60)])
    argv = ["drift", "--log", str(log), "--reference", str(reference)]
    monkeypatch.setattr("sys.argv", [*argv, "--out", str(out)])
    drift.main()
    report = json.loads(out.read_text(encoding="utf-8"))
    assert report["predictions"] == 60 and "stable" in capsys.readouterr().out


def test_reference_uses_the_api_measures(tmp_path):
    """Vrai code de l'API, moteur factice : la référence a les colonnes de la production."""
    # dépendances de l'API (backend/requirements.txt), absentes d'un environnement ML seul
    pytest.importorskip("backend.app.main", exc_type=ImportError)
    from backend.app.inference import PredictionResult, class_statistics
    from backend.app.monitoring import logger
    from src.monitoring.reference import build

    classes = ["background", "crack", "pothole"]

    class Engine:
        def predict_array(self, rgb):
            mask = np.zeros(rgb.shape[:2], np.uint8)
            mask[:8] = 1
            stats = class_statistics(
                mask, mask, np.full((3, *mask.shape), 0.9), classes
            )
            info = {"model_id": "R1", "variant": "fp32", "onnx_sha256": "ab" * 32}
            return PredictionResult(
                image_width=rgb.shape[1],
                image_height=rgb.shape[0],
                mask=mask,
                class_stats=stats,
                regions=[],
                timing_ms={"total_ms": 1.0},
                model=info,
            )

    paths = []
    for i in range(3):
        paths.append(tmp_path / f"nom-prive-{i}.png")
        Image.new("RGB", (64, 32), (100 + i,) * 3).save(paths[-1])
    handlers = list(logger.handlers)
    rows = build(paths, Engine())
    assert rows["brightness"].tolist() == [100, 101, 102]
    assert (rows["crack_pixel_ratio"] == 0.25).all()
    assert rows["pothole_confidence"].isna().all()
    assert set(drift.DATA) < set(rows) and "nom-prive" not in rows.to_csv()
    assert handlers == [] or logger.handlers == handlers


def test_demonstration_log_still_shows_a_drift():
    """Journal fourni avec docs/09 : le drift annoncé doit rester détecté, sans donnée privée."""
    folder = Path(__file__).resolve().parents[1] / "monitoring/drift"
    current = drift.read_log(folder / "exemple_journal.jsonl")
    report = drift.detect(pd.read_csv(folder / "reference.csv"), current)
    assert report["predictions"] == 120
    assert report["data_drift"]["status"] == "drift"
    events = (folder / "exemple_journal.jsonl").read_text(encoding="utf-8")
    assert not any(x in events for x in ("request_id", "filename", ".jpg", ".png"))
