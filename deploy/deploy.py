"""Déploiement staging / production avec retour automatique à la version précédente.

  python deploy/deploy.py staging deploy --tag <version>
  python deploy/deploy.py production deploy --tag <version>   # saine en staging, sinon refus
  python deploy/deploy.py production rollback                 # version saine précédente
  python deploy/deploy.py staging status

Une version n'est retenue que si les conteneurs deviennent « healthy » (modèle chargé) et si les
contrôles HTTP passent. Sinon, la version précédente est remise en service et le code de sortie
est 1. Chaque environnement est une pile Compose distincte (sm-staging, sm-production) avec son
propre volume de données : aucune autre pile n'est concernée.

Le retour arrière change les images, pas les données : l'API ne migre jamais la base.
"""

import argparse
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
# fichiers .env.<environnement> et historique ; hors du dépôt sur un runner GitHub
CONFIG = Path(os.environ.get("DEPLOY_CONFIG_DIR") or REPO / "deploy")
ENVIRONMENTS = ("staging", "production")
WAIT_SECONDS = 180


class DeployError(Exception):
    """Déploiement refusé ou version non saine."""


def env_file(environment):
    return CONFIG / f".env.{environment}"


def read_env(environment):
    path = env_file(environment)
    if not path.is_file():
        raise DeployError(f"{path.name} absent : copier {environment}.env.example.")
    lines = path.read_text(encoding="utf-8").splitlines()
    pairs = (x.split("=", 1) for x in lines if "=" in x and not x.startswith("#"))
    return {k.strip(): v.strip() for k, v in pairs}


def history(environment):
    """Versions saines, de la plus ancienne à celle en service."""
    path = CONFIG / "state" / f"{environment}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else []


def save(environment, entries):
    path = CONFIG / "state" / f"{environment}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(entries, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def compose(environment, tag, *args):
    files = ["docker-compose.yml"]
    if read_env(environment).get("MONITORING") == "1":
        files.append("docker-compose.monitoring.yml")
    files.append("docker-compose.deploy.yml")  # en dernier : ses images l'emportent
    cmd = ["docker", "compose", "-p", f"sm-{environment}"]
    cmd += ["--env-file", str(env_file(environment))]
    for name in files:
        cmd += ["-f", name]
    env = os.environ | {"IMAGE_TAG": tag}
    if subprocess.run([*cmd, *args], cwd=REPO, env=env).returncode:
        raise DeployError(f"docker compose {args[0]} a échoué")


def http(url, data=None):
    """-> (statut, corps JSON ou None)"""
    try:
        with urllib.request.urlopen(url, data=data, timeout=15) as r:
            status, body = r.status, r.read()
    except urllib.error.HTTPError as e:
        status, body = e.code, b""
    except OSError as e:
        raise DeployError(f"{url} injoignable : {e}") from e
    try:
        return status, json.loads(body)
    except ValueError:
        return status, None


def check(environment):
    """Contrôles après démarrage -> version du modèle servi. Aucune écriture en base."""
    env = read_env(environment)
    api = f"http://127.0.0.1:{env['BACKEND_PORT']}"
    web = f"http://127.0.0.1:{env['FRONTEND_PORT']}"
    _, health = http(f"{api}/health")
    if not health or not health.get("model_loaded"):
        raise DeployError("modèle non chargé")
    if health.get("environment") != "production" or health.get("public_predict"):
        raise DeployError("configuration non sécurisée")
    _, relayed = http(f"{web}/api/backend/health")
    if not relayed or relayed.get("model_version") != health["model_version"]:
        raise DeployError("le frontend ne joint pas l'API")
    if http(f"{api}/predict", data=b"")[0] != 401:
        raise DeployError("/predict accepte une requête sans jeton")
    if http(f"{web}/api/backend/metrics")[0] != 404:
        raise DeployError("métriques visibles depuis le frontend")
    return health["model_version"]


def start(environment, tag):
    compose(environment, tag, "pull", "--quiet", "backend", "frontend")
    wait = ["--wait", "--wait-timeout", str(WAIT_SECONDS)]
    compose(environment, tag, "up", "-d", "--no-build", *wait)
    return check(environment)


def deploy(environment, tag):
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}", tag) or tag == "latest":
        raise DeployError(f"version invalide : {tag!r} (« latest » interdit)")
    if environment == "production":
        staging = history("staging")
        if not staging or staging[-1]["tag"] != tag:
            raise DeployError(f"{tag} n'est pas la version saine en staging.")
    entries = history(environment)
    try:
        model = start(environment, tag)
    except DeployError as failure:
        if not entries:
            raise DeployError(
                f"{tag} : {failure}. Aucune version précédente."
            ) from None
        previous = entries[-1]["tag"]
        print(f"{tag} : {failure}. Retour à {previous}.", file=sys.stderr)
        start(environment, previous)
        raise DeployError(f"{tag} refusée ; {previous} est de nouveau en service.")
    date = datetime.now(timezone.utc).isoformat(timespec="seconds")
    entries = [e for e in entries if e["tag"] != tag]
    save(environment, [*entries, {"tag": tag, "model": model, "date": date}])
    print(f"{environment} : {tag} en service (modèle {model}).")


def rollback(environment):
    entries = history(environment)
    if len(entries) < 2:
        raise DeployError("aucune version saine précédente.")
    previous = entries[-2]["tag"]
    start(environment, previous)
    save(environment, entries[:-1])
    print(f"{environment} : retour à {previous}.")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("environment", choices=ENVIRONMENTS)
    ap.add_argument("action", choices=("deploy", "rollback", "status"))
    ap.add_argument("--tag", help="version à déployer (étiquette des deux images)")
    args = ap.parse_args(argv)
    if args.action == "status":
        print(json.dumps(history(args.environment), indent=2))
        return
    if args.action == "deploy" and not args.tag:
        ap.error("deploy exige --tag")
    try:
        if args.action == "deploy":
            deploy(args.environment, args.tag)
        else:
            rollback(args.environment)
    except DeployError as e:
        raise SystemExit(f"Échec : {e}") from None


if __name__ == "__main__":
    main()
