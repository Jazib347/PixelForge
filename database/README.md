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
