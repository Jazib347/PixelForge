"""Orchestrate one authenticated image job across storage, PostgreSQL, and the core."""

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable
from uuid import uuid4

from .core_runner import CoreFailure, CoreResult, CoreRunner, ProcessingRequest


class ImageNotFound(Exception):
    """The image is missing or is not owned by the caller."""


@dataclass(frozen=True)
class JobProcessingFailure(Exception):
    job_id: int
    code: str
    message: str


@dataclass(frozen=True)
class JobSubmission:
    job: Any
    output_id: str
    result: CoreResult


async def submit_job(*, user_id: int, image_id: int, filter_name: str,
                     threads: int, tile_size: int, storage: Any,
                     runner: CoreRunner, connect: Callable[[], Any],
                     repositories: Any) -> JobSubmission:
    """Validate ownership, record transitions, run the core, then persist success."""
    image_path = storage.owned_path(image_id, user_id)
    if image_path is None:
        raise ImageNotFound
    try:
        input_path = Path(image_path).resolve(strict=True).relative_to(runner.input_root)
    except (OSError, RuntimeError, ValueError):
        raise ImageNotFound from None

    output_id = f"{uuid4().hex}.png"
    with connect() as db:
        job = repositories.create_job(db, user_id, image_id, filter_name, threads, tile_size)
    with connect() as db:
        repositories.start_job(db, user_id, job.id)

    request = ProcessingRequest(input_path, Path(output_id), filter_name, threads, tile_size)
    try:
        result = await runner.run(request)
    except CoreFailure as error:
        with connect() as db:
            repositories.fail_job(db, user_id, job.id, error=error.code)
        raise JobProcessingFailure(job.id, error.code, str(error)) from None

    try:
        with connect() as db:
            completed = repositories.complete_job(
                db, user_id, job.id, output_path=output_id,
                processing_ms=result.processing_ms, tiles_total=result.tiles_total,
                tiles_completed=result.tiles_completed,
            )
    except Exception:
        # A result that could not be recorded must not remain available as a success.
        try:
            result.output_path.unlink(missing_ok=True)
        except OSError:
            pass
        try:
            with connect() as db:
                repositories.fail_job(db, user_id, job.id, error="INTERNAL_ERROR")
        except Exception:
            # Preserve the original failure if the database is still unavailable.
            pass
        raise
    return JobSubmission(completed, output_id, result)
