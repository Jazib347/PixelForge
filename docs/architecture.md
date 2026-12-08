# PixelForge architecture

The handbook’s P9 Standard entry specifies a Linux C++ core that filters tiles within each image. The original V17 team proposal supplied the roster and batch workflow. Its desktop option, whole-image tasks, and Advanced designation have been superseded by the assignment and P9 catalogue. A second proposal file listed a different team, so its ownership entries were excluded.

```mermaid
flowchart LR
    browser["1. Browser"] --> presentation["2. React UI"]
    presentation --> api["3. FastAPI job orchestration"]
    api --> database["4. PostgreSQL and private image volume"]
    api -->|"Later: JSON over child pipes"| core["5. Linux C++ / Pthreads core"]
```

## Sprint 1 controller and ownership

1. The controller validates options before loading. The proposed decoder normalizes image input to 8-bit RGB and discards alpha without compositing. PNG is the proposed lossless integration fixture format.
2. The source owns packed RGB bytes. Pixel `(x, y)` starts at `3 * (y * width + x)`. The destination owns a second buffer of equal size, fully allocated before submitting work. Task captures copy the tile bounds and borrow both buffers, which remain alive through pool teardown.
3. Tiles partition the full image with bounds `[x0, x1)` and `[y0, y1)`. Final tiles can be narrower or shorter. Filter output stores are disjoint even when reads across tile boundaries overlap. Filter code uses the shared grayscale formula for grayscale and Sobel. Blur averages each channel and rounds down. Sharpen clamps its kernel output into `[0, 255]`. Sobel clamps the sum of absolute gradients to 255. Neighborhood reads clamp against full-image bounds.
4. Pool ownership belongs to Hassan. The proposed pool mutex protects queue, active count, shutdown flag, and first batch exception. Workers use a condition variable to sleep while there is no work. Worker dequeue and active count increment share a critical section. Completion decrements the active count and notifies waiters when queue and count are zero. Filtering runs outside the lock. `wait_idle()` consumes the first failure after the batch finishes, so the next batch starts clear. Shutdown drains and joins. Pool destruction also drains and joins if submission or waiting fails. Partial `pthread_create` failure must release any workers already started before the constructor throws.
5. The controller’s steady clock starts immediately before submission and ends on return from `wait_idle()`. Loading, allocation, tiling, worker startup and teardown, and writing are outside that interval. A successful file save permits the timing summary on stdout. Failures use stderr and a nonzero exit. Argument errors return 2 and runtime errors return 1.

## Proposed module handoff

| Owner | Interface |
| --- | --- |
| Zohaib Ahmad | `Image`, `load_image(path)`, `save_image(path, image)`, `Tile`, and `make_tiles(width, height, side)`. Confirm decoder formats, PNG writing, exceptions, and the `x0, y0, x1, y1` member order. |
| Hassan Liaqat | `ThreadPool(threads)`, `submit(std::function<void()>)`, `wait_idle()`, `shutdown()`, and a draining nonthrowing destructor. Confirm error ordering, scoped cleanup, and reuse. |
| M Jazib Saeed | Controller and `grayscale(const Image&, Image&, const Tile&)` with shared `grayscale_value`. |
| Muhammad Anas Chaudhry and owner to confirm | Handoff calls for two filters from Anas and build evidence. Confirm which two and the owner of the third. The controller requires `blur`, `sharpen`, and `sobel`, each with the grayscale function signature. |

No teammate source or build files were available when the new workspace was prepared. Header names, entry points, field order, PNG output, and exception semantics are integration proposals. Adjust to the team’s confirmed interfaces when reviewing handoffs. The test doubles live under `tests/` and link only into the isolated controller test.

## D1 backend-to-core contract

Future implementation uses one finite child process per image. FastAPI invokes a fixed executable directly, opens pipes, writes one UTF-8 JSON object followed by a newline, and closes stdin. The child emits one JSON result line on stdout and sends human-readable diagnostics to stderr. The backend drains stdout and stderr while waiting, enforces deadlines, terminates and reaps timed-out children, and validates the schema and process status before publishing any output. A batch consists of individually tracked image jobs.

Request (schema version 1):

```json
{"version":1,"job_id":"p9-123","input_path":"/jobs/p9-123/input.png","output_path":"/jobs/p9-123/result.png","filter":"sobel","threads":4,"tile_size":64}
```

Each field is required. The paths are server-generated job-local absolute paths, with distinct input and output. The backend validates supported formats, allowed filters, positive integer worker count and tile size, image size and resource limits. It limits concurrent children and hides internal paths and raw stderr from clients.

Successful result with exit 0:

```json
{"version":1,"job_id":"p9-123","ok":true,"width":640,"height":480,"threads":4,"tile_size":64,"processing_ms":12.3}
```

Failure with nonzero exit:

```json
{"version":1,"job_id":"p9-123","ok":false,"error":{"code":"WORKER_FAILED","message":"Image processing failed."}}
```

For malformed input the child may return `job_id: null`. Stable child error codes are `INVALID_REQUEST`, `IMAGE_LOAD_FAILED`, `WORKER_FAILED`, `IMAGE_WRITE_FAILED`, and `INTERNAL_ERROR`. The backend synthesizes `TIMEOUT`, `SPAWN_FAILED`, or `CORE_PROTOCOL_ERROR` when the process cannot return a valid result. A signal, mismatched job ID, malformed output, inconsistent exit code, or absent result file must fail the job. Partial outputs stay in the private job directory and are cleaned up. JSON values above are examples.
