"""Vérifie la structure de docker-compose.yml (sortie JSON de `docker compose config`).

Usage : docker compose -f docker-compose.yml config --format json | python check_compose.py

Contrôle les invariants de l'architecture livrée, sans démarrer aucun service :
  - deux services exactement : backend et frontend, sur le même réseau du projet ;
  - backend publié sur 127.0.0.1 uniquement, en production, inférence protégée, CORS sans « * » ;
  - données sur /data (volume nommé par défaut), aucun autre montage ;
  - frontend : le navigateur appelle /api/backend, relayé vers http://backend:8000 ;
  - frontend démarré seulement quand le backend est « healthy » ;
  - conteneurs en lecture seule, sans capacités Linux.
Code de sortie 1 et liste des écarts si un invariant n'est pas respecté.
"""

import json
import sys


def check(cfg):
    errors = []

    def expect(cond, msg):
        if not cond:
            errors.append(msg)

    services = cfg.get("services", {})
    expect(
        set(services) == {"backend", "frontend"},
        f"services attendus backend+frontend : {sorted(services)}",
    )
    if errors:
        return errors
    back, front = services["backend"], services["frontend"]

    env = back.get("environment", {})
    expect(
        env.get("APP_ENV") == "production", "backend : APP_ENV doit valoir production"
    )
    expect(
        env.get("AUTH_MODE") == "supabase", "backend : AUTH_MODE doit valoir supabase"
    )
    expect(
        str(env.get("PUBLIC_PREDICT")).lower() == "false",
        "backend : PUBLIC_PREDICT doit valoir false",
    )
    expect(
        "*" not in str(env.get("CORS_ORIGINS", "")),
        "backend : CORS_ORIGINS ne doit pas contenir *",
    )
    expect(
        env.get("DATABASE_URL", "").startswith("sqlite:////data/"),
        "backend : base SQLite attendue sous /data",
    )
    expect(
        env.get("STORAGE_DIR") == "/data/storage",
        "backend : STORAGE_DIR attendu /data/storage",
    )

    ports = back.get("ports", [])
    expect(len(ports) == 1, f"backend : un seul port publié attendu ({len(ports)})")
    for p in ports:
        expect(
            p.get("host_ip") == "127.0.0.1",
            "backend : le port doit être publié sur 127.0.0.1 uniquement",
        )
        expect(int(p.get("target", 0)) == 8000, "backend : port interne 8000 attendu")

    vols = back.get("volumes", [])
    expect(
        len(vols) == 1 and vols[0].get("target") == "/data",
        "backend : un seul montage, sur /data",
    )
    if vols and vols[0].get("type") == "volume":
        expect(
            vols[0].get("source") == "sm_data",
            "backend : volume nommé sm_data attendu par défaut",
        )

    args = (front.get("build") or {}).get("args", {})
    expect(
        args.get("NEXT_PUBLIC_API_BASE_URL") == "/api/backend",
        "frontend : NEXT_PUBLIC_API_BASE_URL doit valoir /api/backend",
    )
    expect(
        args.get("BACKEND_INTERNAL_URL") == "http://backend:8000",
        "frontend : BACKEND_INTERNAL_URL doit valoir http://backend:8000",
    )
    for k in args:
        expect(
            "SECRET" not in k.upper() and "SERVICE_ROLE" not in k.upper(),
            f"frontend : argument de build sensible interdit ({k})",
        )

    dep = (front.get("depends_on") or {}).get("backend", {})
    expect(
        dep.get("condition") == "service_healthy",
        "frontend : doit attendre backend « service_healthy »",
    )

    nets_b, nets_f = set(back.get("networks") or {}), set(front.get("networks") or {})
    expect(
        nets_b and nets_b == nets_f,
        f"backend et frontend doivent partager le même réseau ({nets_b} / {nets_f})",
    )

    for name, svc in services.items():
        expect(svc.get("read_only") is True, f"{name} : read_only attendu")
        expect("ALL" in (svc.get("cap_drop") or []), f"{name} : cap_drop ALL attendu")
        expect(
            "no-new-privileges:true" in (svc.get("security_opt") or []),
            f"{name} : no-new-privileges attendu",
        )
        expect(not svc.get("privileged"), f"{name} : mode privilégié interdit")
    return errors


def main():
    cfg = json.load(sys.stdin)
    errors = check(cfg)
    for e in errors:
        print(f"::error title=docker-compose.yml::{e}")
    if errors:
        sys.exit(1)
    print(
        "docker-compose.yml : tous les invariants sont respectés "
        f"({len(cfg['services'])} services, réseau partagé, backend local uniquement, "
        "relais /api/backend)."
    )


if __name__ == "__main__":
    main()
