"""Owner-scoped result stream shared by gallery and ZIP handlers (Linux)."""
import os
import stat
from pathlib import Path
from typing import BinaryIO

from ..db import connect
from ..repositories import get_job


class ResultUnavailable(Exception):
    pass


def open_owned_result(user_id: int, job_id: int) -> BinaryIO:
    """Return an opened regular PNG file. The caller closes it."""
    with connect() as db:
        job = get_job(db, user_id, job_id)
    if job is None or job.status != "completed" or not job.output_path:
        raise ResultUnavailable
    root = Path(os.environ["PIXELFORGE_OUTPUT_ROOT"]).resolve()
    stored = Path(job.output_path)
    if stored.is_absolute() and stored.parent == root:
        stored = Path(stored.name)
    if stored.parent != Path(".") or stored.suffix.lower() != ".png":
        raise ResultUnavailable
    try:
        root_fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
        try:
            fd = os.open(stored.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=root_fd)
        finally:
            os.close(root_fd)
    except (OSError, ValueError):
        raise ResultUnavailable from None
    stream = os.fdopen(fd, "rb")
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode) or stream.read(8) != b"\x89PNG\r\n\x1a\n":
            raise ResultUnavailable
        stream.seek(0)
        return stream
    except BaseException:
        stream.close()
        raise
