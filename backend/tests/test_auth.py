import secrets
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
import pytest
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


def test_login_rejects_nul_before_opening_database(monkeypatch):
    def unexpected_connection():
        raise AssertionError("Malformed email reached the database")

    monkeypatch.setattr("backend.app.routes.auth.connect", unexpected_connection)
    with TestClient(create_app(Settings(secrets.token_hex(32)))) as client:
        response = client.post("/auth/login", json={"email": "user\x00@example.com", "password": PASSWORD})
    assert response.status_code == 422
    assert response.json() == {"detail": "Invalid request data"}


def test_seed_style_user_can_log_in(api):
    client, _, prefix = api
    email = f"{prefix}@example.invalid"
    with connect() as db:
        repositories.create_user(db, email, bcrypt.hashpw(PASSWORD.encode(), bcrypt.gensalt()).decode())
    assert client.post("/auth/login", json={"email": email, "password": PASSWORD}).status_code == 200
