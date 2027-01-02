"""Authenticated API-to-real-core smoke test (requires PostgreSQL and a core build)."""

import io
import os
import secrets
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image as PillowImage

from backend.app.config import Settings
from backend.app import repositories
from backend.app.db import connect, migrate
from backend.app.main import create_app
from backend.app.services.core_runner import CoreFailure, CoreRunner


PRODUCTION_BINARY = os.environ.get("PIXELFORGE_TEST_PRODUCTION_BINARY")


class TimeoutRunner:
    def __init__(self, input_root: Path, output_root: Path):
        self.input_root = input_root
        self.output_root = output_root

    async def run(self, _request):
        raise CoreFailure("TIMEOUT")


def _png_fixture() -> bytes:
    image = PillowImage.new("RGB", (5, 3), (80, 120, 200))
    output = io.BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


@pytest.fixture
def api(monkeypatch):
    if not PRODUCTION_BINARY:
        pytest.skip("production core binary is not configured")
    migrate()
    temporary = tempfile.TemporaryDirectory(prefix="pixelforge-api-e2e-")
    root = Path(temporary.name)
    uploads, outputs = root / "uploads", root / "outputs"
    uploads.mkdir()
    outputs.mkdir()
    monkeypatch.setenv("PIXELFORGE_OUTPUT_ROOT", str(outputs))
    settings = Settings(secrets.token_hex(32), upload_root=uploads)
    runner = CoreRunner(Path(PRODUCTION_BINARY), uploads, outputs, timeout_seconds=20)
    app = create_app(settings, core_runner=runner)
    prefix = "e2e-" + secrets.token_hex(8)
    emails = [f"{prefix}-{role}@example.com" for role in ("owner", "other")]
    try:
        with TestClient(app) as client:
            owner = client.post("/auth/register", json={
                "email": emails[0], "password": "test-password-42!"
            })
            assert owner.status_code == 201, owner.text
            token_response = client.post("/auth/login", json={
                "email": emails[0], "password": "test-password-42!"
            })
            assert token_response.status_code == 200, token_response.text
            owner_headers = {"Authorization": "Bearer " + token_response.json()["access_token"]}
            other = client.post("/auth/register", json={
                "email": emails[1], "password": "test-password-42!"
            })
            assert other.status_code == 201, other.text
            other_token = client.post("/auth/login", json={
                "email": emails[1], "password": "test-password-42!"
            }).json()["access_token"]
            other_headers = {"Authorization": "Bearer " + other_token}
            yield client, owner.json()["id"], owner_headers, other_headers, app, uploads, outputs
    finally:
        try:
            with connect() as db:
                db.execute("DELETE FROM jobs WHERE user_id IN (SELECT id FROM users WHERE email LIKE %s)",
                           (prefix + "%",))
                db.execute("DELETE FROM images WHERE user_id IN (SELECT id FROM users WHERE email LIKE %s)",
                           (prefix + "%",))
                db.execute("DELETE FROM users WHERE email LIKE %s", (prefix + "%",))
        finally:
            temporary.cleanup()


def test_authenticated_upload_job_result_and_failure_state(api):
    client, owner_id, owner_headers, other_headers, app, uploads, outputs = api
    assert client.post("/images", files={
        "file": ("fixture.png", _png_fixture(), "image/png")
    }).status_code == 401
    upload = client.post("/images", headers=owner_headers,
                         files={"file": ("fixture.png", _png_fixture(), "image/png")})
    assert upload.status_code == 201, upload.text
    image_id = upload.json()["image_id"]

    invalid = client.post("/jobs", headers=owner_headers, json={
        "image_id": image_id, "filter": "sobel", "threads": 0, "tile_size": 64,
    })
    assert invalid.status_code == 422
    assert client.post("/jobs", json={
        "image_id": image_id, "filter": "sobel", "threads": 1, "tile_size": 2,
    }).status_code == 401
    assert client.post("/jobs", headers=other_headers, json={
        "image_id": image_id, "filter": "sobel", "threads": 1, "tile_size": 2,
    }).status_code == 404

    response = client.post("/jobs", headers=owner_headers, json={
        "image_id": image_id, "filter": "grayscale", "threads": 4, "tile_size": 2,
    })
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["status"] == "completed"
    assert body["result"]["tiles_total"] == body["result"]["tiles_completed"] == 6
    assert body["result"]["processing_ms"] >= 0
    output_path = outputs / body["result"]["output_id"]
    with PillowImage.open(output_path) as result:
        result.load()
        assert result.size == (5, 3)
        assert result.getpixel((2, 1)) == (117, 117, 117)

    job_id = body["job_id"]
    history = client.get(f"/jobs/{job_id}", headers=owner_headers)
    assert history.status_code == 200
    assert history.json()["status"] == "completed"
    assert history.json()["output_name"] == body["result"]["output_id"]
    with connect() as db:
        saved = repositories.get_job(db, owner_id, job_id)
    assert saved is not None and saved.status == "completed"
    assert saved.output_path == body["result"]["output_id"]
    assert saved.tiles_total == saved.tiles_completed == 6
    assert client.get(f"/jobs/{job_id}", headers=other_headers).status_code == 404

    path = f"/jobs/{job_id}/result"
    assert client.get(path).status_code == 401
    assert client.get(path, headers=other_headers).status_code == 404
    assert client.get("/jobs/9223372036854775807/result", headers=owner_headers).status_code == 404
    owned = client.get(path, headers=owner_headers)
    assert owned.status_code == 200 and owned.content == output_path.read_bytes()

    app.state.core_runner = TimeoutRunner(uploads, outputs)
    timeout = client.post("/jobs", headers=owner_headers, json={
        "image_id": image_id, "filter": "sobel", "threads": 2, "tile_size": 2,
    })
    assert timeout.status_code == 504, timeout.text
    failed_id = timeout.json()["detail"]["job_id"]
    assert timeout.json()["detail"]["status"] == "failed"
    failed = client.get(f"/jobs/{failed_id}", headers=owner_headers)
    assert failed.status_code == 200
    assert failed.json()["status"] == "failed"
    assert failed.json()["error"] == "TIMEOUT"
    assert client.get(f"/jobs/{failed_id}/result", headers=owner_headers).status_code == 404
