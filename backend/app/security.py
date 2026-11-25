"""Configuration de sécurité de l'API et refus des configurations dangereuses.

Variables :
  APP_ENV         development (défaut) | test | production. Toute autre valeur est refusée.
  PUBLIC_PREDICT  true | false : /predict et /predict/visualize sans authentification.
                  Défaut : true hors production, false en production.
  CORS_ORIGINS    origines autorisées, séparées par des virgules.
                  Défaut : http://localhost:3000,http://127.0.0.1:3000

En production (``APP_ENV=production``), l'application REFUSE DE DÉMARRER si :
  - AUTH_MODE n'est pas « supabase » (le mode local désactive l'authentification) ;
  - SUPABASE_URL n'est pas défini (aucun jeton ne pourrait être vérifié) ;
  - PUBLIC_PREDICT=true (inférence anonyme) ;
  - CORS_ORIGINS contient « * ».
Le mode local reste réservé au développement et aux tests.
"""

import os
from dataclasses import dataclass

ENVIRONMENTS = ("development", "test", "production")
DEFAULT_CORS = ("http://localhost:3000", "http://127.0.0.1:3000")


class InsecureConfiguration(RuntimeError):
    """Configuration refusée (l'application ne doit pas démarrer)."""


def _bool(value, default):
    if value is None or str(value).strip() == "":
        return default
    v = str(value).strip().lower()
    if v in ("1", "true", "yes", "on"):
        return True
    if v in ("0", "false", "no", "off"):
        return False
    raise InsecureConfiguration(f"valeur booléenne invalide : {value!r}")


@dataclass(frozen=True)
class SecuritySettings:
    environment: str
    public_predict: bool
    cors_origins: tuple

    @property
    def is_production(self):
        return self.environment == "production"


def security_settings_from_env(env=None):
    env = os.environ if env is None else env
    environment = (env.get("APP_ENV") or "development").strip().lower()
    if environment not in ENVIRONMENTS:
        raise InsecureConfiguration(
            f"APP_ENV inconnu : {environment!r} (attendu : {', '.join(ENVIRONMENTS)})"
        )
    origins = (
        tuple(
            o.strip() for o in (env.get("CORS_ORIGINS") or "").split(",") if o.strip()
        )
        or DEFAULT_CORS
    )
    return SecuritySettings(
        environment=environment,
        public_predict=_bool(env.get("PUBLIC_PREDICT"), environment != "production"),
        cors_origins=origins,
    )


def validate_security(security, auth_settings):
    """Lève ``InsecureConfiguration`` pour toute configuration de production dangereuse."""
    if not security.is_production:
        return
    problems = []
    if auth_settings.mode != "supabase":
        problems.append(
            "AUTH_MODE doit valoir « supabase » (le mode local est interdit)"
        )
    if not auth_settings.supabase_url:
        problems.append("SUPABASE_URL doit être défini pour vérifier les jetons")
    if security.public_predict:
        problems.append("PUBLIC_PREDICT=true interdit (inférence anonyme)")
    if "*" in security.cors_origins:
        problems.append("CORS_ORIGINS ne doit pas contenir « * »")
    if problems:
        raise InsecureConfiguration(
            "configuration de production refusée : " + " ; ".join(problems)
        )
