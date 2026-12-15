# Authentication and image uploads

Start from the repository root with a PostgreSQL database for PixelForge. Apply the existing migrations before running the API.

```bash
python -m pip install -r backend/requirements-persistence.txt
export DATABASE_URL='postgresql://USER:PASSWORD@localhost/pixelforge'
export JWT_SECRET="$(python -c 'import secrets; print(secrets.token_hex(32))')"
export PIXELFORGE_INPUT_ROOT="$PWD/backend/uploads"
python -m backend.app.db
python -m uvicorn backend.app.main:create_app --factory
```

Keep the database URL and generated signing secret out of Git. Use a consistent environment-provided secret when restarting the API or running multiple workers. The token lifetime defaults to 900 seconds. The upload defaults are 16 MiB and 16 million pixels. Set `PIXELFORGE_TOKEN_TTL`, `PIXELFORGE_MAX_UPLOAD_BYTES`, or `PIXELFORGE_MAX_IMAGE_PIXELS` to change them within the supported ranges.

| Method and path | Request | Success |
| --- | --- | --- |
| `POST /auth/register` | JSON `email` and `password` | 201 with `id` and `email` |
| `POST /auth/login` | JSON `email` and `password` | 200 with `access_token` and `token_type` |
| `POST /images` | Bearer token and multipart `file` with a PNG or JPEG | 201 with an integer `image_id` |

Registration passwords must be at least eight characters and at most 72 UTF-8 bytes. The API stores bcrypt hashes using the existing user repository. Login returns a signed token with an expiry. The auth dependency loads the matching account and returns 401 on invalid credentials.

Call `backend.app.dependencies.auth.current_user_id` through FastAPI dependency injection in the job routes. Resolve the input with `ImageStorage.owned_path(image_id, user_id)`. It returns the server path only for an image belonging to that user and stored under `PIXELFORGE_INPUT_ROOT`. Treat an unavailable path as a 404 and pass the resolved server path into the core runner. Use the same input root for both the API and the runner.

For the demo, open `http://127.0.0.1:8000/docs`. Register an account, log in, paste the returned `access_token` into **Authorize**, and upload a PNG or JPEG. Then try a corrupt image and inspect the error.

Run the PostgreSQL-backed regression tests against a disposable test database.

```bash
python -m pip install pytest httpx
python -m pytest backend/tests/test_auth.py backend/tests/test_uploads.py backend/tests/test_persistence.py
```
