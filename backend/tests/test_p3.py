"""Tests P3 : position GPS EXIF (réelle uniquement), statistiques, tendances, positions,
isolation par utilisateur, compatibilité d'une base version 2 et migration 2 -> 3.

Base SQLite et stockage temporaires ; jetons signés par une clé de test (voir test_auth.py).
Les seules images réelles lues sont deux images du split VALIDATION (lecture EXIF seulement).
"""

import hashlib
import io
import sqlite3
from datetime import datetime, timedelta, timezone

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image as PILImage
from sqlalchemy import create_engine, inspect

from backend.app.auth import Authenticator, SupabaseJWTVerifier
from backend.app.config import REPO_ROOT
from backend.app.db import Persistence, PersistenceSettings
from backend.app.gps import read_exif_gps
from backend.app.inspections import _bucket_start, compute_trends
from backend.app.main import create_app
from backend.app.db_models import SCHEMA_VERSION
from backend.app.migrate import detect_version, migrate
from test_auth import A, B, KEY, SETTINGS, StaticKeys, USER_A, token
from test_inference import MANIFEST, validation_rows
from test_inspections import PersistFakeEngine


def jpeg(value=100, gps=None, size=(80, 60)):
    """JPEG synthétique, avec bloc GPS EXIF optionnel {ref_lat, lat, ref_lon, lon}."""
    img = PILImage.fromarray(np.full((size[1], size[0], 3), value, np.uint8))
    buf = io.BytesIO()
    if gps is None:
        img.save(buf, "JPEG")
    else:
        exif = PILImage.Exif()
        exif.get_ifd(0x8825).update(gps)
        img.save(buf, "JPEG", exif=exif)
    return buf.getvalue()


PARIS = {1: "N", 2: (48.0, 51.0, 30.0), 3: "E", 4: (2.0, 17.0, 40.0)}
RIO = {1: "S", 2: (22.0, 54.0, 0.0), 3: "W", 4: (43.0, 12.0, 0.0)}


# ----------------------------------------------------------------------------- lecture GPS
def test_read_exif_gps_converts_dms_and_hemispheres():
    assert read_exif_gps(jpeg(gps=PARIS)) == pytest.approx(
        (48.8583333, 2.2944444), abs=1e-6
    )
    assert read_exif_gps(jpeg(gps=RIO)) == pytest.approx((-22.9, -43.2), abs=1e-6)


@pytest.mark.parametrize(
    "gps",
    [
        None,
        {2: (48.0, 51.0, 30.0), 4: (2.0, 17.0, 40.0)},  # sans références N/S E/O
        {1: "N", 2: (0.0, 0.0, 0.0), 3: "E", 4: (0.0, 0.0, 0.0)},  # (0, 0) = pas de fix
        {1: "X", 2: (48.0, 51.0, 30.0), 3: "E", 4: (2.0, 17.0, 40.0)},
        {1: "N", 2: (95.0, 0.0, 0.0), 3: "E", 4: (2.0, 0.0, 0.0)},  # hors bornes
    ],
)
def test_read_exif_gps_returns_none_when_absent_or_invalid(gps):
    assert read_exif_gps(jpeg(gps=gps)) is None


def test_read_exif_gps_ignores_non_images():
    assert read_exif_gps(b"not an image") is None
    buf = io.BytesIO()
    PILImage.new("RGB", (4, 4)).save(buf, "PNG")
    assert read_exif_gps(buf.getvalue()) is None


@pytest.mark.skipif(not MANIFEST.is_file(), reason="données absentes")
def test_real_validation_photos_with_gps_are_read():
    """Deux images crack500 du split validation portent un GPS EXIF (lecture seule)."""
    rows = [r for r in validation_rows() if r["source"] == "crack500"]
    assert rows and all(r["split"] == "val" for r in rows)
    found = [read_exif_gps((REPO_ROOT / r["image"]).read_bytes()) for r in rows]
    assert all(f is not None for f in found)
    assert all(-90 <= lat <= 90 and -180 <= lon <= 180 for lat, lon in found)


# ----------------------------------------------------------------------------- fixtures
@pytest.fixture
def persistence(tmp_path):
    p = Persistence(
        PersistenceSettings(
            f"sqlite:///{(tmp_path / 'p3.db').as_posix()}", tmp_path / "s"
        )
    )
    yield p
    p.dispose()


def auth():
    return Authenticator(
        SETTINGS, verifier=SupabaseJWTVerifier(SETTINGS, StaticKeys(KEY))
    )


@pytest.fixture
def client(persistence):
    with TestClient(
        create_app(engine=PersistFakeEngine(), persistence=persistence, auth=auth())
    ) as c:
        yield c


def post(client, data, headers=A, store_gps=None, name="photo.jpg"):
    form = {"task": "road"}
    if store_gps is not None:
        form["store_gps"] = "true" if store_gps else "false"
    return client.post(
        "/inspections",
        files={"file": (name, data, "image/jpeg")},
        data=form,
        headers=headers,
    )


# ----------------------------------------------------------------------------- store_gps
def test_gps_is_stored_only_when_requested_and_present(client):
    stored = post(client, jpeg(10, PARIS), store_gps=True).json()
    assert stored["gps_status"] == "stored" and stored["has_location"] is True
    assert stored["location"]["source"] == "exif"
    assert stored["location"]["latitude"] == pytest.approx(48.8583333, abs=1e-6)

    not_requested = post(client, jpeg(20, PARIS)).json()  # défaut : store_gps = false
    assert not_requested["gps_status"] == "not_requested"
    assert not_requested["location"] is None and not_requested["has_location"] is False

    absent = post(client, jpeg(30), store_gps=True).json()
    assert absent["gps_status"] == "not_in_image" and absent["location"] is None

    again = post(
        client, jpeg(20, PARIS), store_gps=True
    ).json()  # même image : inchangée
    assert again["deduplicated"] is True and again["gps_status"] == "existing"
    assert again["location"] is None

    detail = client.get(f"/inspections/{stored['id']}", headers=A).json()
    assert detail["location"] == stored["location"]
    items = {i["id"]: i for i in client.get("/inspections", headers=A).json()["items"]}
    assert (
        items[stored["id"]]["has_location"] and not items[absent["id"]]["has_location"]
    )
    located = client.get(
        "/inspections", params={"has_location": True}, headers=A
    ).json()
    assert [i["id"] for i in located["items"]] == [stored["id"]]
    unlocated = client.get(
        "/inspections", params={"has_location": False}, headers=A
    ).json()
    assert {i["id"] for i in unlocated["items"]} == {not_requested["id"], absent["id"]}


def test_locations_endpoint_returns_only_real_points_of_the_caller(client):
    a = post(client, jpeg(10, PARIS), store_gps=True).json()
    post(client, jpeg(11), store_gps=True)
    b = post(client, jpeg(12, RIO), headers=B, store_gps=True).json()

    la = client.get("/inspections/locations", headers=A).json()
    assert la["location_storage"] is True and la["reason"] is None
    assert la["total_inspections"] == 2 and la["located_inspections"] == 1
    assert [p["inspection_id"] for p in la["points"]] == [a["id"]]
    assert la["points"][0]["regions_by_class"] == {"crack": 1, "pothole": 1}

    lb = client.get("/inspections/locations", headers=B).json()
    assert [p["inspection_id"] for p in lb["points"]] == [b["id"]]
    assert lb["points"][0]["latitude"] == pytest.approx(-22.9, abs=1e-6)


# ----------------------------------------------------------------------------- stats
def test_stats_are_exact_and_isolated(client):
    ids = [post(client, jpeg(v)).json()["id"] for v in (40, 41, 42)]
    post(client, jpeg(40))  # doublon : ni nouvelle inspection, ni nouvelle image
    client.patch(
        f"/inspections/{ids[0]}",
        json={"status": "confirmed", "severity": "high"},
        headers=A,
    )
    client.patch(f"/inspections/{ids[1]}", json={"status": "false_positive"}, headers=A)

    s = client.get("/inspections/stats", headers=A).json()
    assert s["total_inspections"] == 3 and s["distinct_images"] == 3
    assert s["inspections_with_regions"] == 3 and s["regions_total"] == 6
    assert s["regions_by_class"] == {"crack": 3, "pothole": 3}
    assert s["inspections_by_class"] == {"crack": 3, "pothole": 3}
    assert s["status_counts"] == {
        "new": 1,
        "in_review": 0,
        "confirmed": 1,
        "false_positive": 1,
        "assigned": 0,
        "resolved": 0,
    }
    assert s["severity_counts"] == {
        "low": 0,
        "medium": 0,
        "high": 1,
        "critical": 0,
        "unset": 2,
    }
    assert s["inference_ms"] == {
        "count": 3,
        "mean": 2.0,
        "median": 2.0,
        "p95": 2.0,
        "min": 2.0,
        "max": 2.0,
    }
    assert s["location_storage"] is True and s["located_inspections"] == 0
    assert s["first_inspection_at"] <= s["last_inspection_at"]

    empty = client.get("/inspections/stats", headers=B).json()
    assert empty["total_inspections"] == 0 and empty["inference_ms"] is None
    assert empty["regions_by_class"] == {"crack": 0, "pothole": 0}
    assert empty["first_inspection_at"] is None


# ----------------------------------------------------------------------------- trends
def test_trends_count_today_and_include_empty_periods(client):
    for v in (50, 51):
        post(client, jpeg(v))
    post(client, jpeg(52), headers=B)
    day = client.get("/inspections/trends", headers=A).json()
    assert (
        day["bucket"] == "day" and day["timezone"] == "UTC" and len(day["points"]) == 14
    )
    assert [p["inspections"] for p in day["points"]][:-1] == [0] * 13
    today = day["points"][-1]
    assert today["inspections"] == 2 and today["regions"] == 4
    assert today["regions_by_class"] == {"crack": 2, "pothole": 2}
    for bucket, n in (("week", 8), ("month", 6)):
        t = client.get(
            "/inspections/trends", params={"bucket": bucket, "periods": n}, headers=A
        ).json()
        assert len(t["points"]) == n and t["points"][-1]["inspections"] == 2
        starts = [datetime.fromisoformat(p["start"]) for p in t["points"]]
        assert starts == sorted(starts) and len(set(starts)) == n


def test_bucket_boundaries():
    t = datetime(2026, 3, 4, 15, 30, tzinfo=timezone.utc)  # mercredi
    assert _bucket_start(t, "day") == datetime(2026, 3, 4, tzinfo=timezone.utc)
    assert _bucket_start(t, "week") == datetime(2026, 3, 2, tzinfo=timezone.utc)
    assert _bucket_start(t, "month") == datetime(2026, 3, 1, tzinfo=timezone.utc)


def test_trends_place_records_in_the_right_period(persistence, client):
    post(client, jpeg(60))
    from backend.app.db_models import Inspection

    with persistence.sessions() as s:
        ins = s.query(Inspection).one()
        ins.created_at = datetime.now(timezone.utc) - timedelta(days=40)
        s.commit()
        res = compute_trends(s, USER_A, "month", 3, ["crack", "pothole"])
    assert [p["inspections"] for p in res["points"]].count(1) == 1
    assert res["points"][-1]["inspections"] == 0


@pytest.mark.parametrize(
    "params", [{"bucket": "year"}, {"periods": 0}, {"periods": 367}, {"periods": "x"}]
)
def test_trends_validate_parameters(client, params):
    r = client.get("/inspections/trends", params=params, headers=A)
    assert r.status_code == 422 and r.json()["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize(
    "path", ["/inspections/stats", "/inspections/trends", "/inspections/locations"]
)
def test_new_routes_require_authentication(client, path):
    r = client.get(path)
    assert r.status_code == 401 and r.json()["code"] == "UNAUTHORIZED"
    bad = client.get(path, headers={"Authorization": f"Bearer {token(exp_in=-120)}"})
    assert bad.status_code == 401


def test_aggregate_routes_are_not_taken_as_inspection_ids(client):
    for path in ("/inspections/stats", "/inspections/trends", "/inspections/locations"):
        assert client.get(path, headers=A).status_code == 200
    assert (
        client.get("/inspections/12345", headers=A).json()["code"]
        == "INSPECTION_NOT_FOUND"
    )


# ----------------------------------------------------------------------------- base version 2
def make_v2_db(tmp_path):
    """Base au schéma version 2 exact (= schéma courant sans les tables additives v3 et v4)."""
    url = f"sqlite:///{(tmp_path / 'v2.db').as_posix()}"
    Persistence(PersistenceSettings(url, tmp_path / "s2")).init().dispose()
    con = sqlite3.connect(tmp_path / "v2.db")
    for table in ("inspection_assignments", "teams", "inspection_locations"):
        con.execute(f"DROP TABLE {table}")
    con.execute("UPDATE schema_version SET version = 2")
    con.commit()
    con.close()
    return tmp_path / "v2.db", url


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_v2_database_works_without_any_schema_change(tmp_path):
    db, url = make_v2_db(tmp_path)
    before = sha(db)
    persistence = Persistence(PersistenceSettings(url, tmp_path / "s2"))
    app = create_app(engine=PersistFakeEngine(), persistence=persistence, auth=auth())
    with TestClient(app) as c:
        assert sha(db) == before  # démarrage : aucune écriture
        assert (
            "inspection_locations" not in inspect(persistence.engine).get_table_names()
        )
        created = post(c, jpeg(70, PARIS), store_gps=True).json()
        assert (
            created["gps_status"] == "storage_unavailable"
            and created["location"] is None
        )
        stats = c.get("/inspections/stats", headers=A).json()
        assert stats["total_inspections"] == 1 and stats["location_storage"] is False
        assert stats["located_inspections"] is None
        loc = c.get("/inspections/locations", headers=A).json()
        assert loc["location_storage"] is False and loc["points"] == []
        assert "migrate" in loc["reason"]
        assert (
            c.get("/inspections", params={"has_location": True}, headers=A).json()[
                "total"
            ]
            == 0
        )
        assert (
            c.get("/inspections", params={"has_location": False}, headers=A).json()[
                "total"
            ]
            == 1
        )
        assert c.get("/inspections/trends", headers=A).status_code == 200
    persistence.dispose()
    assert "inspection_locations" not in inspect(create_engine(url)).get_table_names()


def test_migration_2_to_3_is_additive(tmp_path):
    db, url = make_v2_db(tmp_path)
    persistence = Persistence(PersistenceSettings(url, tmp_path / "s2"))
    with TestClient(
        create_app(engine=PersistFakeEngine(), persistence=persistence, auth=auth())
    ) as c:
        post(c, jpeg(80))
    persistence.dispose()
    con = sqlite3.connect(db)
    before = {
        t: con.execute(f"SELECT * FROM {t}").fetchall()
        for t in ("inspections", "regions", "images")
    }
    con.close()
    original = sha(db)

    assert migrate(url) == SCHEMA_VERSION
    backups = list(db.parent.glob("v2.db.pre-migrate-v2-*.bak"))
    assert len(backups) == 1 and sha(backups[0]) == original
    con = sqlite3.connect(db)
    assert {t: con.execute(f"SELECT * FROM {t}").fetchall() for t in before} == before
    assert con.execute("SELECT COUNT(*) FROM inspection_locations").fetchone()[0] == 0
    assert con.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    con.close()
    engine = create_engine(url)
    assert detect_version(engine) == SCHEMA_VERSION
    engine.dispose()

    persistence = Persistence(PersistenceSettings(url, tmp_path / "s2"))
    with TestClient(
        create_app(engine=PersistFakeEngine(), persistence=persistence, auth=auth())
    ) as c:
        assert post(c, jpeg(81, PARIS), store_gps=True).json()["gps_status"] == "stored"
    persistence.dispose()
