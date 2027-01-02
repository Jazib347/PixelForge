from dataclasses import dataclass
from datetime import datetime
from typing import Literal


@dataclass(frozen=True)
class User:
    id: int
    email: str
    password_hash: str
    created_at: datetime


@dataclass(frozen=True)
class Image:
    id: int
    user_id: int
    path: str
    original_name: str
    created_at: datetime


@dataclass(frozen=True)
class Job:
    id: int
    user_id: int
    image_id: int
    filter: str
    threads: int
    tile_size: int
    status: Literal["queued", "running", "completed", "failed"]
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    output_path: str | None
    processing_ms: float | None
    tiles_total: int
    tiles_completed: int
    error: str | None
