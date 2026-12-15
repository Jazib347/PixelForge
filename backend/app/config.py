import os
from dataclasses import dataclass
from pathlib import Path

CORE_PIXEL_LIMIT = 16_000_000
CORE_BYTE_LIMIT = 128 * 1024 * 1024


@dataclass(frozen=True)
class Settings:
    jwt_secret: str
    token_ttl: int = 900
    upload_root: Path = Path("backend/uploads")
    max_upload_bytes: int = 16 * 1024 * 1024
    max_image_pixels: int = CORE_PIXEL_LIMIT

    def __post_init__(self):
        if len(self.jwt_secret.encode()) < 32:
            raise ValueError("JWT_SECRET must be at least 32 bytes")
        if not 0 < self.token_ttl <= 86_400:
            raise ValueError("Token lifetime must be between 1 and 86400 seconds")

        if not 0 < self.max_upload_bytes <= CORE_BYTE_LIMIT:
            raise ValueError("Upload byte limit exceeds the supported range")
        if not 0 < self.max_image_pixels <= CORE_PIXEL_LIMIT:
            raise ValueError("Image pixel limit exceeds the supported range")

    @classmethod
    def from_env(cls):
        return cls(
            jwt_secret=os.environ["JWT_SECRET"],
            token_ttl=int(os.environ.get("PIXELFORGE_TOKEN_TTL", "900")),
            upload_root=Path(os.environ.get("PIXELFORGE_INPUT_ROOT", "backend/uploads")),
            max_upload_bytes=int(os.environ.get("PIXELFORGE_MAX_UPLOAD_BYTES", str(16 * 1024 * 1024))),
            max_image_pixels=int(os.environ.get("PIXELFORGE_MAX_IMAGE_PIXELS", str(CORE_PIXEL_LIMIT))),
        )
