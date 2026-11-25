"""Tests du moteur d'inférence ONNX (backend/app/inference.py).

- Tests synthétiques : aucune donnée ni modèle requis (exécutables en CI).
- Tests sur le modèle réel : ignorés si le fichier ONNX (DVC) est absent.
- Parité : uniquement sur des images de VALIDATION (règle fixe : 2 premières images de chaque
  source dans l'ordre du manifeste, comme pour la parité ONNX de l'étape 3). Le split test
  n'est jamais lu.
"""

import csv
import io
import subprocess
import sys

import numpy as np
import onnxruntime as ort
import pytest
from PIL import Image

from backend.app.config import REPO_ROOT, VARIANTS, get_settings
from backend.app.inference import (
    InvalidImageError,
    ModelNotLoadedError,
    SegmentationEngine,
    class_statistics,
    decode_image,
    extract_regions,
    mask_to_png,
    preprocess,
    softmax,
)

MEAN, STD = (0.485, 0.456, 0.406), (0.229, 0.224, 0.225)
MANIFEST = REPO_ROOT / "data" / "processed" / "manifest.csv"
FP32_PATH = REPO_ROOT / VARIANTS["fp32"][0]
INT8_PATH = REPO_ROOT / VARIANTS["int8"][0]
needs_model = pytest.mark.skipif(
    not FP32_PATH.is_file(), reason="modèle ONNX absent (dvc pull)"
)
needs_data = pytest.mark.skipif(
    not MANIFEST.is_file(), reason="données absentes (dvc pull)"
)


def _png_bytes(arr, mode=None):
    buf = io.BytesIO()
    Image.fromarray(arr, mode=mode).save(buf, format="PNG")
    return buf.getvalue()


def validation_rows(per_source=2):
    """Règle fixe : 2 premières images de chaque source du split VAL (ordre du manifeste)."""
    with open(MANIFEST, encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r["split"] == "val"]
    picked, count = [], {}
    for r in rows:
        if count.get(r["source"], 0) < per_source:
            picked.append(r)
            count[r["source"]] = count.get(r["source"], 0) + 1
    # garde-fou : aucune image hors validation
    assert all(r["split"] == "val" for r in picked)
    assert all(
        r["image"].replace("\\", "/").startswith("data/validation/") for r in picked
    )
    return picked


@pytest.fixture(scope="module")
def engine():
    if not FP32_PATH.is_file():
        pytest.skip("modèle ONNX absent (dvc pull)")
    return SegmentationEngine(get_settings({})).load()


# ----------------------------------------------------------------------------- configuration
def test_settings_default_is_fp32_reference():
    s = get_settings({})
    assert s.model_variant == "fp32"
    assert s.model_path == FP32_PATH
    assert s.model_sha256 == VARIANTS["fp32"][1]


def test_settings_int8_is_configurable_without_touching_fp32():
    s = get_settings({"MODEL_VARIANT": "INT8"})
    assert s.model_variant == "int8" and s.model_path == INT8_PATH
    assert s.model_sha256 == VARIANTS["int8"][1]


def test_settings_rejects_unknown_variant():
    with pytest.raises(ValueError):
        get_settings({"MODEL_VARIANT": "fp16"})


# ----------------------------------------------------------------------------- décodage
def test_decode_rejects_empty_and_non_image():
    with pytest.raises(InvalidImageError):
        decode_image(b"")
    with pytest.raises(InvalidImageError):
        decode_image(b"ceci n'est pas une image")


def test_decode_converts_grayscale_and_rgba_to_rgb():
    gray = decode_image(_png_bytes(np.full((7, 5), 128, np.uint8), mode="L"))
    rgba = decode_image(_png_bytes(np.zeros((6, 4, 4), np.uint8), mode="RGBA"))
    assert gray.shape == (7, 5, 3) and gray.dtype == np.uint8
    assert rgba.shape == (6, 4, 3)


def test_decode_applies_exif_orientation():
    img = Image.fromarray(np.zeros((20, 40, 3), np.uint8))  # largeur 40, hauteur 20
    exif = Image.Exif()
    exif[0x0112] = 6  # rotation de 90° à l'affichage
    buf = io.BytesIO()
    img.save(buf, format="JPEG", exif=exif)
    assert decode_image(buf.getvalue()).shape == (40, 20, 3)


# ----------------------------------------------------------------------------- prétraitement
def test_preprocess_matches_imagenet_normalization():
    rgb = np.full((10, 30, 3), 255, np.uint8)
    x = preprocess(rgb, 16, MEAN, STD)
    assert x.shape == (1, 3, 16, 16) and x.dtype == np.float32
    expected = (1.0 - np.array(MEAN, np.float32)) / np.array(STD, np.float32)
    assert np.allclose(x[0, :, 0, 0], expected, atol=1e-6)


# ----------------------------------------------------------------------------- post-traitement
def _synthetic_grid():
    mask = np.zeros((64, 64), np.uint8)
    mask[3:8, 5:15] = 1  # fissure : 10 × 5 = 50 px
    mask[30:46, 30:46] = 2  # nid-de-poule : 16 × 16 = 256 px
    mask[60:62, 0:2] = 1  # fragment de 4 px (sous le seuil)
    probs = np.full((3, 64, 64), 0.05, np.float32)
    for c in range(3):
        probs[c][mask == c] = 0.9
    return mask, probs


def test_extract_regions_boxes_polygons_and_confidence():
    mask, probs = _synthetic_grid()
    regions = extract_regions(
        mask, probs, ["background", "crack", "pothole"], (128, 64), min_pixels=16
    )
    by_class = {r["class_name"]: r for r in regions}
    assert set(by_class) == {"crack", "pothole"}  # fond exclu, fragment filtré
    crack = by_class["crack"]
    assert crack["bbox"] == [10.0, 3.0, 30.0, 8.0]  # x mis à l'échelle ×2 (128/64)
    assert crack["area_pixels"] == 50
    assert abs(crack["confidence"] - 0.9) < 1e-6
    for r in regions:
        x1, y1, x2, y2 = r["bbox"]
        assert 0 <= x1 < x2 <= 128 and 0 <= y1 < y2 <= 64
        assert len(r["polygon"]) >= 3
        assert all(0 <= px <= 128 and 0 <= py <= 64 for px, py in r["polygon"])


def test_extract_regions_empty_prediction():
    mask = np.zeros((32, 32), np.uint8)
    probs = softmax(np.zeros((3, 32, 32), np.float32))
    assert (
        extract_regions(mask, probs, ["background", "crack", "pothole"], (32, 32)) == []
    )


def test_class_statistics_ratios_sum_to_one():
    mask, probs = _synthetic_grid()
    stats = class_statistics(mask, mask, probs, ["background", "crack", "pothole"])
    assert abs(sum(s["pixel_ratio"] for s in stats) - 1.0) < 1e-9
    assert all(0.0 <= s["mean_confidence"] <= 1.0 for s in stats)


def test_mask_png_roundtrip():
    mask, _ = _synthetic_grid()
    back = np.array(Image.open(io.BytesIO(mask_to_png(mask))))
    assert np.array_equal(back, mask)


# ----------------------------------------------------------------------------- chargement
def test_missing_model_raises(tmp_path):
    s = get_settings({"MODEL_PATH": str(tmp_path / "absent.onnx")})
    with pytest.raises(ModelNotLoadedError):
        SegmentationEngine(s).load()


@needs_model
def test_unexpected_sha_is_refused():
    s = get_settings({"MODEL_PATH": str(FP32_PATH), "MODEL_SHA256": "0" * 64})
    eng = SegmentationEngine(s)
    with pytest.raises(ModelNotLoadedError):
        eng.load()
    assert not eng.is_loaded and "empreinte" in eng.load_error
    with pytest.raises(ModelNotLoadedError):
        eng.predict_array(np.zeros((8, 8, 3), np.uint8))


@needs_model
def test_model_info(engine):
    info = engine.model_info()
    assert info["onnx_sha256"] == VARIANTS["fp32"][1]
    assert info["classes"] == ["background", "crack", "pothole"]
    assert info["input_size"] == 512 and info["variant"] == "fp32"


# --------------------------------------------------------- modèle réel (validation)
@needs_model
@needs_data
def test_prediction_on_validation_image(engine):
    row = validation_rows()[0]
    data = (REPO_ROOT / row["image"]).read_bytes()
    res = engine.predict_bytes(data)
    h, w = decode_image(data).shape[:2]
    assert res.mask.shape == (h, w) and res.mask.dtype == np.uint8
    assert set(np.unique(res.mask)) <= {0, 1, 2}
    assert abs(sum(s["pixel_ratio"] for s in res.class_stats) - 1.0) < 1e-9
    for r in res.regions:
        x1, y1, x2, y2 = r["bbox"]
        assert 0 <= x1 < x2 <= w and 0 <= y1 < y2 <= h
    assert {
        "decode_ms",
        "preprocess_ms",
        "inference_ms",
        "postprocess_ms",
        "total_ms",
    } <= set(res.timing_ms)


@needs_model
@needs_data
def test_parity_preprocessing_and_logits_on_validation(engine, monkeypatch):
    """Critères 1 et 2 : prétraitement = SegDataset('val') (≤ 1e-4) ; logits = ORT direct."""
    pytest.importorskip("torch")
    monkeypatch.chdir(REPO_ROOT)
    from src.data.dataset import (
        SegDataset,
    )  # environnement d'entraînement (pas le backend)

    ds = SegDataset(str(MANIFEST.relative_to(REPO_ROOT)), "val", 512)
    index = {r: i for i, r in enumerate(ds.df["image"].astype(str))}
    direct = ort.InferenceSession(str(FP32_PATH), providers=["CPUExecutionProvider"])
    rows = validation_rows()
    assert len(rows) == 12
    worst_pre, worst_logit = 0.0, 0.0
    for row in rows:
        x_ref = ds[index[row["image"]]][0][
            None
        ].numpy()  # lecture sans EXIF (entraînement)
        with Image.open(REPO_ROOT / row["image"]) as im:
            raw = np.array(
                im.convert("RGB")
            )  # même lecture brute pour comparer la recette
        x = engine.preprocess(raw)
        worst_pre = max(worst_pre, float(np.abs(x - x_ref).max()))
        a = engine.run_logits(x)
        b = direct.run(None, {direct.get_inputs()[0].name: x})[0]
        worst_logit = max(worst_logit, float(np.abs(a - b).max()))
        assert np.array_equal(a.argmax(1), b.argmax(1))
    assert worst_pre <= 1e-4, worst_pre
    assert worst_logit <= 1e-5, worst_logit


@pytest.mark.skipif(not INT8_PATH.is_file(), reason="modèle INT8 absent (dvc pull)")
def test_int8_variant_loads_and_predicts():
    eng = SegmentationEngine(get_settings({"MODEL_VARIANT": "int8"})).load()
    res = eng.predict_array(np.full((40, 60, 3), 120, np.uint8))
    assert res.mask.shape == (40, 60)
    assert eng.model_info()["onnx_sha256"] == VARIANTS["int8"][1]


# ----------------------------------------------------------------------------- isolation
def test_backend_does_not_import_torch():
    code = (
        "import sys; import backend.app.config, backend.app.inference; "
        "assert 'torch' not in sys.modules, 'torch importé'"
    )
    subprocess.run([sys.executable, "-c", code], cwd=REPO_ROOT, check=True)
