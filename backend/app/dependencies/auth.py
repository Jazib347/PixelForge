from typing import Annotated

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import InvalidTokenError

from .. import repositories
from ..db import connect
from ..models import User
from ..services.auth import token_user_id

bearer = HTTPBearer(auto_error=False)


def unauthorized() -> HTTPException:
    return HTTPException(401, "Invalid or missing credentials", headers={"WWW-Authenticate": "Bearer"})


def current_user(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> User:
    if credentials is None:
        raise unauthorized()
    try:
        user_id = token_user_id(credentials.credentials, request.app.state.settings)
    except (InvalidTokenError, ValueError):
        raise unauthorized() from None
    with connect() as db:
        user = repositories.get_user(db, user_id)
    if user is None:
        raise unauthorized()
    return user


def current_user_id(user: Annotated[User, Depends(current_user)]) -> int:
    return user.id
