"""Run one PixelForge C++ job with server-owned paths and a finite deadline."""

import asyncio
import json
import math
import os
import stat
import subprocess
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image


_MESSAGES = {
    "INVALID_REQUEST": "The processing request is invalid.",
    "IMAGE_LOAD_FAILED": "The input image could not be loaded.",
    "WORKER_FAILED": "Image processing failed.",
    "IMAGE_WRITE_FAILED": "The processed image could not be written.",
    "INTERNAL_ERROR": "The image processing job could not be set up.",
    "TIMEOUT": "Image processing timed out.",
    "SPAWN_FAILED": "The image engine could not be started.",
    "CORE_PROTOCOL_ERROR": "The image engine returned an invalid result.",
    "INVALID_OUTPUT": "The image engine did not produce a valid PNG.",
}
_CORE_ERROR_CODES = {
    "INVALID_REQUEST", "IMAGE_LOAD_FAILED", "WORKER_FAILED", "IMAGE_WRITE_FAILED", "INTERNAL_ERROR",
}
_FILTERS = {"grayscale", "blur", "sharpen", "sobel"}


class CoreFailure(Exception):
    """A stable failure code and message suitable for a public API response."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(_MESSAGES[code])


@dataclass(frozen=True)
class ProcessingRequest:
    input_path: Path
    output_path: Path
    filter: str
    threads: int
    tile_size: int


@dataclass(frozen=True)
class CoreResult:
    processing_ms: float
    tiles_total: int
    tiles_completed: int
    output_path: Path


@dataclass(frozen=True)
class CoreRunner:
    executable: Path
    input_root: Path
    output_root: Path
    timeout_seconds: float = 30.0

    def __post_init__(self) -> None:
        if not math.isfinite(self.timeout_seconds) or not 0 < self.timeout_seconds <= 300:
            raise ValueError("Core timeout must be greater than 0 and at most 300 seconds.")
        for field in ("executable", "input_root", "output_root"):
            object.__setattr__(self, field, getattr(self, field).resolve())
        if not self.input_root.is_dir() or not self.output_root.is_dir():
            raise ValueError("Core storage roots must be existing directories.")

    @classmethod
    def from_env(cls) -> "CoreRunner":
        return cls(
            executable=Path(os.environ["PIXELFORGE_CORE_EXECUTABLE"]),
            input_root=Path(os.environ["PIXELFORGE_INPUT_ROOT"]),
            output_root=Path(os.environ["PIXELFORGE_OUTPUT_ROOT"]),
            timeout_seconds=float(os.environ.get("PIXELFORGE_CORE_TIMEOUT_SECONDS", "30")),
        )

    async def run(self, request: ProcessingRequest) -> CoreResult:
        """Run the blocking process and file operations away from the API event loop."""
        return await asyncio.to_thread(self.run_sync, request)

    def run_sync(self, request: ProcessingRequest) -> CoreResult:
        """Run from a synchronous worker or through the asynchronous run method."""
        source, output = self._paths(request)
        try:
            with TemporaryDirectory(prefix=".pixelforge-", dir=output.parent) as work:
                staged = Path(work) / "result.png"
                stats = self._execute(request, source, staged)
                width, height = _verify_png(staged)
                expected = (
                    (width + request.tile_size - 1) // request.tile_size
                    * ((height + request.tile_size - 1) // request.tile_size)
                )
                if stats[1] != expected:
                    raise CoreFailure("CORE_PROTOCOL_ERROR")
                staged.chmod(0o600)
                # Same filesystem and atomic exclusive publication, even with concurrent runners.
                os.link(staged, output)
        except OSError:
            raise CoreFailure("IMAGE_WRITE_FAILED") from None
        return CoreResult(*stats, output)

    def _paths(self, request: ProcessingRequest) -> tuple[Path, Path]:
        if (
            not isinstance(request.filter, str) or request.filter not in _FILTERS
            or type(request.threads) is not int or not 1 <= request.threads <= 64
            or type(request.tile_size) is not int or not 1 <= request.tile_size <= 4096
            or not isinstance(request.input_path, Path) or not isinstance(request.output_path, Path)
        ):
            raise CoreFailure("INVALID_REQUEST")
        try:
            source = (self.input_root / request.input_path).resolve(strict=True)
            if not source.is_relative_to(self.input_root):
                raise CoreFailure("INVALID_REQUEST")
            if not source.is_file():
                raise CoreFailure("IMAGE_LOAD_FAILED")
        except (OSError, RuntimeError, ValueError):
            raise CoreFailure("IMAGE_LOAD_FAILED") from None
        try:
            requested = self.output_root / request.output_path
            parent = requested.parent.resolve(strict=True)
            output = parent / requested.name
            if (
                not parent.is_relative_to(self.output_root) or not parent.is_dir()
                or output.suffix.lower() != ".png" or output.exists() or output.is_symlink()
            ):
                raise CoreFailure("INVALID_REQUEST")
        except (OSError, RuntimeError, ValueError):
            raise CoreFailure("INVALID_REQUEST") from None
        return source, output

    def _execute(self, request: ProcessingRequest, source: Path, staged: Path) -> tuple[float, int, int]:
        payload = json.dumps(
            dict(input=str(source), output=str(staged), filter=request.filter,
                 threads=request.threads, tile_size=request.tile_size)
        ).encode()
        try:
            # run() drains both pipes. On timeout it kills and waits for the direct child.
            process = subprocess.run(
                [str(self.executable), "--json"],
                input=payload,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                shell=False,
                timeout=self.timeout_seconds,
                check=False,
            )
        except subprocess.TimeoutExpired:
            raise CoreFailure("TIMEOUT") from None
        except (OSError, subprocess.SubprocessError, ValueError):
            raise CoreFailure("SPAWN_FAILED") from None
        return _decode_result(process.returncode, process.stdout)


def _unique_object(pairs: list[tuple[str, object]]) -> dict:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate JSON field")
    return result


def _decode_result(status: int, stdout: bytes) -> tuple[float, int, int]:
    try:
        result = json.loads(stdout.decode("utf-8"), object_pairs_hook=_unique_object)
        if set(result) != {"ok", "processing_ms", "tiles_total", "tiles_completed", "error"}:
            raise ValueError
        ok, elapsed, total, completed, error = (
            result[key] for key in ("ok", "processing_ms", "tiles_total", "tiles_completed", "error")
        )
        if (
            type(ok) is not bool or type(elapsed) not in (int, float)
            or not math.isfinite(elapsed) or elapsed < 0
            or type(total) is not int or type(completed) is not int or not 0 <= completed <= total
        ):
            raise ValueError
        if status == 0 and ok and error is None and 0 < total == completed:
            return float(elapsed), total, completed
        if (
            status in (1, 2) and not ok and isinstance(error, dict)
            and set(error) == {"code", "message"} and isinstance(error["code"], str)
            and isinstance(error["message"], str) and error["message"]
        ):
            code = error["code"]
            if code in _CORE_ERROR_CODES and (status == 2) == (code == "INVALID_REQUEST"):
                raise CoreFailure(code)
    except (TypeError, ValueError, OverflowError, RecursionError):
        raise CoreFailure("CORE_PROTOCOL_ERROR") from None
    raise CoreFailure("CORE_PROTOCOL_ERROR")


def _verify_png(path: Path) -> tuple[int, int]:
    try:
        if not stat.S_ISREG(path.lstat().st_mode):
            raise CoreFailure("INVALID_OUTPUT")
        with Image.open(path, formats=("PNG",)) as image:
            size = image.size
            image.verify()
        with Image.open(path, formats=("PNG",)) as image:
            image.load()
        return size
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError):
        raise CoreFailure("INVALID_OUTPUT") from None
