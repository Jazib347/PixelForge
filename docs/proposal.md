# PixelForge

**P9 Standard · A parallel image processing service**

Operating Systems Lab (CC323L), Section V17 · Instructor Haroon Waheed

## Team

| Member | Student ID |
| --- | --- |
| M Jazib Saeed · Team Leader and Sprint 1 Scrum Master | F2024266202 |
| Zohaib Ahmad | F2024266245 |
| Hassan Liaqat | F2024266227 |
| Muhammad Anas Chaudhry | F2024266443 |

GitHub: [Jazib347](https://github.com/Jazib347). The other profiles and the team number are pending confirmation.

## Problem and users

Student photographers and campus content teams often apply the same filter to many images and need to know which files succeeded. PixelForge will give them a browser workflow for uploads, previews, batch progress, a private gallery, and ZIP export. The planned demonstration pairs that workflow with measured tile-processing speedup at 1, 2, 4, and 8 threads on the deployment server. Comparison with the other P9 team awaits their design.

## OS core design

The Linux C++17 controller loads an image into an owned row-major RGB buffer and discards alpha. It allocates a separate destination, splits the image into non-overlapping half-open tiles, and enqueues a task for each tile. Four filters are planned: integer grayscale, 3×3 box blur, 3×3 sharpen, and Sobel. Neighborhood filters read the shared immutable source and clamp at image edges. Each worker owns its destination tile.

A fixed POSIX Pthreads pool uses `pthread_create`, `pthread_join`, a queue mutex, and condition variables. Dequeue and active-count increment occur under one lock. Workers run filters outside that lock. The controller waits for both the queue and active count to reach zero. Shutdown drains and joins. An exception from a task is reported after the batch settles and prevents saving. Argument, decoding, and write failures result in a nonzero exit and a diagnostic on stderr.

<!-- pagebreak -->

## Five architecture layers

| Layer | Component and rationale |
| --- | --- |
| 1. Client | Browser over HTTPS for ordinary devices and shareable access. |
| 2. Presentation | React for reusable upload, preview, progress, and gallery screens. |
| 3. Application | FastAPI for request validation, job orchestration, and subprocess management. |
| 4. Data | PostgreSQL for related users, jobs, and image metadata. Image files sit in a private volume. |
| 5. OS processing | Linux C++17, GNU Make, and Pthreads for explicit worker lifecycle and a reproducible build. |

```text
Browser → Linux VM: React → FastAPI
                            ├──→ PostgreSQL + private image files
                            └──→ C++ / Pthreads core
```

The browser calls the API through the React UI. The API reads and writes job metadata and launches one core child per image. Later sprints will pass a versioned JSON request to stdin and read the result from stdout. Pipes and process exit status give the backend a clear lifecycle, with a timeout and a reap step. The [D1 architecture contract](architecture.md#d1-backend-to-core-contract) defines requests, replies, and errors.

## Stack and hosting

Docker Compose will start the web stack locally and on a Linux VM. DigitalOcean Droplets are a candidate because they provide Linux VMs and control over the resources used for the speedup experiment. The official setup and pricing documentation were checked. Provider approval, instance capacity, budget, and a public URL are pending. Sprint 1 uses a small core container. GitHub Actions runs Linux tests on pull requests. [Docker Compose](https://docs.docker.com/compose/) · [Droplet setup](https://docs.digitalocean.com/products/droplets/getting-started/recommended-droplet-setup/) · [Droplet billing](https://docs.digitalocean.com/products/droplets/details/pricing/)

## Risks and fallback

- **Races and tile seams.** Compare decoded results across worker counts and tile sizes, test boundary pixels, and run memory checks. A single-worker run isolates scheduling from filter defects.
- **Child process or host failure.** Enforce deadlines, reap failed children, and return stable error codes. Keep a local Compose demo and record the live deployment when it exists.

## Sprint 1 delivery

Demonstrate the standalone core with real workers, decoded correctness, failure handling, timing, memory evidence, and a green Linux build. See the [Sprint 1 plan](sprint-1-plan.md) and [GitHub milestone](https://github.com/Jazib347/PixelForge/milestone/1). The handbook’s P9 entry and D1/D2 rubrics govern deliverables. Stack choices and module interfaces are proposals pending team agreement.
