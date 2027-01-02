# PixelForge

PixelForge applies grayscale, blur, sharpen and edge detection to PNG and JPEG photos.
Process one photo or a batch, compare the result and download selected files as a ZIP.

## Run in GitHub Codespaces

[Open PixelForge in Codespaces](https://codespaces.new/Jazib347/PixelForge)

1. Choose `main` and create the Codespace. The first build downloads
   Docker images, compiles the C++ engine and sets up PostgreSQL.
2. When the app is healthy, open **Ports → 8000 → Open in Browser**. Keep the port private.
3. Choose **Create account**, enter a valid email and a new password of at least
   eight characters, then sign in. Select **Upload**, choose a PNG or JPEG,
   select a filter and press **Process image**.
4. Open **Batch** to preview and remove files before processing. In **Gallery**
   select completed results and choose **Download selected as ZIP**.

If startup is still running, wait for it to finish. To start manually or rebuild
after editing, run this in the repository terminal:

```bash
bash scripts/start.sh
```

Check `docker compose ps` or `docker compose logs --tail=60 app postgres` if
the port does not open. The launcher creates an ignored private `.env` on
first use and preserves it across restarts. Keep it with the same database
volume. Stop with `docker compose down`. Download important results before
deleting or rebuilding the Codespace. A sleeping Codespace does not serve
the app publicly.

## How a photo is processed

```mermaid
flowchart LR
    UI[Browser on port 8000] --> API[FastAPI]
    API --> DB[(PostgreSQL)]
    API --> Files[Private uploads and results]
    API -->|JSON input| Core[C++ child process]
    Core --> Pool[Pthreads tile workers]
    Pool -->|Completed PNG| Files
    Core -->|Job statistics| API
```

See the [worker timing graph](docs/benchmark.md), [Sprint 3 review](docs/retros/sprint-3.md)
and [Sprint 4 review](docs/retros/sprint-4.md). The browser runs up to two jobs at
once. Each image job uses its own worker pool.

## Sprint 1

The C++17 controller validates the requested filter and settings, loads an RGB image, creates a separate destination, and submits one task per half-open tile. Worker tasks borrow the read-only source and each owns its destination tile. The controller waits for queued and active work to reach zero before writing and reporting the measured processing interval. See the [proposal PDF](docs/proposal.pdf), [architecture](docs/architecture.md), [sprint plan](docs/sprint-1-plan.md), and [verification record](docs/sprint-1-validation.md).

### Build and test

On Ubuntu, install the Linux toolchain and JSON headers. The JSON parser uses
[Niels Lohmann's JSON for Modern C++](https://github.com/nlohmann/json), distributed under the MIT license.
The full C++ integration test uses Pillow for PNG fixtures.

```bash
sudo apt-get install g++ make nlohmann-json3-dev python3 python3-pil
```

Run the isolated checks:

```bash
make -C os-core test
make -C os-core test-asan
docker build --target isolated -t pixelforge-core-test os-core
docker run --rm pixelforge-core-test
```

The isolated CLI test links test-only doubles. With the production handoffs joined, build and check the complete core with:

```bash
make -C os-core
make -C os-core test-integration
./os-core/pixelforge --input /tmp/input.png --output /tmp/result.png --filter grayscale --threads 4 --tile-size 64
docker build --target production -t pixelforge-core os-core
```

The production build links the PNG/JPEG codec, tiler, box blur, sharpen, Sobel,
and POSIX thread pool. `TEAM_SOURCES` remains overridable for alternate handoff
paths.

## Sprint 2 integration

The backend runner sends a job as JSON to `pixelforge --json`, checks the exit
status and response, and verifies the PNG before publication. See the
[wire contract](docs/architecture.md#sprint-2-backend-to-core-contract),
[backend setup](backend/README.md), [Sprint 2 plan](docs/sprint-2-plan.md),
and [Jazib's lab commands and viva guide](docs/viva/jazib-sprint-2.md).

If the build reports missing production sources, use `make -C os-core test`
for the isolated checks and verify the production branch handoff before running
the full integration test. If the include file `nlohmann/json.hpp` is missing,
install the JSON headers shown above. A backend `SPAWN_FAILED` means you should
check the executable path and permissions. For `TIMEOUT`, check image size,
worker count and the configured deadline. For `CORE_PROTOCOL_ERROR`, confirm
the configured binary supports `--json` and reserve stdout for the result.

The authenticated API contract and runnable request examples are in
[docs/api.md](docs/api.md). Start the complete local stack and run its suites
through Compose:

```bash
bash scripts/start.sh
# Open http://localhost:8000
docker compose --profile test run --rm core-tests
docker compose --profile test run --rm api-tests
docker compose down
```

Compose runs PostgreSQL migrations before serving the frontend and API. Named
volumes preserve PostgreSQL data, uploads, and results across container
restarts. `docker compose down -v` deletes that development data. The default
signing key is for local development only; set a private `JWT_SECRET` before
deploying.

## Team

| Member | Contribution or planned handoff |
| --- | --- |
| M Jazib Saeed | Team lead, Sprint 1 Scrum Master, controller, grayscale, planning and delivery. [GitHub](https://github.com/Jazib347) |
| [Zohaib Ahmad](https://github.com/Zohaib-Ahmad707) | Image I/O, tiles, and review of Jazib’s work. |
| [Hassan Liaqat](https://github.com/Hassan-cloud173) | Queue and POSIX Pthreads pool. |
| [Muhammad Anas Chaudhry](https://github.com/anasdev-byte) | Sharpen, Sobel edge detection, and repeatable build evidence. |

## AI usage

OpenAI Codex implemented the final worker-count integration, regression tests,
benchmark, signup and batch preview changes, Codespaces startup and technical
notes using the authorized Hassan and Jazib connections. The publishing accounts
do not establish independent authorship or peer review.

OpenAI Codex assisted with the controller, grayscale, isolated and integration test code, proposal, sprint documents, local validation, and GitHub administration. Codex also assisted with the Sprint 2 JSON interface, backend runner, tests, and integration documentation. Teammate authorship and peer approval remain with the contributors.
OpenAI Codex assisted Muhammad Anas Chaudhry with the Sprint 3 batch flow,
owner-checked ZIP export, Compose setup, CI integration, tests, and documentation.

## Licence

Pending team decision.

## Sprint 3 photo editor

Serve `frontend/` as static files at the same origin as the API. The editor uses the signed-in user's upload ID, sends one `POST /jobs` per processing attempt, and fetches the protected PNG using the returned job ID. See the [six-minute demo and verification guide](docs/sprint-3-demo.md) for route handoffs, launch instructions, checks and release dependencies.

M Jazib Saeed used OpenAI Codex to implement the editor, write and run its checks, and prepare the GitHub handoff. Peer review and team release verification are tracked separately in the Sprint 3 pull requests.

The Batch page uploads several images and processes at most two jobs at once.
It counts only confirmed job responses and retries failed items without
resubmitting completed ones. The Gallery ZIP action calls the owner-checked
`POST /exports/zip` endpoint, which validates the full selection before
returning a safe archive. Compose CI starts the real app, exercises a C++ job,
restarts the API, and verifies that the database and private files remain
available.

Pull requests run the core and full Compose checks. The Linux core workflow
also runs `make -C os-core test-integration` with the JSON headers and Pillow
installed; a nonzero test command fails its job. Pushing the `v1.0` tag runs
both the production core integration checks and the Compose smoke, restart,
API and core tests. This repository configures reproducible build and test
workflows; it does not configure a public deployment. See the [Sprint 4 final
handoff](docs/sprint-4-final.md) for the exact coverage and remaining release
steps.
