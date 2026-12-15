# PixelForge API

The Sprint 2 API is served by FastAPI. Open `/docs` on the running API for its
interactive OpenAPI page. The examples below use `http://localhost:8000`.

## Register and log in

```bash
curl -X POST http://localhost:8000/auth/register \
  -H 'Content-Type: application/json' \
  -d '{"email":"student@example.com","password":"choose-a-password"}'

curl -X POST http://localhost:8000/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"student@example.com","password":"choose-a-password"}'
```

Keep the `access_token` from the login response private. Send it as a bearer
token on upload and job requests.

## Upload an image

```bash
curl -X POST http://localhost:8000/images \
  -H "Authorization: Bearer $TOKEN" \
  -F 'file=@input.png;type=image/png'
```

The response contains an `image_id`. Upload accepts validated PNG and JPEG
files. The API stores an owner-scoped record and server-generated path; clients
never choose a filesystem path.

## Submit a processing job

```bash
curl -X POST http://localhost:8000/jobs \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"image_id":12,"filter":"sobel","threads":4,"tile_size":64}'
```

Successful synchronous processing returns HTTP 201:

```json
{
  "job_id": 41,
  "status": "completed",
  "result": {
    "output_id": "a-generated-id.png",
    "processing_ms": 2.5,
    "tiles_total": 6,
    "tiles_completed": 6
  }
}
```

Allowed filters are `grayscale`, `blur`, `sharpen`, and `sobel`; `threads` must
be from 1 to 64 and `tile_size` from 1 to 4096. Image ownership is checked
before a job is created. The server generates both core paths and does not
return absolute paths.

Validation errors return 422, a missing or foreign image returns 404, an engine
failure returns 502, and an engine timeout returns 504. A failed job is saved
with its stable error code. The response keeps the job ID and failure state:

```json
{
  "detail": {
    "job_id": 42,
    "status": "failed",
    "error": {"code": "TIMEOUT", "message": "Image processing timed out."}
  }
}
```

## Read job history

```bash
curl http://localhost:8000/jobs -H "Authorization: Bearer $TOKEN"
curl http://localhost:8000/jobs/41 -H "Authorization: Bearer $TOKEN"
```

History is owner-scoped. Result names and processing statistics are returned;
private filesystem paths are not.

## Reproduce the integration check

After the production C++ modules are integrated, build and run the test stack:

```bash
docker compose up --build --abort-on-container-exit --exit-code-from api-e2e api-e2e
```

The integration test uses a disposable PostgreSQL database and the compiled
core. It uploads a known RGB fixture, submits it through the authenticated
route, decodes the result, and checks the persisted job and failure paths.
