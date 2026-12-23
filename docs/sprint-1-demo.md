# Sprint 1 six-minute demo and viva

Rehearse on Linux with the production source present. Use a small RGB PNG and a permitted larger PNG that leaves processing visible long enough to sample worker threads. Keep both and generated outputs outside the tracked tree. Report the observed terminal and validation results.

| Time | What to show |
| --- | --- |
| 0:00–0:45 | Identify P9 Standard and Sprint 1 scope. Run `make -C os-core` and `./os-core/pixelforge --help`. |
| 0:45–1:45 | Execute the grayscale success command below. Open the saved image, then run the missing-input example and show the nonzero exit and unchanged output path. |
| 1:45–2:45 | Draw load → destination allocation → tile creation → submit → wait → save. Point to a partial edge tile, then explain image-edge clamping and immutable source. |
| 2:45–3:45 | Run the worker contract test and explain the rendezvous on two distinct Pthread IDs. For a sufficiently large image, show `ps -T` while the CLI is active. |
| 3:45–4:40 | Use the grayscale test’s red 77, green 149 and blue 29 samples. Explain integer rounding and the decoded comparisons for different worker counts and tile sizes. |
| 4:40–5:25 | Show the clock start before submission and stop after `wait_idle()`. Report the local result and its dimensions, thread count and tile size. |
| 5:25–6:00 | Show observed test, Linux CI, Docker and memory-check outcomes from the verification record. Record missing gates if integration remains incomplete. |

```bash
make -C os-core
make -C os-core test-integration
./os-core/pixelforge --input /tmp/pixelforge-demo.png --output /tmp/demo-result.png --filter grayscale --threads 4 --tile-size 64
./os-core/pixelforge --input /tmp/pixelforge-missing.png --output /tmp/missing-result.png --filter grayscale --threads 4 --tile-size 64
echo "$?"
./os-core/pixelforge --input /tmp/pixelforge-large.png --output /tmp/demo-sobel.png --filter sobel --threads 4 --tile-size 64 &
pid=$!
ps -T -p "$pid"
wait "$pid"
```

If the live job finishes before `ps` samples it, show `os-core/build/test-pool-contract` and its distinct-ID check.

## Viva prompts

- **Why two buffers?** Neighborhood filters can read anywhere in the immutable source, including across tiles. Every task writes bytes inside its own destination tile. No per-pixel mutex is needed when the partition is disjoint.
- **Why queue-empty alone is insufficient?** A worker may have dequeued the last task and still be writing pixels. Dequeue and active-count increment share a lock. The full completion predicate is empty queue and zero active workers.
- **How does a worker error reach the user?** The proposed pool records the first exception, lets every task settle, and rethrows in the controller. The controller leaves the save step untouched and prints a stage-specific diagnostic to stderr. Pool destruction joins workers before either buffer goes out of scope.
- **Why a steady clock?** The monotonic clock measures elapsed processing time independent of wall-clock changes. Pool startup, teardown and file I/O are outside the interval.
- **What is the green test evidence?** The isolated CLI test uses test-only dependencies to exercise controller behavior, including a thrown tile. The integrated test verifies the team codec and real pool with decoded outputs across thread counts and tile sizes.
