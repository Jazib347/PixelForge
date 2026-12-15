# Sprint 2 retrospective

**Scrum Master:** Zohaib Ahmad. **Status:** Draft ahead of the Week 2 review.

The sprint goal is to take an authenticated image request through the C++ core and PostgreSQL and return a JSON response. Review progress in the [Sprint 2 milestone](https://github.com/Jazib347/PixelForge/milestone/2) and collect two updates per member in [Stand-ups, Sprint 2](https://github.com/Jazib347/PixelForge/issues/32).

## Planning record

| Owner | Issues | Planned points |
| --- | --- | ---: |
| Zohaib Ahmad | [Z4 account authentication](https://github.com/Jazib347/PixelForge/issues/29), [Z5 image uploads and loader checks](https://github.com/Jazib347/PixelForge/issues/30), [Z6 Scrum coordination](https://github.com/Jazib347/PixelForge/issues/31) | 5 + 5 + 3 |
| M Jazib Saeed | [J4 core JSON interface](https://github.com/Jazib347/PixelForge/issues/18), [J5 process runner](https://github.com/Jazib347/PixelForge/issues/19), [J6 integration and release](https://github.com/Jazib347/PixelForge/issues/17) | 5 + 5 + 3 |
| Hassan Liaqat | [H4 PostgreSQL schema](https://github.com/Jazib347/PixelForge/issues/20), [H5 job history](https://github.com/Jazib347/PixelForge/issues/21), [H6 completion metrics](https://github.com/Jazib347/PixelForge/issues/22) | See the issue estimates |
| Anas | Job submission and output handoff in the [integration plan](../sprint-2-plan.md) | Confirm issues and estimates during planning |

The authentication PR uses Hassan’s repository and GitHub branch. The upload API provides owner-scoped image lookup for Anas, and its storage setting matches Jazib’s core runner.

## Evidence recorded before the review

- [Authentication PR](https://github.com/Jazib347/PixelForge/pull/34) and [upload PR](https://github.com/Jazib347/PixelForge/pull/35) use the team’s PostgreSQL schema. The PostgreSQL-backed auth, upload, and persistence suites passed all 13 local tests.
- [Loader PR](https://github.com/Jazib347/PixelForge/pull/33) passed the image I/O regression suite and an address and undefined-behavior sanitizer run with leak detection disabled in the execution environment.
- The isolated C++ JSON and CLI suites passed locally. Jazib’s Python runner suite passed 11 tests, with the production-binary test skipped. The runner branch’s production build still requires the team modules listed by `make -C os-core check-team`.

## Week 2 review

Record the review date, attendees, actual acceptance results, and any unfinished stories within one day of the review. Verify the two stand-up updates per member, reviewer approval and CI, the joined Docker demo, and the v0.2 release decision.

**Proposed improvement for the team to discuss:** Review the dependency order at sprint planning and identify the PRs that must land before the shared Docker demo. Record the agreed improvement and its owner after the review.

OpenAI Codex assisted with the implementation, verification, and preparation of this record.
