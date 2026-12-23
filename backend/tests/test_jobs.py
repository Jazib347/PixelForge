import asyncio
import tempfile
import unittest
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from backend.app.services.core_runner import CoreFailure, CoreResult
from backend.app.services.job_service import ImageNotFound, JobProcessingFailure, submit_job


@dataclass
class Job:
    id: int
    status: str = "queued"


class FakeRepositories:
    def __init__(self):
        self.job = Job(41)
        self.calls = []
        self.fail_completion = False

    def create_job(self, db, user_id, image_id, filter_name, threads, tile_size):
        self.calls.append(("create", user_id, image_id, filter_name, threads, tile_size))
        return self.job

    def start_job(self, db, user_id, job_id):
        self.calls.append(("start", user_id, job_id))
        self.job.status = "running"
        return self.job

    def fail_job(self, db, user_id, job_id, *, error):
        self.calls.append(("fail", user_id, job_id, error))
        self.job.status = "failed"
        return self.job

    def complete_job(self, db, user_id, job_id, **kwargs):
        self.calls.append(("complete", user_id, job_id, kwargs))
        if self.fail_completion:
            raise RuntimeError("database write failed")
        self.job.status = "completed"
        return self.job


class FakeStorage:
    def __init__(self, path):
        self.path = path

    def owned_path(self, image_id, user_id):
        return self.path


class FakeRunner:
    def __init__(self, root, output_root):
        self.input_root = root
        self.output_root = output_root
        self.failure = None
        self.requests = []
        self.result = None

    async def run(self, request):
        self.requests.append(request)
        if self.failure:
            raise self.failure
        return self.result


class TestJobService(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.inputs = self.root / "inputs"
        self.outputs = self.root / "outputs"
        self.inputs.mkdir()
        self.outputs.mkdir()
        self.image = self.inputs / "owned.png"
        self.image.write_bytes(b"input")
        self.storage = FakeStorage(self.image)
        self.runner = FakeRunner(self.inputs, self.outputs)
        self.output = self.outputs / "result.png"
        self.output.write_bytes(b"valid result")
        self.runner.result = CoreResult(3.5, 4, 4, self.output)
        self.repositories = FakeRepositories()

    @contextmanager
    def connect(self):
        yield object()

    def submit(self):
        return asyncio.run(submit_job(
            user_id=7, image_id=12, filter_name="sharpen", threads=4, tile_size=64,
            storage=self.storage, runner=self.runner, connect=self.connect,
            repositories=self.repositories,
        ))

    def test_success_runs_and_persists_result_metadata(self):
        submission = self.submit()
        self.assertEqual(submission.job.status, "completed")
        self.assertEqual(submission.job.id, 41)
        self.assertEqual(submission.output_id, self.repositories.calls[-1][3]["output_path"])
        self.assertEqual(self.repositories.calls[0], ("create", 7, 12, "sharpen", 4, 64))
        self.assertEqual([call[0] for call in self.repositories.calls], ["create", "start", "complete"])
        request = self.runner.requests[0]
        self.assertEqual(request.input_path, Path("owned.png"))
        self.assertEqual(request.output_path, Path(submission.output_id))

    def test_missing_or_foreign_image_is_not_queued(self):
        self.storage.path = None
        with self.assertRaises(ImageNotFound):
            self.submit()
        self.assertEqual(self.repositories.calls, [])
        self.assertEqual(self.runner.requests, [])

    def test_core_failure_records_failed_job(self):
        self.runner.failure = CoreFailure("TIMEOUT")
        with self.assertRaises(JobProcessingFailure) as failure:
            self.submit()
        self.assertEqual((failure.exception.job_id, failure.exception.code), (41, "TIMEOUT"))
        self.assertEqual(self.repositories.job.status, "failed")
        self.assertEqual(self.repositories.calls[-1], ("fail", 7, 41, "TIMEOUT"))

    def test_database_completion_failure_removes_uncommitted_output(self):
        self.repositories.fail_completion = True
        with self.assertRaisesRegex(RuntimeError, "database write failed"):
            self.submit()
        self.assertFalse(self.output.exists())
        self.assertEqual(self.repositories.job.status, "failed")
        self.assertEqual(self.repositories.calls[-1], ("fail", 7, 41, "INTERNAL_ERROR"))


if __name__ == "__main__":
    unittest.main()
