"""Sécurité de configuration (H1, M1, M2, M5) : refus des configurations de production dangereuses,
protection de /predict, CORS, /health, limitation des rechargements du JWKS.

Clés et jetons de test uniquement (voir test_auth.py) ; base SQLite temporaire.
"""

import http.server
import json
import threading
import time
import uuid

import pytest
from fastapi.testclient import TestClient

from backend.app.auth import Authenticator, AuthSettings, SupabaseJWTVerifier
from backend.app.db import Persistence, PersistenceSettings
from backend.app.main import create_app
from backend.app.security import (
    InsecureConfiguration,
    SecuritySettings,
    security_settings_from_env,
)
from test_api import FakeEngine, _png
from test_auth import KEY, SETTINGS, SUPABASE_URL, A, KeyPair, StaticKeys, token


def supabase_auth():
    return Authenticator(
        SETTINGS, verifier=SupabaseJWTVerifier(SETTINGS, StaticKeys(KEY))
    )


PROD = SecuritySettings(
    "production", public_predict=False, cors_origins=("https://app.example",)
)


# ----------------------------------------------------------------------------- H1
@pytest.mark.parametrize(
    "auth, security, message",
    [
        (Authenticator(AuthSettings(mode="local")), PROD, "AUTH_MODE"),
        (
            Authenticator(AuthSettings(mode="supabase", supabase_url=None)),
            PROD,
            "SUPABASE_URL",
        ),
        (
            supabase_auth(),
            SecuritySettings("production", True, ("https://app.example",)),
            "PUBLIC_PREDICT",
        ),
        (
            supabase_auth(),
            SecuritySettings("production", False, ("*",)),
            "CORS_ORIGINS",
        ),
    ],
)
def test_production_refuses_insecure_configuration(auth, security, message):
    with pytest.raises(InsecureConfiguration, match=message):
        create_app(engine=FakeEngine(), persistence=None, auth=auth, security=security)


def test_production_from_environment_refuses_local_mode(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("AUTH_MODE", "local")
    with pytest.raises(InsecureConfiguration):
        create_app(engine=FakeEngine(), persistence=None)


def test_unknown_environment_is_refused():
    with pytest.raises(InsecureConfiguration, match="APP_ENV"):
        security_settings_from_env({"APP_ENV": "prod"})
    with pytest.raises(InsecureConfiguration):
        security_settings_from_env({"PUBLIC_PREDICT": "maybe"})


def test_local_mode_is_allowed_in_development_and_test():
    for env in ("development", "test"):
        app = create_app(
            engine=FakeEngine(),
            persistence=None,
            auth=Authenticator(AuthSettings(mode="local")),
            security=SecuritySettings(env, True, ("http://localhost:3000",)),
        )
        assert app.state.auth.settings.mode == "local"


def test_defaults():
    s = security_settings_from_env({})
    assert s.environment == "development" and s.public_predict is True
    assert s.cors_origins == ("http://localhost:3000", "http://127.0.0.1:3000")
    assert security_settings_from_env({"APP_ENV": "production"}).public_predict is False


# ----------------------------------------------------------------------------- M2 /predict
def test_production_predict_requires_a_valid_token():
    with TestClient(
        create_app(
            engine=FakeEngine(), persistence=None, auth=supabase_auth(), security=PROD
        )
    ) as c:
        files = {"file": ("a.png", _png(), "image/png")}
        r = c.post("/predict", files=files)
        assert r.status_code == 401 and r.json()["code"] == "UNAUTHORIZED"
        assert (
            c.post(
                "/predict/visualize", files={"file": ("a.png", _png(), "image/png")}
            ).status_code
            == 401
        )
        bad = c.post(
            "/predict",
            files={"file": ("a.png", _png(), "image/png")},
            headers={"Authorization": f"Bearer {token(exp_in=-120)}"},
        )
        assert bad.status_code == 401
        ok = c.post(
            "/predict", files={"file": ("a.png", _png(), "image/png")}, headers=A
        )
        assert ok.status_code == 200 and ok.json()["task"] == "road"
        assert c.get("/health").status_code == 200  # santé publique


def test_development_keeps_public_predict_unless_disabled():
    dev = SecuritySettings("development", True, ("http://localhost:3000",))
    with TestClient(
        create_app(
            engine=FakeEngine(), persistence=None, auth=supabase_auth(), security=dev
        )
    ) as c:
        assert (
            c.post(
                "/predict", files={"file": ("a.png", _png(), "image/png")}
            ).status_code
            == 200
        )
    locked = SecuritySettings("development", False, ("http://localhost:3000",))
    with TestClient(
        create_app(
            engine=FakeEngine(), persistence=None, auth=supabase_auth(), security=locked
        )
    ) as c:
        assert (
            c.post(
                "/predict", files={"file": ("a.png", _png(), "image/png")}
            ).status_code
            == 401
        )


# ----------------------------------------------------------------------------- M1 CORS
@pytest.mark.parametrize("origin", ["http://localhost:3000", "http://127.0.0.1:3000"])
def test_default_cors_accepts_localhost_and_loopback(origin):
    with TestClient(
        create_app(
            engine=FakeEngine(),
            persistence=None,
            auth=supabase_auth(),
            security=security_settings_from_env({}),
        )
    ) as c:
        r = c.options(
            "/inspections",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "PATCH",
                "Access-Control-Request-Headers": "authorization",
            },
        )
        assert (
            r.status_code == 200 and r.headers["access-control-allow-origin"] == origin
        )
        assert (
            c.options(
                "/inspections",
                headers={
                    "Origin": "http://evil.example",
                    "Access-Control-Request-Method": "GET",
                },
            ).status_code
            == 400
        )


# ----------------------------------------------------------------------------- /health
def test_health_reports_real_auth_mode_and_features(tmp_path):
    p = Persistence(
        PersistenceSettings(
            f"sqlite:///{(tmp_path / 'h.db').as_posix()}", tmp_path / "s"
        )
    )
    with TestClient(
        create_app(
            engine=FakeEngine(), persistence=p, auth=supabase_auth(), security=PROD
        )
    ) as c:
        h = c.get("/health").json()
    p.dispose()
    assert h["environment"] == "production" and h["auth_mode"] == "supabase"
    assert h["public_predict"] is False and h["persistence"] == "enabled"
    assert h["schema_version"] == p.schema_version
    assert (
        h["features"]["waste_detection"] is False
        and h["features"]["road_segmentation"] is True
    )
    assert h["features"]["gps_locations"] is True
    assert h["version"] == "1.3.0"
    with TestClient(
        create_app(
            engine=FakeEngine(),
            persistence=None,
            auth=Authenticator(AuthSettings(mode="local")),
        )
    ) as c:
        h = c.get("/health").json()
    assert h["auth_mode"] == "local" and h["persistence"] == "disabled"
    assert h["features"]["gps_locations"] is False and h["features"]["teams"] is False


# ----------------------------------------------------------------------------- M5 JWKS
def test_unknown_kids_cannot_force_repeated_jwks_downloads():
    hits = []
    body = json.dumps({"keys": [KEY.jwk]}).encode()

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            hits.append(time.monotonic())
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        settings = AuthSettings(
            mode="supabase",
            supabase_url=SUPABASE_URL,
            jwks_url=f"http://127.0.0.1:{server.server_port}/jwks.json",
            jwks_cooldown_seconds=60,
        )
        auth = Authenticator(settings)
        assert auth.authenticate(f"Bearer {token()}").user_id  # premier chargement
        for _ in range(25):  # 25 jetons forgés, chacun avec un kid inconnu différent
            forged = token(key=KeyPair(f"random-{uuid.uuid4()}"))
            with pytest.raises(Exception) as excinfo:
                auth.authenticate(f"Bearer {forged}")
            assert excinfo.value.reason == "invalid"
        assert len(hits) <= 2, hits  # au plus un rechargement pendant le délai minimal
        assert auth.authenticate(
            f"Bearer {token()}"
        ).user_id  # la vraie clé reste acceptée
    finally:
        server.shutdown()


def test_jwks_cooldown_is_configurable():
    from backend.app.auth import auth_settings_from_env

    assert auth_settings_from_env({}).jwks_cooldown_seconds == 60
    assert (
        auth_settings_from_env(
            {"JWKS_REFRESH_COOLDOWN_SECONDS": "5"}
        ).jwks_cooldown_seconds
        == 5
    )
