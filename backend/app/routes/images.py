from collections.abc import AsyncGenerator
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from python_multipart.exceptions import MultipartParseError
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser

from ..dependencies.auth import current_user
from ..models import User
from ..services.storage import ImageStorage, UploadError

router = APIRouter(prefix="/images", tags=["images"])
MULTIPART_OVERHEAD = 64 * 1024


class UploadResponse(BaseModel):
    image_id: int


class RequestTooLarge(MultiPartException):
    pass


async def _bounded_body(request: Request, limit: int) -> AsyncGenerator[bytes, None]:
    total = 0
    async for chunk in request.stream():
        total += len(chunk)
        if total > limit:
            raise RequestTooLarge("Multipart body exceeds the upload limit")
        yield chunk


def get_storage(request: Request) -> ImageStorage:
    return request.app.state.storage


@router.post(
    "",
    status_code=201,
    responses={
        400: {"description": "Malformed multipart data, invalid filename or corrupt image"},
        401: {"description": "Invalid or missing Bearer token"},
        413: {"description": "Upload exceeds the byte or pixel limit"},
        415: {"description": "Unsupported content type or image format"},
    },
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "multipart/form-data": {
                    "schema": {
                        "type": "object",
                        "properties": {"file": {"type": "string", "format": "binary"}},
                        "required": ["file"],
                    }
                }
            },
        }
    },
)
async def upload_image(
    request: Request,
    user: Annotated[User, Depends(current_user)],
    storage: Annotated[ImageStorage, Depends(get_storage)],
) -> UploadResponse:
    content_type = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    if content_type != "multipart/form-data":
        raise HTTPException(415, "Expected a multipart image upload")

    limit = storage.settings.max_upload_bytes + MULTIPART_OVERHEAD
    parser = MultiPartParser(request.headers, _bounded_body(request, limit), max_files=1, max_fields=0)
    try:
        form = await parser.parse()
    except RequestTooLarge as error:
        raise HTTPException(413, str(error)) from None
    except (MultiPartException, MultipartParseError):
        raise HTTPException(400, "Invalid multipart upload") from None

    try:
        upload = form.get("file")
        if not isinstance(upload, UploadFile):
            raise HTTPException(400, "An image file named 'file' is required")
        image = await run_in_threadpool(
            storage.save, upload.file, upload.filename, upload.content_type, user.id
        )
        return UploadResponse(image_id=image.id)
    except UploadError as error:
        raise HTTPException(error.status_code, str(error)) from None
    finally:
        await form.close()
