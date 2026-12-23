"""Build complete, owner-scoped ZIP archives from finished image results."""

import os
import tempfile
import zipfile
from typing import BinaryIO

from .results import ResultUnavailable, open_owned_result

MAX_EXPORT_ITEMS = 20
MAX_RESULT_BYTES = 64 * 1024 * 1024
MAX_EXPORT_BYTES = 256 * 1024 * 1024
SPOOL_MEMORY_BYTES = 8 * 1024 * 1024


class ExportTooLarge(Exception):
    """The selected results exceed the bounded archive size."""


def build_results_archive(user_id: int, job_ids: list[int]) -> BinaryIO:
    """Validate every result before building an archive that can be returned."""
    if not 1 <= len(job_ids) <= MAX_EXPORT_ITEMS or len(set(job_ids)) != len(job_ids):
        raise ValueError("Select between 1 and 20 different completed jobs.")

    streams: list[tuple[int, BinaryIO, int]] = []
    archive = tempfile.SpooledTemporaryFile(max_size=SPOOL_MEMORY_BYTES, mode="w+b")
    try:
        total_bytes = 0
        for job_id in job_ids:
            stream = open_owned_result(user_id, job_id)
            try:
                size = os.fstat(stream.fileno()).st_size
            except (AttributeError, OSError, ValueError):
                stream.close()
                raise ResultUnavailable from None
            if size <= 0:
                stream.close()
                raise ResultUnavailable
            if size > MAX_RESULT_BYTES or total_bytes + size > MAX_EXPORT_BYTES:
                stream.close()
                raise ExportTooLarge
            streams.append((job_id, stream, size))
            total_bytes += size

        with zipfile.ZipFile(archive, mode="w", compression=zipfile.ZIP_STORED, allowZip64=True) as bundle:
            for job_id, stream, expected_size in streams:
                member = zipfile.ZipInfo(f"pixelforge-job-{job_id}.png")
                member.external_attr = 0o600 << 16
                written = 0
                with bundle.open(member, mode="w") as output:
                    while chunk := stream.read(64 * 1024):
                        written += len(chunk)
                        if written > expected_size or written > MAX_RESULT_BYTES:
                            raise ResultUnavailable
                        output.write(chunk)
                if written != expected_size:
                    raise ResultUnavailable

        archive.seek(0)
        return archive
    except BaseException:
        archive.close()
        raise
    finally:
        for _, stream, _ in streams:
            stream.close()
