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

## Sprint 2 backend-to-core contract

For each job the backend runs `pixelforge --json` and sends one UTF-8 JSON object
on stdin, then closes the pipe. Requests may be at most 16 KiB. All five fields
are required.

```json
{"input":"/jobs/uploads/input.png","output":"/jobs/results/job.png","filter":"grayscale","threads":4,"tile_size":64}
```

The supported filter names are `grayscale`, `blur`, `sharpen`, and `sobel` (Sobel
edge detection). Threads must be an integer from 1 to 64 and tile size an integer
from 1 to 4096. For API jobs, the backend generates the paths within its
configured roots. The input must exist, and the output must be a different file
in an existing directory. The runner uses an unpublished job-local PNG path.

Stdout carries one JSON result line. Stderr carries human-readable diagnostics.
The numbers below illustrate the response format. The binary measures elapsed
milliseconds from submission through the wait and counts tiles that successfully
finish. The counters show progress if a failure occurs after tiling.

```json
{"ok":true,"processing_ms":0.23,"tiles_total":6,"tiles_completed":6,"error":null}
```

```json
{"ok":false,"processing_ms":0,"tiles_total":0,"tiles_completed":0,"error":{"code":"IMAGE_LOAD_FAILED","message":"The input image could not be loaded."}}
```

| Exit code | Result |
| --- | --- |
| 0 | Success. The core saved the output and all tiles completed. |
| 2 | `INVALID_REQUEST`. The JSON or one of its values is invalid. |
| 1 | Runtime failure. The code is `IMAGE_LOAD_FAILED`, `WORKER_FAILED`, `IMAGE_WRITE_FAILED` or `INTERNAL_ERROR`. |

The runner also produces controlled `TIMEOUT`, `SPAWN_FAILED`, `CORE_PROTOCOL_ERROR`
and `INVALID_OUTPUT` errors when a valid success cannot be obtained. It
checks the PNG and the expected tile count before publication. The job API
retains its own job ID and maps the typed runner result to the database record.
