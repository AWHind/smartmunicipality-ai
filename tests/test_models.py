"""Passe avant, pertes et gradients pour les deux architectures (CPU).

Les tests de gradients font une seule rétropropagation, sans optimiseur : aucun poids n'est
mis à jour. Seule la mini-boucle (``real_training``) entraîne ; elle est ignorée par défaut.
"""

import pytest
import torch

from src.models.architecture import build_model
from src.models.train import SegLoss

ARCHS = [("unet", "resnet34"), ("deeplabv3plus", "resnet50")]


@pytest.mark.parametrize("arch,encoder", ARCHS)
def test_forward_shape(arch, encoder):
    torch.manual_seed(0)
    model = build_model(arch, encoder, 3, pretrained=False).eval()
    with torch.no_grad():
        out = model(torch.randn(2, 3, 128, 128))
    assert out.shape == (2, 3, 128, 128)
    assert torch.isfinite(out).all()


@pytest.mark.parametrize("kind", ["ce_dice", "ce", "dice"])
def test_losses_finite_and_differentiable(kind):
    logits = torch.randn(2, 3, 16, 16, requires_grad=True)
    target = torch.randint(0, 3, (2, 16, 16))
    w = torch.tensor([0.2, 1.4, 1.4]) if kind != "dice" else None
    loss = SegLoss(kind, w)(logits, target)
    assert torch.isfinite(loss) and loss.ndim == 0
    loss.backward()
    assert logits.grad is not None and logits.grad.abs().sum() > 0


def test_loss_components():
    logits, target = torch.randn(1, 3, 8, 8), torch.randint(0, 3, (1, 8, 8))
    ce, dice, both = (SegLoss(k)(logits, target) for k in ("ce", "dice", "ce_dice"))
    assert torch.isclose(both, ce + dice)
    with pytest.raises(ValueError):
        SegLoss("focal")


@pytest.mark.parametrize("arch,encoder", ARCHS)
def test_gradients_reach_encoder_and_head(arch, encoder):
    torch.manual_seed(0)
    model = build_model(arch, encoder, 3, pretrained=False).train()
    x, y = torch.randn(2, 3, 64, 64), torch.randint(0, 3, (2, 64, 64))
    SegLoss("ce_dice")(model(x), y).backward()
    no_grad = [
        n for n, p in model.named_parameters() if p.requires_grad and p.grad is None
    ]
    assert not no_grad, no_grad[:5]
    assert model.encoder.conv1.weight.grad.abs().sum() > 0
    assert model.segmentation_head[0].weight.grad.abs().sum() > 0


@pytest.mark.parametrize("kind", ["ce_dice", "ce", "dice"])
def test_loss_rewards_correct_predictions(kind):
    """Sans entraîner : plus les logits désignent la bonne classe, plus la perte est faible."""
    target = torch.zeros(2, 16, 16, dtype=torch.long)
    target[:, 4:8, :] = 1
    target[:, 10:14, 10:14] = 2
    good = torch.nn.functional.one_hot(target, 3).permute(0, 3, 1, 2).float()
    crit = SegLoss(kind, torch.tensor([0.3, 1.3, 1.4]) if kind != "dice" else None)
    losses = [crit(k * good, target).item() for k in (-10, 0, 2, 10)]
    assert losses == sorted(losses, reverse=True) and losses[-1] < 0.05 * losses[1]


@pytest.mark.real_training
def test_small_loop_overfits_one_batch():
    torch.manual_seed(0)
    model = build_model("unet", "resnet34", 3, pretrained=False).train()
    x = torch.randn(2, 3, 64, 64)
    y = torch.zeros(2, 64, 64, dtype=torch.long)
    y[:, 20:30, :] = 1
    y[:, 40:50, 40:50] = 2
    crit = SegLoss("ce_dice", torch.tensor([0.3, 1.3, 1.4]))
    opt = torch.optim.AdamW(model.parameters(), lr=1e-3)
    losses = []
    for _ in range(25):
        opt.zero_grad()
        loss = crit(model(x), y)
        loss.backward()
        opt.step()
        losses.append(loss.item())
    assert losses[-1] < 0.5 * losses[0], losses
