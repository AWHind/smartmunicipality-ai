"""Image annotée d'une inspection enregistrée : rendue depuis l'image et le masque STOCKÉS
(aucune nouvelle inférence), correspondance pixel/classe exacte, erreurs explicites."""

import io

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image as PILImage

from backend.app.db import Persistence, PersistenceSettings
from backend.app.main import OVERLAY_ALPHA, create_app
from test_api import COLORS
from test_auth import A, B
from test_inspections import PersistFakeEngine
from test_p3 import auth


def png(w=96, h=64, value=120):
    buf = io.BytesIO()
    PILImage.fromarray(np.full((h, w, 3), value, np.uint8)).save(buf, "PNG")
    return buf.getvalue()


@pytest.fixture
def env(tmp_path):
    p = Persistence(
        PersistenceSettings(
            f"sqlite:///{(tmp_path / 'a.db').as_posix()}", tmp_path / "s"
        )
    )
    engine = PersistFakeEngine()
    with TestClient(create_app(engine=engine, persistence=p, auth=auth())) as c:
        yield c, engine, p
    p.dispose()


def create(c, data, headers=A):
    r = c.post(
        "/inspections",
        files={"file": ("r.png", data, "image/png")},
        data={"task": "road"},
        headers=headers,
    )
    assert r.status_code == 201
    return r.json()


def decode(data, flags=cv2.IMREAD_COLOR):
    return cv2.imdecode(np.frombuffer(data, np.uint8), flags)


def test_annotated_matches_stored_mask_pixel_for_pixel(env):
    c, engine, _ = env
    ins = create(c, png())
    calls = engine.calls
    r = c.get(f"/inspections/{ins['id']}/annotated", headers=A)
    assert r.status_code == 200 and r.headers["content-type"] == "image/png"
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-mask-classes"] == "background,crack,pothole"
    assert engine.calls == calls  # aucune nouvelle inférence

    mask = decode(
        c.get(f"/inspections/{ins['id']}/mask", headers=A).content, cv2.IMREAD_UNCHANGED
    )
    out = cv2.cvtColor(decode(r.content), cv2.COLOR_BGR2RGB)
    assert out.shape[:2] == mask.shape == (64, 96)
    base = np.full(3, 120, np.float32)
    for cls in (0, 1, 2):
        px = out[mask == cls]
        assert len(px) > 0
        expected = (
            base
            if cls == 0
            else (
                base * (1 - OVERLAY_ALPHA) + np.float32(COLORS[cls]) * OVERLAY_ALPHA
            ).round()
        )
        assert np.all(px == expected.astype(np.uint8)), cls


def test_annotated_is_owner_only_and_authenticated(env):
    c, _, _ = env
    ins = create(c, png(value=80))
    assert c.get(f"/inspections/{ins['id']}/annotated", headers=B).status_code == 404
    assert c.get(f"/inspections/{ins['id']}/annotated").status_code == 401
    assert c.get("/inspections/9999/annotated", headers=A).status_code == 404


def test_annotated_unavailable_when_engine_not_loaded(env):
    c, engine, _ = env
    ins = create(c, png(value=70))
    engine.is_loaded = False
    r = c.get(f"/inspections/{ins['id']}/annotated", headers=A)
    assert r.status_code == 503 and r.json()["code"] == "ANNOTATION_UNAVAILABLE"
    assert c.get("/health").json()["features"]["annotated_images"] is False
    assert (
        c.get(f"/inspections/{ins['id']}/mask", headers=A).status_code == 200
    )  # le masque reste servi


def test_annotated_refuses_palette_of_another_model(env):
    c, engine, _ = env
    ins = create(c, png(value=60))
    engine.classes = ["background", "crack", "pothole", "other"]
    r = c.get(f"/inspections/{ins['id']}/annotated", headers=A)
    assert r.status_code == 503 and "classes" in r.json()["detail"]["reason"]


def test_corrupted_stored_mask_is_reported_not_rendered(env):
    c, _, p = env
    ins = create(c, png(value=50))
    mask_file = (
        next(p.storage.root.rglob("*.png"), None)
        if hasattr(p.storage, "root")
        else None
    )
    if mask_file is None:
        pytest.skip("racine de stockage non exposée")
    # le stockage vérifie le sha256 : un fichier altéré est refusé (500 STORAGE_ERROR), jamais rendu
    for f in p.storage.root.rglob("*"):
        if (
            f.is_file()
            and f.read_bytes()
            == c.get(f"/inspections/{ins['id']}/mask", headers=A).content
        ):
            f.write_bytes(f.read_bytes()[:-8])
            break
    r = c.get(f"/inspections/{ins['id']}/annotated", headers=A)
    assert r.status_code == 500 and r.json()["code"] == "STORAGE_ERROR"


def test_renderer_rejects_mismatched_mask_and_out_of_range_classes():
    from backend.app.inspections import AnnotationMismatch, AnnotationUnavailable
    from backend.app.main import render_stored_annotation

    eng = PersistFakeEngine()
    image = png(40, 30)
    classes = ["background", "crack", "pothole"]

    def mask_png(m):
        return cv2.imencode(".png", m)[1].tobytes()

    with pytest.raises(AnnotationMismatch, match="≠"):
        render_stored_annotation(
            eng, image, mask_png(np.zeros((31, 40), np.uint8)), classes
        )
    with pytest.raises(AnnotationMismatch, match="hors palette"):
        render_stored_annotation(
            eng, image, mask_png(np.full((30, 40), 3, np.uint8)), classes
        )
    with pytest.raises(AnnotationMismatch, match="illisible"):
        render_stored_annotation(eng, image, b"not a png", classes)
    with pytest.raises(AnnotationUnavailable):
        render_stored_annotation(
            None, image, mask_png(np.zeros((30, 40), np.uint8)), classes
        )
    ok = render_stored_annotation(
        eng, image, mask_png(np.zeros((30, 40), np.uint8)), classes
    )
    assert decode(ok).shape == (30, 40, 3)


def test_search_treats_percent_and_underscore_literally(env):
    c, _, _ = env
    for name, value in (
        ("road_1.png", 11),
        ("roadX1.png", 12),
        ("100%.png", 13),
        ("1000.png", 14),
    ):
        r = c.post(
            "/inspections",
            files={"file": (name, png(value=value), "image/png")},
            data={"task": "road"},
            headers=A,
        )
        assert r.status_code == 201

    def names(q):
        items = c.get("/inspections", params={"q": q}, headers=A).json()["items"]
        return sorted(i["original_filename"] for i in items)

    assert names("road_") == ["road_1.png"]
    assert names("0%") == ["100%.png"]
    assert names("road") == ["roadX1.png", "road_1.png"]
