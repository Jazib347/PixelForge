# Sprint 1 verification

The workspace was empty at the start. The new private repository uses the authenticated personal account because no team organization was found. No teammate module or Anas pull request was available at checkout. Current production checks are gated on image I/O, tiling, the real pool, blur, sharpen, and Sobel.

## GitHub delivery

[J2 grayscale PR](https://github.com/Jazib347/PixelForge/pull/5) is based on `main`. [J1 controller PR](https://github.com/Jazib347/PixelForge/pull/6) is stacked on J2. [J3 delivery PR](https://github.com/Jazib347/PixelForge/pull/7) is stacked on J1. Retarget the child PRs after their prerequisites merge, and verify the checks on the updated bases. The new repository’s Git identity is M Jazib Saeed with the authenticated GitHub account’s no-reply email.

The private Sprint board has three numbered story issues with 5, 3, and 5 points, nine proposed draft items in Backlog, and the pinned coordination issue. J2 is In Review. J1 and J3 remain In Progress while waiting for production handoffs. [Sprint board](https://github.com/users/Jazib347/projects/1) · [Stand-ups](https://github.com/Jazib347/PixelForge/issues/4)

Both earlier PRs passed their Linux checks, including the sanitizer step. J2 ran the grayscale suite. J1 ran the grayscale suite and isolated controller tests. [J2 Actions](https://github.com/Jazib347/PixelForge/actions/runs/48035997752) · [J1 Actions](https://github.com/Jazib347/PixelForge/actions/runs/48035998996)

GitHub’s main-branch protection endpoint returned HTTP 403 with “Upgrade to GitHub Pro or make this repository public to enable this feature.” Keep the repository private per the handbook. Until protection is available, require at least one genuine approving teammate review and green applicable checks before merging to `main`. A v0.1 tag also requires the approved integrated core, production Docker, worker, determinism, and memory evidence. [GitHub branch protection documentation](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches)

## Build and test results

| Check | Command | Observed result |
| --- | --- | --- |
| Windows isolated build and tests | `make -C os-core test BUILD_DIR=build/windows CXXFLAGS="-O2 -g -Werror"` | Passed with portable MinGW-w64 GCC 16.2.0. Both the grayscale and isolated controller executables reported success. |
| Compile-check the production entry and integration test sources | `g++ -std=c++17 -Wall -Wextra -Wpedantic -Werror -Ios-core/include -fsyntax-only os-core/src/main.cpp os-core/tests/test_cli.cpp os-core/tests/test_pool_contract.cpp` | Passed on Windows. |
| Production build | `make -C os-core` | Blocked. Make reported missing `src/image.cpp src/tile.cpp src/thread_pool.cpp src/blur.cpp src/sharpen.cpp src/sobel.cpp`. |
| Linux tests and memory checks | `make -C os-core test` and `make -C os-core test-asan` | Passed on GitHub’s Ubuntu 24.04 runner at `006c708`. Both suites passed normally and with ASan/UBSan and leak detection enabled. [Linux test log](https://github.com/Jazib347/PixelForge/actions/runs/48035786304/job/147372075517) |
| Proposed core test container | `docker build --target isolated -t pixelforge-core-test os-core` and `docker run --rm pixelforge-core-test` | Passed on GitHub’s Ubuntu 24.04 runner at `006c708`. Container build ran both plain and sanitizer tests, and container execution reran the plain tests. [Docker test log](https://github.com/Jazib347/PixelForge/actions/runs/48035786304/job/147372076094) |
| Production Docker, decoded determinism, and real Pthreads | `docker build --target production -t pixelforge-core os-core` and `make -C os-core test-integration` | Blocked by production handoffs. |
| Local timing baseline | `./os-core/pixelforge --input /tmp/input.png --output /tmp/result.png --filter grayscale --threads 4 --tile-size 64` | Awaiting real production processing. An isolated test-double time would measure the wrong workload. |
| Proposal export | `docs/proposal.pdf` | Chrome headless PDF export. Verified exactly two A4 page objects in the PDF byte stream. |

Once the production build is available, use `make -C os-core test-integration BUILD_DIR=build/integration-asan CXXFLAGS="-O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer -fno-pie" LDFLAGS="-fsanitize=address,undefined -no-pie"` on Linux with `ASAN_OPTIONS=detect_leaks=1`. Record actual output and timing conditions: platform, image/format, tile size, worker count, and measured duration. The assignment reserves deployment-host 1/2/4/8-thread results for the final demo.

## Anas review handoff

Awaiting Anas’s actual branch or pull request. During review, locate the two owned filters and confirm the third owner. Check the exact kernel and integer behavior, image-edge clamping, independent tile writes, source immutability, known fixture outputs, seam tests and documented Linux/Docker evidence. Review each finding against source and request a concrete correction before approval if needed.
