import math

import torch

from src.models.metrics import (
    confusion_batch,
    flat_metrics,
    metrics_from_confusion,
    run_eval,
)

CLASSES = ["background", "crack", "pothole"]


def test_known_confusion():
    # conf[vrai, prédit]
    conf = torch.tensor([[90, 5, 5], [2, 6, 2], [0, 1, 9]])
    m = metrics_from_confusion(conf, CLASSES)
    # crack : TP=6, FP=5+1=6, FN=2+2=4
    assert math.isclose(m["iou"]["crack"], 6 / 16)
    assert math.isclose(m["dice"]["crack"], 12 / 22)
    assert math.isclose(m["precision"]["crack"], 6 / 12)
    assert math.isclose(m["recall"]["crack"], 6 / 10)
    # pothole : TP=9, FP=5+2=7, FN=1
    assert math.isclose(m["iou"]["pothole"], 9 / 17)
    assert math.isclose(m["miou_fg"], (6 / 16 + 9 / 17) / 2)
    assert math.isclose(m["pixel_acc"], 105 / 120)
    assert m["n_pixels"] == 120


def test_absent_and_never_predicted_classes():
    conf = torch.tensor(
        [[50, 0, 0], [0, 0, 0], [3, 0, 0]]
    )  # crack absent ; pothole jamais prédit
    m = metrics_from_confusion(conf, CLASSES)
    assert math.isnan(m["iou"]["crack"]) and math.isnan(m["recall"]["crack"])
    assert math.isnan(m["precision"]["crack"])
    assert m["iou"]["pothole"] == 0 and m["precision"]["pothole"] == 0
    assert m["miou_fg"] == 0  # NaN exclu de la moyenne
    assert all(v == v for v in flat_metrics(m, "x_").values())  # aucun NaN exporté


def test_run_eval_matches_manual_count():
    class Fixed(torch.nn.Module):
        def forward(self, x):  # prédit toujours la classe 1
            out = torch.zeros(x.shape[0], 3, *x.shape[2:])
            out[:, 1] = 1
            return out

    y = torch.tensor([[[0, 1], [2, 1]]])
    loader = [(torch.zeros(1, 3, 2, 2), y)]
    conf, by = run_eval(Fixed(), loader, torch.device("cpu"), 3, groups=["g"])
    assert conf.tolist() == [[0, 1, 0], [0, 2, 0], [0, 1, 0]]
    assert by["g"].tolist() == conf.tolist()
    assert confusion_batch(y[0], torch.ones_like(y[0]), 3).sum() == 4
