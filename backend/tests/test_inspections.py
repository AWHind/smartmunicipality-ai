"""Tests de la persistance P1 (``/inspections``, base SQLite et stockage temporaires).

- Faux moteur (réutilisé de test_api.py, post-traitement réel de inference.py) : aucun modèle
  ni aucune donnée requis.
- Un test sur le modèle réel, ignoré s'il est absent, sur UNE image de VALIDATION uniquement.
"""

import io
import os
from dataclasses import replace
from datetime import datetime, timedelta, timezone

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image as PILImage
from sqlalchemy import func, select

from backend.app.auth import Authenticator, AuthSettings
from backend.app.config import REPO_ROOT, get_settings
from backend.app.db import (
    Persistence,
    PersistenceSettings,
    persistence_settings_from_env,
)
from backend.app.db_models import ClassStat, Image, Inspection, Region, StatusChange
from backend.app.inference import SegmentationEngine
from backend.app.inspection_schemas import InspectionDetail, InspectionPage
from backend.app.main import create_app
from backend.app.schemas import ErrorResponse
from backend.app.storage import LocalStorage, StorageError, sha256_bytes
from test_api import FakeEngine, _png
from test_inference import FP32_PATH, MANIFEST, validation_rows

# Ces tests couvrent le comportement fonctionnel de P1 ; l'authentification Supabase et
# l'isolation entre utilisateurs sont testées dans test_auth.py. Mode local explicite.
LOCAL_AUTH = Authenticator(AuthSettings(mode="local"))


class PersistFakeEngine(FakeEngine):
    """Faux moteur + paramètres de post-traitement (lus pour la déduplication)."""

    def __init__(self, loaded=True, min_region_pixels=16):
        super().__init__(loaded)
        self.settings = replace(get_settings({}), min_region_pixels=min_region_pixels)
        self.input_size = 512


def _jpeg(w=80, h=60, value=100):
    buf = io.BytesIO()
    PILImage.fromarray(np.full((h, w, 3), value, np.uint8)).save(buf, "JPEG")
    return buf.getvalue()


@pytest.fixture
def persistence(tmp_path):
    p = Persistence(
        PersistenceSettings(
            f"sqlite:///{(tmp_path / 'db' / 't.db').as_posix()}", tmp_path / "s"
        )
    )
    yield p
    p.dispose()


@pytest.fixture
def fake():
    return PersistFakeEngine()


@pytest.fixture
def client(fake, persistence):
    with TestClient(
        create_app(engine=fake, persistence=persistence, auth=LOCAL_AUTH)
    ) as c:
        yield c


def _post(client, data, name="road.png", task="road", mime="image/png"):
    return client.post(
        "/inspections", files={"file": (name, data, mime)}, data={"task": task}
    )


def _count(persistence, model):
    with persistence.sessions() as s:
        return s.scalar(select(func.count()).select_from(model))


def _files(persistence):
    root = persistence.storage.root
    return sorted(
        str(p.relative_to(root)).replace("\\", "/")
        for p in root.rglob("*")
        if p.is_file()
    )


def _error(resp, status, code):
    assert resp.status_code == status, resp.text
    body = ErrorResponse.model_validate(resp.json())
    assert body.code == code
    return body


# ----------------------------------------------------------------------------- création
def test_create_persists_real_engine_output(client, persistence, fake):
    data = _png(96, 64)
    r = _post(client, data)
    assert r.status_code == 201, r.text
    body = r.json()
    d = InspectionDetail.model_validate(
        {k: v for k, v in body.items() if k not in ("deduplicated", "gps_status")}
    )
    assert body["deduplicated"] is False and fake.calls == 1
    assert d.status == "new" and d.severity is None and d.severity_source is None
    assert d.region_count == 2 and d.regions_by_class == {"crack": 1, "pothole": 1}
    assert (d.image_width, d.image_height) == (96, 64)
    assert d.image.sha256 == sha256_bytes(data) and d.image.mime_type == "image/png"
    assert d.image.original_filename == "road.png"
    assert d.model.onnx_sha256 == "ab" * 32 and d.model_version == "R1-fp32-abababab"
    assert [s.class_name for s in d.class_stats] == ["background", "crack", "pothole"]
    assert d.params["min_region_pixels"] == 16 and d.timing_ms.inference_ms == 2.0
    assert d.image_url == f"/inspections/{d.id}/image"
    assert _count(persistence, Inspection) == 1 and _count(persistence, Region) == 2
    assert _count(persistence, ClassStat) == 3
    assert len(_files(persistence)) == 2  # image + masque


def test_inspection_matches_predict_response(client):
    data = _png(96, 64)
    pred = client.post("/predict", files={"file": ("a.png", data, "image/png")}).json()
    ins = _post(client, data).json()
    assert [(d["class_name"], d["bbox"], d["mask"]) for d in pred["detections"]] == [
        (r["class_name"], r["bbox"], r["mask"]) for r in ins["regions"]
    ]
    assert pred["class_stats"] == ins["class_stats"]


def test_created_at_is_utc_and_recent(client):
    body = _post(client, _png()).json()
    created = datetime.fromisoformat(body["created_at"])
    assert created.tzinfo is not None
    assert abs(datetime.now(timezone.utc) - created) < timedelta(minutes=1)


# ----------------------------------------------------------------------------- déduplication
def test_same_image_is_deduplicated_without_any_write(client, persistence):
    data = _png(96, 64)
    first = _post(client, data).json()
    files = {
        p: os.stat(persistence.storage.root / p).st_mtime_ns
        for p in _files(persistence)
    }
    again = _post(client, data, name="renamed.png")
    assert again.status_code == 200
    assert again.json()["deduplicated"] is True and again.json()["id"] == first["id"]
    assert (
        again.json()["image"]["original_filename"] == "road.png"
    )  # rien n'est réécrit
    assert _count(persistence, Inspection) == 1 and _count(persistence, Image) == 1
    assert {
        p: os.stat(persistence.storage.root / p).st_mtime_ns
        for p in _files(persistence)
    } == files


def test_other_params_create_new_inspection_reusing_image(fake, persistence):
    data = _png(96, 64)
    with TestClient(
        create_app(engine=fake, persistence=persistence, auth=LOCAL_AUTH)
    ) as c:
        first = _post(c, data).json()
    other = PersistFakeEngine(min_region_pixels=64)
    with TestClient(
        create_app(engine=other, persistence=persistence, auth=LOCAL_AUTH)
    ) as c:
        second = _post(c, data)
    assert second.status_code == 201 and second.json()["id"] != first["id"]
    assert second.json()["image"]["sha256"] == first["image"]["sha256"]
    assert _count(persistence, Inspection) == 2 and _count(persistence, Image) == 1
    assert sum(p.startswith("images/") for p in _files(persistence)) == 1


def test_new_records_do_not_modify_existing_ones(client, persistence):
    first = _post(client, _png(96, 64)).json()
    _post(client, _jpeg())
    _post(client, _png(50, 40))
    assert client.get(f"/inspections/{first['id']}").json() == {
        k: v for k, v in first.items() if k not in ("deduplicated", "gps_status")
    }
    assert _count(persistence, Inspection) == 3


def test_corrupted_stored_file_is_never_overwritten(client, persistence):
    data = _png(96, 64)
    rel = LocalStorage.relative_path("images", sha256_bytes(data), "png")
    target = persistence.storage.resolve(rel)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(b"corrupted")
    _error(_post(client, data), 500, "STORAGE_ERROR")
    assert target.read_bytes() == b"corrupted"
    assert _count(persistence, Inspection) == 0 and _count(persistence, Image) == 0


# ----------------------------------------------------------------------------- erreurs
def test_waste_is_refused_without_inference_or_record(client, persistence, fake):
    _error(_post(client, _png(), task="waste"), 400, "TASK_NOT_SUPPORTED")
    assert (
        fake.calls == 0
        and _count(persistence, Inspection) == 0
        and not _files(persistence)
    )


@pytest.mark.parametrize("payload", [b"", b"not an image"])
def test_invalid_image_creates_nothing(client, persistence, payload):
    _error(_post(client, payload), 400, "INVALID_IMAGE")
    assert _count(persistence, Inspection) == 0 and not _files(persistence)


def test_too_large_creates_nothing(fake, persistence):
    with TestClient(
        create_app(
            engine=fake, persistence=persistence, max_upload_bytes=1000, auth=LOCAL_AUTH
        )
    ) as c:
        _error(_post(c, b"\0" * 5000), 413, "FILE_TOO_LARGE")
    assert _count(persistence, Inspection) == 0


def test_model_not_loaded_returns_503(persistence):
    with TestClient(
        create_app(
            engine=PersistFakeEngine(loaded=False),
            persistence=persistence,
            auth=LOCAL_AUTH,
        )
    ) as c:
        _error(_post(c, _png()), 503, "MODEL_NOT_LOADED")


def test_persistence_disabled_keeps_inference_routes_intact(fake):
    with TestClient(create_app(engine=fake, persistence=None, auth=LOCAL_AUTH)) as c:
        _error(_post(c, _png()), 503, "PERSISTENCE_DISABLED")
        _error(c.get("/inspections"), 503, "PERSISTENCE_DISABLED")
        assert fake.calls == 0
        assert (
            c.post(
                "/predict", files={"file": ("a.png", _png(), "image/png")}
            ).status_code
            == 200
        )
        assert c.get("/health").json()["status"] == "ok"
        assert c.get("/model/info").status_code == 200


def test_persistence_init_failure_is_reported(fake, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "nosuchdialect://x")
    monkeypatch.setenv("STORAGE_DIR", "unused")
    with TestClient(create_app(engine=fake, auth=LOCAL_AUTH)) as c:
        body = _error(c.get("/inspections"), 503, "PERSISTENCE_UNAVAILABLE")
        assert body.detail["reason"]
        assert (
            c.post(
                "/predict", files={"file": ("a.png", _png(), "image/png")}
            ).status_code
            == 200
        )


def test_settings_from_env():
    assert persistence_settings_from_env({}) is None
    assert persistence_settings_from_env({"DATABASE_URL": "sqlite://"}) is None
    assert persistence_settings_from_env({"STORAGE_DIR": "x"}) is None
    s = persistence_settings_from_env(
        {
            "DATABASE_URL": "postgresql+psycopg://u:secret@db:5432/sm",
            "STORAGE_DIR": "store",
        }
    )
    assert s.storage_dir.is_absolute() and "secret" not in s.redacted_url()


# ----------------------------------------------------------------------------- lecture
def test_get_detail_and_404(client):
    created = _post(client, _png()).json()
    r = client.get(f"/inspections/{created['id']}")
    assert r.status_code == 200 and r.json()["id"] == created["id"]
    _error(client.get("/inspections/999"), 404, "INSPECTION_NOT_FOUND")
    _error(client.get("/inspections/abc"), 422, "VALIDATION_ERROR")


def test_image_and_mask_files(client, fake):
    data = _png(96, 64)
    created = _post(client, data).json()
    img = client.get(created["image_url"])
    assert img.status_code == 200 and img.content == data
    assert img.headers["content-type"] == "image/png"
    assert img.headers["etag"] == f'"{created["image"]["sha256"]}"'
    mask = client.get(created["mask_url"])
    assert mask.headers["content-type"] == "image/png"
    assert mask.headers["x-mask-classes"] == "background,crack,pothole"
    expected = fake.predict_array(np.zeros((64, 96, 3), np.uint8)).mask
    assert np.array_equal(np.array(PILImage.open(io.BytesIO(mask.content))), expected)
    _error(client.get("/inspections/999/image"), 404, "INSPECTION_NOT_FOUND")


def test_missing_stored_file_is_a_clear_500(client, persistence):
    created = _post(client, _png()).json()
    for p in _files(persistence):
        if p.startswith("masks/"):
            os.remove(persistence.storage.root / p)
    _error(client.get(created["mask_url"]), 500, "STORAGE_ERROR")


def test_list_pagination_sorting_and_filters(client):
    a = _post(client, _png(96, 64), name="street-a.png").json()
    b = _post(client, _jpeg(), name="lot-b.jpg", mime="image/jpeg").json()
    c = _post(client, _png(50, 40), name="street-c.png").json()
    client.patch(
        f"/inspections/{b['id']}", json={"status": "confirmed", "severity": "high"}
    )

    page = InspectionPage.model_validate(client.get("/inspections").json())
    assert page.total == 3 and [i.id for i in page.items] == [c["id"], b["id"], a["id"]]
    p2 = client.get("/inspections", params={"page": 2, "page_size": 2}).json()
    assert p2["total"] == 3 and [i["id"] for i in p2["items"]] == [a["id"]]
    asc = client.get("/inspections", params={"sort": "created_at"}).json()
    assert [i["id"] for i in asc["items"]] == [a["id"], b["id"], c["id"]]

    def ids(**params):
        return [
            i["id"] for i in client.get("/inspections", params=params).json()["items"]
        ]

    assert ids(status="confirmed") == [b["id"]]
    assert ids(severity="high") == [b["id"]]
    assert ids(q="street") == [c["id"], a["id"]]
    assert ids(class_name="pothole") == [c["id"], b["id"], a["id"]]
    assert ids(class_name="unknown") == []
    assert ids(has_regions=False) == []
    future = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    assert ids(created_from=future) == []
    assert len(ids(created_to=future)) == 3
    summary = client.get("/inspections").json()["items"][0]
    assert summary["regions_by_class"] == {"crack": 1, "pothole": 1}


@pytest.mark.parametrize(
    "params",
    [
        {"page": 0},
        {"page_size": 0},
        {"page_size": 101},
        {"status": "done"},
        {"sort": "id"},
    ],
)
def test_list_rejects_invalid_parameters(client, params):
    _error(client.get("/inspections", params=params), 422, "VALIDATION_ERROR")


# ----------------------------------------------------------------------------- mise à jour
def test_patch_manual_fields_and_history(client, persistence):
    created = _post(client, _png()).json()
    url = f"/inspections/{created['id']}"
    r = client.patch(
        url,
        json={
            "status": "in_review",
            "severity": "medium",
            "notes": "à vérifier",
            "comment": "c1",
        },
    )
    assert r.status_code == 200, r.text
    d = r.json()
    assert (d["status"], d["severity"], d["severity_source"], d["notes"]) == (
        "in_review",
        "medium",
        "manual",
        "à vérifier",
    )
    assert [
        (h["field"], h["old_value"], h["new_value"], h["comment"]) for h in d["history"]
    ] == [
        ("status", "new", "in_review", "c1"),
        ("severity", None, "medium", "c1"),
        ("notes", None, "à vérifier", "c1"),
    ]
    assert (
        d["regions"] == created["regions"]
    )  # les résultats du modèle ne changent jamais

    cleared = client.patch(url, json={"severity": None, "notes": None}).json()
    assert cleared["severity"] is None and cleared["severity_source"] is None
    assert cleared["notes"] is None and len(cleared["history"]) == 5

    same = client.patch(url, json={"status": "in_review"}).json()
    assert len(same["history"]) == 5  # aucun changement, aucune ligne d'historique
    assert _count(persistence, StatusChange) == 5


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"comment": "seul"},
        {"status": None},
        {"status": "done"},
        {"severity": "extreme"},
        {"severity_source": "model"},
        {"region_count": 0},
    ],
)
def test_patch_rejects_invalid_or_non_manual_fields(client, payload):
    created = _post(client, _png()).json()
    _error(
        client.patch(f"/inspections/{created['id']}", json=payload),
        422,
        "VALIDATION_ERROR",
    )


def test_patch_unknown_inspection(client):
    _error(
        client.patch("/inspections/999", json={"status": "resolved"}),
        404,
        "INSPECTION_NOT_FOUND",
    )


def test_openapi_documents_inspection_routes(client):
    paths = client.get("/openapi.json").json()["paths"]
    for p in (
        "/inspections",
        "/inspections/{inspection_id}",
        "/inspections/{inspection_id}/image",
        "/inspections/{inspection_id}/mask",
    ):
        assert p in paths
    assert {"get", "post"} <= set(paths["/inspections"])
    assert {"get", "patch"} <= set(paths["/inspections/{inspection_id}"])


def test_cors_allows_patch_from_frontend(client):
    r = client.options(
        "/inspections/1",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "PATCH",
        },
    )
    assert r.status_code == 200 and "PATCH" in r.headers["access-control-allow-methods"]


# ----------------------------------------------------------------------------- stockage
def test_storage_rejects_path_escape_and_bad_names(tmp_path):
    st = LocalStorage(tmp_path)
    with pytest.raises(StorageError):
        st.resolve("../outside.txt")
    with pytest.raises(ValueError):
        st.relative_path("images", "../" + "a" * 61, "png")
    with pytest.raises(ValueError):
        st.relative_path("other", "a" * 64, "png")
    with pytest.raises(ValueError):
        st.relative_path("images", "a" * 64, "p/ng")


def test_storage_put_is_idempotent_and_verifies_reads(tmp_path):
    st = LocalStorage(tmp_path)
    st.ensure()
    rel, sha, created = st.put("images", b"abc", "png")
    assert created and st.read(rel, sha) == b"abc"
    assert st.put("images", b"abc", "png") == (rel, sha, False)
    assert not list(tmp_path.rglob(".tmp-*"))
    with pytest.raises(StorageError):
        st.read(rel, "0" * 64)


# ----------------------------------------------------------------------------- modèle réel
@pytest.mark.skipif(
    not (FP32_PATH.is_file() and MANIFEST.is_file()), reason="modèle ou données absents"
)
def test_real_model_inspection_on_validation_image(persistence):
    row = validation_rows()[0]
    assert row["split"] == "val"
    data = (REPO_ROOT / row["image"]).read_bytes()
    engine = SegmentationEngine(get_settings({})).load()
    expected = engine.predict_bytes(data)
    with TestClient(
        create_app(engine=engine, persistence=persistence, auth=LOCAL_AUTH)
    ) as c:
        r = _post(c, data, name="val.jpg", mime="image/jpeg")
        assert r.status_code == 201, r.text
        body = r.json()
        mask = np.array(PILImage.open(io.BytesIO(c.get(body["mask_url"]).content)))
    assert body["region_count"] == len(expected.regions)
    assert [x["bbox"] for x in body["regions"]] == [x["bbox"] for x in expected.regions]
    assert np.array_equal(mask, expected.mask)
    assert (
        body["model"]["onnx_sha256"]
        == "125c50eeb2cf9bc528a2d4f633f32077ce0c62e093db96321fabc431a5561de7"
    )
    assert body["image"]["mime_type"] == "image/jpeg"
