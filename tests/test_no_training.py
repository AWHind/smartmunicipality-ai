"""Garde-fou de conftest.py : aucun test ne peut entraîner un modèle, surtout pas en CI."""

import subprocess
import sys

import pytest
import torch

from tests.conftest import training_tests_allowed


@pytest.mark.parametrize("optimizer", [torch.optim.AdamW, torch.optim.SGD])
def test_real_optimizer_step_is_refused(optimizer):
    weight = torch.nn.Parameter(torch.ones(2))
    weight.sum().backward()
    with pytest.raises(AssertionError, match="Entraînement interdit"):
        optimizer([weight], lr=0.1).step()
    assert torch.equal(weight.detach(), torch.ones(2))


@pytest.mark.parametrize(
    "module", ["src.models.train", "src.models.run_all", "src.pipeline.train_stage"]
)
def test_training_subprocess_is_refused(module):
    with pytest.raises(AssertionError, match="Entraînement interdit"):
        subprocess.run([sys.executable, "-m", module, "--help"])


def test_no_learning_keeps_initial_weights(project, no_learning):
    """Preuve sur un run complet : les poids sauvegardés sont les poids initiaux."""
    from src.models import train
    from src.models.architecture import build_model
    from tests.conftest import TRAIN_ARGS

    run_dir = train.main(TRAIN_ARGS + ["--epochs", "2"])
    train.set_seed(42)  # graine de configs/test_run.yaml
    initial = build_model("unet", "resnet34", 3, pretrained=False).state_dict()
    for name in ("best.pt", "last.pt"):
        saved = torch.load(run_dir / name, weights_only=False)["model_state"]
        assert saved.keys() == initial.keys()
        assert all(torch.equal(saved[k], initial[k]) for k in initial), name


def test_real_training_never_allowed_in_ci():
    allowed = {"ALLOW_TRAINING_TESTS": "1"}
    assert training_tests_allowed(allowed)
    assert not training_tests_allowed({})
    assert not training_tests_allowed(allowed | {"GITHUB_ACTIONS": "true"})
    assert not training_tests_allowed(allowed | {"CI": "true"})
