"""Authentification (P2) : vérification des jetons d'accès Supabase et identité de l'appelant.

Le projet Supabase signe ses jetons avec une clé ASYMÉTRIQUE (ES256, clé EC P-256) publiée dans
son JWKS : ``<SUPABASE_URL>/auth/v1/.well-known/jwks.json``. Le backend vérifie donc chaque jeton
avec la clé publique correspondante : aucun secret partagé, aucune clé service-role.

Contrôles appliqués à chaque jeton (``Authorization: Bearer <jeton>``) :
- signature, avec la clé du JWKS désignée par ``kid`` ; algorithmes asymétriques uniquement
  (ES256, RS256) : ``HS256`` et ``none`` sont refusés ;
- ``exp`` (expiration), ``iat`` ; tolérance d'horloge ``AUTH_LEEWAY_SECONDS`` (défaut 10 s) ;
- ``iss`` = ``<SUPABASE_URL>/auth/v1`` ; ``aud`` contient ``authenticated`` (configurable) ;
- ``sub`` (identifiant utilisateur) non vide ; ``role`` = ``authenticated`` ;
- utilisateurs anonymes Supabase (``is_anonymous``) refusés.

L'identité utilisée est EXCLUSIVEMENT le ``sub`` du jeton vérifié : aucun identifiant fourni par
ailleurs par le client n'est pris en compte. Aucun jeton n'est jamais journalisé.

Modes (``AUTH_MODE``) :
  supabase (défaut)  jeton obligatoire sur les routes /inspections
  local              pas de jeton ; toutes les inspections appartiennent au principal fixe
                     ``local`` (développement, démo sans Supabase). À ne pas exposer.

Variables :
  AUTH_MODE              supabase | local
  SUPABASE_URL           https://<ref>.supabase.co (même valeur que NEXT_PUBLIC_SUPABASE_URL)
  SUPABASE_JWT_AUDIENCE  défaut authenticated
  SUPABASE_JWKS_URL      défaut <SUPABASE_URL>/auth/v1/.well-known/jwks.json
  AUTH_LEEWAY_SECONDS    défaut 10
  JWKS_REFRESH_COOLDOWN_SECONDS  délai minimal entre deux rechargements du JWKS déclenchés par
                         un ``kid`` inconnu (défaut 60) : un jeton forgé avec un ``kid``
                         aléatoire ne peut pas provoquer une requête sortante à chaque appel.
"""

import os
from dataclasses import dataclass
from typing import Optional

import jwt
from fastapi import Header, Request

ALLOWED_ALGORITHMS = ("ES256", "RS256")
LOCAL_PRINCIPAL = "local"


@dataclass(frozen=True)
class Principal:
    """Appelant authentifié. ``user_id`` = ``sub`` du jeton (ou ``local``)."""

    user_id: str
    mode: str  # "supabase" | "local"
    email: Optional[str] = None


class AuthError(Exception):
    """Authentification refusée (HTTP 401). ``reason`` : catégorie, jamais le jeton."""

    def __init__(self, reason, message):
        super().__init__(message)
        self.reason = reason
        self.message = message


class AuthNotConfigured(Exception):
    """Mode supabase sans SUPABASE_URL (HTTP 503)."""


@dataclass(frozen=True)
class AuthSettings:
    mode: str
    supabase_url: Optional[str] = None
    audience: str = "authenticated"
    jwks_url: Optional[str] = None
    leeway_seconds: int = 10
    jwks_cooldown_seconds: float = 60.0

    @property
    def issuer(self):
        return f"{self.supabase_url}/auth/v1" if self.supabase_url else None


def auth_settings_from_env(env=None):
    env = os.environ if env is None else env
    mode = (env.get("AUTH_MODE") or "supabase").strip().lower()
    if mode not in ("supabase", "local"):
        mode = "supabase"  # une valeur inconnue ne désactive jamais l'authentification
    url = (env.get("SUPABASE_URL") or "").strip().rstrip("/") or None
    jwks = (env.get("SUPABASE_JWKS_URL") or "").strip() or (
        f"{url}/auth/v1/.well-known/jwks.json" if url else None
    )
    return AuthSettings(
        mode=mode,
        supabase_url=url,
        audience=(env.get("SUPABASE_JWT_AUDIENCE") or "authenticated").strip(),
        jwks_url=jwks,
        leeway_seconds=int(env.get("AUTH_LEEWAY_SECONDS", "10")),
        jwks_cooldown_seconds=float(env.get("JWKS_REFRESH_COOLDOWN_SECONDS", "60")),
    )


class SupabaseJWTVerifier:
    """Vérifie un jeton d'accès Supabase. ``key_provider`` : objet ``PyJWKClient`` ou équivalent
    (méthode ``get_signing_key_from_jwt``), injectable pour les tests."""

    def __init__(self, settings: AuthSettings, key_provider=None):
        if not settings.supabase_url:
            raise AuthNotConfigured("SUPABASE_URL n'est pas défini")
        self.settings = settings
        self.keys = key_provider or jwt.PyJWKClient(
            settings.jwks_url,
            cache_keys=True,
            lifespan=600,
            timeout=5,
            cooldown_duration=settings.jwks_cooldown_seconds,
        )

    def verify(self, token) -> Principal:
        if not token or token.count(".") != 2:
            raise AuthError("malformed", "Jeton mal formé.")
        try:
            header = jwt.get_unverified_header(token)
        except jwt.PyJWTError:
            raise AuthError("malformed", "Jeton mal formé.")
        if header.get("alg") not in ALLOWED_ALGORITHMS:
            raise AuthError("invalid", "Algorithme de signature non accepté.")
        try:
            signing_key = self.keys.get_signing_key_from_jwt(token)
        except jwt.PyJWKClientConnectionError:
            raise AuthError("unavailable", "Clés de vérification indisponibles.")
        except jwt.PyJWTError:
            raise AuthError("invalid", "Clé de signature inconnue.")
        try:
            claims = jwt.decode(
                token,
                signing_key.key,
                algorithms=list(ALLOWED_ALGORITHMS),
                audience=self.settings.audience,
                issuer=self.settings.issuer,
                leeway=self.settings.leeway_seconds,
                options={"require": ["exp", "iat", "sub", "iss", "aud"]},
            )
        except jwt.ExpiredSignatureError:
            raise AuthError("expired", "Jeton expiré.")
        except jwt.PyJWTError:
            raise AuthError("invalid", "Jeton invalide.")
        sub = claims.get("sub")
        if not isinstance(sub, str) or not sub.strip():
            raise AuthError("invalid", "Jeton sans identifiant utilisateur.")
        if claims.get("role") != "authenticated":
            raise AuthError("invalid", "Rôle non autorisé.")
        if claims.get("is_anonymous") is True:
            raise AuthError("invalid", "Utilisateur anonyme non autorisé.")
        if sub == LOCAL_PRINCIPAL:
            raise AuthError("invalid", "Identifiant utilisateur réservé.")
        return Principal(user_id=sub, mode="supabase", email=claims.get("email"))


class Authenticator:
    """Point d'entrée unique : ``authenticate(authorization_header) -> Principal``."""

    def __init__(self, settings: AuthSettings, verifier=None):
        self.settings = settings
        self._verifier = verifier
        self.error = None
        if settings.mode == "supabase" and verifier is None:
            try:
                self._verifier = SupabaseJWTVerifier(settings)
            except AuthNotConfigured as e:
                self.error = str(e)

    def authenticate(self, authorization: Optional[str]) -> Principal:
        if self.settings.mode == "local":
            return Principal(user_id=LOCAL_PRINCIPAL, mode="local")
        if self._verifier is None:
            raise AuthNotConfigured(self.error or "authentification non configurée")
        if not authorization:
            raise AuthError("missing", "Authentification requise.")
        scheme, _, token = authorization.partition(" ")
        if scheme.lower() != "bearer" or not token.strip():
            raise AuthError(
                "malformed", "En-tête Authorization attendu : Bearer <jeton>."
            )
        return self._verifier.verify(token.strip())


def principal_dependency(api_error):
    """Dépendance FastAPI : identité de l'appelant (``Principal``) ou erreur HTTP de l'API.

    401 jeton absent / invalide / expiré (en-tête ``WWW-Authenticate``),
    503 authentification non configurée ou clés de vérification indisponibles.
    """

    def current_principal(
        request: Request,
        authorization: Optional[str] = Header(
            None, description="Bearer <jeton d'accès Supabase>"
        ),
    ) -> Principal:
        authenticator = getattr(request.app.state, "auth", None)
        try:
            if authenticator is None:
                raise AuthNotConfigured("authentification non initialisée")
            return authenticator.authenticate(authorization)
        except AuthNotConfigured as e:
            raise api_error(
                503,
                "AUTH_NOT_CONFIGURED",
                "L'authentification n'est pas configurée (AUTH_MODE, SUPABASE_URL).",
                {"reason": str(e)},
            )
        except AuthError as e:
            if e.reason == "unavailable":
                raise api_error(
                    503,
                    "AUTH_UNAVAILABLE",
                    "Vérification des jetons momentanément indisponible.",
                    None,
                )
            raise api_error(
                401,
                "UNAUTHORIZED",
                e.message,
                {"reason": e.reason},
                headers={"WWW-Authenticate": 'Bearer realm="smartmunicipality"'},
            )

    return current_principal
