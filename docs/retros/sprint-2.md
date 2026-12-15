# Sprint 2 retrospective

**Scrum Master:** Zohaib Ahmad. **Status:** Draft ahead of the Week 2 review.

The sprint goal is to take an authenticated image request through the C++ core and PostgreSQL and return a JSON response. Review progress in the [Sprint 2 milestone](https://github.com/Jazib347/PixelForge/milestone/2) and collect two updates per member in [Stand-ups, Sprint 2](https://github.com/Jazib347/PixelForge/issues/32).

## Planning record

| Owner | Issues | Planned points |
| --- | --- | ---: |
| Zohaib Ahmad | [Z4 account authentication](https://github.com/Jazib347/PixelForge/issues/29), [Z5 image uploads and loader checks](https://github.com/Jazib347/PixelForge/issues/30), [Z6 Scrum coordination](https://github.com/Jazib347/PixelForge/issues/31) | 5 + 5 + 3 |
| M Jazib Saeed | [J4 core JSON interface](https://github.com/Jazib347/PixelForge/issues/18), [J5 process runner](https://github.com/Jazib347/PixelForge/issues/19), [J6 integration and release](https://github.com/Jazib347/PixelForge/issues/17) | 5 + 5 + 3 |
| Hassan Liaqat | [H4 PostgreSQL schema](https://github.com/Jazib347/PixelForge/issues/20), [H5 job history](https://github.com/Jazib347/PixelForge/issues/21), [H6 completion metrics](https://github.com/Jazib347/PixelForge/issues/22) | 5 + 5 + 3 |
| Anas | Job submission and output handoff in the [integration plan](../sprint-2-plan.md) | Awaiting issue links and estimates |

The nine linked stories account for 39 of the 52 planned points. The upload API provides an owner-scoped image lookup for Anas. The API and Jazib’s runner share the same input directory through `PIXELFORGE_INPUT_ROOT`.

## Evidence recorded before the review

- [Authentication PR](https://github.com/Jazib347/PixelForge/pull/34) and [upload PR](https://github.com/Jazib347/PixelForge/pull/35) use the team’s PostgreSQL schema. All 13 local auth, upload and persistence tests passed. [PostgreSQL CI](https://github.com/Jazib347/PixelForge/actions/runs/49552833822/job/152571411741) also passed.
- [Loader PR](https://github.com/Jazib347/PixelForge/pull/33) passed the [image I/O regression suite](https://github.com/Jazib347/PixelForge/actions/runs/49553262212/job/152572943035). The local address and undefined-behavior sanitizers passed with leak detection disabled.
- Concurrent attempts to register the same email returned 201 and 409. Two concurrent uploads with the same filename produced separate files for each tested format. After an owner-scoped lookup, the C++ loader decoded all four uploads as 13 × 7 RGB images. A corrupt PNG returned 400.
- Zohaib posted [the authentication update](https://github.com/Jazib347/PixelForge/issues/32#issuecomment-7736917925) and [the integration update](https://github.com/Jazib347/PixelForge/issues/32#issuecomment-7736968376). Check the thread at review time for each teammate’s two updates.
- The [isolated Docker checks](https://github.com/Jazib347/PixelForge/actions/runs/49553357542/job/152573284840) passed. The isolated C++ JSON and CLI suites passed locally. Jazib’s Python runner suite passed 11 tests, with the production-binary test skipped. The runner branch’s production build still requires the team modules listed by `make -C os-core check-team`.

## Week 2 review

Record the review date, attendees, actual acceptance results, and any unfinished stories within one day of the review. Verify the two stand-up updates per member, reviewer approval and CI, the joined Docker demo, and the v0.2 release decision.

**Proposed improvement for the team to discuss:** Review the dependency order at sprint planning and identify the PRs that must land before the shared Docker demo. Record the agreed improvement and its owner after the review.

OpenAI Codex assisted with the implementation, verification, and preparation of this record.
