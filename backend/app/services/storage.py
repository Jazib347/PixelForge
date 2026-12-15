import os
import tempfile
from pathlib import Path
from typing import BinaryIO
from uuid import uuid4

from PIL import Image as PillowImage, UnidentifiedImageError

from ..config import Settings
from .. import repositories
from ..db import connect
from ..models import Image

CHUNK_BYTES = 64 * 1024
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
PNG_END = b"\x00\x00\x00\x00IEND\xae\x42\x60\x82"
JPEG_SIGNATURE = b"\xff\xd8"
JPEG_END = b"\xff\xd9"
FORMATS = {
    "PNG": ("png", "image/png", PNG_END),
    "JPEG": ("jpg", "image/jpeg", JPEG_END),
}


class UploadError(Exception):
    def __init__(self, status_code: int, message: str):
        super().__init__(message)
        self.status_code = status_code


def _inspect_image(file: BinaryIO, content_type: str | None, pixel_limit: int):
    signature = file.read(len(PNG_SIGNATURE))
    file.seek(0)
    if signature.startswith(PNG_SIGNATURE):
        image_format = "PNG"
    elif signature.startswith(JPEG_SIGNATURE):
        image_format = "JPEG"
    elif not signature:
        raise UploadError(400, "Image file is empty")
    else:
        raise UploadError(415, "Only PNG and JPEG images are supported")

    extension, expected_type, end_marker = FORMATS[image_format]
    if content_type not in {None, "application/octet-stream", expected_type}:
        raise UploadError(415, "Image data does not match its content type")
    try:
        if file.seek(0, os.SEEK_END) < len(end_marker):
            raise UploadError(400, "Image data is incomplete")
        file.seek(-len(end_marker), os.SEEK_END)
        if file.read() != end_marker:
            raise UploadError(400, "Image data is incomplete")
        file.seek(0)
        with PillowImage.open(file, formats=[image_format]) as image:
            width, height = image.size
            if width <= 0 or height <= 0:
                raise UploadError(400, "Image dimensions are invalid")
            if width > pixel_limit // height:
                raise UploadError(413, "Image exceeds the pixel limit")
            if getattr(image, "is_animated", False):
                raise UploadError(415, "Animated images are unsupported")
            image.verify()

        # verify() checks structure. A fresh decoder also checks the pixel data.
        file.seek(0)
        with PillowImage.open(file, formats=[image_format]) as image:
            image.load()
    except PillowImage.DecompressionBombError:
        raise UploadError(413, "Image exceeds the pixel limit") from None
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError, IndexError, OverflowError):
        raise UploadError(400, "Image is corrupt or incomplete") from None
    return extension


class ImageStorage:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.root = settings.upload_root.resolve()

    def owned_path(self, image_id: int, owner_id: int) -> Path | None:
        with connect() as db:
            image = repositories.get_image(db, owner_id, image_id)
        if image is None:
            return None
        path = (self.root / image.path).resolve()
        return path if path.is_relative_to(self.root) and path.is_file() else None

    def save(
        self, file: BinaryIO, filename: str | None, content_type: str | None, owner_id: int
    ) -> Image:
        if not filename or len(filename) > 255 or filename in {".", ".."} or any(c in filename for c in "/\\:\x00"):
            raise UploadError(400, "Unsafe image filename")
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode="w+b", dir=self.root) as staged:
            total = 0
            while chunk := file.read(CHUNK_BYTES):
                total += len(chunk)
                if total > self.settings.max_upload_bytes:
                    raise UploadError(413, "Image exceeds the upload byte limit")
                staged.write(chunk)
            staged.flush()
            staged.seek(0)
            extension = _inspect_image(staged, content_type, self.settings.max_image_pixels)
            path = self.root / f"{uuid4().hex}.{extension}"
            # An exclusive link publishes the validated file without overwriting another upload.
            os.link(staged.name, path)
            try:
                with connect() as db:
                    image = repositories.create_image(db, owner_id, str(path), filename)
            except Exception:
                path.unlink()
                raise
        return image
