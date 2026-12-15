# Jazib's Sprint 2 viva

PixelForge's API starts one C++ child process per image. In Linux terms the backend is the parent and the separately running executable is its child. `CoreRunner` passes a fixed executable and `--json` as a list of arguments. The parent writes the request to the child's standard input and closes that pipe to signal the end of the request. Standard output carries one machine-readable result. Standard error carries diagnostics for investigation.

The C++ main function dispatches `--json` to `run_json`. The JSON and terminal entry points share the processing function. It decodes the source, allocates a separate destination, divides the image into tiles and submits one task per tile to the existing Pthreads pool. Each worker writes only its tile. After a task returns successfully, an atomic counter records completion. The controller waits for the pool and measures the time between submission and completion. It saves the image after processing succeeds.

The program exits with 0 on success, 2 for an invalid request, or 1 for processing or file failures. The Python runner checks both the exit code and the result fields before checking the PNG. An exit code lets the parent detect failure even if the child crashes before it can write JSON.

The API delegates the blocking work to a Python worker thread so it can continue handling other requests. Python's subprocess deadline ends an overdue job. On Linux the timeout path kills the direct child and waits for it, letting the OS remove its exit record so it does not remain a zombie. The C++ workers are threads in that child process. Python drains stdout and stderr separately and checks the staged output before exposing it.

The runner launches the executable directly, with shell parsing disabled. Image filenames travel inside the JSON payload, so spaces and shell metacharacters in them cannot change the command. The job handler supplies paths derived from server records and the runner checks that they resolve inside the configured storage roots. A fresh, private output is checked and published with an atomic filesystem operation.

| Source | Explain during the demo |
| --- | --- |
| `os-core/src/main.cpp` | `main`, `run_cli`, `run_json`, and `process`. Point out the shared pipeline, clock and tile counter. |
| `os-core/src/request_json.cpp` | `read_json_request` checks the request. `write_json_result` writes the result. |
| `backend/app/services/core_runner.py` | `CoreRunner.run`, `run_sync`, `_execute`, `_decode_result`, and `_verify_png`. Explain the timeout and why file publication comes last. |
| `os-core/tests/test_json_mode.py` and `backend/tests/test_core_runner.py` | Show successful processing, invalid input, an injected failure and a timeout with a reaped child. |

## Lab commands

Run from the repository root on Linux after installing the dependencies in the [README](../../README.md).

```bash
make -C os-core test
python3 -m unittest discover -s backend/tests -v
```

After all production core modules are available, run both modes on an image. Substitute the path to a sample PNG for `/path/to/sample.png`.

```bash
make -C os-core
make -C os-core test-integration
demo_dir="$(mktemp -d)"
sample_png=/path/to/sample.png
./os-core/pixelforge --input "$sample_png" --output "$demo_dir/cli.png" \
  --filter grayscale --threads 4 --tile-size 64
python3 -c 'import json,sys; print(json.dumps(dict(input=sys.argv[1], output=sys.argv[2], filter="grayscale", threads=4, tile_size=64)))' \
  "$sample_png" "$demo_dir/json.png" | ./os-core/pixelforge --json
cmp "$demo_dir/cli.png" "$demo_dir/json.png"
PIXELFORGE_TEST_PRODUCTION_BINARY="$PWD/os-core/pixelforge" \
  python3 -m unittest discover -s backend/tests -v
```

Describe which runs use test doubles and which use production modules. Point to your actual test output when discussing timing, failures, and release status.
