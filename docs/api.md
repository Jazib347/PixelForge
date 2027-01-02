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

## Download selected results as a ZIP

The Gallery supplies selected completed job IDs. The endpoint checks every ID
against the authenticated owner before creating the archive. It rejects empty,
duplicate, foreign, missing, and unfinished selections without returning a
partial ZIP.

```bash
curl -X POST http://localhost:8000/exports/zip \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"job_ids":[41,42]}' \
  -o pixelforge-results.zip
```

Archive entries use unique `pixelforge-job-<id>.png` names. Selection errors
return 422, unavailable results return 404, and selections over the bounded
archive size return 413.

## Reproduce the integration check

Start the frontend, API, PostgreSQL database, and compiled C++ core with:

```bash
docker compose up --build --wait
```

Migrations run before the API starts. PostgreSQL, uploads, and outputs use named
volumes and survive an API restart. Run the isolated C++ and PostgreSQL-backed
API suites with:

```bash
docker compose --profile test run --rm core-tests
docker compose --profile test run --rm api-tests
```

The API suite uses the compiled core, uploads a known fixture, submits an
authenticated job, decodes the returned image, and checks persisted job state
and failure paths.
