# PixelForge

PixelForge is a proposed web service for student photographers and campus content teams to filter photo batches. Sprint 1 covers the standalone P9 Standard Linux core. Public URL, final demo video, and deployment results are pending later milestones.

## Sprint 1

The C++17 controller validates the requested filter and settings, loads an RGB image, creates a separate destination, and submits one task per half-open tile. Worker tasks borrow the read-only source and each owns its destination tile. The controller waits for queued and active work to reach zero before writing and reporting the measured processing interval. See the [proposal PDF](docs/proposal.pdf), [architecture](docs/architecture.md), [sprint plan](docs/sprint-1-plan.md), and [verification record](docs/sprint-1-validation.md).

### Build and test

Run the isolated checks on Linux with GNU Make and G++:

```bash
make -C os-core test
make -C os-core test-asan
docker build --target isolated -t pixelforge-core-test os-core
docker run --rm pixelforge-core-test
```

The isolated CLI test links test-only doubles. The production target needs Zohaib’s decoder, writer and tiler, Hassan’s Pthreads pool, and the three neighborhood filters. When those are integrated, run:

```bash
make -C os-core
make -C os-core test-integration
./os-core/pixelforge --input /tmp/input.png --output /tmp/result.png --filter grayscale --threads 4 --tile-size 64
docker build --target production -t pixelforge-core os-core
```

The Makefile reports absent production sources. It uses default handoff paths in `TEAM_SOURCES`. Override that variable on the command line if teammates use different source paths, or reconcile the Makefile with their delivered build.

## Team

| Member | Contribution or planned handoff |
| --- | --- |
| M Jazib Saeed | Team lead, Sprint 1 Scrum Master, controller, grayscale, planning and delivery. [GitHub](https://github.com/Jazib347) |
| Zohaib Ahmad | Image I/O, tiles, and review of Jazib’s work. |
| Hassan Liaqat | Queue and POSIX Pthreads pool. |
| Muhammad Anas Chaudhry | Two neighborhood filters and build evidence, with exact filter ownership to confirm. |

## AI usage

OpenAI Codex assisted with the controller, grayscale, isolated and integration test code, proposal, sprint documents, local validation, and GitHub administration. Teammate authorship and peer approval remain with the contributors.

## Licence

Pending team decision.
