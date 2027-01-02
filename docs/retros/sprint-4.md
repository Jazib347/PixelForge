# Sprint 4 technical retrospective

## What changed

The queue now reports accepted and successful work separately. The controller
drains tasks before reporting failure. The blur test links the queue, and
the 5 × 3 tiling case checks all 15 pixels. Private-result tests cover two
accounts and a failed job. Registration and removable batch previews complete
the first-use flow. The Codespaces startup script reuses its database credentials.

## What the measurements showed

The [benchmark](../benchmark.md) found identical pixels in 16 runs, but two
workers were slower than one on this test host. The old script averaged two
samples. The new script takes the middle of three sorted samples and records
all timings so the comparison can be repeated.

## Follow-up for the team

Recheck the app in a new Codespace before the lab. Use a separate persistent
host if a public URL is required. Capture the live demo and team feedback,
agree on the licence, and record actual attendance and points from the team
review. These notes describe technical work only.

For future sprints, test one integrated branch from the first week and keep
the real image, restart and private-result checks in every integration run.
