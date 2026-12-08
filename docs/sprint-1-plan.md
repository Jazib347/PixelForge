# PixelForge Sprint 1 plan

**Goal** — At the Week 1 lab, demonstrate a Linux C++17 command that loads an image, splits it into tiles, processes grayscale, blur, sharpen, and Sobel on a real Pthreads pool, and saves after successful completion. Show errors, a reproducible Docker build, test and memory evidence, and an automated Linux build.

M Jazib Saeed (F2024266202) is team leader and Sprint 1 Scrum Master for CC323L, V17, with instructor Haroon Waheed. His assigned total is 13 points. Zohaib reviews Jazib. Jazib reviews Anas. Confirm review assignments for Zohaib and Hassan with the team.

## Backlog

J1–J3 are Jazib’s assignment. The matching team proposal gives the roster and broad roles. The other member worksheets and agreed issue list were unavailable. Entries P1–P9 below propose scope and estimates for team confirmation. Names in the handoff rows reflect the assignment’s named handoffs. The third neighborhood filter’s owner and Anas’s two specific filters are open.

| ID | Scope | Story | Owner or handoff | Points | Acceptance |
| --- | --- | --- | --- | ---: | --- |
| J1 | Sprint 1 | Run an image job from the terminal | Jazib | 5 | Help, four filters, positive integer threads/tile size, readable argument and runtime errors. Real load → allocate → tile → submit → wait → save. No successful output on worker failure. Timing covers dispatch and wait; tests cover success and failures. |
| J2 | Sprint 1 | Produce a grayscale version of an image | Jazib | 3 | Integer reference values 0/255/77/149/29 with equal channels. Immutable input, untouched outside tile, partial and odd dimensions, and identical decoded output across worker counts and tile sizes. |
| J3 | Sprint 1 | Plan and integrate a reproducible core delivery | Jazib | 5 | Two-page P9 proposal, five layers and D1 contract, 12+ stories and reviews, board/milestone/stand-up tracking, real integration and evidence, six-minute demo, retrospective and reviewed v0.1 gate. |
| P1 | Proposed Sprint 1 | Open and save supported photos | Zohaib, handoff | 5 | Decode into packed RGB with alpha policy; save lossless PNG; report bad input and failed writes. |
| P2 | Proposed Sprint 1 | Create full image coverage from tiles | Zohaib, handoff | 3 | In-bounds half-open tiles, no overlap or omissions, partial edges on odd dimensions. |
| P3 | Proposed Sprint 1 | Process tile jobs on a fixed worker pool | Hassan, handoff | 8 | Real Pthreads overlap; queue and active state stay consistent; wait settles tasks, rethrows first failure, and permits pool reuse; shutdown drains and joins. |
| P4 | Proposed Sprint 1 | Apply blur, sharpen, and Sobel | Anas (two filters), remaining owner open | 8 | Verify the three kernels, saturation/rounding, image-edge clamping, and seam-free decoded output. Split story and estimate after ownership is confirmed. |
| P5 | Proposed Sprint 1 | Reproduce builds and verify worker memory | Anas, build evidence handoff | 5 | Linux build and Docker commands work; PR check runs; publish genuine test and memory output. |
| P6 | Proposed later | Sign in and manage a private gallery | Open | 5 | A signed-in user can view only their own results, with an empty state and persistence after restart. |
| P7 | Proposed later | Upload photos and preview filters | Open | 5 | Validate supported formats and limits; present four choices and show filtered preview. |
| P8 | Proposed later | Run batches and download results | Open | 8 | Track queued/running/completed/failed status per image; ZIP includes successfully completed files with distinct names. |
| P9 | Proposed later | Launch the web stack and measure speedup | Open | 8 | API validates child JSON and handles malformed output, exit and timeout; Compose starts integrated services; public HTTPS and actual 1/2/4/8-thread server results demonstrated. |

## Dependencies and sequence

| Checkpoint | Planned work |
| --- | --- |
| Day 1 | Confirm image, tile, pool, filter, error and Docker interfaces. Open planning items and agree review/access assignments. |
| Days 2–3 | Implement and test grayscale and the first CLI path. Publish proposal and backlog. |
| Days 4–5 | Connect teammate production code, run regression builds, review Anas’s changes, and send Jazib’s work to Zohaib. |
| Week 1 lab | Demo the working core, real threads and recorded diagnostics, tests, timing and memory evidence. |
| Within one day after review | Record actual retrospective feedback and select one Sprint 2 improvement. |

Use the [architecture interfaces](architecture.md#proposed-module-handoff) as discussion starting points. J2 can run in isolation while Zohaib’s types and tiling are finalized. J1 needs J2 and all teammate handoffs for a real pipeline. J3 integration and v0.1 require those modules and all checks. For stacked PRs, compare each child to the branch containing its prerequisite, then retarget after the parent merges.

## Definition of Done and delivery checklist

- [ ] Confirm team interfaces and filter/CI ownership, and link verified teammate PRs.
- [ ] Publish the proposal, Sprint 1 milestone and planning backlog. Use project statuses Backlog, In progress, In review, and Done where available.
- [ ] Maintain a pinned “Stand-ups, Sprint 1” issue and add two truthful checkpoint updates during the sprint. Each entry covers completed work, next work, and blockers.
- [ ] Build and exercise all four filters with teammate I/O, tiling, and Pthreads, in Linux and the core Docker environment.
- [ ] Verify deterministic decoded pixels, pool behavior, failure handling, memory evidence, and a local timing baseline. Store commands and observed results in [verification](sprint-1-validation.md).
- [ ] Send PRs for substantive review. Use actual issue IDs, AI disclosure, test results, and closing references. Jazib reviews Anas; Zohaib reviews Jazib.
- [ ] Require teammate approval and green checks before merging. Until repository rules have been verified, enforce the same rule manually. A passing isolated check must be accompanied by reviewed integrated evidence before release.
- [ ] Rehearse from the [demo script](sprint-1-demo.md), demo the core in the lab, and record the [retro](retros/sprint-1.md) within one day of review.
- [ ] Tag v0.1 only on the approved integrated commit with successful Linux build, tests, Docker, memory, and review evidence.

## GitHub organization and access

[Sprint 1 milestone](https://github.com/Jazib347/PixelForge/milestone/1) · [GitHub Project](https://github.com/users/Jazib347/projects/1) · [Pinned stand-up](https://github.com/Jazib347/PixelForge/issues/4) · [J1](https://github.com/Jazib347/PixelForge/issues/1) · [J2](https://github.com/Jazib347/PixelForge/issues/2) · [J3](https://github.com/Jazib347/PixelForge/issues/3)

The handbook calls for a private organization repository during the semester with the instructor added as a member. Confirm organization ownership and each actual GitHub identity before transfer or invitation. Proposed minimum roles are team members with write access and instructor with read visibility. Confirm the intended organization and repository roles before sending invitations. Keep member branches and commit attribution intact.

Use a pull request with one genuine approving teammate review and a required Linux status check on main where supported. Once available, add a required production integration check. Exact repository feature or policy restrictions and the actual milestone/board links belong in the [verification record](sprint-1-validation.md).
