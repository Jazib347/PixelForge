import secrets
from io import BytesIO
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
import pytest
from PIL import Image
from fastapi.testclient import TestClient

from backend.app import repositories
from backend.app.config import Settings
from backend.app.db import connect, migrate
from backend.app.main import create_app
from backend.app.services.auth import ISSUER

PASSWORD = "test-password-for-registration"


@pytest.fixture
def api():
    migrate()
    email_prefix = f"test-{secrets.token_hex(8)}"
    secret = secrets.token_hex(32)
    with TestClient(create_app(Settings(secret))) as client:
        yield client, secret, email_prefix
    with connect() as db:
        db.execute("DELETE FROM users WHERE email LIKE %s", (email_prefix + "%",))


def test_registration_hashes_password_and_rejects_duplicate(api):
    client, _, prefix = api
    email = f"{prefix}@example.com"
    response = client.post("/auth/register", json={"email": email, "password": PASSWORD})
    assert response.status_code == 201
    assert set(response.json()) == {"id", "email"}
    with connect() as db:
        user = repositories.get_user_by_email(db, email)
    assert user.password_hash != PASSWORD
    assert bcrypt.checkpw(PASSWORD.encode(), user.password_hash.encode())
    assert client.post("/auth/register", json={"email": email.upper(), "password": PASSWORD}).status_code == 409


def test_login_issues_token_and_rejects_bad_credentials(api):
    client, secret, prefix = api
    credentials = {"email": f"{prefix}@example.com", "password": PASSWORD}
    user = client.post("/auth/register", json=credentials).json()
    response = client.post("/auth/login", json=credentials)
    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"
    token = response.json()["access_token"]
    claims = jwt.decode(token, secret, algorithms=["HS256"], issuer=ISSUER)
    assert claims["sub"] == str(user["id"])
    assert claims["exp"] > claims["iat"]
    assert client.get("/jobs", headers={"Authorization": f"Bearer {token}"}).status_code == 200
    for invalid in [
        {**credentials, "password": "wrong"},
        {**credentials, "email": f"{prefix}-unknown@example.com"},
    ]:
        response = client.post("/auth/login", json=invalid)
        assert response.status_code == 401
        assert response.headers["WWW-Authenticate"] == "Bearer"


def test_history_rejects_missing_expired_forged_and_unknown_user_tokens(api):
    client, secret, prefix = api
    user = client.post("/auth/register", json={"email": f"{prefix}@example.com", "password": PASSWORD}).json()
    now = datetime.now(timezone.utc)
    claims = {"sub": str(user["id"]), "iss": ISSUER, "iat": now - timedelta(minutes=2)}
    expired = jwt.encode({**claims, "exp": now - timedelta(seconds=1)}, secret, algorithm="HS256")
    valid_claims = {**claims, "exp": now + timedelta(minutes=2)}
    forged = jwt.encode(valid_claims, secrets.token_hex(32), algorithm="HS256")
    unknown_user = jwt.encode({**valid_claims, "sub": str(2**63 - 1)}, secret, algorithm="HS256")
    for token in [None, expired, forged, unknown_user, "invalid"]:
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        response = client.get("/jobs", headers=headers)
        assert response.status_code == 401
        assert response.headers["WWW-Authenticate"] == "Bearer"


def test_validation_does_not_echo_password(api):
    client, _, prefix = api
    for password in ["secret", "é" * 40]:
        response = client.post("/auth/register", json={"email": f"{prefix}@example.com", "password": password})
        assert response.status_code == 422
        assert password not in response.text


def test_seed_style_user_can_log_in(api):
    client, _, prefix = api
    email = f"{prefix}@example.invalid"
    with connect() as db:
        repositories.create_user(db, email, bcrypt.hashpw(PASSWORD.encode(), bcrypt.gensalt()).decode())
    assert client.post("/auth/login", json={"email": email, "password": PASSWORD}).status_code == 200


def test_owned_results_across_app_restart(tmp_path, monkeypatch):
    monkeypatch.setenv("PIXELFORGE_OUTPUT_ROOT", str(tmp_path))
    settings = Settings(secrets.token_hex(32))
    migrate()
    owners = []
    try:
        with TestClient(create_app(settings)) as client:
            for _ in range(2):
                login = {"email": secrets.token_hex(8) + "@example.com", "password": secrets.token_hex(16)}
                registered = client.post("/auth/register", json=login)
                assert registered.status_code == 201
                token = client.post("/auth/login", json=login).json()["access_token"]
                owners.append((registered.json()["id"], {"Authorization": "Bearer " + token}))
            (user, headers), (_, foreign) = owners
            assert client.get("/jobs", headers=headers).json() == []
            Image.new("RGB", (4, 2), "blue").save(tmp_path / "result.png")
            (tmp_path / "link.png").symlink_to(tmp_path / "result.png")
            with connect() as db:
                image = repositories.create_image(db, user, "/private/input.png", "input.png")
                jobs = []
                for name in ("result.png", "../result.png", "link.png", "missing.png", None):
                    job = repositories.create_job(db, user, image.id, "blur", 2, 16)
                    jobs.append(job.id)
                    repositories.start_job(db, user, job.id)
                    if name:
                        repositories.complete_job(db, user, job.id, output_path=name, processing_ms=1,
                                          tiles_total=1, tiles_completed=1)
                    else:
                        repositories.fail_job(db, user, job.id, error="CORE_ERROR")
        with TestClient(create_app(settings)) as client:
            url = f"/jobs/{jobs[0]}/result"
            assert len(client.get("/jobs", headers=headers).json()) == len(jobs)
            result = client.get(url, headers=headers)
            assert result.status_code == 200 and result.headers["content-type"] == "image/png"
            with Image.open(BytesIO(result.content)) as decoded:
                assert decoded.getpixel((0, 0)) == (0, 0, 255)
            assert client.get(url).status_code == 401
            for response in [client.get(url, headers=foreign)] + [
                client.get(f"/jobs/{j}/result", headers=headers) for j in jobs[1:] + [2**63 - 1]
            ]:
                assert response.status_code == 404 and response.json() == {"detail": "Result not found"}
    finally:
        with connect() as db:
            for user, _ in owners:
                db.execute("DELETE FROM jobs WHERE user_id=%s", (user,))
                db.execute("DELETE FROM images WHERE user_id=%s", (user,))
                db.execute("DELETE FROM users WHERE id=%s", (user,))


def test_gallery_entry_point_loads_its_assets(api):
    client, _, _ = api
    page = client.get("/gallery")
    assert page.status_code == 200 and page.url.path == "/gallery/"
    for asset in ("gallery.css", "gallery.js"):
        assert asset in page.text
        assert client.get(f"/gallery/{asset}").status_code == 200
