# Sprint 2 integration plan

PixelForge targets v0.2 after the four team members' Sprint 2 pull requests are reviewed, merged, and green. The current integration uses the Sprint 1 controller change and delivery branch from [#6](https://github.com/Jazib347/PixelForge/pull/6) and [#7](https://github.com/Jazib347/PixelForge/pull/7). Keep the Sprint 2 pull requests stacked until their dependencies can be retargeted to the merged base.

| Assigned story | Points | Integration scope |
| --- | ---: | --- |
| [J4](https://github.com/Jazib347/PixelForge/issues/18) | 5 | Add the `--json` entry point, validate the wire request, and report measured processing and completed tiles. |
| [J5](https://github.com/Jazib347/PixelForge/issues/19) | 5 | Run the configured binary, handle process and protocol failures, and verify and publish the PNG. |
| [J6](https://github.com/Jazib347/PixelForge/issues/17) | 3 | Document the handoffs, verify the joined system, and coordinate the release gate. |
| A4 | 5 | Add authenticated `POST /jobs`, validate the owned image and settings, call the core runner, and persist terminal status. |
| A5 | 3 | Publish C++ output through a same-directory temporary file and atomic rename; preserve prior output on failure. |
| A6 | 5 | Document auth/upload/job/history requests and add PostgreSQL plus real-core integration coverage. |

## API and storage handoffs

| Component | Required integration behavior |
| --- | --- |
| Authentication | `POST /auth/register` and `POST /auth/login` establish the user and issue a bearer token. The upload and both read and write job routes require it. |
| Zohaib's upload path | `POST /images` accepts the validated upload and returns its ID. The job handler resolves that ID and the authenticated owner to the server path under `PIXELFORGE_INPUT_ROOT`. |
| Anas's job API and output | `POST /jobs` accepts `image_id`, `filter`, `threads`, and `tile_size`. The job service allocates a unique `.png` filename under `PIXELFORGE_OUTPUT_ROOT` and passes both paths into `ProcessingRequest`. `GET /jobs` and `GET /jobs/{id}` return the caller's persisted jobs. |
| Hassan's PostgreSQL layer | Persist success only after the runner has verified and published the PNG. Persist the job/image reference, state, authorized output identifier and processing stats using the agreed schema. A controlled runner failure may be stored as a failed job. If persistence fails after file publication, reconcile the file before retrying. |

Use [backend setup](../backend/README.md) for startup configuration and [the JSON contract](architecture.md#sprint-2-backend-to-core-contract) for the C++ request and result fields.

## Acceptance run on the joined branches

1. Build the C++ engine with its production modules and run `make -C os-core test-integration`. Run the Python integration test with `PIXELFORGE_TEST_PRODUCTION_BINARY` pointed at the production binary.
2. Using the team's API and PostgreSQL configuration, register and log in. Confirm successful bearer-authenticated upload and confirm that an unauthenticated upload/job request is rejected.
3. Submit a known RGB PNG by image ID for grayscale with a small tile size. Verify the real binary was invoked and that a PNG was published with the expected dimensions and grayscale pixels. Check that the total equals the number of tiles that cover the image and that all tiles completed.
4. Compare the status, output identifier, timing, and tile counts returned by the API with the PostgreSQL row. Check both job read endpoints and verify another user cannot read that job.
5. Try a failed job and check the returned failure, the absence of a success row, and the absence of a published output.
6. Confirm review, merge, CI and team verification for all four assignments before tagging v0.2.

## Current dependency status

The Sprint 1 delivery branch still needs the production sources integrated. This feature branch supplies sharpen and Sobel; the image codec, tiler, blur, and Pthreads sources remain teammate handoffs. The authenticated upload and PostgreSQL modules are also on separate branches. The new job route depends on those modules and the core runner, so run the acceptance flow after the team integrates those pull requests.

OpenAI Codex assisted with the J4–J6 code, tests, documentation, and GitHub updates. Review and acceptance evidence come from the actual build and team process.

Anas's A4–A6 issue numbers are pending creation in GitHub. The current feature
branch adds the job service and route, the C++ output publisher, and API/e2e
validation scaffolding. The route expects the authenticated upload and
PostgreSQL handoffs above; the e2e check awaits those dependencies and the
production core sources.
