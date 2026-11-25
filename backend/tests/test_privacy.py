"""M4 : la copie stockée d'une image ne conserve jamais son bloc GPS EXIF, sans perte d'image.

Images synthétiques + une photo du split VALIDATION (lecture seule) ; base temporaire.
"""

import io

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image as PILImage

from backend.app.config import REPO_ROOT
from backend.app.db import Persistence, PersistenceSettings
from backend.app.gps import read_exif_gps
from backend.app.inference import decode_image
from backend.app.main import create_app
from backend.app.privacy import strip_gps
from test_auth import A
from test_inference import MANIFEST, validation_rows
from test_inspections import PersistFakeEngine
from test_p3 import PARIS, auth

ARR = np.random.default_rng(0).integers(0, 255, (48, 64, 3), dtype=np.uint8)


def encoded(fmt, gps=None, orientation=None, extra=None):
    exif = PILImage.Exif()
    if gps:
        exif.get_ifd(0x8825).update(gps)
    if orientation:
        exif[0x0112] = orientation
    for k, v in (extra or {}).items():
        exif[k] = v
    buf = io.BytesIO()
    kwargs = {"exif": exif} if len(exif) or gps else {}
    if fmt == "WEBP":
        kwargs["lossless"] = True
    PILImage.fromarray(ARR).save(buf, fmt, **kwargs)
    return buf.getvalue()


@pytest.mark.parametrize("fmt", ["JPEG", "PNG", "WEBP"])
def test_gps_block_is_removed_without_touching_pixels(fmt):
    original = encoded(fmt, gps=PARIS, extra={0x010F: "TestMake", 0x0110: "TestModel"})
    snapshot = bytes(original)
    assert read_exif_gps(original) is not None
    stripped, changed = strip_gps(original)
    assert changed and original == snapshot  # l'entrée n'est jamais modifiée
    assert read_exif_gps(stripped) is None
    assert len(stripped) == len(original)  # effacement sur place
    assert np.array_equal(decode_image(stripped), decode_image(original))
    with PILImage.open(io.BytesIO(stripped)) as im:
        im.load()  # structure valide (CRC PNG recalculé)
        exif = im.getexif()
        assert exif.get(0x010F) == "TestMake" and exif.get(0x0110) == "TestModel"
        assert dict(exif.get_ifd(0x8825)) == {}


def test_orientation_is_preserved_so_masks_stay_aligned():
    original = encoded("JPEG", gps=PARIS, orientation=6)
    stripped, changed = strip_gps(original)
    assert changed
    a, b = decode_image(original), decode_image(stripped)
    assert a.shape == b.shape == (64, 48, 3) and np.array_equal(a, b)


@pytest.mark.parametrize("fmt", ["JPEG", "PNG", "WEBP"])
def test_images_without_gps_are_returned_unchanged(fmt):
    original = encoded(fmt, extra={0x010F: "Make"})
    assert strip_gps(original) == (original, False)


@pytest.mark.parametrize(
    "payload", [b"", b"not an image", encoded("JPEG", gps=PARIS)[:60]]
)
def test_invalid_or_truncated_data_is_left_as_is(payload):
    out, changed = strip_gps(payload)  # ne lève jamais
    assert read_exif_gps(out) is None
    if not changed:
        assert out == payload


@pytest.mark.skipif(not MANIFEST.is_file(), reason="données absentes")
def test_real_validation_photo():
    row = [r for r in validation_rows() if r["source"] == "crack500"][0]
    assert row["split"] == "val"
    original = (REPO_ROOT / row["image"]).read_bytes()
    stripped, changed = strip_gps(original)
    assert (
        changed
        and read_exif_gps(original) is not None
        and read_exif_gps(stripped) is None
    )
    assert np.array_equal(decode_image(stripped), decode_image(original))
    with PILImage.open(io.BytesIO(original)) as a, PILImage.open(
        io.BytesIO(stripped)
    ) as b:
        ea, eb = a.getexif(), b.getexif()
        assert {k: v for k, v in ea.items() if k != 0x8825} == {
            k: v for k, v in eb.items() if k != 0x8825
        }


# ----------------------------------------------------------------------------- API
@pytest.fixture
def client(tmp_path):
    p = Persistence(
        PersistenceSettings(
            f"sqlite:///{(tmp_path / 'p.db').as_posix()}", tmp_path / "s"
        )
    )
    with TestClient(
        create_app(engine=PersistFakeEngine(), persistence=p, auth=auth())
    ) as c:
        yield c
    p.dispose()


def post(client, data, store_gps):
    return client.post(
        "/inspections",
        files={"file": ("photo.jpg", data, "image/jpeg")},
        data={"task": "road", "store_gps": "true" if store_gps else "false"},
        headers=A,
    ).json()


@pytest.mark.parametrize("store_gps", [True, False])
def test_stored_image_never_keeps_gps(client, store_gps):
    original = encoded("JPEG", gps=PARIS)
    created = post(client, original, store_gps)
    assert created["gps_status"] == ("stored" if store_gps else "not_requested")
    assert (
        created["location"] is not None
    ) is store_gps  # position en base seulement si demandée
    stored = client.get(created["image_url"], headers=A).content
    assert read_exif_gps(stored) is None
    assert np.array_equal(decode_image(stored), decode_image(original))
    assert created["image"]["size_bytes"] == len(stored)
    again = post(client, original, store_gps)  # même photo : déduplication stable
    assert again["deduplicated"] is True and again["id"] == created["id"]
