"""One transaction per connection. Successful exits commit, exceptions roll back."""
import os
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

MIGRATIONS = Path(__file__).resolve().parents[2] / "database" / "migrations"


def connect():
    return psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row, connect_timeout=5)


def migrate():
    with connect() as db:
        db.execute("SELECT pg_advisory_xact_lock(72625402)")
        db.execute("CREATE TABLE IF NOT EXISTS schema_migrations (name text PRIMARY KEY)")
        for path in sorted(MIGRATIONS.glob("*.sql")):
            if not db.execute("SELECT 1 FROM schema_migrations WHERE name = %s",
                              (path.name,)).fetchone():
                db.execute(path.read_text(encoding="utf-8"))
                db.execute("INSERT INTO schema_migrations VALUES (%s)", (path.name,))


if __name__ == "__main__":
    migrate()
