"""Tests de la migration explicite P1 -> P2 (schéma version 1 -> 2), sur SQLite temporaire.

Le schéma P1 est reproduit avec le DDL EXACT d'une base P1 réelle (relevé en lecture seule).
Les lignes insérées sont des fixtures de test, pas des résultats.
"""

import hashlib
import sqlite3

import pytest
from fastapi.testclient import TestClient

from backend.app import migrate as migrate_module
from backend.app.auth import Authenticator, SupabaseJWTVerifier
from backend.app.db import Persistence, PersistenceSettings
from backend.app.main import create_app
from backend.app.migrate import detect_version, main as migrate_main, migrate
from backend.app.storage import LocalStorage
from backend.app.db_models import SCHEMA_VERSION
from sqlalchemy import create_engine
from test_auth import SETTINGS, A, StaticKeys, KEY, post
from test_api import _png
from test_inspections import PersistFakeEngine

P1_DDL = [
    """CREATE TABLE images (id INTEGER NOT NULL, sha256 VARCHAR(64) NOT NULL,
    storage_path VARCHAR(255) NOT NULL, mime_type VARCHAR(64) NOT NULL,
    size_bytes INTEGER NOT NULL, width INTEGER NOT NULL, height INTEGER NOT NULL,
    original_filename VARCHAR(255), uploaded_at DATETIME NOT NULL, PRIMARY KEY (id),
    UNIQUE (sha256))""",
    """CREATE TABLE model_versions (id INTEGER NOT NULL, onnx_sha256 VARCHAR(64) NOT NULL,
    version VARCHAR(64) NOT NULL, model_id VARCHAR(32), architecture VARCHAR(64),
    variant VARCHAR(16), onnx_file VARCHAR(255), opset INTEGER, classes JSON NOT NULL,
    val_miou_fg FLOAT, mlflow_run_id VARCHAR(64), first_seen_at DATETIME NOT NULL,
    PRIMARY KEY (id), UNIQUE (onnx_sha256))""",
    """CREATE TABLE inspections (id INTEGER NOT NULL, image_id INTEGER NOT NULL,
    model_version_id INTEGER NOT NULL, task VARCHAR(16) NOT NULL, params JSON NOT NULL,
    params_key VARCHAR(64) NOT NULL, region_count INTEGER NOT NULL,
    image_width INTEGER NOT NULL, image_height INTEGER NOT NULL,
    mask_path VARCHAR(255) NOT NULL, mask_sha256 VARCHAR(64) NOT NULL,
    timing_ms JSON NOT NULL, inference_ms FLOAT NOT NULL, server_ms FLOAT NOT NULL,
    status VARCHAR(16) NOT NULL, severity VARCHAR(16), severity_source VARCHAR(16),
    notes TEXT, created_by VARCHAR(64), created_at DATETIME NOT NULL,
    updated_at DATETIME NOT NULL, PRIMARY KEY (id),
    CONSTRAINT ck_inspections_status CHECK (status IN ('new', 'in_review', 'confirmed',
        'false_positive', 'assigned', 'resolved')),
    CONSTRAINT ck_inspections_severity CHECK (severity IS NULL OR severity IN ('low',
        'medium', 'high', 'critical')),
    CONSTRAINT ck_inspections_severity_manual CHECK ((severity IS NULL AND
        severity_source IS NULL) OR severity_source = 'manual'),
    CONSTRAINT uq_inspection_identity UNIQUE (image_id, model_version_id, params_key),
    FOREIGN KEY(image_id) REFERENCES images (id),
    FOREIGN KEY(model_version_id) REFERENCES model_versions (id))""",
    """CREATE TABLE regions (id INTEGER NOT NULL, inspection_id INTEGER NOT NULL,
    position INTEGER NOT NULL, class_id INTEGER NOT NULL, class_name VARCHAR(32) NOT NULL,
    confidence FLOAT NOT NULL, bbox JSON NOT NULL, polygon JSON NOT NULL,
    area_pixels INTEGER, area_ratio FLOAT NOT NULL, PRIMARY KEY (id),
    FOREIGN KEY(inspection_id) REFERENCES inspections (id) ON DELETE CASCADE)""",
    """CREATE TABLE class_stats (id INTEGER NOT NULL, inspection_id INTEGER NOT NULL,
    class_id INTEGER NOT NULL, class_name VARCHAR(32) NOT NULL, pixel_count INTEGER NOT NULL,
    pixel_ratio FLOAT NOT NULL, mean_confidence FLOAT NOT NULL, PRIMARY KEY (id),
    CONSTRAINT uq_class_stat UNIQUE (inspection_id, class_id),
    FOREIGN KEY(inspection_id) REFERENCES inspections (id) ON DELETE CASCADE)""",
    """CREATE TABLE status_history (id INTEGER NOT NULL, inspection_id INTEGER NOT NULL,
    field VARCHAR(16) NOT NULL, old_value TEXT, new_value TEXT, comment TEXT,
    changed_by VARCHAR(64), changed_at DATETIME NOT NULL, PRIMARY KEY (id),
    FOREIGN KEY(inspection_id) REFERENCES inspections (id) ON DELETE CASCADE)""",
    "CREATE INDEX ix_inspections_status ON inspections (status)",
    "CREATE INDEX ix_inspections_created_at ON inspections (created_at)",
    "CREATE INDEX ix_regions_inspection_class ON regions (inspection_id, class_name)",
]

T = "2026-11-25 14:00:00.000000"


def make_p1_db(path, storage_root, image_bytes):
    """Base P1 avec une inspection (fixture), son image et son masque dans le stockage."""
    storage = LocalStorage(storage_root)
    storage.ensure()
    image_path, image_sha, _ = storage.put("images", image_bytes, "png")
    mask_path, mask_sha, _ = storage.put("masks", b"fixture-mask", "png")
    con = sqlite3.connect(path)
    for ddl in P1_DDL:
        con.execute(ddl)
    con.execute(
        "INSERT INTO images VALUES (1, ?, ?, 'image/png', ?, 96, 64, 'legacy-road.png', ?)",
        (image_sha, image_path, len(image_bytes), T),
    )
    con.execute(
        "INSERT INTO model_versions VALUES (1, ?, 'R1-fp32-abababab', 'R1', 'unet+resnet34',"
        " 'fp32', 'fake.onnx', 17, '[\"background\", \"crack\", \"pothole\"]', 0.5, 'run', ?)",
        ("ab" * 32, T),
    )
    from backend.app.inspections import _params

    params, key = _params(PersistFakeEngine())
    con.execute(
        "INSERT INTO inspections VALUES (1, 1, 1, 'road', ?, ?, 1, 96, 64, ?, ?, ?, 2.0, 6.0,"
        " 'confirmed', 'high', 'manual', 'note P1', NULL, ?, ?)",
        (
            '{"min_region_pixels": %d, "max_regions_per_class": %d, "polygon_epsilon": %s,'
            ' "input_size": %d}'
            % (
                params["min_region_pixels"],
                params["max_regions_per_class"],
                params["polygon_epsilon"],
                params["input_size"],
            ),
            key,
            mask_path,
            mask_sha,
            '{"inference_ms": 2.0, "total_ms": 6.0}',
            T,
            T,
        ),
    )
    con.execute(
        "INSERT INTO regions VALUES (1, 1, 0, 2, 'pothole', 0.9, '[1,2,3,4]',"
        " '[[1,2],[3,2],[3,4]]', 50, 0.01)"
    )
    con.execute("INSERT INTO class_stats VALUES (1, 1, 0, 'background', 10, 0.9, 0.99)")
    con.execute(
        "INSERT INTO status_history VALUES (1, 1, 'status', 'new', 'confirmed', NULL, NULL, ?)",
        (T,),
    )
    con.commit()
    con.close()


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rows(path, table):
    con = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    try:
        return con.execute(f"SELECT * FROM {table} ORDER BY id").fetchall()
    finally:
        con.close()


@pytest.fixture
def p1(tmp_path):
    db = tmp_path / "p1.db"
    make_p1_db(db, tmp_path / "storage", _png(96, 64))
    return db, tmp_path / "storage", f"sqlite:///{db.as_posix()}"


def auth():
    return Authenticator(
        SETTINGS, verifier=SupabaseJWTVerifier(SETTINGS, StaticKeys(KEY))
    )


def test_detect_version(tmp_path, p1):
    empty = create_engine(f"sqlite:///{(tmp_path / 'empty.db').as_posix()}")
    assert detect_version(empty) == 0
    empty.dispose()
    engine = create_engine(p1[2])
    assert detect_version(engine) == 1
    engine.dispose()


def test_api_refuses_p1_database_without_touching_it(p1):
    db, storage, url = p1
    before = sha(db)
    persistence = Persistence(PersistenceSettings(url, storage))
    app = create_app(engine=PersistFakeEngine(), persistence=persistence, auth=auth())
    with pytest.raises(migrate_module.MigrationRequired):
        with TestClient(app):
            pass
    persistence.dispose()
    assert sha(db) == before  # aucune écriture sur une base ancienne


def test_api_reports_migration_required_when_configured_from_env(p1, monkeypatch):
    db, storage, url = p1
    before = sha(db)
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("STORAGE_DIR", str(storage))
    with TestClient(create_app(engine=PersistFakeEngine(), auth=auth())) as c:
        r = c.get("/inspections", headers=A)
        assert r.status_code == 503 and r.json()["code"] == "PERSISTENCE_UNAVAILABLE"
        assert "migrate apply" in r.json()["detail"]["reason"]
        assert (
            c.post(
                "/predict", files={"file": ("a.png", _png(), "image/png")}
            ).status_code
            == 200
        )
    assert sha(db) == before


def test_migration_preserves_every_row_and_backs_up(p1, capsys):
    db, storage, url = p1
    original_sha = sha(db)
    snapshot = {t: rows(db, t) for t in migrate_module.APP_TABLES}
    files_before = sorted(p.name for p in storage.rglob("*") if p.is_file())

    assert migrate(url) == SCHEMA_VERSION  # 1 -> 2 -> 3 -> 4
    out = capsys.readouterr().out
    assert "sauvegarde vérifiée" in out and "1 inspection(s) sans propriétaire" in out

    backups = list(db.parent.glob("p1.db.pre-migrate-v1-*.bak"))
    assert len(backups) == 1 and sha(backups[0]) == original_sha

    for t in ("images", "model_versions", "regions", "class_stats", "status_history"):
        assert rows(db, t) == snapshot[t], t
    con = sqlite3.connect(db)
    cols = [r[1] for r in con.execute("PRAGMA table_info(inspections)")]
    ins = dict(zip(cols, con.execute("SELECT * FROM inspections").fetchone()))
    assert ins["created_by"] is None  # non attribuée
    assert ins["original_filename"] == "legacy-road.png"  # copiée, pas perdue
    assert (ins["status"], ins["severity"], ins["notes"]) == (
        "confirmed",
        "high",
        "note P1",
    )
    old = dict(
        zip([c for c in cols if c != "original_filename"], snapshot["inspections"][0])
    )
    assert {k: ins[k] for k in old} == old
    idx = {r[1] for r in con.execute("PRAGMA index_list(inspections)")}
    assert {
        "ix_inspections_created_by",
        "ix_inspections_status",
        "ix_inspections_created_at",
    } <= idx
    assert con.execute("PRAGMA foreign_key_check").fetchall() == []
    assert con.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    con.close()
    assert sorted(p.name for p in storage.rglob("*") if p.is_file()) == files_before

    assert migrate(url) == SCHEMA_VERSION  # idempotent
    assert "déjà à jour" in capsys.readouterr().out
    assert len(list(db.parent.glob("p1.db.pre-migrate-v1-*.bak"))) == 1


def test_after_migration_legacy_is_invisible_and_api_works(p1):
    db, storage, url = p1
    migrate(url)
    persistence = Persistence(PersistenceSettings(url, storage))
    with TestClient(
        create_app(engine=PersistFakeEngine(), persistence=persistence, auth=auth())
    ) as c:
        assert c.get("/inspections", headers=A).json()["total"] == 0
        assert c.get("/inspections/1", headers=A).status_code == 404
        assert c.get("/inspections/1/image", headers=A).status_code == 404
        # même image que l'inspection P1 : nouvelle inspection pour A, aucun conflit
        r = post(c, _png(96, 64), headers=A)
        assert r.status_code == 201 and r.json()["id"] != 1
    persistence.dispose()
    assert len(rows(db, "inspections")) == 2 and len(rows(db, "images")) == 1


def test_failed_migration_rolls_back(p1, monkeypatch):
    db, storage, url = p1
    snapshot = {t: rows(db, t) for t in migrate_module.APP_TABLES}
    monkeypatch.setattr(migrate_module, "_COPY_COLUMNS", ["id", "no_such_column"])
    with pytest.raises(sqlite3.OperationalError):
        migrate(url)
    assert {t: rows(db, t) for t in migrate_module.APP_TABLES} == snapshot
    engine = create_engine(url)
    assert detect_version(engine) == 1
    engine.dispose()
    con = sqlite3.connect(db)
    names = {
        r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")
    }
    con.close()
    assert "inspections__p2" not in names and "schema_version" not in names


def test_cli_status_is_read_only(p1, capsys):
    db, _, url = p1
    before = sha(db)
    assert migrate_main(["status", "--database-url", url]) == 2
    assert "version du schéma : 1" in capsys.readouterr().out
    assert sha(db) == before


def test_fresh_database_gets_current_schema(tmp_path):
    url = f"sqlite:///{(tmp_path / 'new.db').as_posix()}"
    p = Persistence(PersistenceSettings(url, tmp_path / "s")).init()
    assert p.schema_version == SCHEMA_VERSION
    p.dispose()
    assert migrate_main(["status", "--database-url", url]) == 0
