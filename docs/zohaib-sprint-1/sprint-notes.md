# Sprint 1 team updates

## Stand-up draft 1

- **Completed** — Z1 passed its image suite with PNG and JPEG fixtures, RGB validation and the tiny PNG round-trip. Z2 passed with complete pixel coverage, including the 7×5 case with tile size 3.
- **Next** — Share the image and tile interfaces with Jazib and walk through the validation cases with Hassan.
- **Blockers** — The team Linux and Docker checks for these new branches still need a suitable runner.

## Stand-up draft 2

- **Completed** — Added and tested Z3. The decoded RGB results matched across different tile sizes and one versus four workers. All three suites also passed Windows AddressSanitizer, and a sample blurred PNG is available.
- **Next** — Review the three story branches with Hassan. Combine with the team delivery branch and run the production CLI and sanitizers on Linux.
- **Blockers** — The team branches inspected lacked the Pthreads pool implementation and the production sharpen and Sobel sources. The Windows workspace has no working Docker runtime.

## Retrospective

The team already had shared headers on a feature branch while `main` only
had a Git ignore file. Finding and comparing those headers early would
have avoided changing the first image implementation's types and paths.

## Remaining checklist

- [ ] Read and explain the image indexing, tile coverage and corner blur examples.
- [ ] Review the three issue branches and open the pull requests using the drafts.
- [ ] Request Hassan's GitHub review and agree with Jazib on integration order.
- [ ] Run the production CLI and pool tests when the missing teammate sources are ready.
- [ ] Run Linux ASan, LeakSanitizer, UBSan and the team Docker builds.
- [ ] Share the deterministic fixture header and demo instructions with Anas.
- [ ] Record the final team integration results in the sprint delivery notes.
