# PixelForge

PixelForge is a proposed web service for student photographers and campus content teams to filter photo batches. Sprint 1 covers the standalone P9 Standard Linux core. Public URL, final demo video, and deployment results are pending later milestones.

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
cp .env.example .env
docker compose up --build --wait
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
| Zohaib Ahmad | Image I/O, tiles, and review of Jazib’s work. |
| Hassan Liaqat | Queue and POSIX Pthreads pool. |
| Muhammad Anas Chaudhry | Sharpen, Sobel edge detection, and repeatable build evidence. |

## AI usage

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
