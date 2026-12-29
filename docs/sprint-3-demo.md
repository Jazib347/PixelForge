# Sprint 3 editor and six-minute lab demo

M Jazib Saeed owns image and effect selection (#40), the processed preview (#39), and editor navigation and release preparation (#37).
Muhammad Anas Chaudhry owns batch processing (#50), selected-result ZIP export (#51), and Compose/CI integration (#52).

## Run the editor

From the repository root, start the full Compose stack:

```sh
cp .env.example .env
docker compose up --build --wait
```

Open http://127.0.0.1:8000/ and sign in with a registered account. Compose runs database migrations before the app becomes healthy and serves the frontend and API on one origin.

## Screen handoffs

| Owner | Connection | Expected behavior |
| --- | --- | --- |
| Zohaib | Upload at `#/upload` | The fallback form sends the file to `POST /images`. A replacement screen calls `selectImage({id, name, blob})` with the returned positive image ID and original PNG or JPEG. |
| Jazib | Editor at `#/editor` | Select an effect, then process it. The page sends one authenticated `POST /jobs` with the image ID, effect, four threads and tile size 64. Edge detection uses `sobel`. |
| Hassan | `GET /jobs/{job_id}/result` in [PR #44](https://github.com/Jazib347/PixelForge/pull/44) | Fetch the private PNG with the same bearer token. Use the returned job ID. Retrying the download reuses that ID. |
| Anas | Batch at `#/batch` | Upload several PNG/JPEG files, choose one filter, and process at most two jobs at a time. Each row moves through pending, running, completed or failed from real request outcomes. Retry failed rows without resubmitting successful jobs. |
| Anas and Hassan | Gallery at `#/gallery`; ZIP export | Select completed jobs in the private gallery. The workspace ZIP action posts those IDs to `/exports/zip`; the API rechecks ownership and completion before returning a ZIP with unique job-based names. |

The editor aborts obsolete requests when the filter changes or the user leaves. Each response also checks that its request still owns the preview before changing the page. Returning to the editor reloads the selected job's result. The selected image and filter survive refresh in the same tab when browser storage allows. Signing out or receiving an active 401 response clears them.

## Six-minute demonstration

| Clock | Presenter | Show and explain |
| --- | --- | --- |
| 0:00–0:45 | Zohaib | Start the reviewed stack with `docker compose up`. Open the app in a fresh browser, sign in, and select a color photo. |
| 0:45–1:30 | Zohaib → Jazib | Upload the photo. Show its original preview. Point out that processing stays disabled until an effect is selected. |
| 1:30–2:40 | Jazib | Choose grayscale. In the browser Network panel, show one jobs POST and the protected PNG GET. Compare the two images. Avoid displaying the bearer token. |
| 2:40–3:25 | Jazib | Switch quickly between two effects and show that only the current result appears. Narrow the window to phone width. Refresh and show the restored editor. |
| 3:25–4:30 | Anas | Open Batch, select the agreed inputs and start a real batch. Check each item's outcome and return to the editor. |
| 4:30–5:25 | Hassan | Reopen saved results in Gallery. Download the ZIP and open it to verify the expected images. |
| 5:25–6:00 | Team | Show the reviewed commit, green CI and the verified v0.3 tag build. Record failures against the owning story before another rehearsal. |

## Verification record

Run the editor unit tests and the standalone browser check from the repository root:

```sh
node --test frontend/tests/*.test.mjs
python -m pip install Pillow
python frontend/tests/browser_check.py --browser /path/to/google-chrome --core /path/to/pixelforge --gallery-dir backend/app/gallery
```

The browser fixture accepts test credentials on loopback and enforces a bearer token on upload, submit and result requests. With `--core`, it runs the compiled CLI on the uploaded bytes. For each of the four effects it separately processes the known source and compares decoded browser pixels to that reference. The batch state tests cover the two-job concurrency cap, controlled failure and retry-only-failed behavior. Compose CI starts a real job, restarts the API, and checks persistent history, uploads and ZIP output.

| Check | Observed on Jazib's branch |
| --- | --- |
| Two uploads and all four effects | Passed in WebKit. The selected IDs matched the submitted requests. Every displayed result matched a direct C++ run pixel-for-pixel. |
| Request and error handling | A double click produced one job. Failed PNG retrieval retried the GET only. A late result could not replace the new filter. A 404 returned to upload and a 401 cleared the session. |
| Navigation and screen width | Desktop previews aligned side by side at 1000 px and stacked at 375 px. Batch and Gallery navigation returned to the prior editor result. With PR #47’s gallery assets, the already signed-in user reopened a saved thumbnail in its full-size dialog. Reload preserved the chosen image and effect. |
| Production engine | The C++ JSON suite passed using the real grayscale, blur, sharpen and Sobel implementations at 1, 2, 4 and 8 threads. One deliberately injected worker-failure test is fixture-only. |
| Full stack and release | The Compose stack and CI path are wired for PostgreSQL, the compiled core, persistent uploads/results, batch and ZIP. A clean-start run, full CI result and release-tag build require GitHub Actions and team review. |

After team integration, run the timed demo twice, including a fresh sign-in and restart. Track elapsed time and failures in #37. Merge through approved pull requests after CI and Docker pass. The final Sprint 4 workflow also runs on `v1.0`; tag the reviewed main commit only after approval, inspect that tag's CI run, then share its release link with Hassan.
