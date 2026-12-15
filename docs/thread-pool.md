# PixelForge Sprint 1 thread pool

The concurrency module uses C++17 and Linux POSIX threads. The controller
submits one callback for each half-open image tile. Each callback reads the
shared source, writes only its tile in the preallocated destination and returns
before the controller saves the output.

```cpp
pixelforge::ThreadPool pool(worker_count);
for (const auto& tile : tiles) {
    pool.submit([&source, &destination, &filter, tile] {
        filter(source, destination, tile);
    });
}
pool.wait_idle();
```

Keep the source, destination and filter alive until every callback settles.
Reuse the pool across jobs by completing the current batch with `wait_idle()`
before submitting the next. Use a single controller to own batch boundaries
and consume exceptions. If submission itself fails after earlier tiles were
accepted, keep all referenced objects alive while the accepted work drains.
The destructor drains and joins workers on scope exit, so declare the pool
after any objects its callbacks borrow.

## Synchronization and lifecycle

| State or resource | Responsibility |
| --- | --- |
| Queue mutex | Guards FIFO, close state, active and completed counters, and the first recorded exception. A worker claims a task and increments the active count in one critical section. |
| Work condition | Waits while the FIFO is empty and still open. Successful submission signals one worker. Closing broadcasts so all waiting workers can reconsider their predicate. |
| Idle condition | Waits while the FIFO has tasks or the active count is nonzero. The final completion broadcasts so all idle waiters can return. |
| Shutdown mutex | Serializes close and join across simultaneous calls to `shutdown()`. Workers finish using the queue mutex while the shutdown caller joins them. |

Workers invoke and release their callbacks outside the queue lock. Each
callback completion, including a throw, decrements the active count and
increments the completed count. `wait_idle()` rethrows the first exception
recorded in completion order after all work settles, and consumes it for the
next batch. A pool worker calling `wait_idle()` or `shutdown()` on its own
pool receives a logic error because either operation would wait on that
worker itself.

`shutdown()` closes submissions, drains accepted work and joins the workers.
An explicit shutdown can be followed by `wait_idle()` to consume a pending
task exception. Pool destruction must be externally coordinated with its
callers. Standalone queue users must pair each successful claim with
`complete()` and stop all queue users before destroying it.

Initialization and thread creation errors become `std::system_error`. If
creation fails partway through, the constructor closes the queue and joins
every worker that started. A failed synchronization or join operation on a
live pool terminates with a diagnostic because continuing could leave worker
state or resource ownership inconsistent.

## Build and test on Linux

Run from the repository root. The tests use promises and futures to gate worker
progress and `timeout` to catch hangs.

```bash
set -e
build_dir=$(mktemp -d)
flags=(-std=c++17 -Wall -Wextra -Werror -pedantic -pthread -Ios-core/include)
task_queue=os-core/src/task_queue.cpp
thread_pool=os-core/src/thread_pool.cpp

g++ "${flags[@]}" "$task_queue" os-core/tests/test_task_queue.cpp \
  -o "$build_dir/test_task_queue"
g++ "${flags[@]}" "$task_queue" "$thread_pool" \
  os-core/tests/test_thread_pool.cpp -o "$build_dir/test_thread_pool"
timeout 15s "$build_dir/test_task_queue"
timeout 15s "$build_dir/test_thread_pool"

# GNU/Linux linker fault injection after two workers successfully start.
g++ "${flags[@]}" -DPIXELFORGE_TEST_CREATE_FAILURE \
  -Wl,--wrap=pthread_create,--wrap=pthread_join \
  "$task_queue" "$thread_pool" os-core/tests/test_thread_pool.cpp \
  -o "$build_dir/test_create_failure"
timeout 15s "$build_dir/test_create_failure"
```

The pool test verifies two workers can be active simultaneously, that idle
waits for active work, and that each task ID runs once with one or four workers.
It also covers repeated batches, exception reset, graceful draining and
destructor cleanup.

## Controller integration

The pool uses the public header already shared by the controller branch.
When combining the feature branches, add `src/task_queue.cpp` alongside
`src/thread_pool.cpp` in the controller Makefile’s `TEAM_SOURCES`. The
standalone commands above explicitly link both sources.

## Local verification

- The Linux queue, pool and injected thread-creation failure tests passed.
  The pool test passed 50 consecutive runs with a 15-second timeout per run.
- AddressSanitizer and UndefinedBehaviorSanitizer passed with leak detection
  disabled. ThreadSanitizer passed the pool tests. LeakSanitizer could not run
  under the execution environment, so a leak-check result is still pending.
- A standalone harness blurred a 4096×4096 RGB image in 1,024 tiles.
  Linux showed the main thread and four workers. The decoded RGB outputs
  matched exactly with one and four workers.

## Live lab demonstration

Use the team-built Linux CLI and a real image large enough to produce many
tiles. Set `core_binary` to the built CLI path and `image` to the source
image. A sufficiently large Sobel run gives time to observe the live workers.
Run the same commands in the team's core Docker environment.

```bash
set -e
demo_dir=$(mktemp -d)
"$core_binary" --input "$image" --output "$demo_dir/four.png" \
  --filter sobel --threads 4 --tile-size 128 &
core_pid=$!
while kill -0 "$core_pid" 2>/dev/null; do
  ps -L -p "$core_pid" -o pid,tid,comm || true
  sleep 0.1
done
wait "$core_pid"

"$core_binary" --input "$image" --output "$demo_dir/one.png" \
  --filter sobel --threads 1 --tile-size 128
# ImageMagick, when installed. An absolute error count of 0 means equal pixels.
compare -metric AE "$demo_dir/one.png" "$demo_dir/four.png" null:

valgrind --leak-check=full --show-leak-kinds=all --error-exitcode=1 \
  "$core_binary" --input "$image" --output "$demo_dir/checked.png" \
  --filter sobel --threads 4 --tile-size 128
```

Point out the main thread and the four worker thread IDs in the `ps` output.
Use the independent tests to explain the idle predicate and show how a thrown
callback reaches the controller after the remaining work drains. The
sanitizer or Valgrind run checks memory behavior, while the concurrency tests
check the queue and completion invariants.

AI assistance disclosure for submission. ChatGPT assisted with the
implementation, tests and documentation.

## Sprint 2 tile counts

Submit one callback per tile. After wait_idle returns or throws, read
`const auto counts = pool.metrics();` and copy `counts.tiles_total` and
`counts.tiles_completed` to the corresponding JSON fields. On a submission
error, drain before reading. Total counts accepted callbacks. Completed counts
only callbacks that returned successfully. The queue mutex protects both
counters and snapshots. A transiently empty queue does not end the batch.
The first successful submit after wait_idle resets both counters. Read the
snapshot before starting the next job. Run `make -C os-core test` to exercise
the blocked, throwing, repeated and multi-worker cases.
