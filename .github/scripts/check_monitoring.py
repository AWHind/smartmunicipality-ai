"""Vérifie la surveillance : docker-compose.yml fusionné avec docker-compose.monitoring.yml.

Usage : docker compose -f docker-compose.yml -f docker-compose.monitoring.yml \
          config --format json | python check_monitoring.py

Contrôle, sans démarrer aucun service :
  - Prometheus, Pushgateway et Grafana s'ajoutent à backend et frontend, sans autre service ;
  - leurs ports sont publiés sur 127.0.0.1 uniquement, port des métriques jamais publié ;
  - frontend absent du réseau de surveillance ;
  - Prometheus lit bien le port METRICS_PORT de l'API ;
  - conteneurs en lecture seule, sans capacités Linux, mémoire limitée, versions épinglées ;
  - configurations montées en lecture seule.
Code de sortie 1 et liste des écarts si un invariant n'est pas respecté.
"""

import json
import sys
from pathlib import Path

PROMETHEUS = Path(__file__).parents[2] / "monitoring/prometheus/prometheus.yml"
ADDED = ("prometheus", "pushgateway", "grafana")


def check(cfg, prometheus_config):
    services = cfg.get("services", {})
    if set(services) != {"backend", "frontend", *ADDED}:
        return [f"services inattendus : {sorted(services)}"]
    errors = []

    def expect(cond, msg):
        if not cond:
            errors.append(msg)

    env = services["backend"].get("environment", {})
    port = str(env.get("METRICS_PORT", ""))
    expect(env.get("METRICS_HOST") == "0.0.0.0", "backend : METRICS_HOST inattendu")
    expect(port.isdigit() and int(port) > 0, "backend : METRICS_PORT absent")
    expect(
        f'"backend:{port}"' in prometheus_config,
        f"prometheus.yml : cible backend:{port} absente",
    )
    expect(
        "monitoring" not in (services["frontend"].get("networks") or {}),
        "frontend : ne doit pas rejoindre le réseau monitoring",
    )
    for name, svc in services.items():
        for p in svc.get("ports", []):
            expect(
                str(p.get("target")) != port,
                f"{name} : le port des métriques ne doit pas être publié",
            )
            expect(
                name == "frontend" or p.get("host_ip") == "127.0.0.1",
                f"{name} : port {p.get('published')} à publier sur 127.0.0.1",
            )
    for name in ADDED:
        svc = services[name]
        tag = svc.get("image", "").partition(":")[2]
        expect(tag not in ("", "latest"), f"{name} : version d'image à épingler")
        expect(svc.get("read_only") is True, f"{name} : read_only attendu")
        expect("ALL" in (svc.get("cap_drop") or []), f"{name} : cap_drop ALL attendu")
        expect(
            "no-new-privileges:true" in (svc.get("security_opt") or []),
            f"{name} : no-new-privileges attendu",
        )
        expect(not svc.get("privileged"), f"{name} : mode privilégié interdit")
        expect(svc.get("mem_limit"), f"{name} : limite de mémoire attendue")
        for v in svc.get("volumes", []):
            expect(
                v.get("type") == "volume" or v.get("read_only") is True,
                f"{name} : {v.get('target')} doit être monté en lecture seule",
            )
    return errors


def main():
    errors = check(json.load(sys.stdin), PROMETHEUS.read_text(encoding="utf-8"))
    for e in errors:
        print(f"::error title=docker-compose.monitoring.yml::{e}")
    if errors:
        sys.exit(1)
    print("docker-compose.monitoring.yml : tous les invariants sont respectés.")


if __name__ == "__main__":
    main()
