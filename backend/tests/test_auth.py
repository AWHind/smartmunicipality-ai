"""Tests P2 : vérification des jetons Supabase et isolation des inspections par utilisateur.

Aucune donnée d'authentification réelle : une paire de clés EC P-256 est générée pour les
tests, et le JWKS correspondant est servi localement (objet en mémoire, ou petit serveur HTTP
local pour le chemin ``PyJWKClient`` réel). Même algorithme (ES256) et mêmes revendications que
les jetons d'accès Supabase du projet.
"""

import http.server
import json
import logging
import threading
import time
import uuid

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient
from sqlalchemy import select

from backend.app.auth import (
    LOCAL_PRINCIPAL,
    Authenticator,
    AuthSettings,
    SupabaseJWTVerifier,
    auth_settings_from_env,
)
from backend.app.db import Persistence, PersistenceSettings
from backend.app.db_models import Image, Inspection
from backend.app.main import create_app
from backend.app.schemas import ErrorResponse
from test_api import _png
from test_inspections import PersistFakeEngine, _count, _files, _jpeg

SUPABASE_URL = "https://test-project.supabase.co"
ISSUER = f"{SUPABASE_URL}/auth/v1"
SETTINGS = AuthSettings(mode="supabase", supabase_url=SUPABASE_URL)
USER_A = str(uuid.UUID(int=1))
USER_B = str(uuid.UUID(int=2))


class KeyPair:
    def __init__(self, kid):
        self.kid = kid
        self.private = ec.generate_private_key(ec.SECP256R1())
        jwk = json.loads(jwt.algorithms.ECAlgorithm.to_jwk(self.private.public_key()))
        self.jwk = {**jwk, "kid": kid, "alg": "ES256", "use": "sig"}


KEY = KeyPair("test-key-1")
OTHER_KEY = KeyPair("test-key-1")  # même kid, autre clé : signature invalide


class StaticKeys:
    """Fournisseur de clés en mémoire (même interface que PyJWKClient)."""

    def __init__(self, *pairs):
        self.jwks = jwt.PyJWKSet.from_dict({"keys": [p.jwk for p in pairs]})

    def get_signing_key_from_jwt(self, token):
        kid = jwt.get_unverified_header(token).get("kid")
        for key in self.jwks.keys:
            if key.key_id == kid:
                return key
        raise jwt.PyJWKClientError("kid inconnu")


def token(
    sub=USER_A,
    key=KEY,
    exp_in=3600,
    iss=ISSUER,
    aud="authenticated",
    role="authenticated",
    alg="ES256",
    drop=(),
    **extra,
):
    now = int(time.time())
    claims = {
        "sub": sub,
        "iss": iss,
        "aud": aud,
        "role": role,
        "iat": now - 10,
        "exp": now + exp_in,
        "email": f"{sub[-1]}@example.test",
        "aal": "aal1",
        "session_id": str(uuid.uuid4()),
        "is_anonymous": False,
        **extra,
    }
    for name in drop:
        claims.pop(name, None)
    return jwt.encode(claims, key.private, algorithm=alg, headers={"kid": key.kid})


def bearer(tok):
    return {"Authorization": f"Bearer {tok}"}


A = bearer(token(USER_A))
B = bearer(token(USER_B))


@pytest.fixture
def persistence(tmp_path):
    p = Persistence(
        PersistenceSettings(
            f"sqlite:///{(tmp_path / 'a.db').as_posix()}", tmp_path / "s"
        )
    )
    yield p
    p.dispose()


@pytest.fixture
def authenticator():
    return Authenticator(
        SETTINGS, verifier=SupabaseJWTVerifier(SETTINGS, key_provider=StaticKeys(KEY))
    )


@pytest.fixture
def fake():
    return PersistFakeEngine()


@pytest.fixture
def client(fake, persistence, authenticator):
    app = create_app(engine=fake, persistence=persistence, auth=authenticator)
    with TestClient(app) as c:
        yield c


def post(client, data=None, headers=A, name="road.png", task="road"):
    return client.post(
        "/inspections",
        files={"file": (name, data if data is not None else _png(96, 64), "image/png")},
        data={"task": task},
        headers=headers,
    )


def err(resp, status, code):
    assert resp.status_code == status, resp.text
    body = ErrorResponse.model_validate(resp.json())
    assert body.code == code
    return body


ROUTES = [
    ("get", "/inspections"),
    ("get", "/inspections/1"),
    ("get", "/inspections/1/image"),
    ("get", "/inspections/1/mask"),
    ("patch", "/inspections/1"),
]


def call(client, method, path, headers=None):
    if method == "patch":
        return client.patch(path, json={"status": "resolved"}, headers=headers or {})
    return client.get(path, headers=headers or {})


# ----------------------------------------------------------------------------- 401
@pytest.mark.parametrize("method,path", ROUTES)
def test_missing_token_is_401_on_every_route(client, method, path):
    r = call(client, method, path)
    body = err(r, 401, "UNAUTHORIZED")
    assert body.detail == {"reason": "missing"}
    assert r.headers["www-authenticate"].startswith("Bearer")


def test_missing_token_on_create_is_401_without_inference(client, fake, persistence):
    err(post(client, headers={}), 401, "UNAUTHORIZED")
    assert fake.calls == 0 and _count(persistence, Inspection) == 0


BAD_TOKENS = {
    "not a jwt": ("not-a-jwt", "malformed"),
    "two segments": ("abc.def", "malformed"),
    "garbage segments": ("aaa.bbb.ccc", "malformed"),
    "expired": (token(exp_in=-120), "expired"),
    "invalid signature (other key, same kid)": (token(key=OTHER_KEY), "invalid"),
    "tampered payload": (None, "invalid"),
    "unknown kid": (token(key=KeyPair("unknown-kid")), "invalid"),
    "wrong issuer": (token(iss="https://evil.supabase.co/auth/v1"), "invalid"),
    "wrong audience": (token(aud="anon"), "invalid"),
    "anon role": (token(role="anon"), "invalid"),
    "service_role": (token(role="service_role"), "invalid"),
    "no sub": (token(drop=("sub",)), "invalid"),
    "empty sub": (token(sub=" "), "invalid"),
    "no exp": (token(drop=("exp",)), "invalid"),
    "anonymous user": (token(is_anonymous=True), "invalid"),
    "reserved local principal": (token(sub=LOCAL_PRINCIPAL), "invalid"),
    "HS256 with a shared secret": (
        jwt.encode(
            {
                "sub": USER_A,
                "iss": ISSUER,
                "aud": "authenticated",
                "role": "authenticated",
                "iat": int(time.time()),
                "exp": int(time.time()) + 600,
            },
            "secret-key-for-tests-only-32-bytes!",
            algorithm="HS256",
            headers={"kid": KEY.kid},
        ),
        "invalid",
    ),
    "alg none": (
        jwt.encode(
            {
                "sub": USER_A,
                "iss": ISSUER,
                "aud": "authenticated",
                "role": "authenticated",
                "iat": int(time.time()),
                "exp": int(time.time()) + 600,
            },
            None,
            algorithm="none",
        ),
        "invalid",
    ),
}


def _tampered():
    header, payload, sig = token(USER_A).split(".")
    claims = json.loads(jwt.utils.base64url_decode(payload))
    claims["sub"] = USER_B
    forged = jwt.utils.base64url_encode(json.dumps(claims).encode()).decode()
    return f"{header}.{forged}.{sig}"


@pytest.mark.parametrize("case", list(BAD_TOKENS))
def test_invalid_tokens_are_401(client, case):
    tok, reason = BAD_TOKENS[case]
    if tok is None:
        tok = _tampered()
    body = err(client.get("/inspections", headers=bearer(tok)), 401, "UNAUTHORIZED")
    assert body.detail == {"reason": reason}
    assert tok not in json.dumps(body.model_dump())


@pytest.mark.parametrize(
    "header", ["Basic dXNlcjpwYXNz", "Bearer", "Bearer ", "Token abc.def.ghi", "bearer"]
)
def test_bad_authorization_header_is_401(client, header):
    err(
        client.get("/inspections", headers={"Authorization": header}),
        401,
        "UNAUTHORIZED",
    )


def test_valid_token_is_accepted_and_case_insensitive_scheme(client):
    assert client.get("/inspections", headers=A).status_code == 200
    tok = token(USER_A)
    r = client.get("/inspections", headers={"Authorization": f"bearer {tok}"})
    assert r.status_code == 200


def test_clock_leeway_is_small(client):
    assert (
        client.get("/inspections", headers=bearer(token(exp_in=-5))).status_code == 200
    )
    err(
        client.get("/inspections", headers=bearer(token(exp_in=-30))),
        401,
        "UNAUTHORIZED",
    )


def test_tokens_are_never_logged(client, caplog):
    tok = token(key=OTHER_KEY)
    with caplog.at_level(logging.DEBUG):
        client.get("/inspections", headers=bearer(tok))
        client.get("/inspections", headers=A)
    assert tok not in caplog.text and A["Authorization"][7:] not in caplog.text


# ----------------------------------------------------------------------------- isolation
def test_owner_is_taken_from_token_only(client, persistence):
    created = post(client).json()
    assert created["created_by"] == USER_A
    # un identifiant envoyé à part par le client n'est jamais pris en compte
    r = client.post(
        "/inspections",
        files={"file": ("x.png", _jpeg(), "image/jpeg")},
        data={"task": "road", "created_by": USER_B, "owner": USER_B},
        headers={**A, "X-User-Id": USER_B},
    )
    assert r.status_code == 201 and r.json()["created_by"] == USER_A
    with persistence.sessions() as s:
        assert set(s.scalars(select(Inspection.created_by))) == {USER_A}


def test_user_a_full_access_to_own_inspection(client):
    created = post(client).json()
    i = created["id"]
    assert client.get("/inspections", headers=A).json()["total"] == 1
    assert client.get(f"/inspections/{i}", headers=A).status_code == 200
    assert client.get(f"/inspections/{i}/image", headers=A).status_code == 200
    assert client.get(f"/inspections/{i}/mask", headers=A).status_code == 200
    patched = client.patch(f"/inspections/{i}", json={"status": "in_review"}, headers=A)
    assert patched.status_code == 200
    assert patched.json()["history"][0]["changed_by"] == USER_A


def test_user_b_cannot_see_or_touch_user_a_data(client, persistence):
    a = post(client).json()
    i = a["id"]
    client.patch(
        f"/inspections/{i}",
        json={"notes": "note privée A", "severity": "high"},
        headers=A,
    )

    listing = client.get("/inspections", headers=B).json()
    assert listing == {"items": [], "total": 0, "page": 1, "page_size": 20}
    for q in (
        {"q": "road"},
        {"status": "new"},
        {"severity": "high"},
        {"class_name": "crack"},
    ):
        assert client.get("/inspections", params=q, headers=B).json()["total"] == 0

    for method, path in [(m, p.replace("/1", f"/{i}")) for m, p in ROUTES[1:]]:
        r = call(client, method, path, headers=B)
        body = err(r, 404, "INSPECTION_NOT_FOUND")
        assert "note privée" not in r.text and "road.png" not in r.text
        assert body.detail == {"id": i}

    # réponse identique pour une inspection inexistante : l'existence n'est pas révélée
    missing = client.get("/inspections/99999", headers=B)
    other = client.get(f"/inspections/{i}", headers=B)
    assert missing.status_code == other.status_code == 404
    assert missing.json()["code"] == other.json()["code"]

    with persistence.sessions() as s:  # le PATCH de B n'a rien modifié
        ins = s.get(Inspection, i)
        assert (ins.status, ins.notes, ins.severity) == ("new", "note privée A", "high")
        assert len(ins.history) == 2


def test_deduplication_is_scoped_to_the_owner(client, persistence):
    data = _png(96, 64)
    a = post(client, data, headers=A, name="a-secret-name.png").json()
    client.patch(f"/inspections/{a['id']}", json={"notes": "A only"}, headers=A)

    b = post(client, data, headers=B, name="b.png")
    assert b.status_code == 201  # nouvelle inspection pour B, pas celle de A
    body = b.json()
    assert body["deduplicated"] is False and body["id"] != a["id"]
    assert body["created_by"] == USER_B and body["original_filename"] == "b.png"
    assert body["notes"] is None and body["history"] == []
    assert "a-secret-name" not in b.text and "A only" not in b.text

    again_b = post(client, data, headers=B, name="b2.png").json()
    assert again_b["deduplicated"] is True and again_b["id"] == body["id"]
    again_a = post(client, data, headers=A).json()
    assert again_a["deduplicated"] is True and again_a["id"] == a["id"]

    # le contenu est stocké une seule fois ; les deux inspections sont distinctes
    assert _count(persistence, Image) == 1 and _count(persistence, Inspection) == 2
    assert sum(f.startswith("images/") for f in _files(persistence)) == 1
    assert [i["id"] for i in client.get("/inspections", headers=B).json()["items"]] == [
        body["id"]
    ]
    assert [i["id"] for i in client.get("/inspections", headers=A).json()["items"]] == [
        a["id"]
    ]


def test_unowned_legacy_records_are_invisible(client, persistence):
    created = post(client).json()
    with persistence.sessions() as s:  # simule une inspection créée avant P2
        s.get(Inspection, created["id"]).created_by = None
        s.commit()
    for headers in (A, B):
        assert client.get("/inspections", headers=headers).json()["total"] == 0
        err(
            client.get(f"/inspections/{created['id']}", headers=headers),
            404,
            "INSPECTION_NOT_FOUND",
        )
    assert _count(persistence, Inspection) == 1  # rien n'est supprimé


# ----------------------------------------------------------------------------- régressions
def test_inference_routes_stay_public_and_unchanged(client, fake):
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/model/info").json() == client.get("/model/metadata").json()
    files = {"file": ("a.png", _png(), "image/png")}
    assert client.post("/predict", files=files).status_code == 200
    v = client.post(
        "/predict/visualize", files={"file": ("a.png", _png(), "image/png")}
    )
    assert v.headers["content-type"] == "image/png"


def test_waste_stays_unsupported(client, fake, persistence):
    err(post(client, task="waste", headers=A), 400, "TASK_NOT_SUPPORTED")
    err(post(client, task="waste", headers={}), 401, "UNAUTHORIZED")
    files = {"file": ("a.png", _png(), "image/png")}
    err(
        client.post("/predict", files=files, data={"task": "waste"}),
        400,
        "TASK_NOT_SUPPORTED",
    )
    assert fake.calls == 0 and _count(persistence, Inspection) == 0


def test_supabase_mode_without_url_is_503(fake, persistence):
    auth = Authenticator(AuthSettings(mode="supabase", supabase_url=None))
    with TestClient(create_app(engine=fake, persistence=persistence, auth=auth)) as c:
        err(c.get("/inspections", headers=A), 503, "AUTH_NOT_CONFIGURED")
        assert (
            c.post(
                "/predict", files={"file": ("a.png", _png(), "image/png")}
            ).status_code
            == 200
        )


def test_local_mode_needs_no_token_and_ignores_headers(fake, persistence):
    auth = Authenticator(AuthSettings(mode="local"))
    with TestClient(create_app(engine=fake, persistence=persistence, auth=auth)) as c:
        created = post(c, headers={}).json()
        assert created["created_by"] == LOCAL_PRINCIPAL
        assert c.get("/inspections", headers=B).json()["total"] == 1


def test_settings_from_env():
    s = auth_settings_from_env({"SUPABASE_URL": "https://x.supabase.co/"})
    assert s.mode == "supabase" and s.issuer == "https://x.supabase.co/auth/v1"
    assert s.jwks_url == "https://x.supabase.co/auth/v1/.well-known/jwks.json"
    assert s.audience == "authenticated" and s.leeway_seconds == 10
    assert auth_settings_from_env({"AUTH_MODE": "LOCAL"}).mode == "local"
    assert auth_settings_from_env({"AUTH_MODE": "none"}).mode == "supabase"
    assert auth_settings_from_env({}).mode == "supabase"


def test_jwks_client_path_over_http():
    """Chemin réel PyJWKClient : JWKS servi par un serveur HTTP local (clé de test)."""
    body = json.dumps({"keys": [KEY.jwk]}).encode()

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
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
        )
        auth = Authenticator(settings)
        principal = auth.authenticate(f"Bearer {token(USER_B)}")
        assert principal.user_id == USER_B and principal.mode == "supabase"
        with pytest.raises(Exception) as excinfo:
            auth.authenticate(f"Bearer {token(key=OTHER_KEY)}")
        assert excinfo.value.reason == "invalid"
    finally:
        server.shutdown()


def test_unreachable_jwks_is_503_not_401(fake, persistence):
    settings = AuthSettings(
        mode="supabase",
        supabase_url=SUPABASE_URL,
        jwks_url="http://127.0.0.1:9/jwks.json",
    )
    with TestClient(
        create_app(engine=fake, persistence=persistence, auth=Authenticator(settings))
    ) as c:
        err(c.get("/inspections", headers=A), 503, "AUTH_UNAVAILABLE")
