"""Run from the repository root with python -m database.seed."""
import os

import bcrypt

from backend.app.db import connect


def seed():
    password = os.environ["DEMO_PASSWORD"].encode()
    if not 12 <= len(password) <= 72:
        raise ValueError("DEMO_PASSWORD must contain 12 to 72 UTF-8 bytes")
    digest = bcrypt.hashpw(password, bcrypt.gensalt()).decode()
    with connect() as db:
        db.execute(
            """INSERT INTO users (email, password_hash) VALUES (%s, %s)
               ON CONFLICT (email) DO NOTHING""",
            ("demo@example.invalid", digest),
        )


if __name__ == "__main__":
    seed()
