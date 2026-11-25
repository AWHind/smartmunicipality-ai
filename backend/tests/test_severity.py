"""Sévérité suggérée (règle explicable r1-heuristic-1) : seuils, confiance, intégration API.

La suggestion n'est jamais enregistrée : la sévérité validée reste manuelle.
"""

import pytest
from fastapi.testclient import TestClient

from backend.app.db import Persistence, PersistenceSettings
from backend.app.main import create_app
from backend.app.severity import RULE_VERSION, factors_from, suggest_severity
from test_auth import A
from test_inspections import PersistFakeEngine
from test_p3 import auth, jpeg


def f(**kw):
    base = {
        "pothole_pixel_ratio": 0.0,
        "crack_pixel_ratio": 0.0,
        "pothole_regions": 0,
        "crack_regions": 0,
        "largest_pothole_area_ratio": 0.0,
        "mean_region_confidence": 0.9,
    }
    return {**base, **kw}


@pytest.mark.parametrize(
    "factors, level",
    [
        (f(), None),
        (f(crack_regions=2, crack_pixel_ratio=0.005), "low"),
        (f(crack_regions=2, crack_pixel_ratio=0.0199), "low"),
        (f(crack_regions=2, crack_pixel_ratio=0.02), "medium"),
        (
            f(
                pothole_regions=1,
                pothole_pixel_ratio=0.001,
                largest_pothole_area_ratio=0.001,
            ),
            "medium",
        ),
        (
            f(
                pothole_regions=1,
                pothole_pixel_ratio=0.0099,
                largest_pothole_area_ratio=0.009,
            ),
            "medium",
        ),
        (
            f(
                pothole_regions=1,
                pothole_pixel_ratio=0.01,
                largest_pothole_area_ratio=0.01,
            ),
            "high",
        ),
        (
            f(
                pothole_regions=3,
                pothole_pixel_ratio=0.002,
                largest_pothole_area_ratio=0.001,
            ),
            "high",
        ),
        (f(crack_regions=9, crack_pixel_ratio=0.08), "high"),
        (
            f(
                pothole_regions=1,
                pothole_pixel_ratio=0.05,
                largest_pothole_area_ratio=0.02,
            ),
            "critical",
        ),
        (
            f(
                pothole_regions=1,
                pothole_pixel_ratio=0.03,
                largest_pothole_area_ratio=0.03,
            ),
            "critical",
        ),
    ],
)
def test_rule_thresholds(factors, level):
    s = suggest_severity(factors)
    assert s["level"] == level and s["rule_version"] == RULE_VERSION
    assert s["reasons"] and all(isinstance(r, str) and r for r in s["reasons"])
    assert s["factors"]["pothole_pixel_ratio"] == factors["pothole_pixel_ratio"]


def test_low_confidence_lowers_one_level_but_never_below_low():
    high = f(
        pothole_regions=1,
        pothole_pixel_ratio=0.02,
        largest_pothole_area_ratio=0.01,
        mean_region_confidence=0.4,
    )
    s = suggest_severity(high)
    assert s["level"] == "medium" and "confidence" in s["reasons"][-1]
    low = suggest_severity(
        f(crack_regions=1, crack_pixel_ratio=0.001, mean_region_confidence=0.3)
    )
    assert low["level"] == "low"


def test_factors_come_only_from_model_outputs():
    stats = [
        {"class_name": "background", "pixel_ratio": 0.9},
        {"class_name": "crack", "pixel_ratio": 0.04},
        {"class_name": "pothole", "pixel_ratio": 0.06},
    ]
    regions = [
        {"class_name": "pothole", "confidence": 0.8, "area_ratio": 0.05},
        {"class_name": "crack", "confidence": 0.6, "area_ratio": 0.01},
    ]
    got = factors_from(stats, regions)
    assert got == {
        "pothole_pixel_ratio": 0.06,
        "crack_pixel_ratio": 0.04,
        "pothole_regions": 1,
        "crack_regions": 1,
        "largest_pothole_area_ratio": 0.05,
        "mean_region_confidence": pytest.approx(0.7),
    }
    assert factors_from([], [])["mean_region_confidence"] is None


# ----------------------------------------------------------------------------- API
@pytest.fixture
def client(tmp_path):
    p = Persistence(
        PersistenceSettings(
            f"sqlite:///{(tmp_path / 's.db').as_posix()}", tmp_path / "s"
        )
    )
    with TestClient(
        create_app(engine=PersistFakeEngine(), persistence=p, auth=auth())
    ) as c:
        yield c
    p.dispose()


def test_suggestion_is_consistent_and_never_stored_as_validated(client):
    created = client.post(
        "/inspections",
        files={"file": ("a.jpg", jpeg(90), "image/jpeg")},
        data={"task": "road"},
        headers=A,
    ).json()
    sug = created["suggested_severity_detail"]
    assert sug["rule_version"] == RULE_VERSION and sug["level"] in (
        "low",
        "medium",
        "high",
        "critical",
    )
    assert created["suggested_severity"] == sug["level"]
    assert (
        created["severity"] is None and created["severity_source"] is None
    )  # rien de validé
    listed = client.get("/inspections", headers=A).json()["items"][0]
    assert listed["suggested_severity"] == sug["level"]
    stats = client.get("/inspections/stats", headers=A).json()
    assert stats["suggested_severity_counts"][sug["level"]] == 1
    assert stats["severity_counts"]["unset"] == 1
    # l'utilisateur garde la main : une sévérité manuelle différente est acceptée
    other = "low" if sug["level"] != "low" else "critical"
    patched = client.patch(
        f"/inspections/{created['id']}", json={"severity": other}, headers=A
    ).json()
    assert patched["severity"] == other and patched["severity_source"] == "manual"
    assert patched["suggested_severity"] == sug["level"]  # la suggestion ne change pas
