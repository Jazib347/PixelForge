# Backend core runner

Install Python 3.10 or later and run these commands from the repository root.

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r backend/requirements-core.txt
python3 -m unittest discover -s backend/tests -v
```

Set the variables in [`.env.example`](../.env.example) in the process environment before building a `CoreRunner.from_env()` at application startup. The configuration loader reads the environment. Create both storage roots and make them writable only by the service account where it needs to write. Keep the core executable and its parent directories controlled by the operator. Use a dedicated service account.

On an authorized job request, resolve the upload record by both `image_id` and the authenticated owner. Pass its validated path and a server-generated, job-specific PNG path to the runner. Create the job output parent directory first. Both paths may be relative to their respective configured roots. The runner checks resolved paths against those roots. The API should limit concurrent jobs to match available CPU and memory.

```python
from backend.app.services.core_runner import CoreFailure, ProcessingRequest

request = ProcessingRequest(upload_path, output_path, job.filter, job.threads, job.tile_size)
try:
    result = await runner.run(request)
except CoreFailure as error:
    # Persist or report failure according to the job API contract.
    failure = {"code": error.code, "message": str(error)}
```

`run_sync` is available for an existing synchronous worker. Async handlers use `await runner.run(...)`. On success, the result contains `processing_ms`, `tiles_total`, `tiles_completed`, and the internal `output_path`. Publish a job ID or authorized output URL through the API. Keep absolute paths and child stderr internal.

The runner writes to a private staging directory, checks the PNG and tile counts, then publishes the file atomically at the requested name. Each execution needs a fresh output name. If a database commit fails after publication, the job service owns output cleanup or reconciliation. A timed-out child is killed and reaped before the runner reports failure.

Run the production integration test after building the core.

```bash
PIXELFORGE_TEST_PRODUCTION_BINARY="$PWD/os-core/pixelforge" \
  python3 -m unittest discover -s backend/tests -v
```
