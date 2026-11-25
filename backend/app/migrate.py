"""Version du schéma et migration EXPLICITE de la base (P1 -> P2).

Rien n'est migré automatiquement : au démarrage, ``check_schema`` se contente de détecter la
version. Une base P1 (version 1) rend la persistance indisponible (503) jusqu'à ce que la
migration soit lancée à la main :

    python -m backend.app.migrate status   # lecture seule
    python -m backend.app.migrate apply    # sauvegarde vérifiée puis migration

La commande lit ``DATABASE_URL`` (ou ``--database-url``).

Migration 3 -> 4 (équipes, additive) : crée ``teams`` et ``inspection_assignments`` ; aucune
table existante modifiée. Une base en version 2 ou 3 reste utilisable (équipes indisponibles).

Migration 2 -> 3 (P3, additive) : crée la table ``inspection_locations`` ; aucune table
existante n'est modifiée. Une base en version 2 reste utilisable sans cette migration.

Migration 1 -> 2 (propriété des inspections) :
- ajoute ``inspections.original_filename`` (copié depuis ``images.original_filename`` pour les
  lignes existantes : aucune donnée perdue) ;
- remplace l'unicité ``(image_id, model_version_id, params_key)`` par
  ``(created_by, image_id, model_version_id, params_key)`` et ajoute un index sur ``created_by`` ;
- crée ``schema_version``.
Les inspections existantes gardent ``created_by`` NULL (sans propriétaire) : elles ne sont ni
attribuées, ni supprimées, et restent invisibles par l'API. Aucune ligne n'est supprimée ;
les comptages de toutes les tables sont vérifiés avant validation.

SQLite : sauvegarde du fichier (copie vérifiée par SHA256,
``<base>.pre-migrate-v<version>-<horodatage>.bak``),
puis reconstruction de la table selon la procédure officielle SQLite, dans UNE transaction
(``PRAGMA foreign_key_check`` et ``integrity_check`` avant validation).
PostgreSQL : ALTER TABLE transactionnels. Faites une sauvegarde (pg_dump) avant.
"""

import argparse
import hashlib
import shutil
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.schema import CreateIndex, CreateTable

from .db_models import (
    MIN_COMPATIBLE_VERSION,
    SCHEMA_VERSION,
    Base,
    Inspection,
    InspectionAssignment,
    InspectionLocation,
    SchemaVersion,
    Team,
)

APP_TABLES = (
    "images",
    "model_versions",
    "inspections",
    "regions",
    "class_stats",
    "status_history",
)


class MigrationRequired(RuntimeError):
    """Base d'une version antérieure : migration explicite nécessaire."""


def detect_version(engine):
    """0 = base vide ; 1 = schéma P1 ; n = valeur de ``schema_version``. Lecture seule."""
    insp = inspect(engine)
    tables = set(insp.get_table_names())
    if "inspections" not in tables:
        return 0
    if "schema_version" not in tables:
        return 1
    with engine.connect() as conn:
        v = conn.execute(text("SELECT MAX(version) FROM schema_version")).scalar()
    return int(v or 1)


def check_schema(engine):
    """Appelé au démarrage. Base vide : schéma courant créé. Base compatible : AUCUNE écriture
    (version 2 : utilisable sans les positions ; version courante : tables manquantes créées).
    Base trop ancienne ou plus récente que ce code : ``MigrationRequired``.
    """
    version = detect_version(engine)
    if version == 0:
        Base.metadata.create_all(engine)
        with engine.begin() as conn:
            conn.execute(
                SchemaVersion.__table__.insert().values(
                    version=SCHEMA_VERSION, applied_at=datetime.now(timezone.utc)
                )
            )
        return SCHEMA_VERSION
    if version < MIN_COMPATIBLE_VERSION:
        raise MigrationRequired(
            f"schéma de base version {version} (attendu {SCHEMA_VERSION}) : "
            "lancez « python -m backend.app.migrate apply » (sauvegarde automatique)"
        )
    if version > SCHEMA_VERSION:
        raise MigrationRequired(
            f"schéma de base version {version} plus récent que ce code ({SCHEMA_VERSION})"
        )
    if version == SCHEMA_VERSION:
        Base.metadata.create_all(engine)  # tables manquantes uniquement ; n'altère rien
    return version


def _counts(conn):
    return {
        t: conn.execute(text(f"SELECT COUNT(*) FROM {t}")).scalar() for t in APP_TABLES
    }


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def backup_sqlite(database_path, from_version):
    src = Path(database_path)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    dst = src.with_name(f"{src.name}.pre-migrate-v{from_version}-{stamp}.bak")
    if dst.exists():
        raise RuntimeError(f"sauvegarde déjà présente : {dst}")
    shutil.copy2(src, dst)
    if _sha256(src) != _sha256(dst):
        raise RuntimeError("sauvegarde : SHA256 différent, migration annulée")
    return dst


_COPY_COLUMNS = [
    c.name for c in Inspection.__table__.columns if c.name != "original_filename"
]


def _migrate_sqlite_1_to_2(engine, database_path):
    """Procédure SQLite de reconstruction de table, en UNE transaction explicite.

    Le pilote ``sqlite3`` est utilisé directement en mode autocommit, avec BEGIN/COMMIT
    explicites : sans cela, les ordres DDL ne seraient pas couverts par la transaction.
    """
    table = Inspection.__table__
    ddl = str(CreateTable(table).compile(engine)).strip()
    prefix = "CREATE TABLE inspections "
    if not ddl.startswith(prefix):
        raise RuntimeError("DDL inattendu pour inspections")
    ddl = "CREATE TABLE inspections__p2 " + ddl[len(prefix) :]
    index_ddl = [str(CreateIndex(i).compile(engine)) for i in table.indexes]
    version_ddl = str(
        CreateTable(Base.metadata.tables["schema_version"]).compile(engine)
    )
    cols = ", ".join(_COPY_COLUMNS)
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S.%f")

    conn = sqlite3.connect(database_path, isolation_level=None)
    try:
        conn.execute("PRAGMA foreign_keys=OFF")  # hors transaction (sinon sans effet)

        def counts():
            return {
                t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                for t in APP_TABLES
            }

        conn.execute("BEGIN IMMEDIATE")
        try:
            before = counts()
            conn.execute(ddl)
            conn.execute(
                f"INSERT INTO inspections__p2 ({cols}, original_filename) "
                f"SELECT {', '.join('i.' + c for c in _COPY_COLUMNS)}, img.original_filename "
                "FROM inspections i JOIN images img ON img.id = i.image_id"
            )
            copied = conn.execute("SELECT COUNT(*) FROM inspections__p2").fetchone()[0]
            if copied != before["inspections"]:
                raise RuntimeError(
                    f"copie incomplète ({copied}/{before['inspections']})"
                )
            conn.execute("DROP TABLE inspections")
            conn.execute("ALTER TABLE inspections__p2 RENAME TO inspections")
            for statement in index_ddl:
                conn.execute(statement)
            conn.execute(version_ddl)
            conn.execute(
                "INSERT INTO schema_version (version, applied_at) VALUES (2, ?)", (now,)
            )
            fk = conn.execute("PRAGMA foreign_key_check").fetchall()
            if fk:
                raise RuntimeError(f"clés étrangères incohérentes : {fk[:5]}")
            after = counts()
            if after != before:
                raise RuntimeError(f"comptages modifiés {before} -> {after}")
            ok = conn.execute("PRAGMA integrity_check").fetchone()[0]
            if ok != "ok":
                raise RuntimeError(f"integrity_check : {ok}")
            conn.execute("COMMIT")
        except BaseException:
            conn.execute("ROLLBACK")
            raise
        finally:
            conn.execute("PRAGMA foreign_keys=ON")
    finally:
        conn.close()
    return before


def _migrate_postgres_1_to_2(engine):
    with engine.begin() as conn:
        before = _counts(conn)
        conn.execute(
            text("ALTER TABLE inspections ADD COLUMN original_filename VARCHAR(255)")
        )
        conn.execute(
            text(
                "UPDATE inspections SET original_filename = images.original_filename "
                "FROM images WHERE images.id = inspections.image_id"
            )
        )
        conn.execute(
            text("ALTER TABLE inspections DROP CONSTRAINT uq_inspection_identity")
        )
        conn.execute(
            text(
                "ALTER TABLE inspections ADD CONSTRAINT uq_inspection_owner_identity "
                "UNIQUE (created_by, image_id, model_version_id, params_key)"
            )
        )
        conn.execute(
            text("CREATE INDEX ix_inspections_created_by ON inspections (created_by)")
        )
        Base.metadata.tables["schema_version"].create(conn, checkfirst=True)
        conn.execute(
            SchemaVersion.__table__.insert().values(
                version=2, applied_at=datetime.now(timezone.utc)
            )
        )
        if _counts(conn) != before:
            raise RuntimeError("comptages modifiés : annulée")
    return before


_LOCATION_TABLE = InspectionLocation.__table__


def _sqlite_counts(conn):
    return {
        t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in APP_TABLES
    }


def _migrate_sqlite_2_to_3(engine, database_path):
    """Ajout de la table ``inspection_locations`` (additif), en une transaction explicite."""
    ddl = str(CreateTable(_LOCATION_TABLE).compile(engine))
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S.%f")
    conn = sqlite3.connect(database_path, isolation_level=None)
    try:
        conn.execute("BEGIN IMMEDIATE")
        try:
            before = _sqlite_counts(conn)
            conn.execute(ddl)
            conn.execute(
                "INSERT INTO schema_version (version, applied_at) VALUES (3, ?)", (now,)
            )
            after = _sqlite_counts(conn)
            if after != before:
                raise RuntimeError(f"comptages modifiés {before} -> {after}")
            ok = conn.execute("PRAGMA integrity_check").fetchone()[0]
            if ok != "ok":
                raise RuntimeError(f"integrity_check : {ok}")
            conn.execute("COMMIT")
        except BaseException:
            conn.execute("ROLLBACK")
            raise
    finally:
        conn.close()
    return before


def _migrate_postgres_2_to_3(engine):
    with engine.begin() as conn:
        before = _counts(conn)
        _LOCATION_TABLE.create(conn)
        conn.execute(
            SchemaVersion.__table__.insert().values(
                version=3, applied_at=datetime.now(timezone.utc)
            )
        )
        if _counts(conn) != before:
            raise RuntimeError("comptages modifiés : annulée")
    return before


_TEAM_TABLES = (Team.__table__, InspectionAssignment.__table__)


def _migrate_sqlite_3_to_4(engine, database_path):
    """Ajout des tables d'équipes (additif), en une transaction explicite."""
    ddl = [str(CreateTable(t).compile(engine)) for t in _TEAM_TABLES]
    ddl += [
        str(CreateIndex(i).compile(engine)) for t in _TEAM_TABLES for i in t.indexes
    ]
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S.%f")
    conn = sqlite3.connect(database_path, isolation_level=None)
    try:
        conn.execute("BEGIN IMMEDIATE")
        try:
            before = _sqlite_counts(conn)
            for statement in ddl:
                conn.execute(statement)
            conn.execute(
                "INSERT INTO schema_version (version, applied_at) VALUES (4, ?)", (now,)
            )
            if _sqlite_counts(conn) != before:
                raise RuntimeError("comptages modifiés")
            fk = conn.execute("PRAGMA foreign_key_check").fetchall()
            if fk:
                raise RuntimeError(f"clés étrangères incohérentes : {fk[:5]}")
            ok = conn.execute("PRAGMA integrity_check").fetchone()[0]
            if ok != "ok":
                raise RuntimeError(f"integrity_check : {ok}")
            conn.execute("COMMIT")
        except BaseException:
            conn.execute("ROLLBACK")
            raise
    finally:
        conn.close()
    return before


def _migrate_postgres_3_to_4(engine):
    with engine.begin() as conn:
        before = _counts(conn)
        for table in _TEAM_TABLES:
            table.create(conn)
        conn.execute(
            SchemaVersion.__table__.insert().values(
                version=4, applied_at=datetime.now(timezone.utc)
            )
        )
        if _counts(conn) != before:
            raise RuntimeError("comptages modifiés : annulée")
    return before


def migrate(database_url, log=print):
    """Applique les migrations nécessaires. Retourne la version finale."""
    url = make_url(database_url)
    engine = create_engine(url)
    try:
        version = detect_version(engine)
        log(f"base : {url.render_as_string(hide_password=True)} ; version {version}")
        if version == 0:
            log("base vide : rien à migrer (le schéma sera créé au démarrage de l'API)")
            return version
        if version >= SCHEMA_VERSION:
            log("déjà à jour")
            return version
        backend = url.get_backend_name()
        if backend not in ("sqlite", "postgresql"):
            raise RuntimeError(f"moteur non pris en charge : {backend}")
        if backend == "sqlite":
            if not url.database or url.database == ":memory:":
                raise RuntimeError("base SQLite en mémoire : rien à migrer")
            engine.dispose()
            backup = backup_sqlite(url.database, version)
            log(f"sauvegarde vérifiée : {backup}")
        else:
            log("PostgreSQL : assurez-vous d'avoir une sauvegarde (pg_dump)")
        if version == 1:
            counts = (
                _migrate_sqlite_1_to_2(engine, url.database)
                if backend == "sqlite"
                else _migrate_postgres_1_to_2(engine)
            )
            log(f"migration 1 -> 2 appliquée ; lignes conservées : {counts}")
            version = 2
        if version == 2:
            counts = (
                _migrate_sqlite_2_to_3(engine, url.database)
                if backend == "sqlite"
                else _migrate_postgres_2_to_3(engine)
            )
            log(
                f"migration 2 -> 3 appliquée (inspection_locations) ; lignes : {counts}"
            )
            version = 3
        if version == 3:
            counts = (
                _migrate_sqlite_3_to_4(engine, url.database)
                if backend == "sqlite"
                else _migrate_postgres_3_to_4(engine)
            )
            log(
                f"migration 3 -> 4 appliquée (teams, inspection_assignments) ; lignes : {counts}"
            )
        unowned = 0
        with engine.connect() as conn:
            unowned = conn.execute(
                text("SELECT COUNT(*) FROM inspections WHERE created_by IS NULL")
            ).scalar()
        log(
            f"{unowned} inspection(s) sans propriétaire (créées avant P2) : conservées, "
            "invisibles par l'API, non attribuées"
        )
        return detect_version(engine)
    finally:
        engine.dispose()


def main(argv=None):
    import os

    parser = argparse.ArgumentParser(
        description="Migration du schéma de la base backend"
    )
    parser.add_argument("command", choices=["status", "apply"])
    parser.add_argument("--database-url", default=os.environ.get("DATABASE_URL"))
    args = parser.parse_args(argv)
    if not args.database_url:
        parser.error("DATABASE_URL non défini (variable ou --database-url)")
    if args.command == "status":
        engine = create_engine(args.database_url)
        try:
            v = detect_version(engine)
        finally:
            engine.dispose()
        print(f"version du schéma : {v} (code : {SCHEMA_VERSION})")
        if v == 2:
            print("version 2 compatible : positions GPS et équipes indisponibles")
        if v == 3:
            print("version 3 compatible : équipes indisponibles avant la migration 4")
        return 0 if v in (0, SCHEMA_VERSION) else 2
    return 0 if migrate(args.database_url) == SCHEMA_VERSION else 1


if __name__ == "__main__":
    sys.exit(main())
