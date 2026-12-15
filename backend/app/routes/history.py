"""Mount router in the team app. Override current_user_id for a different auth provider."""
import os
from dataclasses import asdict
from pathlib import PurePath
from typing import Annotated

import jwt
from fastapi import APIRouter, Depends, HTTPException, Path, Query
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from ..db import connect
from ..models import Job
from ..repositories import get_job, list_jobs

router = APIRouter(tags=["history"])
bearer = HTTPBearer(auto_error=False)
MAX_ID = 2**63 - 1


def current_user_id(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> int:
    unauthorized = HTTPException(401, "Invalid or missing bearer token",
                                 headers={"WWW-Authenticate": "Bearer"})
    if credentials is None:
        raise unauthorized
    secret = os.environ.get("JWT_SECRET", "")
    if len(secret.encode()) < 32:
        raise HTTPException(503, "Authentication unavailable")
    try:
        claims = jwt.decode(credentials.credentials, secret, algorithms=["HS256"],
                            options={"require": ["exp", "sub"]})
        user_id = int(claims["sub"])
    except (jwt.InvalidTokenError, TypeError, ValueError, OverflowError):
        raise unauthorized from None
    if not 0 < user_id <= MAX_ID:
        raise unauthorized
    return user_id


Owner = Annotated[int, Depends(current_user_id)]


def public_job(job: Job) -> dict:
    data = asdict(job)
    path = data.pop("output_path")
    data["output_name"] = PurePath(path).name if path else None
    return data


@router.get("/jobs")
def history(user_id: Owner, limit: int = Query(50, ge=1, le=100),
            offset: int = Query(0, ge=0, le=MAX_ID)):
    with connect() as db:
        return [public_job(job) for job in list_jobs(db, user_id, limit, offset)]


@router.get("/jobs/{id}")
def detail(user_id: Owner, job_id: int = Path(alias="id", ge=1, le=MAX_ID)):
    with connect() as db:
        job = get_job(db, user_id, job_id)
    if job is None:
        raise HTTPException(404, "Job not found")
    return public_job(job)
