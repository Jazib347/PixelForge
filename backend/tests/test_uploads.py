import io
import secrets
from pathlib import Path
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from backend.app import repositories
from backend.app.config import Settings
from backend.app.db import connect, migrate
from backend.app.main import create_app

PASSWORD = "valid-test-password"


def image_bytes(image_format="PNG", size=(4, 4)):
    file = io.BytesIO()
    Image.new("RGB", size, "blue").save(file, image_format)
    return file.getvalue()


def upload(client, headers=None, filename="picture.png", payload=None, content_type="image/png"):
    if payload is None:
        payload = image_bytes()
    return client.post("/images", headers=headers, files={"file": (filename, payload, content_type)})


@pytest.fixture
def api(tmp_path):
    migrate()
    settings = Settings(
        secrets.token_hex(32), upload_root=tmp_path, max_upload_bytes=1024, max_image_pixels=100
    )
    app = create_app(settings)
    prefix = f"test-{secrets.token_hex(8)}"
    with TestClient(app, raise_server_exceptions=False) as client:
        accounts = []
        for index in (1, 2):
            credentials = {"email": f"{prefix}-{index}@example.com", "password": PASSWORD}
            registration = client.post("/auth/register", json=credentials)
            assert registration.status_code == 201
            token = client.post("/auth/login", json=credentials).json()["access_token"]
            accounts.append((registration.json()["id"], {"Authorization": f"Bearer {token}"}))
        yield client, app.state.storage, accounts
    with connect() as db:
        db.execute("DELETE FROM images WHERE user_id IN (%s, %s)", (accounts[0][0], accounts[1][0]))
        db.execute("DELETE FROM users WHERE email LIKE %s", (prefix + "%",))


def test_valid_png_and_jpeg_and_owner_only_lookup(api):
    client, storage, [(owner, headers), (other, _)] = api
    for image_format, content_type, extension in [("PNG", "image/png", ".png"), ("JPEG", "image/jpeg", ".jpg")]:
        payload = image_bytes(image_format)
        response = upload(client, headers, filename="client-name.dat", content_type=content_type, payload=payload)
        assert response.status_code == 201
        assert set(response.json()) == {"image_id"}
        image_id = response.json()["image_id"]
        assert isinstance(image_id, int)
        path = storage.owned_path(image_id, owner)
        assert UUID(hex=path.stem).version == 4
        assert path.suffix == extension
        assert path.read_bytes() == payload
        assert storage.owned_path(image_id, other) is None
        with connect() as db:
            assert repositories.get_image(db, owner, image_id).original_name == "client-name.dat"


def test_rejects_missing_token_and_bad_multipart(api):
    client, storage, [(_, headers), _] = api
    assert upload(client).status_code == 401
    assert client.post("/images", headers=headers, json={}).status_code == 415
    response = client.post("/images", headers=headers, files={"photo": ("photo.png", image_bytes(), "image/png")})
    assert response.status_code == 400
    assert list(storage.root.iterdir()) == []


def test_rejects_corrupt_unsupported_oversized_and_unsafe_uploads(api):
    client, storage, [(_, headers), _] = api
    for payload, content_type, expected in [
        (b"", "image/png", 400),
        (image_bytes()[:-1], "image/png", 400),
        (b"GIF89a", "image/gif", 415),
        (image_bytes(), "image/jpeg", 415),
        (image_bytes(size=(11, 10)), "image/png", 413),
        (b"0" * 1025, "image/png", 413),
        (b"0" * (1024 + 64 * 1024 + 1), "image/png", 413),
    ]:
        assert upload(client, headers, content_type=content_type, payload=payload).status_code == expected
    for filename in ("../picture.png", r"..\picture.png", "/picture.png", "C:picture.png"):
        assert upload(client, headers, filename=filename).status_code == 400
    assert list(storage.root.iterdir()) == []


def test_repository_cannot_resolve_outside_upload_root(api, tmp_path):
    _, storage, [(owner, _), _] = api
    outside = tmp_path.parent / f"outside-{tmp_path.name}.png"
    outside.write_bytes(image_bytes())
    try:
        with connect() as db:
            record = repositories.create_image(db, owner, str(outside), "image.png")
        assert storage.owned_path(record.id, owner) is None
        symlink = Path(storage.root, "link.png")
        symlink.symlink_to(outside)
        with connect() as db:
            record = repositories.create_image(db, owner, str(symlink), "image.png")
        assert storage.owned_path(record.id, owner) is None
    finally:
        outside.unlink()


def test_rolls_back_file_if_image_insert_fails(api, monkeypatch):
    client, storage, [(_, headers), _] = api

    def fail_insert(*args):
        raise RuntimeError("Test repository unavailable")

    monkeypatch.setattr(repositories, "create_image", fail_insert)
    response = upload(client, headers)
    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error"}
    assert list(storage.root.iterdir()) == []
