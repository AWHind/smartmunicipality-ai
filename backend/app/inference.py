"""Moteur d'inférence ONNX de segmentation sémantique (sans PyTorch).

Chaîne : octets d'image -> décodage (PIL, orientation EXIF corrigée, RGB) -> prétraitement
identique à l'entraînement (resize 512×512 bilinéaire OpenCV, /255, normalisation ImageNet, NCHW)
-> ONNX Runtime -> logits [1, C, 512, 512] -> softmax / argmax -> masque de classes remis à la
taille d'origine (plus proche voisin) -> statistiques par classe -> zones (composantes connexes
de chaque classe d'intérêt : boîte, contour, confiance moyenne).

Les zones sont extraites sur la grille du modèle (512×512) puis remises à l'échelle de l'image
d'origine : c'est la résolution à laquelle le modèle décide réellement.
"""

import base64
import hashlib
import io
import json
import time
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np
import onnxruntime as ort
from PIL import Image, ImageOps, UnidentifiedImageError


class ModelNotLoadedError(RuntimeError):
    """Modèle absent, illisible ou d'empreinte inattendue (l'API répondra 503)."""


class InvalidImageError(ValueError):
    """Octets qui ne forment pas une image décodable (l'API répondra 400)."""


# ----------------------------------------------------------------------------- utilitaires
def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def decode_image(data):
    """Octets -> tableau RGB uint8 (H, W, 3), orientation EXIF appliquée.

    L'orientation EXIF est appliquée pour que le masque corresponde à l'image telle qu'un
    navigateur l'affiche (décision du 24/11/2026). Les images en niveaux de gris, palette ou
    avec canal alpha sont converties en RGB.
    """
    if not data:
        raise InvalidImageError("fichier vide")
    try:
        with Image.open(io.BytesIO(data)) as im:
            im.load()
            im = ImageOps.exif_transpose(im)
            rgb = np.array(im.convert("RGB"))
    except (
        UnidentifiedImageError,
        OSError,
        ValueError,
        Image.DecompressionBombError,
    ) as e:
        raise InvalidImageError(f"image illisible : {e}") from e
    if rgb.ndim != 3 or rgb.shape[2] != 3 or min(rgb.shape[:2]) < 1:
        raise InvalidImageError("dimensions d'image invalides")
    return rgb


def preprocess(rgb, size, mean, std):
    """RGB uint8 (H, W, 3) -> float32 (1, 3, size, size), identique à l'entraînement.

    Même recette que ``SegDataset`` (albumentations Resize = cv2 INTER_LINEAR, Normalize
    ImageNet) et que ``src/models/export_onnx.py::reference_preprocess``.
    """
    img = cv2.resize(rgb, (size, size), interpolation=cv2.INTER_LINEAR)
    x = (img.astype(np.float32) / 255.0 - np.asarray(mean, np.float32)) / np.asarray(
        std, np.float32
    )
    return x.transpose(2, 0, 1)[None].astype(np.float32)


def softmax(logits, axis=0):
    z = logits - logits.max(axis=axis, keepdims=True)
    e = np.exp(z)
    return e / e.sum(axis=axis, keepdims=True)


def class_statistics(mask_full, mask_grid, probs, classes):
    """Part de pixels (image d'origine) et confiance moyenne (grille du modèle) par classe."""
    total = mask_full.size
    stats = []
    for cid, name in enumerate(classes):
        n_full = int((mask_full == cid).sum())
        sel = mask_grid == cid
        conf = float(probs[cid][sel].mean()) if sel.any() else 0.0
        stats.append(
            {
                "class_id": cid,
                "class_name": name,
                "pixel_count": n_full,
                "pixel_ratio": n_full / total,
                "mean_confidence": conf,
            }
        )
    return stats


def extract_regions(
    mask_grid,
    probs,
    classes,
    image_size,
    min_pixels=16,
    max_per_class=100,
    epsilon=1.0,
    background_id=0,
):
    """Zones par classe d'intérêt : composantes connexes (8-connexité) sur la grille du modèle.

    Retourne, en pixels de l'image d'origine : ``bbox`` [x1, y1, x2, y2] (x2, y2 exclusifs),
    ``polygon`` [[x, y], ...] (contour externe principal simplifié), ``area_pixels`` (grille),
    ``area_ratio`` (part de l'image) et ``confidence`` (probabilité moyenne de la classe
    sur la zone).
    """
    gh, gw = mask_grid.shape
    width, height = image_size
    sx, sy = width / gw, height / gh
    regions = []
    for cid, name in enumerate(classes):
        if cid == background_id:
            continue
        binary = (mask_grid == cid).astype(np.uint8)
        if not binary.any():
            continue
        n, labels, stats, _ = cv2.connectedComponentsWithStats(binary, connectivity=8)
        comps = [i for i in range(1, n) if stats[i, cv2.CC_STAT_AREA] >= min_pixels]
        comps.sort(key=lambda i: -stats[i, cv2.CC_STAT_AREA])
        for i in comps[:max_per_class]:
            x, y, w, h, area = (int(v) for v in stats[i])
            comp = labels == i
            contours, _ = cv2.findContours(
                comp.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
            )
            contour = max(contours, key=cv2.contourArea)
            if epsilon > 0:
                contour = cv2.approxPolyDP(contour, epsilon, True)
            pts = contour.reshape(-1, 2).astype(np.float64)
            polygon = [
                [
                    float(min(max(px * sx, 0.0), width)),
                    float(min(max(py * sy, 0.0), height)),
                ]
                for px, py in pts
            ]
            regions.append(
                {
                    "class_id": cid,
                    "class_name": name,
                    "confidence": float(probs[cid][comp].mean()),
                    "bbox": [
                        float(x * sx),
                        float(y * sy),
                        float(min((x + w) * sx, width)),
                        float(min((y + h) * sy, height)),
                    ],
                    "polygon": polygon,
                    "area_pixels": area,
                    "area_ratio": area / float(gh * gw),
                }
            )
    return regions


def colorize(mask, colors):
    """Masque de classes (H, W) -> image RGB uint8 avec la palette d'affichage."""
    palette = np.asarray(colors, dtype=np.uint8)
    return palette[mask]


def mask_to_png(mask):
    """Masque de classes uint8 -> PNG (octets), valeurs = indices de classe."""
    ok, buf = cv2.imencode(".png", mask.astype(np.uint8))
    if not ok:
        raise RuntimeError("encodage PNG impossible")
    return buf.tobytes()


def mask_to_base64_png(mask):
    return base64.b64encode(mask_to_png(mask)).decode("ascii")


# ----------------------------------------------------------------------------- moteur
@dataclass
class PredictionResult:
    image_width: int
    image_height: int
    mask: np.ndarray  # (H, W) uint8, indices de classe, taille d'origine
    class_stats: list
    regions: list
    timing_ms: dict
    model: dict = field(default_factory=dict)


class SegmentationEngine:
    """Charge un modèle ONNX vérifié et produit masque, statistiques et zones."""

    def __init__(self, settings):
        self.settings = settings
        self.session = None
        self.metadata = None
        self.model_sha256 = None
        self.load_error = None

    # -- chargement
    @property
    def is_loaded(self):
        return self.session is not None

    def load(self):
        """Charge métadonnées et modèle ; lève ModelNotLoadedError en cas de problème."""
        s = self.settings
        try:
            if not s.metadata_path.is_file():
                raise ModelNotLoadedError(f"métadonnées absentes : {s.metadata_path}")
            meta = json.loads(s.metadata_path.read_text(encoding="utf-8"))
            if not s.model_path.is_file():
                raise ModelNotLoadedError(f"modèle absent : {s.model_path}")
            digest = sha256_file(s.model_path)
            if s.model_sha256 and digest != s.model_sha256:
                raise ModelNotLoadedError(
                    f"empreinte du modèle inattendue : {digest} (attendu {s.model_sha256})"
                )
            opts = ort.SessionOptions()
            opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
            if s.ort_intra_op_threads > 0:
                opts.intra_op_num_threads = s.ort_intra_op_threads
            session = ort.InferenceSession(
                str(s.model_path), opts, providers=["CPUExecutionProvider"]
            )
            self._check_io(session, meta)
        except ModelNotLoadedError as e:
            self.load_error = str(e)
            raise
        except Exception as e:  # fichier corrompu, graphe invalide, JSON illisible…
            self.load_error = f"chargement impossible : {e}"
            raise ModelNotLoadedError(self.load_error) from e
        self.metadata, self.model_sha256, self.session = meta, digest, session
        self.load_error = None
        self._warmup()
        return self

    @staticmethod
    def _check_io(session, meta):
        size = meta["input"]["shape"][2]
        n_classes = len(meta["classes"])
        inp, out = session.get_inputs()[0], session.get_outputs()[0]
        if inp.shape[1:] != [3, size, size]:
            raise ModelNotLoadedError(f"entrée du modèle inattendue : {inp.shape}")
        if out.shape[1] != n_classes:
            raise ModelNotLoadedError(f"sortie du modèle inattendue : {out.shape}")

    def _warmup(self):
        size = self.input_size
        self.session.run(
            None, {self.input_name: np.zeros((1, 3, size, size), np.float32)}
        )

    # -- propriétés du modèle
    @property
    def input_name(self):
        return self.session.get_inputs()[0].name

    @property
    def input_size(self):
        return int(self.metadata["input"]["shape"][2])

    @property
    def classes(self):
        return [c["name"] for c in self.metadata["classes"]]

    @property
    def colors(self):
        return [c["color"] for c in self.metadata["classes"]]

    @property
    def mean(self):
        return self.metadata["preprocessing"]["normalize_mean"]

    @property
    def std(self):
        return self.metadata["preprocessing"]["normalize_std"]

    def model_info(self):
        m = self.metadata or {}
        return {
            "model_id": m.get("model_id"),
            "architecture": m.get("architecture"),
            "variant": self.settings.model_variant,
            "onnx_file": Path(self.settings.model_path).name,
            "onnx_sha256": self.model_sha256,
            "opset": m.get("opset"),
            "input_size": self.input_size if self.metadata else None,
            "classes": self.classes if self.metadata else [],
            "colors": self.colors if self.metadata else [],
            "val_miou_fg": m.get("val_miou_fg"),
            "mlflow_run_id": m.get("mlflow_run_id"),
            "provider": self.session.get_providers()[0] if self.session else None,
        }

    # -- inférence
    def preprocess(self, rgb):
        return preprocess(rgb, self.input_size, self.mean, self.std)

    def run_logits(self, x):
        """Tenseur prétraité (N, 3, S, S) -> logits float32 (N, C, S, S)."""
        if not self.is_loaded:
            raise ModelNotLoadedError(self.load_error or "modèle non chargé")
        return self.session.run(None, {self.input_name: x})[0]

    def predict_array(self, rgb):
        """Image RGB uint8 déjà décodée -> PredictionResult."""
        if not self.is_loaded:
            raise ModelNotLoadedError(self.load_error or "modèle non chargé")
        t0 = time.perf_counter()
        x = self.preprocess(rgb)
        t1 = time.perf_counter()
        logits = self.run_logits(x)[0]
        t2 = time.perf_counter()
        probs = softmax(logits, axis=0)
        mask_grid = logits.argmax(axis=0).astype(np.uint8)
        height, width = rgb.shape[:2]
        mask_full = cv2.resize(
            mask_grid, (width, height), interpolation=cv2.INTER_NEAREST
        )
        s = self.settings
        stats = class_statistics(mask_full, mask_grid, probs, self.classes)
        regions = extract_regions(
            mask_grid,
            probs,
            self.classes,
            (width, height),
            min_pixels=s.min_region_pixels,
            max_per_class=s.max_regions_per_class,
            epsilon=s.polygon_epsilon,
        )
        t3 = time.perf_counter()
        timing = {
            "preprocess_ms": (t1 - t0) * 1000,
            "inference_ms": (t2 - t1) * 1000,
            "postprocess_ms": (t3 - t2) * 1000,
            "total_ms": (t3 - t0) * 1000,
        }
        return PredictionResult(
            image_width=width,
            image_height=height,
            mask=mask_full,
            class_stats=stats,
            regions=regions,
            timing_ms=timing,
            model=self.model_info(),
        )

    def predict_bytes(self, data):
        """Octets d'un fichier image -> PredictionResult (décodage compris dans le total)."""
        t0 = time.perf_counter()
        rgb = decode_image(data)
        decode_ms = (time.perf_counter() - t0) * 1000
        result = self.predict_array(rgb)
        result.timing_ms["decode_ms"] = decode_ms
        result.timing_ms["total_ms"] += decode_ms
        return result
