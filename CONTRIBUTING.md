# Contributing

Three things matter in this repository. The rest is up to you.

1. **`main` is never rewritten.** The image build in [radeon-cloud-images](https://github.com/AMD-RC-TEAM/radeon-cloud-images) downloads this repository at a full 40-character commit SHA. If `main` is force-pushed, a pinned commit can disappear, and that image can no longer be rebuilt or audited. So changes reach `main` only through pull requests, merged with **Squash and merge**. To undo a merged change, open a new pull request with `git revert <commit>`.
2. **Run the checks before you push.** `python3 tools/ci_verify.py` must end with `0 issue(s)`. It looks for AI-tool and editor configuration, `.env` files, private network addresses, home-directory paths and secrets, and for web files that load external resources or use APIs the Creative Factory sandbox blocks (see [docs/runtime-contract.md](docs/runtime-contract.md)). The same script runs on every pull request as the `verify` check. If the web-file checks flag a line that never reaches the browser, such as a build script or a test, add the comment `ci-verify: allow` on that line.
3. **Merging here does not release anything.** Creative Factory restarts and warms up an app on every deployment, so it is normal to merge several small changes here and release them together.

## Releasing an app

When a batch of changes is ready, pin the app's image to the new commit in radeon-cloud-images.

1. Get the commit: `git log -1 --format=%H origin/main -- apps/<name>`.
2. In a branch or fork of radeon-cloud-images, set that commit in `images/<name>/Dockerfile`. The first time an app is released from this repository, also point the source at it. For doodle, that means changing `fetch_src.py tar chejh-amd/demos ${DOODLE_COMMIT} ...` to `fetch_src.py tar AMD-AIM/creative-factory-apps ${DOODLE_COMMIT} ...`, and the path that is moved to `/app` from `.../doodle` to `.../apps/doodle`. If dependencies changed, update the dependency list in `images/<name>/` as well.
3. Check locally as that repository's README describes: `python3 tools/release.py <name> --dry-run`, `docker build`, and `smoke.sh` on an AMD GPU.
4. Open the pull request there. Say what changed and why, list every step the build runs, and include measured numbers: the GPU model, the time to `/health` from an empty model directory and on a restart, and the time per request. [radeon-cloud-images#88](https://github.com/AMD-RC-TEAM/radeon-cloud-images/pull/88) is a good example.

A new app also needs a new `images/<name>/` in radeon-cloud-images. Start from that repository's `docs/image-template/`.
