"""Pass a connection from db.connect() to group writes in one transaction."""
from ..models import Image, Job, User


class InvalidTransition(ValueError):
    pass


def create_user(db, email: str, password_hash: str) -> User:
    row = db.execute(
        "INSERT INTO users (email, password_hash) VALUES (lower(btrim(%s)), %s) RETURNING *",
        (email, password_hash),
    ).fetchone()
    return User(**row)


def get_user_by_email(db, email: str) -> User | None:
    row = db.execute("SELECT * FROM users WHERE email = lower(btrim(%s))", (email,)).fetchone()
    return User(**row) if row else None


def get_user(db, user_id: int) -> User | None:
    row = db.execute("SELECT * FROM users WHERE id = %s", (user_id,)).fetchone()
    return User(**row) if row else None


def create_image(db, user_id: int, path: str, original_name: str) -> Image:
    row = db.execute(
        "INSERT INTO images (user_id, path, original_name) VALUES (%s, %s, %s) RETURNING *",
        (user_id, path, original_name),
    ).fetchone()
    return Image(**row)


def get_image(db, user_id: int, image_id: int) -> Image | None:
    row = db.execute("SELECT * FROM images WHERE user_id=%s AND id=%s",
                     (user_id, image_id)).fetchone()
    return Image(**row) if row else None


def create_job(db, user_id: int, image_id: int, filter_name: str, threads: int, tile_size: int) -> Job:
    row = db.execute(
        """INSERT INTO jobs (user_id, image_id, filter, threads, tile_size)
           VALUES (%s, %s, %s, %s, %s) RETURNING *""",
        (user_id, image_id, filter_name, threads, tile_size),
    ).fetchone()
    return Job(**row)


def get_job(db, user_id: int, job_id: int) -> Job | None:
    row = db.execute("SELECT * FROM jobs WHERE user_id=%s AND id=%s",
                     (user_id, job_id)).fetchone()
    return Job(**row) if row else None


def list_jobs(db, user_id: int, limit: int = 50, offset: int = 0) -> list[Job]:
    rows = db.execute(
        """SELECT * FROM jobs WHERE user_id=%s
           ORDER BY created_at DESC, id DESC LIMIT %s OFFSET %s""",
        (user_id, limit, offset),
    )
    return [Job(**row) for row in rows]


def _updated(cursor) -> Job:
    row = cursor.fetchone()
    if row is None:
        raise InvalidTransition("Job unavailable or state already changed")
    return Job(**row)


def start_job(db, user_id: int, job_id: int) -> Job:
    return _updated(db.execute(
        """UPDATE jobs SET status='running', started_at=clock_timestamp()
           WHERE user_id=%s AND id=%s AND status='queued' RETURNING *""",
        (user_id, job_id),
    ))


def complete_job(db, user_id: int, job_id: int, *, output_path: str,
                 processing_ms: float, tiles_total: int, tiles_completed: int) -> Job:
    """Call only after the runner verifies the core result and output file."""
    return _updated(db.execute(
        """UPDATE jobs SET status='completed', finished_at=clock_timestamp(),
               output_path=%s, processing_ms=%s, tiles_total=%s, tiles_completed=%s
           WHERE user_id=%s AND id=%s AND status='running' RETURNING *""",
        (output_path, processing_ms, tiles_total, tiles_completed, user_id, job_id),
    ))


def fail_job(db, user_id: int, job_id: int, *, error: str, tiles_total: int = 0,
             tiles_completed: int = 0, processing_ms: float | None = None) -> Job:
    """Store a public error code or message, never raw process diagnostics."""
    if not error.strip():
        raise ValueError("A failure requires an error message")
    return _updated(db.execute(
        """UPDATE jobs SET status='failed', finished_at=clock_timestamp(), error=%s,
               tiles_total=%s, tiles_completed=%s, processing_ms=%s
           WHERE user_id=%s AND id=%s AND status IN ('queued','running') RETURNING *""",
        (error, tiles_total, tiles_completed, processing_ms, user_id, job_id),
    ))
