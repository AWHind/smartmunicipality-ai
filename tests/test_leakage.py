from pathlib import Path

import pandas as pd
import pytest

from src.data import leakage

SOURCES = [
    "cnr-road-dataset",
    "crack500",
    "cracks-and-potholes-in-road",
    "edmcrack600",
    "gaps384",
    "pothole600",
]
NAMES = {
    "training": {
        "edmcrack600": ["010", "020"],
        "crack500": ["20160222_081000"],
        "cracks-and-potholes-in-road": ["1_RS_12_ab_100"],
    },
    "validation": {"edmcrack600": ["030"]},
    "testing": {
        "edmcrack600": [
            "012",
            "016",
        ],  # 012 : écart 2 -> signalé ; 016 : écart 4 -> non
        "crack500": ["20160222_081050", "20160222_081500", "IMG_0001"],
        "cracks-and-potholes-in-road": ["2_RS_12_ab_105", "3_RS_99_zz_100"],
        "gaps384": ["test_0001"],
    },
}


@pytest.fixture
def raw_tree(tmp_path):
    for split in ("training", "validation", "testing"):
        for src in SOURCES:
            for sub in ("images", "masks"):
                d = tmp_path / split / src / sub
                d.mkdir(parents=True)
                for n in NAMES[split].get(src, []):
                    (d / f"{n}.png").write_bytes(b"")
    return {
        "splits": {
            "train": str(tmp_path / "training"),
            "val": str(tmp_path / "validation"),
            "test": str(tmp_path / "testing"),
        },
        "sources": SOURCES,
        "layout": {"images_dir": "images", "masks_dir": "masks"},
    }


def test_rules(raw_tree):
    flags, summary = leakage.compute_flags(raw_tree)
    t = set(flags["test"]["image"])
    assert t == {
        "edmcrack600/012",
        "crack500/20160222_081050",
        "cracks-and-potholes-in-road/2_RS_12_ab_105",
    }
    assert summary["test"]["crack500_sans_horodatage_non_evaluables"] == 1
    assert summary["test"]["images"] == 8 and summary["test"]["faible_risque"] == 5
    assert flags["val"].empty  # 030 est à 10 numéros de 020


def test_confirmed_pairs_and_unknown(raw_tree):
    conf = pd.DataFrame([{"split": "test", "image": "gaps384/test_0001"}])
    flags, _ = leakage.compute_flags(raw_tree, conf)
    assert "gaps384/test_0001" in set(flags["test"]["image"])
    with pytest.raises(SystemExit):
        leakage.compute_flags(
            raw_tree, pd.DataFrame([{"split": "test", "image": "x/y"}])
        )


def test_write_once(tmp_path):
    p = Path(tmp_path) / "f.csv"
    leakage.write_once(p, "a\n")
    leakage.write_once(p, "a\n")  # identique : accepté
    with pytest.raises(SystemExit):
        leakage.write_once(p, "b\n")
