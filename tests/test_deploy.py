"""Tests de deploy/deploy.py : Docker et HTTP remplacés par des doublures, aucun conteneur."""

import importlib.util
import io
import json
import tarfile
from pathlib import Path
from types import SimpleNamespace

import pytest

PATH = Path(__file__).resolve().parents[1] / "deploy" / "deploy.py"
HEALTH = {"model_loaded": True, "environment": "production", "public_predict": False}


def _archive(*names):
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        for name in names:
            tar.addfile(tarfile.TarInfo(name))
    return buffer.getvalue()


@pytest.fixture
def dep(tmp_path, monkeypatch):
    """Module chargé sur un dépôt temporaire ; ``broken`` : versions dont le modèle manque."""
    spec = importlib.util.spec_from_file_location("deploy_script", PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "REPO", tmp_path)
    monkeypatch.setattr(module, "CONFIG", tmp_path / "deploy")
    (tmp_path / "deploy").mkdir()
    for name in module.ENVIRONMENTS:
        text = "# commentaire\nBACKEND_PORT=1\nFRONTEND_PORT=2\nMONITORING=0\n"
        module.env_file(name).write_text(text, encoding="utf-8")
    fake = SimpleNamespace(module=module, commands=[], running={}, broken=set())
    fake.archive = _archive("smartmunicipality.db")

    def run(cmd, cwd, env, stdout=None):
        fake.commands.append(cmd)
        if "exec" in cmd:
            stdout.write(fake.archive)
        project = cmd[cmd.index("-p") + 1]
        if "up" in cmd:
            fake.running[project] = env["IMAGE_TAG"]
            return SimpleNamespace(returncode=int(env["IMAGE_TAG"] in fake.broken))
        return SimpleNamespace(returncode=0)

    def http(url, data=None):
        if data is not None:
            return 401, None
        if url.endswith("/metrics"):
            return 404, None
        return 200, HEALTH | {"model_version": "R1"}

    monkeypatch.setattr(module.subprocess, "run", run)
    monkeypatch.setattr(module, "http", http)
    return fake


def _tags(dep, environment):
    return [e["tag"] for e in dep.module.history(environment)]


def test_production_accepts_only_the_version_healthy_in_staging(dep):
    with pytest.raises(SystemExit, match="staging"):
        dep.module.main(["production", "deploy", "--tag", "v1"])
    assert not dep.commands  # refusée avant toute commande Docker
    dep.module.main(["staging", "deploy", "--tag", "v1"])
    dep.module.main(["production", "deploy", "--tag", "v1"])
    assert dep.running == {"sm-staging": "v1", "sm-production": "v1"}


def test_unhealthy_version_is_rolled_back_and_not_recorded(dep):
    dep.module.main(["staging", "deploy", "--tag", "v1"])
    dep.broken.add("v2")
    with pytest.raises(SystemExit, match="v1 est de nouveau en service"):
        dep.module.main(["staging", "deploy", "--tag", "v2"])
    assert dep.running["sm-staging"] == "v1" and _tags(dep, "staging") == ["v1"]
    with pytest.raises(SystemExit, match="staging"):
        dep.module.main(["production", "deploy", "--tag", "v2"])


def test_failed_first_deployment_is_reported(dep):
    dep.broken.add("v1")
    with pytest.raises(SystemExit, match="Aucune version précédente"):
        dep.module.main(["staging", "deploy", "--tag", "v1"])
    assert _tags(dep, "staging") == []


def test_manual_rollback(dep):
    for tag in ("v1", "v2"):
        dep.module.main(["staging", "deploy", "--tag", tag])
    dep.module.main(["staging", "rollback"])
    assert dep.running["sm-staging"] == "v1" and _tags(dep, "staging") == ["v1"]
    with pytest.raises(SystemExit, match="aucune version saine"):
        dep.module.main(["staging", "rollback"])


@pytest.mark.parametrize("tag", ["latest", "-v", "a/b", ""])
def test_ambiguous_tags_are_refused(dep, tag):
    with pytest.raises((SystemExit, dep.module.DeployError)):
        dep.module.deploy("staging", tag)
    assert not dep.commands


@pytest.mark.parametrize(
    "change",
    [{"model_loaded": False}, {"environment": "test"}, {"public_predict": True}],
)
def test_health_checks(dep, monkeypatch, change):
    health = HEALTH | {"model_version": "R1"} | change
    monkeypatch.setattr(dep.module, "http", lambda url, data=None: (200, health))
    with pytest.raises(dep.module.DeployError):
        dep.module.check("staging")


def test_commands_never_remove_data_nor_touch_other_projects(dep):
    dep.module.main(["staging", "deploy", "--tag", "v1"])
    for cmd in dep.commands:
        assert cmd[:4] == ["docker", "compose", "-p", "sm-staging"]
        assert not {"down", "rm", "-v", "build", "--build"} & set(cmd)
        assert cmd[cmd.index("docker-compose.deploy.yml") + 1] in ("pull", "up")


def test_missing_environment_file(dep):
    dep.module.env_file("staging").unlink()
    with pytest.raises(SystemExit, match="staging.env.example"):
        dep.module.main(["staging", "deploy", "--tag", "v1"])


def _deploy_everywhere(dep, tag):
    dep.module.main(["staging", "deploy", "--tag", tag])
    dep.module.main(["production", "deploy", "--tag", tag])


def test_production_is_backed_up_before_each_new_version(dep):
    backups = dep.module.CONFIG / "backups" / "production"
    _deploy_everywhere(dep, "v1")
    assert not backups.exists()  # première version : rien à sauvegarder
    dep.commands.clear()
    _deploy_everywhere(dep, "v2")
    steps = [next(a for a in c if a in ("exec", "pull", "up")) for c in dep.commands]
    assert steps == ["pull", "up", "exec", "pull", "up"]  # staging, puis production
    assert len(list(backups.glob("*.tar.gz"))) == 1


@pytest.mark.parametrize("archive", [b"", b"illisible", _archive("storage")])
def test_failed_backup_stops_the_deployment(dep, archive):
    _deploy_everywhere(dep, "v1")
    dep.module.main(["staging", "deploy", "--tag", "v2"])
    dep.archive = archive
    with pytest.raises(SystemExit, match="sauvegarde"):
        dep.module.main(["production", "deploy", "--tag", "v2"])
    assert dep.running["sm-production"] == "v1" and _tags(dep, "production") == ["v1"]


def test_domain_adds_a_checked_https_proxy(dep, monkeypatch):
    path = dep.module.env_file("staging")
    path.write_text(path.read_text() + "DOMAIN=example.org\n", encoding="utf-8")
    urls, real = [], dep.module.http
    monkeypatch.setattr(
        dep.module, "http", lambda u, data=None: (urls.append(u), real(u, data))[1]
    )
    dep.module.main(["staging", "deploy", "--tag", "v1"])
    assert "docker-compose.https.yml" in dep.commands[-1]
    assert "https://example.org/api/backend/health" in urls
    assert "docker-compose.server.yml" not in dep.commands[-1]  # MONITORING=0


def test_server_monitoring_targets_the_public_address(dep):
    path = dep.module.env_file("staging")
    text = path.read_text().replace("MONITORING=0", "MONITORING=1")
    path.write_text(text + "DOMAIN=example.org\n", encoding="utf-8")
    dep.module.main(["staging", "deploy", "--tag", "v1"])
    files = [a for a in dep.commands[-1] if a.endswith(".yml")]
    assert files[-2:] == ["docker-compose.server.yml", "docker-compose.deploy.yml"]
    folder = dep.module.CONFIG / "state" / "prometheus-staging"
    (target,) = json.loads((folder / "site.json").read_text(encoding="utf-8"))
    assert target["labels"] == {"environment": "staging"}
    assert target["targets"][0] == "https://example.org/"


def test_version_without_valid_https_is_refused(dep, monkeypatch):
    dep.module.main(["staging", "deploy", "--tag", "v1"])
    path = dep.module.env_file("staging")
    path.write_text(path.read_text() + "DOMAIN=example.org\n", encoding="utf-8")
    monkeypatch.setattr(dep.module, "HTTPS_SECONDS", 0)
    monkeypatch.setattr(dep.module.time, "sleep", lambda s: None)
    real = dep.module.http

    def http(url, data=None):
        if url.startswith("https://"):
            raise dep.module.DeployError("certificat invalide")
        return real(url, data)

    monkeypatch.setattr(dep.module, "http", http)
    with pytest.raises(dep.module.DeployError, match="certificat invalide"):
        dep.module.check("staging")
