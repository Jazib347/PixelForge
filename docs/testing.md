# Core build, validation, and timing

Run these commands from the repository root on Linux with the C++17 toolchain,
Pthreads, and the JSON headers installed:

```bash
make
make test
make -C os-core test-asan
make clean
```

The isolated tests cover grayscale, sharpen, Sobel, CLI validation, and JSON
protocol behavior using test doubles. `make -C os-core test-integration` also
checks production image I/O, tiling, filters, and the real thread pool when all
team-owned production modules are present. The core test container can be run
with `docker compose run --build --rm core-tests`.

For memory validation on a complete Linux build, run Valgrind on both a valid
image and an invalid input. Confirm the process exits successfully for the
valid image, reports a nonzero status for the invalid input, and Valgrind
reports no definitely lost bytes:

```bash
valgrind --leak-check=full --show-leak-kinds=all --error-exitcode=1 \
  ./os-core/pixelforge --input IMAGE.png --output /tmp/pixelforge-ok.png \
  --filter sharpen --threads 4 --tile-size 64
failure_dir=$(mktemp -d)
set +e
valgrind --leak-check=full --show-leak-kinds=all --error-exitcode=99 \
  ./os-core/pixelforge --input "$failure_dir/missing.png" \
  --output "$failure_dir/result.png" --filter sobel --threads 4 --tile-size 64
status=$?
set -e
test "$status" -eq 1 # Expected application error; 99 means Valgrind found an error.
```

Collect the local one/four-worker baseline with:

```bash
bash scripts/benchmark.sh IMAGE.png sharpen 64 /tmp/pixelforge-benchmark
```

The script performs one warm-up and three measured runs for each worker count.
It reads the core's `processing_ms` summary, whose interval begins immediately
before tile submission and ends after `wait_idle()`. Image loading and saving
are outside that interval. Record the input dimensions, image format, exact
command, CPU, compiler, OS, tile size, raw samples, medians, and T1/T4 ratio
alongside the review evidence. Do not treat a local ratio as a deployed-server
result.

No measured timing or Valgrind result is recorded here yet. Add only results
observed from the complete production build; isolated test-double timings do
not represent filter performance.
