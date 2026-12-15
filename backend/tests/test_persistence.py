"""Run against a dedicated PostgreSQL test database."""
import os
import secrets
import time
from concurrent.futures import ThreadPoolExecutor

import jwt
import psycopg
import pytest
from fastapi.testclient import TestClient

from backend.app import repositories as repo
from backend.app.db import connect, migrate
from backend.app.history_api import app


@pytest.fixture
def records(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", secrets.token_hex(32))
    migrate()
    with connect() as db:
        owner, other = [repo.create_user(db, secrets.token_hex(8) + "@example.invalid", "disabled")
                        for _ in range(2)]
        image = repo.create_image(db, owner.id, "/private/source.png", "source.png")
        job = repo.create_job(db, owner.id, image.id, "blur", 4, 32)
    try:
        yield owner, other, image, job
    finally:
        with connect() as db:
            for table in ("jobs", "images", "users"):
                key = "id" if table == "users" else "user_id"
                db.execute(f"DELETE FROM {table} WHERE {key} IN (%s, %s)", (owner.id, other.id))


def auth(user, seconds=120):
    token = jwt.encode({"sub": str(user.id), "exp": int(time.time()) + seconds},
                       os.environ["JWT_SECRET"], algorithm="HS256")
    return {"Authorization": "Bearer " + token}


def test_ownership_and_constraints(records):
    owner, other, image, job = records
    with connect() as db:
        assert repo.get_image(db, other.id, image.id) is None
        assert repo.get_user_by_email(db, owner.email.upper()) == owner
        assert repo.get_job(db, other.id, job.id) is None
    with pytest.raises(psycopg.errors.ForeignKeyViolation), connect() as db:
        repo.create_job(db, other.id, image.id, "blur", 4, 32)
    with pytest.raises(psycopg.errors.UniqueViolation), connect() as db:
        repo.create_user(db, owner.email.upper(), "disabled")
    with pytest.raises(repo.InvalidTransition), connect() as db:
        repo.start_job(db, other.id, job.id)


def test_history(records):
    owner, other, image, job = records
    with connect() as db:
        repo.start_job(db, owner.id, job.id)
        repo.complete_job(db, owner.id, job.id, output_path="/private/result.png",
                          processing_ms=2.5, tiles_total=6, tiles_completed=6)
        failed = repo.create_job(db, owner.id, image.id, "sobel", 2, 64)
        repo.start_job(db, owner.id, failed.id)
        repo.fail_job(db, owner.id, failed.id, error="filter failed", tiles_total=4, tiles_completed=3)
    with TestClient(app) as client:
        path = f"/jobs/{job.id}"
        assert client.get("/jobs").status_code == 401
        assert client.get(path, headers=auth(owner, -5)).status_code == 401
        assert client.get(path, headers=auth(other)).status_code == 404
        assert client.get("/jobs", headers=auth(other)).json() == []
        result = client.get(path, headers=auth(owner)).json()
        assert result["output_name"] == "result.png" and "output_path" not in result
        assert result["processing_ms"] == 2.5 and result["tiles_completed"] == 6
        history = client.get("/jobs", headers=auth(owner)).json()
        assert [row["status"] for row in history] == ["failed", "completed"]
        assert history[0]["error"] == "filter failed" and history[0]["output_name"] is None
        assert all(row["started_at"] and row["finished_at"] for row in history)
        assert client.get("/jobs?offset=1&limit=1", headers=auth(owner)).json() == [result]


def test_atomic_claim_and_terminal_state(records):
    owner, _, _, job = records

    def claim(_):
        try:
            with connect() as db:
                repo.start_job(db, owner.id, job.id)
            return True
        except repo.InvalidTransition:
            return False

    with ThreadPoolExecutor(4) as workers:
        assert sum(workers.map(claim, range(4))) == 1
    with pytest.raises(psycopg.errors.CheckViolation), connect() as db:
        repo.complete_job(db, owner.id, job.id, output_path="bad.png",
                          processing_ms=1, tiles_total=5, tiles_completed=4)
    with connect() as db:
        assert repo.get_job(db, owner.id, job.id).status == "running"
        repo.fail_job(db, owner.id, job.id, error="timeout")
    with pytest.raises(repo.InvalidTransition), connect() as db:
        repo.start_job(db, owner.id, job.id)
