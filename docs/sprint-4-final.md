# Sprint 4 final integration and verification handoff

## Review starting point

The Sprint 3 combined branch is `feat/50-batch-export-compose` at
`dd7741cd4969c635dcfea2b716d4cd8543a938a2`. Its integration review is
[PR #53](https://github.com/Jazib347/PixelForge/pull/53), tracking stories
#50, #51 and #52. The A11/A12 follow-up is tracked in
[issue #54](https://github.com/Jazib347/PixelForge/issues/54) and is proposed
on a separate branch based on the combined branch.

Before this follow-up, the browser batch already limited concurrent jobs to
two and retried failed items. The parallel filter test already used an odd
7x5 image and compared sharpen and Sobel output with a one-worker result.
The ZIP service already opened and checked every selected owner's completed
result before constructing a response. This follow-up makes the batch retry
case explicit with three images and checks that the filter test preserves the
odd dimensions for one and four workers.

## CI coverage

Both workflows keep their `pull_request` triggers. `.github/workflows/linux-core.yml`
also runs on `v0.1` and `v1.0` tags. It installs `nlohmann-json3-dev` and
`python3-pil`, runs isolated tests, runs the production
`make -C os-core test-integration` suite, then runs the sanitizer suite.
The integration target builds the production core, checks the CLI and pool
contract, compares sharpen and edge detection across worker counts and tile
sizes, and exercises JSON mode with real image files.

`.github/workflows/api-e2e.yml` keeps pull request checks and main pushes, and
also runs for the `v1.0` tag. It starts the Compose app, submits a real image
through the C++ core, restarts the app and checks persistence and ZIP export,
then runs the isolated core and PostgreSQL-backed API suites. GitHub Actions
marks a job failed when any direct test command returns a nonzero exit status,
so failed tests block a green workflow result.

## Reproduce on Linux

From a clean checkout, install Docker Compose, Node.js 22 and the core's
integration dependencies (`g++`, `make`, `nlohmann-json3-dev`, `python3`, and
`python3-pil`). Set private `JWT_SECRET` and `POSTGRES_PASSWORD` values in a
local `.env` file, then run:

```sh
docker compose up --build --wait -d app
curl --fail http://127.0.0.1:8000/healthz
docker compose --profile test run --rm core-tests
docker compose --profile test run --rm api-tests
node --test frontend/tests/*.test.mjs
make -C os-core test-integration
docker compose down --volumes --remove-orphans
```

The GitHub integration workflow also performs a real upload/job/result check,
restarts the app and verifies stored history and ZIP output. To reproduce that
restart check locally, use the `exercise` and `verify-restart` commands shown
in `.github/workflows/api-e2e.yml`, passing a private temporary state file to
both commands and removing it afterward.

## Release and deployment status

The v1.0 workflows are configured but only produce evidence after GitHub runs
them for the reviewed commit or tag. No public deployment URL, authorised
Linux host, cross-network check, demo account or teammate access is recorded
here. Those results must be added after the team supplies and verifies the
deployment. Do not describe the app as publicly deployed until that check is
complete.

The Sprint 4 retrospective must record actual stand-up updates, points,
carryover and an improvement from the team. Those meeting facts are not
invented in this handoff.
