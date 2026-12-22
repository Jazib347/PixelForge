# Sprint 3 planning and Week 3 review

Hassan Liaqat is Scrum Master and gallery owner. Jazib Saeed is team lead. The sprint target is a browser workflow from sign-in through processing to private history and ZIP export. Hassan owns 13 of the team's 52 planned points.

[Sprint 3 milestone](https://github.com/Jazib347/PixelForge/milestone/3) · [Pinned stand-ups](https://github.com/Jazib347/PixelForge/issues/38)

| Story | Points | Acceptance evidence |
| --- | ---: | --- |
| [H7 · Reopen previous results](https://github.com/Jazib347/PixelForge/issues/41) | 5 | New account, mixed history, completed-only selection, phone and desktop layouts, refresh after API restart |
| [H8 · Serve images to their owner](https://github.com/Jazib347/PixelForge/issues/42) | 5 | Owner gets decodable PNG, unauthenticated request gets 401, foreign/failed/absent jobs get 404 |
| [H9 · Coordinate Sprint 3 and review](https://github.com/Jazib347/PixelForge/issues/43) | 3 | Two updates per teammate, rehearsal, actual acceptance decisions, carryover reasons, retrospective and release evidence |

## Dependencies checked at planning

The Sprint 2 retrospective proposed checking merge order before the joined Docker demo. On 22 December Hassan traced the job list to #27, the authenticated application to #34 and #35, and the job writer and output-root setting to Anas’s feat/anas-sprint-2-delivery branch. H8 branches from #35. H7 branches from H8. Jazib’s editor (#39) can use the result route once H8 is integrated. The ZIP handler needs the same result volume and owner lookup. Confirm the joined branch contains all of these before running the lab workflow.

## Browser and API handoff

| Consumer | Contract |
| --- | --- |
| Jazib, editor and navigation | Link to /gallery/. GET /jobs?limit=13&offset=0 returns an array ordered newest first. The gallery uses id, filter, status and created_at. Fetch GET /jobs/{id}/result with the bearer token and display the PNG response. |
| Anas, ZIP | Listen for the pixelforge:selection window event and read event.detail.jobIds, or call window.PixelForgeGallery.getSelectedJobIds() on the gallery page. The array contains completed job IDs. Recheck every ID on the server with backend.app.services.results.open_owned_result(owner_id, job_id) and close each stream. Configure the same PIXELFORGE_OUTPUT_ROOT in writer and reader. |
| Zohaib, browser session | The standalone gallery uses POST /auth/login and the sessionStorage key pixelforge.access_token. On a 401 or the pixelforge:signout window event it clears selection, thumbnails, and the token. Confirm this handoff when integrating the shared session client. |

## Evidence before the review

On 22 December the [gallery PR](https://github.com/Jazib347/PixelForge/pull/47) passed 15 local API/database tests and two Chromium tests against a real API and PostgreSQL. Both widths (390 and 1280 pixels) reopened the saved image after an API restart. The tests also exercised mixed history, pagination, completed-only selection, loading, history failure, retry and session expiry. The [result PR](https://github.com/Jazib347/PixelForge/pull/44) passed its GitHub PostgreSQL and isolated Linux checks. Jazib’s [editor client](https://github.com/Jazib347/PixelForge/pull/46) requests the same protected route. Anas has been asked to review.

Hassan checked the thread during [planning](https://github.com/Jazib347/PixelForge/issues/38#issuecomment-7949117958) and after [browser verification](https://github.com/Jazib347/PixelForge/issues/38#issuecomment-7949311087). At the second check the counts were Hassan 2, Jazib 1, Zohaib 0 and Anas 0. The thread requests outstanding first-person updates. Zohaib’s four open PRs were Sprint 2 work already reviewed by Hassan. A Sprint 3 review from Hassan is pending a submission from Zohaib.

## Six-minute rehearsal agenda

| Elapsed time | Demonstration |
| --- | --- |
| 0:00–1:00 | Hassan opens the review. Jazib identifies the candidate commit and starts the joined stack with docker compose up. |
| 1:00–3:00 | Sign in, upload, preview a filter, and process a batch through the C++ engine and PostgreSQL. |
| 3:00–4:30 | Hassan refreshes the gallery and opens a saved result. Use a second account to request that result directly. Explain that the server must check ownership on every request because clients can submit arbitrary job IDs. |
| 4:30–6:00 | Anas demonstrates ZIP selection and download. Jazib shows the reviewed v0.3 release and successful tag build. |
| Following two minutes | Questions from the lab audience. |

## Review outcome

The rehearsal, Week 3 review and release confirmation are pending. Within one day of the review Hassan will record its date and participants, accepted story IDs and actual points, one lesson and one agreed change with an owner. For each unfinished story record the specific blocker and move it to Backlog. Check two substantive updates per member in #38. Link the reviewed release, tag build and joined Docker run after verification with Jazib.
