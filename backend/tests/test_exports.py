import tempfile
import zipfile

import pytest
from pydantic import ValidationError

from backend.app.routes.exports import ZipRequest
from backend.app.services import exports
from backend.app.services.results import ResultUnavailable


def _result(data: bytes):
    stream = tempfile.TemporaryFile(mode="w+b")
    stream.write(data)
    stream.seek(0)
    return stream


def test_zip_contains_selected_results_under_unique_safe_names(monkeypatch):
    streams = {19: _result(b"png-one"), 4: _result(b"png-two")}
    seen_owners = []

    def open_result(owner_id, job_id):
        seen_owners.append(owner_id)
        return streams[job_id]

    monkeypatch.setattr(exports, "open_owned_result", open_result)
    archive = exports.build_results_archive(72, [19, 4])
    try:
        with zipfile.ZipFile(archive) as bundle:
            assert bundle.namelist() == ["pixelforge-job-19.png", "pixelforge-job-4.png"]
            assert bundle.read("pixelforge-job-19.png") == b"png-one"
            assert bundle.read("pixelforge-job-4.png") == b"png-two"
        assert seen_owners == [72, 72]
        assert all(stream.closed for stream in streams.values())
    finally:
        archive.close()


def test_foreign_or_unfinished_result_rejects_whole_selection_and_closes_prior_stream(monkeypatch):
    first = _result(b"png-one")

    def open_result(_owner_id, job_id):
        if job_id == 1:
            return first
        # The owner-scoped result lookup uses the same unavailable response for
        # an ownership mismatch and a job that has not reached completed.
        raise ResultUnavailable

    monkeypatch.setattr(exports, "open_owned_result", open_result)
    with pytest.raises(ResultUnavailable):
        exports.build_results_archive(72, [1, 2])
    assert first.closed


def test_selection_rejects_empty_duplicate_non_integer_and_oversized_lists():
    for ids in ([], [1, 1], [True], list(range(1, 22))):
        with pytest.raises(ValidationError):
            ZipRequest(job_ids=ids)
