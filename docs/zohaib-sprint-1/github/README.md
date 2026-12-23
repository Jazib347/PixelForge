# GitHub issues and pull requests

Each feature branch starts from the team's `main`. The branches share
identical copies of some build and contract files so they can be combined
cleanly. Use this order for review, since the full blur tests depend on
the image and tile implementations.

| Issue | Issue text | Branch | Pull request draft |
| --- | --- | --- | --- |
| [#8](https://github.com/Jazib347/PixelForge/issues/8) | [Z1](issue-z1.md) | `feat/8-image-loading` | [PR text](pr-z1.md) |
| [#9](https://github.com/Jazib347/PixelForge/issues/9) | [Z2](issue-z2.md) | `feat/9-image-tiling` | [PR text](pr-z2.md) |
| [#10](https://github.com/Jazib347/PixelForge/issues/10) | [Z3](issue-z3.md) | `feat/10-box-blur` | [PR text](pr-z3.md) |

To open the pull requests in a browser, use the corresponding compare
page and paste the PR text. Select Hassan in the Reviewers menu.
[Z1 compare](https://github.com/Jazib347/PixelForge/compare/main...feat/8-image-loading?expand=1) ·
[Z2 compare](https://github.com/Jazib347/PixelForge/compare/main...feat/9-image-tiling?expand=1) ·
[Z3 compare](https://github.com/Jazib347/PixelForge/compare/main...feat/10-box-blur?expand=1)

If using GitHub CLI, run these commands from a checkout containing this
folder after signing in with `gh auth login --hostname github.com`.
Use Hassan's exact GitHub username when selecting him as a reviewer.

```sh
gh pr create --repo Jazib347/PixelForge --base main --head feat/8-image-loading --title 'Implement validated PNG and JPEG image I/O' --body-file docs/zohaib-sprint-1/github/pr-z1.md
gh pr create --repo Jazib347/PixelForge --base main --head feat/9-image-tiling --title 'Partition images into complete half-open tiles' --body-file docs/zohaib-sprint-1/github/pr-z2.md
gh pr create --repo Jazib347/PixelForge --base main --head feat/10-box-blur --title 'Apply a seam-free 3×3 RGB box blur' --body-file docs/zohaib-sprint-1/github/pr-z3.md
```
