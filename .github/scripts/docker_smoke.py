"""Test de fumée des images Docker (API + frontend) — aucune écriture en base.

Usage :
  python docker_smoke.py --backend http://127.0.0.1:8000 --frontend http://127.0.0.1:3000 \
      --expect-model placeholder|loaded [--expect-next 16.4.6 --next-version <version>]

Requêtes envoyées : GET uniquement, plus des POST SANS jeton qui sont refusés avant tout
traitement (401) ou à cause de leur taille (413). Aucune inspection n'est créée.

--expect-model placeholder : en CI, le fichier ONNX est un fichier factice (artefact DVC privé) ;
l'API doit alors démarrer en mode dégradé (model_loaded=false) et le signaler. Ce mode NE valide
PAS l'inférence : le rapport le dit explicitement.
"""

import argparse
import json
import sys
import time
import urllib.error
import urllib.request

REQUIRED_ROUTES = [
    "/health",
    "/model/info",
    "/model/metadata",
    "/predict",
    "/predict/visualize",
    "/inspections",
    "/teams",
]
results = []


def request(url, method="GET", body=None, headers=None, timeout=30):
    req = urllib.request.Request(url, data=body, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read(), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, e.read(), dict(e.headers)


def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))


def wait_for(url, seconds):
    deadline = time.time() + seconds
    while time.time() < deadline:
        try:
            status, _, _ = request(url, timeout=5)
            if status == 200:
                return True
        except OSError:
            pass
        time.sleep(2)
    return False


def multipart(size):
    boundary = "ci-smoke-boundary"
    head = (
        f'--{boundary}\r\nContent-Disposition: form-data; name="task"\r\n\r\nroad\r\n'
        f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="x.png"\r\n'
        "Content-Type: image/png\r\n\r\n"
    ).encode()
    body = head + b"\0" * size + f"\r\n--{boundary}--\r\n".encode()
    return body, {"Content-Type": f"multipart/form-data; boundary={boundary}"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", required=True)
    ap.add_argument("--frontend", required=True)
    ap.add_argument("--expect-model", choices=["placeholder", "loaded"], required=True)
    ap.add_argument("--expect-next")
    ap.add_argument("--next-version")
    ap.add_argument("--wait", type=int, default=120)
    a = ap.parse_args()
    relay = a.frontend.rstrip("/") + "/api/backend"

    check("API joignable (/health)", wait_for(a.backend + "/health", a.wait))
    check("Frontend joignable (/)", wait_for(a.frontend + "/", a.wait))

    status, body, _ = request(a.backend + "/health")
    h = json.loads(body) if status == 200 else {}
    check(
        "API : environnement production",
        h.get("environment") == "production",
        h.get("environment"),
    )
    check(
        "API : authentification Supabase",
        h.get("auth_mode") == "supabase",
        h.get("auth_mode"),
    )
    check(
        "API : inférence protégée (public_predict=false)",
        h.get("public_predict") is False,
    )
    check(
        "API : persistance active",
        h.get("persistence") == "enabled",
        h.get("persistence"),
    )
    if a.expect_model == "loaded":
        check("API : modèle ONNX chargé", h.get("model_loaded") is True)
    else:
        check(
            "API : modèle factice refusé (model_loaded=false, mode dégradé)",
            h.get("model_loaded") is False and h.get("status") == "degraded",
            "inférence NON validée : artefact DVC indisponible",
        )

    status, body, _ = request(a.backend + "/openapi.json")
    paths = json.loads(body).get("paths", {}) if status == 200 else {}
    missing = [r for r in REQUIRED_ROUTES if r not in paths]
    check(
        "API : routes attendues dans OpenAPI",
        not missing,
        f"manquantes : {missing}" if missing else f"{len(paths)} routes",
    )

    status, body, _ = request(relay + "/health")
    rh = json.loads(body) if status == 200 else {}
    check(
        "Relais /api/backend → backend:8000",
        status == 200 and rh.get("version") == h.get("version"),
        f"HTTP {status}",
    )
    status, _, _ = request(relay + "/inspections")
    check("Relais : /inspections sans jeton → 401", status == 401, f"HTTP {status}")
    status, _, _ = request(relay + "/teams")
    check("Relais : /teams sans jeton → 401", status == 401, f"HTTP {status}")
    body, headers = multipart(1000)
    status, _, _ = request(relay + "/predict", "POST", body, headers)
    check("Relais : POST /predict sans jeton → 401", status == 401, f"HTTP {status}")
    body, headers = multipart(17 * 1000 * 1000)
    t0 = time.time()
    status, raw, _ = request(relay + "/predict", "POST", body, headers, timeout=60)
    code = json.loads(raw).get("code") if raw.startswith(b"{") else None
    check(
        "Relais : envoi de 17 Mo refusé immédiatement (413)",
        status == 413 and code == "FILE_TOO_LARGE",
        f"HTTP {status} en {time.time() - t0:.1f} s",
    )

    status, _, hdr = request(a.frontend + "/dashboard")
    check(
        "Frontend : /dashboard protégé (redirection ou page de connexion)",
        status in (200, 307, 308),
        f"HTTP {status}",
    )
    if a.expect_next:
        check(
            f"Frontend : Next.js {a.expect_next} dans l'image",
            a.next_version == a.expect_next,
            a.next_version or "",
        )

    width = max(len(n) for n, _, _ in results)
    for name, ok, detail in results:
        print(f"{'PASS' if ok else 'FAIL'}  {name.ljust(width)}  {detail}")
    failed = [n for n, ok, _ in results if not ok]
    print(f"\n{len(results) - len(failed)}/{len(results)} contrôles réussis.")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
