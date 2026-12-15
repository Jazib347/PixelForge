# PixelForge persistence

Use Python 3.11+ and a dedicated PostgreSQL database. Run from the repository root.
Set DATABASE_URL to a PostgreSQL connection URI supplied by your environment.
Use a fresh local DEMO_PASSWORD of 12–72 UTF-8 bytes for the optional seed.

```sh
python -m pip install -r backend/requirements-persistence.txt
python -m backend.app.db
python -m database.seed
```

Migrations run in filename order in a locked transaction. Add a new numbered
file for each change. The demo login is demo@example.invalid. Repeating the
seed preserves its existing bcrypt hash. Keep passwords and database URIs
out of version control.

Use the fields in backend/app/models for the database handoff. A user owns
images and jobs. The composite foreign key requires each job to reference an
image belonging to the same user. Server paths stay internal. All timestamps
use PostgreSQL timestamptz.

## History and job handoff

Install the requirements again after updating. Set JWT_SECRET to a random
secret of at least 32 bytes shared with the token issuer. Mount
`app.routes.history.router` in the team FastAPI app. For standalone inspection
from the root use `python -m pip install uvicorn pytest httpx` and
`python -m uvicorn backend.app.history_api:app`. The default dependency verifies
HS256 bearer tokens with an expiry and a decimal user ID in the string subject.
Override current_user_id with the team verifier when using another provider.

GET /jobs?limit=50&offset=0 returns newest first. GET /jobs/{id} returns a single
owned job or 404. Both include status, timestamps, processing_ms, tiles_total,
tiles_completed, error and output_name. Internal paths are omitted.

Use `with connect() as db:` and pass db first to each repository call.
The context commits on success and rolls back on exceptions.

- Auth and upload use create_user(db, email, password_hash), get_user_by_email(db, email),
  create_image(db, user_id, path, original_name) and get_image(db, user_id, image_id).
- Queue with create_job(db, user_id, image_id, filter_name, threads, tile_size).
  Claim with start_job(db, user_id, job_id). Commit before running the core.
- After verified success call complete_job(db, user_id, job_id, output_path=...,
  processing_ms=..., tiles_total=..., tiles_completed=...). On dispatch or execution
  failure call fail_job(db, user_id, job_id, error=...) with a safe public message
  and optional partial counts. A guarded update allows one winner and raises
  InvalidTransition for a stale or inaccessible job. Terminal states are final.

Run `python -m pytest -q backend/tests/test_persistence.py` against a dedicated
test database. To demonstrate durability, commit jobs, restart PostgreSQL with
the same data directory, then repeat the authenticated GET requests.
