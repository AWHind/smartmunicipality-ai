"""Tests de l'API FastAPI (backend/app/main.py).

- Tests synthétiques : un faux moteur (même interface que SegmentationEngine, post-traitement
  réel de inference.py) est injecté ; ni modèle ONNX ni données ne sont nécessaires.
- Tests sur le modèle réel : ignorés si le modèle ou le manifeste est absent ; uniquement sur
  une image de VALIDATION (même règle que test_inference.py). Le split test n'est jamais lu.
"""

import base64
import io
import subprocess
import sys

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from backend.app.config import REPO_ROOT, get_settings
from backend.app.inference import (
    PredictionResult,
    SegmentationEngine,
    class_statistics,
    extract_regions,
)
from backend.app.main import create_app
from backend.app.schemas import (
    ErrorResponse,
    HealthResponse,
    ModelMetadataResponse,
    PredictResponse,
    PredictVisualizeResponse,
)
from test_inference import FP32_PATH, MANIFEST, validation_rows

CLASSES = ["background", "crack", "pothole"]
COLORS = [[0, 0, 0], [255, 0, 0], [0, 0, 255]]


class FakeEngine:
    """Moteur factice : masque synthétique fixe, post-traitement réel du moteur T1."""

    def __init__(self, loaded=True):
        self.is_loaded = loaded
        self.load_error = None if loaded else "modèle absent : test"
        self.classes, self.colors = CLASSES, COLORS
        self.calls = 0

    def model_info(self):
        return {
            "model_id": "R1",
            "architecture": "unet+resnet34",
            "variant": "fp32",
            "onnx_file": "fake.onnx",
            "onnx_sha256": "ab" * 32,
            "opset": 17,
            "input_size": 64,
            "classes": CLASSES,
            "colors": COLORS,
            "val_miou_fg": 0.5,
            "mlflow_run_id": "run",
            "provider": "CPUExecutionProvider",
        }

    def predict_array(self, rgb):
        self.calls += 1
        h, w = rgb.shape[:2]
        grid = np.zeros((64, 64), np.uint8)
        grid[4:12, 4:20] = 1
        grid[32:48, 32:48] = 2
        probs = np.full((3, 64, 64), 0.05, np.float32)
        for c in range(3):
            probs[c][grid == c] = 0.9
        full = cv2.resize(grid, (w, h), interpolation=cv2.INTER_NEAREST)
        return PredictionResult(
            image_width=w,
            image_height=h,
            mask=full,
            class_stats=class_statistics(full, grid, probs, CLASSES),
            regions=extract_regions(grid, probs, CLASSES, (w, h)),
            timing_ms={
                "preprocess_ms": 1.0,
                "inference_ms": 2.0,
                "postprocess_ms": 3.0,
                "total_ms": 6.0,
            },
            model=self.model_info(),
        )


def _png(w=96, h=64, mode="RGB"):
    shape = (h, w, 3) if mode == "RGB" else (h, w)
    buf = io.BytesIO()
    Image.fromarray(np.full(shape, 120, np.uint8), mode=mode).save(buf, "PNG")
    return buf.getvalue()


def _post(client, path, data, task="road", name="img.png", **params):
    return client.post(
        path,
        files={"file": (name, data, "image/png")},
        data={"task": task},
        params=params,
    )


@pytest.fixture
def fake():
    return FakeEngine()


@pytest.fixture
def client(fake):
    with TestClient(create_app(engine=fake)) as c:
        yield c


@pytest.fixture
def unloaded_client():
    with TestClient(create_app(engine=FakeEngine(loaded=False))) as c:
        yield c


def _assert_error(resp, status, code):
    assert resp.status_code == status, resp.text
    body = ErrorResponse.model_validate(resp.json())
    assert body.code == code
    return body


# ----------------------------------------------------------------------------- /health
def test_health_ok(client):
    r = client.get("/health")
    assert r.status_code == 200
    h = HealthResponse.model_validate(r.json())
    assert h.status == "ok" and h.model_loaded and h.load_error is None
    assert h.model_version == "R1-fp32-abababab"


def test_health_degraded_when_model_missing(unloaded_client):
    r = unloaded_client.get("/health")
    assert r.status_code == 200
    h = HealthResponse.model_validate(r.json())
    assert h.status == "degraded" and not h.model_loaded
    assert "absent" in h.load_error and h.model_version is None


def test_startup_with_missing_model_is_degraded_not_fatal(monkeypatch, tmp_path):
    monkeypatch.setenv("MODEL_PATH", str(tmp_path / "absent.onnx"))
    with TestClient(create_app()) as c:
        h = c.get("/health").json()
        assert h["status"] == "degraded" and "absent" in h["load_error"]
        _assert_error(_post(c, "/predict", _png()), 503, "MODEL_NOT_LOADED")


# ----------------------------------------------------------------------------- /model
def test_model_info_and_metadata_alias(client):
    a, b = client.get("/model/info"), client.get("/model/metadata")
    assert a.status_code == b.status_code == 200
    assert a.json() == b.json()
    m = ModelMetadataResponse.model_validate(a.json())
    assert m.classes == CLASSES and m.colors["crack"] == [255, 0, 0]
    assert m.metrics == {"val_miou_fg": 0.5} and m.task == "road"


def test_model_info_503_when_not_loaded(unloaded_client):
    for path in ("/model/info", "/model/metadata"):
        _assert_error(unloaded_client.get(path), 503, "MODEL_NOT_LOADED")


# ----------------------------------------------------------------------------- /predict
def test_predict_valid_image(client, fake):
    r = _post(client, "/predict", _png(96, 64))
    assert r.status_code == 200, r.text
    p = PredictResponse.model_validate(r.json())
    assert (p.image_width, p.image_height) == (96, 64) and p.task == "road"
    assert {d.class_name for d in p.detections} == {"crack", "pothole"}
    for d in p.detections:
        x1, y1, x2, y2 = d.bbox
        assert 0 <= x1 < x2 <= 96 and 0 <= y1 < y2 <= 64 and len(d.mask) >= 3
    mask = np.array(Image.open(io.BytesIO(base64.b64decode(p.mask.data))))
    assert mask.shape == (64, 96) and set(np.unique(mask)) <= {0, 1, 2}
    assert abs(sum(s.pixel_ratio for s in p.class_stats) - 1.0) < 1e-9
    assert p.timing_ms.decode_ms >= 0 and p.server_ms == p.timing_ms.total_ms
    assert p.server_ms >= 6.0 and p.inference_ms == 2.0
    assert fake.calls == 1


def test_predict_task_defaults_to_road(client):
    r = client.post("/predict", files={"file": ("a.png", _png(), "image/png")})
    assert r.status_code == 200 and r.json()["task"] == "road"


def test_predict_response_matches_frontend_contract(client):
    """Champs lus par frontend/.../lib/api/types.ts (RawDetection, PredictResponse)."""
    body = _post(client, "/predict", _png()).json()
    for key in (
        "detections",
        "image_width",
        "image_height",
        "inference_ms",
        "model_version",
    ):
        assert key in body
    det = body["detections"][0]
    assert {"class_name", "confidence", "bbox", "mask"} <= set(det)
    assert len(det["bbox"]) == 4 and all(len(pt) == 2 for pt in det["mask"])


def test_predict_grayscale_image_accepted(client):
    r = _post(client, "/predict", _png(mode="L"))
    assert r.status_code == 200


def test_predict_applies_exif_orientation(client):
    exif = Image.Exif()
    exif[0x0112] = 6  # rotation de 90° à l'affichage
    buf = io.BytesIO()
    Image.fromarray(np.zeros((20, 40, 3), np.uint8)).save(buf, "JPEG", exif=exif)
    body = _post(client, "/predict", buf.getvalue(), name="a.jpg").json()
    assert (body["image_width"], body["image_height"]) == (20, 40)


@pytest.mark.parametrize("payload", [b"", b"ceci n'est pas une image", _png()[:40]])
def test_predict_invalid_image_400(client, fake, payload):
    _assert_error(_post(client, "/predict", payload), 400, "INVALID_IMAGE")
    assert fake.calls == 0


def test_predict_waste_400_without_inference(client, fake):
    body = _assert_error(
        _post(client, "/predict", _png(), task="waste"), 400, "TASK_NOT_SUPPORTED"
    )
    assert body.detail["supported"] == ["road"]
    assert fake.calls == 0


def test_predict_waste_400_even_if_model_not_loaded(unloaded_client):
    _assert_error(
        _post(unloaded_client, "/predict", _png(), task="waste"),
        400,
        "TASK_NOT_SUPPORTED",
    )


def test_predict_unknown_task_422(client, fake):
    _assert_error(
        _post(client, "/predict", _png(), task="fire"), 422, "VALIDATION_ERROR"
    )
    assert fake.calls == 0


def test_predict_missing_file_422(client):
    r = client.post("/predict", data={"task": "road"})
    _assert_error(r, 422, "VALIDATION_ERROR")


def test_predict_503_when_model_not_loaded(unloaded_client):
    _assert_error(_post(unloaded_client, "/predict", _png()), 503, "MODEL_NOT_LOADED")


def test_predict_file_too_large_413(fake):
    with TestClient(create_app(engine=fake, max_upload_bytes=1000)) as c:
        body = _assert_error(_post(c, "/predict", b"\0" * 5000), 413, "FILE_TOO_LARGE")
        assert body.detail["max_bytes"] == 1000
    assert fake.calls == 0


def test_get_on_predict_is_405(client):
    assert client.get("/predict").status_code == 405


# ----------------------------------------------------------------------------- /predict/visualize
def test_visualize_png_with_headers(client):
    r = _post(client, "/predict/visualize", _png(96, 64))
    assert r.status_code == 200
    assert r.headers["content-type"] == "image/png"
    assert r.headers["x-model-version"] == "R1-fp32-abababab"
    assert r.headers["x-regions-count"] == "2"
    assert r.headers["cache-control"] == "no-store"
    assert float(r.headers["x-inference-ms"]) == 2.0
    img = Image.open(io.BytesIO(r.content))
    assert img.size == (96, 64) and img.mode == "RGB"
    arr = np.array(img)
    assert tuple(arr[0, 0]) == (120, 120, 120)  # fond inchangé
    assert arr[40, 60, 2] > arr[40, 60, 0]  # nid-de-poule teinté en bleu


def test_visualize_json_for_frontend(client):
    r = _post(client, "/predict/visualize", _png(96, 64), response_format="json")
    assert r.status_code == 200 and r.headers["content-type"] == "application/json"
    p = PredictVisualizeResponse.model_validate(r.json())
    img = Image.open(io.BytesIO(base64.b64decode(p.annotated_image)))
    assert img.size == (96, 64) and len(p.detections) == 2


def test_visualize_same_errors_as_predict(client, unloaded_client, fake):
    _assert_error(
        _post(client, "/predict/visualize", _png(), task="waste"),
        400,
        "TASK_NOT_SUPPORTED",
    )
    _assert_error(_post(client, "/predict/visualize", b"xx"), 400, "INVALID_IMAGE")
    _assert_error(
        _post(client, "/predict/visualize", _png(), response_format="gif"),
        422,
        "VALIDATION_ERROR",
    )
    _assert_error(
        _post(unloaded_client, "/predict/visualize", _png()), 503, "MODEL_NOT_LOADED"
    )
    assert fake.calls == 0


# ----------------------------------------------------------------------------- documentation
def test_openapi_and_swagger(client):
    assert client.get("/docs").status_code == 200
    spec = client.get("/openapi.json").json()
    for path in (
        "/health",
        "/model/info",
        "/model/metadata",
        "/predict",
        "/predict/visualize",
    ):
        assert path in spec["paths"]
    responses = spec["paths"]["/predict"]["post"]["responses"]
    assert {"200", "400", "413", "422", "503"} <= set(responses)


def test_cors_allows_frontend_origin(client):
    r = client.get("/health", headers={"Origin": "http://localhost:3000"})
    assert r.headers.get("access-control-allow-origin") == "http://localhost:3000"


# ----------------------------------------------------------------------------- isolation
def test_api_does_not_import_torch():
    code = (
        "import sys; import backend.app.main; "
        "assert 'torch' not in sys.modules, 'torch importé'"
    )
    subprocess.run([sys.executable, "-c", code], cwd=REPO_ROOT, check=True)


# ----------------------------------------------------------------------------- modèle réel
needs_real = pytest.mark.skipif(
    not (FP32_PATH.is_file() and MANIFEST.is_file()),
    reason="modèle ONNX ou données absents (dvc pull)",
)


@pytest.fixture(scope="module")
def real_engine():
    if not FP32_PATH.is_file():
        pytest.skip("modèle ONNX absent (dvc pull)")
    return SegmentationEngine(get_settings({})).load()


@needs_real
def test_real_model_predict_matches_engine(real_engine):
    row = validation_rows()[0]
    assert row["split"] == "val"
    data = (REPO_ROOT / row["image"]).read_bytes()
    expected = real_engine.predict_bytes(data)
    with TestClient(create_app(engine=real_engine)) as c:
        r = _post(c, "/predict", data, name="val.jpg")
        assert r.status_code == 200, r.text
        p = PredictResponse.model_validate(r.json())
        v = _post(c, "/predict/visualize", data, name="val.jpg")
        assert v.status_code == 200 and v.headers["content-type"] == "image/png"
    mask = np.array(Image.open(io.BytesIO(base64.b64decode(p.mask.data))))
    assert np.array_equal(mask, expected.mask)
    assert [d.bbox for d in p.detections] == [r["bbox"] for r in expected.regions]
    assert (p.image_width, p.image_height) == (
        expected.image_width,
        expected.image_height,
    )
    assert p.model_version.startswith("R1-fp32-125c50ee")
