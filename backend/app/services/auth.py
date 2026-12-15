from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from ..config import Settings

ALGORITHM = "HS256"
ISSUER = "pixelforge"
MAX_USER_ID = 2**63 - 1
MAX_PASSWORD_BYTES = 72
DUMMY_HASH = bcrypt.hashpw(b"pixelforge-login-placeholder", bcrypt.gensalt()).decode()


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, encoded_hash: str) -> bool:
    value = password.encode()
    if len(value) > MAX_PASSWORD_BYTES:
        return False
    try:
        return bcrypt.checkpw(value, encoded_hash.encode())
    except ValueError:
        # Demo or migrated records can have an intentionally disabled password.
        bcrypt.checkpw(value, DUMMY_HASH.encode())
        return False


def issue_token(user_id: int, settings: Settings) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {"sub": str(user_id), "iss": ISSUER, "iat": now, "exp": now + timedelta(seconds=settings.token_ttl)},
        settings.jwt_secret,
        algorithm=ALGORITHM,
    )


def token_user_id(token: str, settings: Settings) -> int:
    claims = jwt.decode(
        token, settings.jwt_secret, algorithms=[ALGORITHM], issuer=ISSUER,
        options={"require": ["sub", "iss", "iat", "exp"]},
    )
    subject = claims["sub"]
    if not isinstance(subject, str) or not subject.isascii() or not subject.isdecimal() or len(subject) > 19:
        raise ValueError("Invalid token subject")
    user_id = int(subject)
    if not 0 < user_id <= MAX_USER_ID:
        raise ValueError("Invalid token subject")
    return user_id
