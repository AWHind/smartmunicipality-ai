"""Équipes et affectations (schéma v4) : disponibilité, validation, isolation, cycle d'affectation,
compatibilité d'une base v3 (aucune écriture) et migration 3 -> 4. Bases temporaires uniquement.
"""

import hashlib
import sqlite3

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect

from backend.app.db import Persistence, PersistenceSettings
from backend.app.main import create_app
from backend.app.migrate import detect_version, migrate
from test_auth import A, B
from test_inspections import PersistFakeEngine
from test_p3 import auth, jpeg


def app_for(url, storage):
    p = Persistence(PersistenceSettings(url, storage))
    return p, create_app(engine=PersistFakeEngine(), persistence=p, auth=auth())


@pytest.fixture
def client(tmp_path):
    p, app = app_for(f"sqlite:///{(tmp_path / 't.db').as_posix()}", tmp_path / "s")
    with TestClient(app) as c:
        yield c
    p.dispose()


def inspection(client, value, headers=A):
    return client.post(
        "/inspections",
        files={"file": ("x.jpg", jpeg(value), "image/jpeg")},
        data={"task": "road"},
        headers=headers,
    ).json()


def team(client, name, headers=A):
    return client.post("/teams", json={"name": name}, headers=headers)


# ----------------------------------------------------------------------------- équipes
def test_team_crud_and_validation(client):
    r = team(client, "  Roads   Crew North ")
    assert (
        r.status_code == 201 and r.json()["name"] == "Roads Crew North"
    )  # espaces normalisés
    assert r.json()["active"] is True and r.json()["open_assignments"] == 0
    assert team(client, "Roads Crew North").json()["code"] == "TEAM_EXISTS"
    for bad in ("x", "a" * 81, "<script>", "bad\x01name"):
        assert team(client, bad).status_code == 422
    assert (
        client.post(
            "/teams", json={"name": "Ok", "owner_id": "x"}, headers=A
        ).status_code
        == 422
    )
    tid = r.json()["id"]
    renamed = client.patch(
        f"/teams/{tid}", json={"name": "Roads North"}, headers=A
    ).json()
    assert renamed["name"] == "Roads North"
    off = client.patch(f"/teams/{tid}", json={"active": False}, headers=A).json()
    assert off["active"] is False
    assert client.get("/teams", headers=A).json()["items"] == []
    assert [
        t["id"]
        for t in client.get(
            "/teams", params={"include_inactive": True}, headers=A
        ).json()["items"]
    ] == [tid]
    assert client.patch(f"/teams/{tid}", json={}, headers=A).status_code == 422


def test_teams_are_isolated_per_user(client):
    tid = team(client, "Crew A").json()["id"]
    ins_b = inspection(client, 21, headers=B)
    ins_a = inspection(client, 22)
    assert client.get("/teams", headers=B).json()["items"] == []
    assert (
        client.patch(f"/teams/{tid}", json={"name": "Taken"}, headers=B).json()["code"]
        == "TEAM_NOT_FOUND"
    )
    # B ne peut pas utiliser l'équipe de A, ni A affecter l'inspection de B
    r = client.put(
        f"/inspections/{ins_b['id']}/assignment", json={"team_id": tid}, headers=B
    )
    assert r.status_code == 404 and r.json()["code"] == "TEAM_NOT_FOUND"
    r = client.put(
        f"/inspections/{ins_b['id']}/assignment", json={"team_id": tid}, headers=A
    )
    assert r.status_code == 404 and r.json()["code"] == "INSPECTION_NOT_FOUND"
    assert (
        client.get(f"/inspections/{ins_a['id']}/assignments", headers=B).status_code
        == 404
    )
    assert (
        team(client, "Crew A", headers=B).status_code == 201
    )  # même nom permis pour un autre compte


def test_assignment_lifecycle_keeps_history(client):
    t1 = team(client, "Crew 1").json()["id"]
    t2 = team(client, "Crew 2").json()["id"]
    ins = inspection(client, 30)
    url = f"/inspections/{ins['id']}/assignment"

    s = client.put(url, json={"team_id": t1, "note": "urgent"}, headers=A).json()
    assert (
        s["status"] == "assigned"
        and s["current"]["team_name"] == "Crew 1"
        and s["current"]["note"] == "urgent"
    )
    detail = client.get(f"/inspections/{ins['id']}", headers=A).json()
    assert (
        detail["assignment"]["team_name"] == "Crew 1"
        and detail["assigned_team"] == "Crew 1"
    )
    assert (
        detail["history"][-1]["new_value"] == "assigned"
        and "Crew 1" in detail["history"][-1]["comment"]
    )

    same = client.put(url, json={"team_id": t1}, headers=A).json()
    assert len(same["history"]) == 1  # réaffecter à la même équipe ne change rien

    s = client.put(url, json={"team_id": t2}, headers=A).json()
    assert s["current"]["team_name"] == "Crew 2" and len(s["history"]) == 2
    assert (
        s["history"][1]["ended_at"] is not None
    )  # l'ancienne affectation est close, pas supprimée

    listed = client.get("/inspections", params={"team_id": t2}, headers=A).json()
    assert [i["id"] for i in listed["items"]] == [ins["id"]] and listed["items"][0][
        "assigned_team"
    ] == "Crew 2"
    assert (
        client.get("/inspections", params={"team_id": t1}, headers=A).json()["total"]
        == 0
    )
    teams = {
        t["name"]: t["open_assignments"]
        for t in client.get("/teams", headers=A).json()["items"]
    }
    assert teams == {"Crew 1": 0, "Crew 2": 1}

    client.patch(f"/inspections/{ins['id']}", json={"status": "resolved"}, headers=A)
    s = client.put(url, json={"team_id": None}, headers=A).json()
    assert s["current"] is None and len(s["history"]) == 2 and s["status"] == "resolved"
    s = client.put(url, json={"team_id": t1}, headers=A).json()
    assert s["status"] == "resolved"  # une inspection résolue n'est pas rouverte


def test_inactive_team_cannot_receive_assignments(client):
    tid = team(client, "Old crew").json()["id"]
    client.patch(f"/teams/{tid}", json={"active": False}, headers=A)
    ins = inspection(client, 40)
    r = client.put(
        f"/inspections/{ins['id']}/assignment", json={"team_id": tid}, headers=A
    )
    assert r.status_code == 409 and r.json()["code"] == "TEAM_INACTIVE"


@pytest.mark.parametrize(
    "method,path",
    [
        ("get", "/teams"),
        ("post", "/teams"),
        ("patch", "/teams/1"),
        ("put", "/inspections/1/assignment"),
        ("get", "/inspections/1/assignments"),
    ],
)
def test_team_routes_require_authentication(client, method, path):
    kwargs = {} if method == "get" else {"json": {"name": "xx", "team_id": None}}
    r = getattr(client, method)(path, **kwargs)
    assert r.status_code == 401


def test_cors_allows_every_method_the_frontend_calls(client):
    """Frontend et API sur deux ports (développement) : affecter une équipe passe par PUT."""
    for path, method in (
        ("/inspections", "GET"),
        ("/teams", "POST"),
        ("/teams/1", "PATCH"),
        ("/inspections/1/assignment", "PUT"),
    ):
        r = client.options(
            path,
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": method,
                "Access-Control-Request-Headers": "authorization,content-type",
            },
        )
        assert r.status_code == 200, f"{method} {path} refusé par le CORS"
    unused = client.options(
        "/teams/1",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "DELETE",
        },
    )
    assert unused.status_code == 400  # aucune route DELETE : toujours refusé


# ----------------------------------------------------------------------------- base v3
def make_v3_db(tmp_path):
    url = f"sqlite:///{(tmp_path / 'v3.db').as_posix()}"
    Persistence(PersistenceSettings(url, tmp_path / "s3")).init().dispose()
    con = sqlite3.connect(tmp_path / "v3.db")
    con.execute("DROP TABLE inspection_assignments")
    con.execute("DROP TABLE teams")
    con.execute("UPDATE schema_version SET version = 3")
    con.commit()
    con.close()
    return tmp_path / "v3.db", url


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_v3_database_reports_teams_unavailable_without_writing(tmp_path):
    db, url = make_v3_db(tmp_path)
    before = sha(db)
    p, app = app_for(url, tmp_path / "s3")
    with TestClient(app) as c:
        assert sha(db) == before
        assert c.get("/health").json()["features"]["teams"] is False
        r = c.get("/teams", headers=A)
        assert r.status_code == 503 and r.json()["code"] == "TEAMS_UNAVAILABLE"
        assert "migrate" in r.json()["detail"]["reason"]
        ins = inspection(c, 50)
        assert ins["assignment"] is None and ins["assigned_team"] is None
        assert (
            c.put(
                f"/inspections/{ins['id']}/assignment", json={"team_id": 1}, headers=A
            ).status_code
            == 503
        )
        assert (
            c.get("/inspections", params={"team_id": 1}, headers=A).json()["total"] == 0
        )
    p.dispose()
    assert "teams" not in inspect(create_engine(url)).get_table_names()


def test_migration_3_to_4_is_additive(tmp_path):
    db, url = make_v3_db(tmp_path)
    p, app = app_for(url, tmp_path / "s3")
    with TestClient(app) as c:
        inspection(c, 60)
    p.dispose()
    con = sqlite3.connect(db)
    before = {
        t: con.execute(f"SELECT * FROM {t}").fetchall()
        for t in ("inspections", "regions", "images")
    }
    con.close()
    original = sha(db)
    assert migrate(url) == 4
    backups = list(db.parent.glob("v3.db.pre-migrate-v3-*.bak"))
    assert len(backups) == 1 and sha(backups[0]) == original
    con = sqlite3.connect(db)
    assert {t: con.execute(f"SELECT * FROM {t}").fetchall() for t in before} == before
    assert con.execute("SELECT COUNT(*) FROM teams").fetchone()[0] == 0
    assert con.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    con.close()
    engine = create_engine(url)
    assert detect_version(engine) == 4
    engine.dispose()
    p, app = app_for(url, tmp_path / "s3")
    with TestClient(app) as c:
        assert team(c, "Crew").status_code == 201
    p.dispose()
