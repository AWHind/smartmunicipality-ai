"""Tests de la surveillance (backend/app/monitoring.py) : journaux JSON, métriques, latence.

Moteur factice de test_api.py (aucun modèle, aucun apprentissage). La latence est aussi mesurée
avec le vrai modèle R1, en inférence seule, sur une image synthétique ; ignoré s'il est absent.
"""

import io
import json
import logging
import re
import socket
import statistics
import time
import urllib.error
import urllib.request

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from backend.app import monitoring
from backend.app.auth import Authenticator, AuthSettings, Principal
from backend.app.config import REPO_ROOT
from backend.app.db import Persistence, PersistenceSettings
from backend.app.inference import sha256_file
from backend.app.main import create_app
from test_api import FakeEngine, _png, _post, real_engine  # noqa: F401
from test_inference import FP32_PATH
from test_inspections import PersistFakeEngine

SECRETS = {
    "nom de fichier": "rue-des-lilas-dupont.jpg",
    "jeton": "eyJhbGciOi.jeton-secret.signature",
    "identité": "agent-martin",
    "recherche": "recherche-privee",
    "adresse IP": "203.0.113.77",
}


@pytest.fixture
def logs():
    """Sortie réelle du journal de l'API, une ligne par événement."""
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(monitoring.JsonFormatter())
    monitoring.logger.addHandler(handler)
    yield lambda: [json.loads(line) for line in stream.getvalue().splitlines()]
    monitoring.logger.removeHandler(handler)


@pytest.fixture
def client():
    with TestClient(create_app(engine=FakeEngine())) as c:
        yield c


def _value(app, name, **labels):
    return app.state.monitoring.registry.get_sample_value(f"sm_{name}", labels) or 0


def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


# ----------------------------------------------------------------------------- journaux


def test_prediction_is_logged_as_json(client, logs):
    r = _post(client, "/predict", _png())
    (event,) = logs()
    assert event.keys() == {
        "timestamp",
        "level",
        "event",
        "request_id",
        "model_version",
        "image_width",
        "image_height",
        "brightness",
        "contrast",
        "timing_ms",
        "classes",
    }
    assert (event["event"], event["level"]) == ("prediction", "info")
    assert event["model_version"] == r.json()["model_version"]
    assert (event["image_width"], event["image_height"]) == (96, 64)
    assert (event["brightness"], event["contrast"]) == (120, 0)  # image unie
    assert event["classes"]["crack"]["regions"] == 1
    assert event["timing_ms"]["inference_ms"] == 2.0
    _post(client, "/predict", _png())
    assert len({e["request_id"] for e in logs()}) == 2


@pytest.mark.parametrize(
    "data, task, status, code",
    [
        (b"pas une image", "road", 400, "INVALID_IMAGE"),
        (_png(), "waste", 400, "TASK_NOT_SUPPORTED"),
        (_png(), "inconnue", 422, "VALIDATION_ERROR"),
    ],
)
def test_client_errors_are_logged_and_counted(client, logs, data, task, status, code):
    assert _post(client, "/predict", data, task=task).status_code == status
    (event,) = logs()
    assert (event["event"], event["level"]) == ("error", "warning")
    assert (event["status"], event["code"]) == (status, code)
    assert (event["method"], event["route"]) == ("POST", "/predict")
    assert _value(client.app, "errors_total", code=code) == 1
    assert "detail" not in event and "message" not in event


def test_unavailable_model_is_an_error(logs):
    with TestClient(create_app(engine=FakeEngine(loaded=False))) as c:
        assert _post(c, "/predict", _png()).status_code == 503
        assert _value(c.app, "model_loaded") == 0
    (event,) = logs()
    assert (event["level"], event["code"]) == ("error", "MODEL_NOT_LOADED")


def test_unexpected_exception_is_logged_without_its_message(logs):
    class Broken(FakeEngine):
        def predict_array(self, rgb):
            raise RuntimeError(SECRETS["nom de fichier"])

    app = create_app(engine=Broken())
    with TestClient(app, raise_server_exceptions=False) as c:
        assert _post(c, "/predict", _png()).status_code == 500
    (event,) = logs()
    assert (event["status"], event["exception"]) == (500, "RuntimeError")
    assert SECRETS["nom de fichier"] not in json.dumps(event)
    assert _value(app, "http_requests_total", **_labels("POST", "/predict", 500)) == 1


def _labels(method, route, status):
    return {"method": method, "route": route, "status": str(status)}


class KnownUser(Authenticator):
    """Authentification factice : identité reconnaissable dans les sorties."""

    def authenticate(self, authorization):
        return Principal(user_id=SECRETS["identité"], mode="local")


def _gps_jpeg():
    """JPEG avec position EXIF : 43°17'47.1" N, 5°22'12.3" E."""
    exif = Image.Exif()
    exif.get_ifd(0x8825).update(
        {1: "N", 2: (43.0, 17.0, 47.1), 3: "E", 4: (5.0, 22.0, 12.3)}
    )
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), (90, 90, 90)).save(buf, "JPEG", exif=exif)
    return buf.getvalue()


# Valeurs techniques aléatoires : leurs chiffres peuvent former par hasard « 999999 » ou « 5.37 ».
# Elles seules sont retirées, au format exact attendu : libellés et autres champs restent.
MEASURES = [
    r'(?<="request_id": )"[0-9a-f]{32}"',
    r'(?<="timestamp": )"[-\dT:.]+\+00:00"',
    r'(?<="duration_ms": )[\d.]+',
    r'(?<="timing_ms": )\{(?:"\w+_ms": [\d.]+(?:, )?)+\}',
]
TIME_SERIES = re.compile(r"sm_\w*(?:_seconds|_created)\w*[ {]")


def _without_measures(text):
    """Texte des journaux et des métriques, sans la valeur des durées, dates et identifiants."""
    for pattern in MEASURES:
        text = re.sub(pattern, "<mesure>", text)
    return "\n".join(
        re.sub(r" [-+.\de]+$", " <mesure>", line) if TIME_SERIES.match(line) else line
        for line in text.splitlines()
    )


@pytest.mark.parametrize(
    "line, leak",
    [
        ('sm_http_request_duration_seconds_sum{route="/health"} 0.10999999537', False),
        ('sm_errors_created{code="HTTP_404"} 1.7999999e+09', False),
        ('{"duration_ms": 5.37, "status": 404}', False),
        ('{"timing_ms": {"decode_ms": 5.37, "total_ms": 9.0}, "a": 1}', False),
        ('{"request_id": "%s"}' % ("999999ab" * 4), False),
        ('sm_http_request_duration_seconds_sum{route="/inspections/999999"} 0.1', True),
        ('sm_http_requests_total{route="/inspections/999999"} 1.0', True),
        ("sm_errors_total 999999.0", True),
        ('{"request_id": "inspection-999999"}', True),
        ('{"event": "error", "id": 999999, "duration_ms": 1.2}', True),
        ('{"event": "prediction", "position": [43.2964, 5.3700]}', True),
    ],
)
def test_leak_check_ignores_measures_only(line, leak):
    text = _without_measures(line)
    assert any(s in text for s in ("999999", "43.29", "5.37")) is leak


def test_no_personal_data_in_logs_or_metrics(tmp_path, logs, capfd):
    """Parcours complet avec persistance, GPS, jeton, nom de fichier et recherche."""
    persistence = Persistence(
        PersistenceSettings(
            database_url=f"sqlite:///{(tmp_path / 'db.sqlite').as_posix()}",
            storage_dir=tmp_path / "storage",
        )
    )
    app = create_app(
        engine=PersistFakeEngine(),
        persistence=persistence,
        auth=KnownUser(AuthSettings(mode="local")),
    )
    headers = {
        "Authorization": f"Bearer {SECRETS['jeton']}",
        "X-Forwarded-For": SECRETS["adresse IP"],
    }
    with TestClient(app, headers=headers) as c:
        r = c.post(
            "/inspections",
            files={"file": (SECRETS["nom de fichier"], _gps_jpeg(), "image/jpeg")},
            data={"task": "road", "store_gps": "true"},
        )
        assert r.status_code == 201 and r.json()["gps_status"] == "stored"
        number = r.json()["id"]
        assert c.get(f"/inspections/{number}").status_code == 200
        assert (
            c.get("/inspections", params={"q": SECRETS["recherche"]}).status_code == 200
        )
        assert c.get(f"/inconnu/{SECRETS['identité']}").status_code == 404
        assert c.get("/inspections/999999").status_code == 404
    metrics = monitoring_text(app)
    text = "\n".join(
        [json.dumps(logs(), ensure_ascii=False), metrics, *capfd.readouterr()]
    )
    for kind, secret in SECRETS.items():
        assert secret not in text, kind
    for word in ("latitude", "longitude", "gps"):
        assert word not in text.lower(), word
    for value in ("43.29", "5.37", "999999"):  # position et identifiant demandé
        assert value not in _without_measures(text), value
    assert "/inspections/{inspection_id}" in metrics
    assert 'route="unmatched"' in metrics


def monitoring_text(app):
    from prometheus_client import generate_latest

    return generate_latest(app.state.monitoring.registry).decode()


def test_uvicorn_logs_do_not_leak():
    """Le journal d'accès (IP, URL complète) est coupé ; les traces perdent leur message."""
    monitoring.configure_logging()
    assert logging.getLogger("uvicorn.access").disabled
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    uvicorn = logging.getLogger("uvicorn.error")
    uvicorn.addHandler(handler)
    try:
        raise ValueError(SECRETS["nom de fichier"])
    except ValueError:
        uvicorn.error("Exception in ASGI application\n", exc_info=True)
    finally:
        uvicorn.removeHandler(handler)
    text = stream.getvalue()
    assert (
        "ValueError" in text and "test_monitoring.py" in text
    )  # reste utile au diagnostic
    assert SECRETS["nom de fichier"] not in text


# ----------------------------------------------------------------------------- métriques


def test_metrics_count_requests_predictions_and_classes(client):
    version = _post(client, "/predict", _png()).json()["model_version"]
    assert _post(client, "/predict/visualize", _png()).status_code == 200
    client.get("/health")
    app = client.app
    assert _value(app, "predictions_total", model_version=version) == 2
    assert _value(app, "http_requests_total", **_labels("POST", "/predict", 200)) == 1
    assert _value(app, "http_requests_total", **_labels("GET", "/health", 200)) == 1
    for name in ("crack", "pothole"):
        assert _value(app, "detected_regions_total", class_name=name) == 2
        assert _value(app, "images_with_class_total", class_name=name) == 2
        assert _value(app, "class_pixel_ratio_count", class_name=name) == 2
        assert _value(app, "region_confidence_count", class_name=name) == 2
    assert _value(app, "detected_regions_total", class_name="background") == 0
    assert _value(app, "prediction_duration_seconds_sum", stage="inference") == (
        pytest.approx(0.004)
    )
    duration = {"method": "POST", "route": "/predict"}
    assert _value(app, "http_request_duration_seconds_count", **duration) == 1
    assert _value(app, "model_loaded") == 1


def _series(app):
    """Séries exposées -> {(nom, labels triés): valeur}."""
    return {
        (s.name, tuple(sorted(s.labels.items()))): s.value
        for metric in app.state.monitoring.registry.collect()
        for s in metric.samples
        if not s.name.endswith("_created")
    }


def test_useful_series_start_at_zero(client):
    """Sans série à 0, Prometheus ne compterait pas la première erreur (``increase``)."""
    series = _series(client.app)
    expected = [
        ("http_requests_total", _labels("POST", route, status))
        for route in ("/predict", "/predict/visualize", "/inspections")
        for status in (200, 500, 503)
    ]
    expected += [("http_requests_total", _labels("GET", "/inspections", 500))]
    expected += [("errors_total", {"code": c}) for c in monitoring.INFERENCE_ERRORS]
    version = client.get("/health").json()["model_version"]
    expected += [("predictions_total", {"model_version": version})]
    for name in ("crack", "pothole"):
        for metric in ("detected_regions_total", "images_with_class_total"):
            expected.append((metric, {"class_name": name}))
        expected.append(("region_confidence_count", {"class_name": name}))
    route = {"method": "POST", "route": "/predict"}
    expected.append(("http_request_duration_seconds_count", route))
    for name, labels in expected:
        key = (f"sm_{name}", tuple(sorted(labels.items())))
        assert series.get(key) == 0, key
    # démarrer ne compte rien : seul l'état du modèle est non nul
    assert {name for (name, _), value in series.items() if value} == {"sm_model_loaded"}
    assert not [key for key in series if ("class_name", "background") in key[1]]


def test_first_event_reuses_the_initial_series(client):
    """Les labels créés au démarrage sont bien ceux des événements réels."""
    before = _series(client.app).keys()
    assert _post(client, "/predict", _png()).status_code == 200
    assert _post(client, "/predict", b"xx").status_code == 400
    added = {key for key in _series(client.app) if key not in before}
    assert {name.rsplit("_", 1)[0] for name, _ in added} == {
        "sm_prediction_duration_seconds"
    }


def test_initial_series_without_model():
    with TestClient(create_app(engine=FakeEngine(loaded=False))) as c:
        names = {name for name, _ in _series(c.app)}
        assert "sm_predictions_total" not in names  # version inconnue
        assert _series(c.app)[("sm_model_loaded", ())] == 0
        assert ("sm_errors_total", (("code", "MODEL_NOT_LOADED"),)) in _series(c.app)


def test_initialization_failure_does_not_stop_the_api(logs, monkeypatch):
    def broken(*args):
        raise RuntimeError("panne")

    monkeypatch.setattr(monitoring.Monitoring, "_initialize", broken)
    with TestClient(create_app(engine=FakeEngine())) as c:
        assert _post(c, "/predict", _png()).status_code == 200
    assert logs()[0]["event"] == "monitoring_failed"


def test_monitoring_configuration_uses_existing_metrics(client):
    """Alertes et tableau de bord : métriques et routes réellement exposées par l'API."""
    _post(client, "/predict", _png())
    exposed = {name for name, _ in _series(client.app)}
    folder = REPO_ROOT / "monitoring"
    alerts = (folder / "prometheus" / "alerts.yml").read_text(encoding="utf-8")
    dashboard = json.loads(
        (folder / "grafana" / "dashboards" / "smartmunicipality.json").read_text(
            encoding="utf-8"
        )
    )
    queries = [
        target["expr"]
        for panel in dashboard["panels"]
        for target in panel.get("targets", [])
    ]
    for text in (alerts, "\n".join(queries)):
        # sm_drift_* : publiées par src/flows/drift.py, vérifiées dans tests/test_flows.py
        used = set(re.findall(r"\bsm_(?!drift_)\w+", text))
        assert used and used <= exposed, used - exposed
        paths = client.app.openapi()["paths"]
        for routes in re.findall(r'route=~"([^"]+)"', text):
            assert set(routes.split("|")) <= set(paths), routes


def test_monitoring_failure_never_breaks_a_prediction(client, logs, monkeypatch):
    expected = _post(client, "/predict", _png()).json()

    def broken(*args):
        raise RuntimeError("panne")

    monkeypatch.setattr(client.app.state.monitoring, "_prediction", broken)
    r = _post(client, "/predict", _png())
    assert r.status_code == 200 and r.json().keys() == expected.keys()
    assert logs()[-1]["event"] == "monitoring_failed"


def test_responses_are_unchanged(client):
    """Ni en-tête, ni champ, ni route ajoutés par la surveillance."""
    r = _post(client, "/predict", _png())
    assert set(r.headers) == {"content-length", "content-type", "vary"}  # vary : CORS
    paths = client.app.openapi()["paths"]
    assert not [p for p in paths if "metric" in p or "monitoring" in p]
    for path in ("/metrics", "/metrics/", "/api/metrics"):
        assert client.get(path).status_code == 404


def test_metrics_server_is_disabled_by_default(monkeypatch):
    monkeypatch.delenv("METRICS_PORT", raising=False)
    with TestClient(create_app(engine=FakeEngine())) as c:
        assert c.app.state.monitoring._server is None


def test_metrics_server_uses_its_own_port_and_stops(monkeypatch):
    port = _free_port()
    monkeypatch.setenv("METRICS_PORT", str(port))
    url = f"http://127.0.0.1:{port}/metrics"
    with TestClient(create_app(engine=FakeEngine())) as c:
        assert c.app.state.monitoring._server[0].server_address[0] == "127.0.0.1"
        _post(c, "/predict", _png())
        with urllib.request.urlopen(url, timeout=5) as r:
            text = r.read().decode()
        assert "sm_predictions_total{" in text and "sm_model_loaded 1.0" in text
        assert c.get("/metrics").status_code == 404  # jamais par l'API
    with pytest.raises(urllib.error.URLError):
        urllib.request.urlopen(url, timeout=2)


@pytest.mark.parametrize("port", ["abc", "70000"])
def test_invalid_metrics_port_does_not_stop_the_api(port, logs, monkeypatch):
    monkeypatch.setenv("METRICS_PORT", port)
    with TestClient(create_app(engine=FakeEngine())) as c:
        assert c.get("/health").status_code == 200
    assert logs()[0]["event"] == "metrics_server_failed"


# ----------------------------------------------------------------------------- latence


def _median_ms(client, data, n):
    times = []
    for _ in range(n):
        start = time.perf_counter()
        assert _post(client, "/predict", data).status_code == 200
        times.append((time.perf_counter() - start) * 1000)
    return statistics.median(times)


def test_api_overhead_latency(client):
    """Hors modèle : décodage, post-traitement, journal, métriques et JSON."""
    assert _median_ms(client, _png(1280, 960), 10) < 1000


def test_real_model_latency(real_engine, capsys):  # noqa: F811
    """R1 (CPU), inférence seule. Plafond large : détecte une régression, pas un benchmark."""
    before = sha256_file(FP32_PATH)
    rgb = np.random.default_rng(0).integers(0, 255, (960, 1280, 3), dtype=np.uint8)
    buf = io.BytesIO()
    Image.fromarray(rgb).save(buf, "JPEG")
    with TestClient(create_app(engine=real_engine)) as c:
        median = _median_ms(c, buf.getvalue(), 10)
    with capsys.disabled():
        print(f"\nlatence /predict R1 (médiane de 10, 1280x960) : {median:.0f} ms")
    assert median < 3000
    assert sha256_file(FP32_PATH) == before
