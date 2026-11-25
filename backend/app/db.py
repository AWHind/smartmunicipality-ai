"""Persistance (P1) : configuration de la base de données et du stockage de fichiers.

La persistance est OPTIONNELLE : elle n'est activée que si ``DATABASE_URL`` et ``STORAGE_DIR``
sont tous deux définis. Sans eux, l'API fonctionne exactement comme avant (inférence sans
état) et les routes ``/inspections`` répondent 503 ``PERSISTENCE_DISABLED``. Rien n'est donc
écrit par défaut, ni dans le dépôt ni dans un conteneur en lecture seule.

Variables :
  DATABASE_URL   URL SQLAlchemy, par exemple
                   sqlite:///C:/chemin/smartmunicipality.db       (développement, tests)
                   postgresql+psycopg://user:motdepasse@db:5432/sm (Docker Compose)
  STORAGE_DIR    dossier des images et masques (créé s'il n'existe pas)
  DB_ECHO        1 pour journaliser le SQL (débogage)

Les tables sont créées au démarrage si elles n'existent pas (``create_all`` : n'altère ni ne
supprime jamais une table existante). Aucune migration n'est encore gérée (voir README).
"""

import os
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.orm import Session, sessionmaker

from .storage import LocalStorage


@dataclass(frozen=True)
class PersistenceSettings:
    database_url: str
    storage_dir: Path
    echo: bool = False

    def redacted_url(self):
        """URL sans mot de passe (pour les journaux)."""
        return make_url(self.database_url).render_as_string(hide_password=True)


def persistence_settings_from_env(env=None):
    """Retourne la configuration, ou None si la persistance n'est pas configurée."""
    env = os.environ if env is None else env
    url = (env.get("DATABASE_URL") or "").strip()
    storage = (env.get("STORAGE_DIR") or "").strip()
    if not url or not storage:
        return None
    return PersistenceSettings(
        database_url=url,
        storage_dir=Path(storage).expanduser().resolve(),
        echo=env.get("DB_ECHO", "0") == "1",
    )


def _sqlite_pragmas(dbapi_connection, _record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


class Persistence:
    """Moteur SQLAlchemy, fabrique de sessions et stockage local."""

    def __init__(self, settings: PersistenceSettings):
        self.settings = settings
        url = make_url(settings.database_url)
        kwargs = {"echo": settings.echo, "pool_pre_ping": True}
        if url.get_backend_name() == "sqlite":
            kwargs["connect_args"] = {"check_same_thread": False}
            if url.database:
                Path(url.database).expanduser().parent.mkdir(
                    parents=True, exist_ok=True
                )
        self.engine: Engine = create_engine(url, **kwargs)
        if url.get_backend_name() == "sqlite":
            event.listen(self.engine, "connect", _sqlite_pragmas)
        self.sessions = sessionmaker(
            self.engine, expire_on_commit=False, class_=Session
        )
        self.storage = LocalStorage(settings.storage_dir)

    def init(self):
        """Prépare la base et le stockage.

        Base vide : schéma créé. Base à jour : tables manquantes créées (rien n'est altéré).
        Base d'une version antérieure : ``MigrationRequired`` (aucune modification ; voir
        ``migrate.py``).
        """
        from .migrate import check_schema

        self.schema_version = check_schema(self.engine)
        self.storage.ensure()
        return self

    def dispose(self):
        self.engine.dispose()
