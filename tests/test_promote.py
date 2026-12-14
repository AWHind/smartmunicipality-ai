"""Tests de la promotion : base MLflow temporaire, fichiers factices, aucun vrai modèle."""

import pytest
from mlflow import MlflowClient

from src.models import promote as pro
from src.pipeline import sha256


@pytest.fixture
def store(tmp_path, monkeypatch):
    """Deux versions validées ; la v1 est en staging et correspond au fichier servi."""
    monkeypatch.chdir(tmp_path)
    served = tmp_path / "served.onnx"
    served.write_bytes(b"v1")
    client = MlflowClient(f"sqlite:///{(tmp_path / 'mlflow.db').as_posix()}")
    client.create_registered_model(pro.MODEL)
    for content in (b"v1", b"v2"):
        (tmp_path / "f").write_bytes(content)
        tags = {"parity_verdict": "true", "onnx_sha256": sha256(tmp_path / "f")}
        client.create_model_version(pro.MODEL, tmp_path.as_uri(), tags=tags)
    client.set_registered_model_alias(pro.MODEL, "staging", "1")
    return client, served


def _production(client):
    version = pro.by_alias(client, "production")
    return version and str(version.version)


def test_promotion_is_a_dry_run_by_default(store):
    client, served = store
    assert "--apply" in pro.promote(client, "1", served=served)
    assert _production(client) is None


def test_only_the_staging_and_served_version_is_promoted(store):
    client, served = store
    with pytest.raises(SystemExit, match="staging.*différent"):
        pro.promote(client, "2", apply=True, served=served)
    client.set_model_version_tag(pro.MODEL, "1", "parity_verdict", "false")
    with pytest.raises(SystemExit, match="parité"):
        pro.promote(client, "1", apply=True, served=served)
    with pytest.raises(SystemExit, match="absent"):
        pro.promote(client, "1", apply=True, served="absent.onnx")
    assert _production(client) is None


def test_promotion_then_rollback(store):
    client, served = store
    pro.promote(client, "1", apply=True, served=served)
    assert _production(client) == "1"
    with pytest.raises(SystemExit, match="précédente"):
        pro.rollback(client, apply=True)
    served.write_bytes(b"v2")  # nouvelle version servie, puis validée en staging
    client.set_registered_model_alias(pro.MODEL, "staging", "2")
    pro.promote(client, "2", apply=True, served=served)
    assert _production(client) == "2"
    assert "--apply" in pro.rollback(client) and _production(client) == "2"
    pro.rollback(client, apply=True)
    assert _production(client) == "1"


def test_missing_store_is_never_created(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit, match="absent"):
        pro.main(["status"])
    assert not list(tmp_path.iterdir())
