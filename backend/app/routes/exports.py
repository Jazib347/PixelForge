"""Authenticated ZIP export for selected completed results."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator
from starlette.background import BackgroundTask

from ..dependencies.auth import current_user_id
from ..services.exports import ExportTooLarge, build_results_archive
from ..services.results import ResultUnavailable

router = APIRouter(prefix="/exports", tags=["exports"])


class ZipRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    job_ids: list[StrictInt] = Field(min_length=1, max_length=20)

    @field_validator("job_ids")
    @classmethod
    def unique_job_ids(cls, value: list[int]) -> list[int]:
        if len(set(value)) != len(value):
            raise ValueError("Job IDs must be unique.")
        if any(not 1 <= job_id <= 2**63 - 1 for job_id in value):
            raise ValueError("Job IDs must be positive database IDs.")
        return value


@router.post(
    "/zip",
    response_class=StreamingResponse,
    responses={
        200: {"description": "A ZIP archive of the selected completed PNG results."},
        401: {"description": "Missing or invalid bearer token."},
        404: {"description": "One or more results are unavailable to this user."},
        413: {"description": "The selected results exceed the archive size limit."},
        422: {"description": "Invalid or empty selection."},
    },
)
def export_zip(
    payload: ZipRequest,
    user_id: Annotated[int, Depends(current_user_id)],
) -> StreamingResponse:
    try:
        archive = build_results_archive(user_id, payload.job_ids)
    except ResultUnavailable:
        raise HTTPException(404, "One or more results are unavailable.") from None
    except ExportTooLarge:
        raise HTTPException(413, "Selected results exceed the ZIP size limit.") from None
    except ValueError:
        raise HTTPException(422, "Select between 1 and 20 different completed jobs.") from None

    size = archive.seek(0, 2)
    archive.seek(0)
    return StreamingResponse(
        archive,
        media_type="application/zip",
        headers={
            "Content-Disposition": 'attachment; filename="pixelforge-results.zip"',
            "Content-Length": str(size),
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
        background=BackgroundTask(archive.close),
    )
