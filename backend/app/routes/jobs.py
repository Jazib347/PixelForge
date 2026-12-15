"""Authenticated synchronous processing job submission."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StrictInt

from ..db import connect
from ..dependencies.auth import current_user
from ..models import User
from .. import repositories
from ..services.core_runner import CoreRunner
from ..services.job_service import ImageNotFound, JobProcessingFailure, submit_job
from ..services.storage import ImageStorage
from .images import get_storage

router = APIRouter(prefix="/jobs", tags=["jobs"])


class JobRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    image_id: StrictInt = Field(gt=0)
    filter: Literal["grayscale", "blur", "sharpen", "sobel"]
    threads: StrictInt = Field(ge=1, le=64)
    tile_size: StrictInt = Field(ge=1, le=4096)


class JobResultResponse(BaseModel):
    output_id: str
    processing_ms: float
    tiles_total: int
    tiles_completed: int


class JobResponse(BaseModel):
    job_id: int
    status: Literal["completed"]
    result: JobResultResponse


def get_core_runner(request: Request) -> CoreRunner:
    runner = getattr(request.app.state, "core_runner", None)
    if runner is None:
        try:
            runner = CoreRunner.from_env()
        except (KeyError, OSError, ValueError):
            raise HTTPException(
                status_code=503,
                detail={"code": "CORE_NOT_CONFIGURED", "message": "The image engine is unavailable."},
            ) from None
        request.app.state.core_runner = runner
    return runner


@router.post(
    "",
    status_code=201,
    responses={
        201: {"description": "The image was processed and the result was saved."},
        401: {"description": "Missing or invalid bearer token."},
        404: {"description": "The image does not exist or belongs to another user."},
        422: {"description": "Invalid job settings."},
        502: {"description": "The image engine failed."},
        504: {"description": "The image engine timed out."},
    },
)
async def create_job(
    payload: JobRequest,
    user: Annotated[User, Depends(current_user)],
    storage: Annotated[ImageStorage, Depends(get_storage)],
    runner: Annotated[CoreRunner, Depends(get_core_runner)],
) -> JobResponse:
    try:
        submission = await submit_job(
            user_id=user.id,
            image_id=payload.image_id,
            filter_name=payload.filter,
            threads=payload.threads,
            tile_size=payload.tile_size,
            storage=storage,
            runner=runner,
            connect=connect,
            repositories=repositories,
        )
    except ImageNotFound:
        raise HTTPException(
            status_code=404,
            detail={"code": "IMAGE_NOT_FOUND", "message": "Image not found."},
        ) from None
    except JobProcessingFailure as error:
        status_code = 504 if error.code == "TIMEOUT" else 502
        return JSONResponse(
            status_code=status_code,
            content={
                "detail": {
                    "job_id": error.job_id,
                    "status": "failed",
                    "error": {"code": error.code, "message": error.message},
                }
            },
        )

    result = submission.result
    return JobResponse(
        job_id=submission.job.id,
        status="completed",
        result=JobResultResponse(
            output_id=submission.output_id,
            processing_ms=result.processing_ms,
            tiles_total=result.tiles_total,
            tiles_completed=result.tiles_completed,
        ),
    )
