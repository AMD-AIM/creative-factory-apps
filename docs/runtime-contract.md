# Runtime contract for Creative Factory apps

What an app's image, service and page must do to run on Creative Factory.

- **Scope.** This page covers only the external contract between an app and the platform: the port, the health check, the user and writable directories, how models are downloaded, and the sandbox the page runs in. It does not prescribe a web framework or a directory layout inside `apps/<name>/`.
- It collects only what public sources say, and names the source after each item; the links are at the end. The Creative Factory team has its own integration notes. Where the two differ, theirs win.
- Most examples come from doodle, the first app that went live. Its code is in [`apps/doodle/`](../apps/doodle/).
- Last checked: 2026-12-11. The upstream repositories change, so re-check with the commands at the end before relying on a detail, and update this date.

## 1. Where an app is served

- Each app is served under `https://creative.oneclickamd.ai/apps/<name>/`. (Source: #88)
- Visitors must sign in, and the Creative Factory entry rate-limits requests. (Source: #88)
- The entry adds a Content Security Policy (CSP) to every response (see section 5) and handles CORS. (Source: #88)

## 2. Container

- The service listens on port **7860**. (Source: #88, doodle's README)
- **It runs as a non-root user.** doodle uses uid 10001. It must also run under an arbitrary uid that has no `/etc/passwd` entry; for that, doodle's image sets `USER` and points `TORCHINDUCTOR_CACHE_DIR` and the other cache directories at writable locations. (Source: #88, doodle's Dockerfile)
- **The writable directories are `/models` and `/cache`.** Creative Factory mounts volumes at both. `/models` is persistent, so the models survive a container restart. (Source: #88) doodle puts `HF_HOME`, `TORCH_HOME`, `XDG_CACHE_HOME`, `MIOPEN_USER_DB_PATH` and its other cache directories under `/cache`. (Source: doodle's Dockerfile)
- **A non-root user reaches the GPU** through the video and render groups added to the container. On the radeon-cloud-images CI GPU node their gids are 44 and 993, and the Creative Factory deployment uses the same setting. (Source: #88)

## 3. Health check

- Serve `GET /health`. It returns 200 only after the models are downloaded and warmed up. (Source: doodle's README)
- doodle, a FastAPI app, loads and warms up its models in `lifespan`. uvicorn does not answer until that finishes, so `/health` naturally comes up after the warm-up.

## 4. Models and image

- **No models in the image.** They are downloaded when the container starts: each Hugging Face repository is pinned to a commit and downloaded into `/models` from the address given in the `HF_ENDPOINT` environment variable. (Source: #88)
- **Skip the download when it is already complete.** doodle writes a marker file, `.complete`, that records the pinned commits and the file list, and skips the download on the next start if both still match. (Source: #88)
- **A failed download must be visible.** If it still fails after a few retries, exit non-zero rather than start with incomplete models. (Source: doodle's `download_models.py`)
- **Run offline after the download.** Set `HF_HUB_OFFLINE=1` before starting the service, so nothing is downloaded while it runs. (Source: #88)
- **Allow enough time for the first start.** doodle's models are about 11 GB. The first start takes about 3 minutes on the cluster network, and once took 1352 seconds over the public internet. The platform's start-up probe and deployment timeout must allow for that. (Source: #88)
- **Pin the base image by digest.** Write `FROM` as `<public upstream image>:<tag>@sha256:<digest>`. (Source: radeon-cloud-images README) doodle uses the same `rocm/pytorch` image as `images/comfyui` and sets `TORCH_BLAS_PREFER_HIPBLASLT=0`, so that torch matrix multiplication on the W7900D (gfx1100) goes through rocBLAS. (Source: doodle's Dockerfile, #88)
- **The build does not run the app's own code.** The image build downloads this repository's GitHub source archive at a full 40-character commit and unpacks it. The app's scripts and service run only when the container starts. (Source: #88) This is why this repository has to be public.
- **Dependencies are pinned in the image repository.** doodle's image pins every dependency with `==` and installs with `pip install --no-deps`, so nothing is resolved at build time; the review suggested pinning by hash later. (Source: #88) That list lives in `images/<name>/` in radeon-cloud-images, built for the target base image. In this repository an app declares its dependencies however suits it.

## 5. Page

The CSP that the Creative Factory entry adds to every response is: (Source: doodle's [`server.py`](../apps/doodle/server.py))

```text
sandbox allow-scripts allow-forms; default-src 'self'; img-src 'self' data: blob:;
style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; connect-src 'self';
frame-src 'none'; form-action 'self'
```

By the browser rules for these directives, a page cannot do the following. These follow from the CSP above; they are not additional requirements.

- `sandbox` has no `allow-same-origin`, so the page's origin is opaque. `localStorage`, `sessionStorage`, IndexedDB and cookies are unavailable. Requests from the page to its own API count as cross-origin: responses need CORS headers, and a JSON POST is preceded by a preflight request. The entry answers these. (Source for cross-origin and preflight: #88)
- No `allow-popups`: `window.open` cannot open a new window.
- No `allow-downloads`: downloads such as `<a download>` are not triggered. To let visitors keep their work, show the image in the page and let them long-press or right-click to save it.
- `default-src 'self'` and `connect-src 'self'`: no external scripts, styles, fonts or images, and no requests to other sites.
- `frame-src 'none'`: no iframes.

Three more points:

- An app is served under the sub-path `/apps/<name>/`, so the page requests its own API with relative paths. doodle uses `fetch("api/generate")`. (Source: doodle's `static/index.html`)
- **Mind the trailing slash when testing under a sub-path.** Open `/apps/<name>/` with the final `/`. Without it, the browser resolves `fetch("api/...")` against `/apps/` and requests `/apps/api/...`, which returns 404. This follows from how browsers resolve relative URLs.
- To test locally, doodle adds the same CSP and CORS headers to its responses when `DOODLE_DEV_CSP=1` is set, which imitates the entry. (Source: doodle's README)

[`tools/ci_verify.py`](../tools/ci_verify.py) checks the web files under `apps/<name>/` for storage, cookies, `window.open`, external resources and iframes on every pull request. Downloads and cross-origin requests have to be tested in a browser.

## 6. API

An app is a publicly reachable API. The review of #88 made two suggestions for doodle:

- **Bound the request before decoding it.** Reject bodies larger than a few MB. After `Image.open` and before any conversion, check the image size, for example no larger than 2048×2048, and set `Image.MAX_IMAGE_PIXELS` to match.
- **Cap the queue.** A sync handler runs on FastAPI's thread pool, and every request waits for the same GPU lock. Return 429 once more than a set number of requests are waiting, so that a burst cannot tie up the card.

The review agreed to leave both to a follow-up change, given that the entry already requires sign-in and rate-limits. (Source: #88)

## 7. Smoke test and release

- Each image has a `smoke.sh` that runs inside the image on one GPU and prints `SMOKE PASS` as its last line. radeon-cloud-images runs smoke tests only on gfx1100, for example the W7900D. (Source: radeon-cloud-images README)
- doodle's smoke test follows how Creative Factory runs the app: it runs `start.sh` as the image's non-root user from an empty model directory, waits for `/health` to return 200, calls the real generation endpoint once and checks that the output is not blank, then starts again to confirm that the download is skipped. New apps can follow the same pattern. (Source: #88, doodle's `smoke.sh`)
- A pull request to radeon-cloud-images runs the `validate` and `smoke` checks. Both must pass, and a code owner must approve before it is merged. After the merge, the release workflow runs the smoke test again and then publishes a new version of the image. Earlier versions are kept, so a release can be rolled back. (Source: radeon-cloud-images README)
- Creative Factory deploys an image by digest, for example `rc/doodle@<digest>`. (Source: #88)

For the steps, see "Releasing an app" in [`CONTRIBUTING.md`](../CONTRIBUTING.md).

## Sources and how to re-check

| Short name | Source | Read on |
|---|---|---|
| #88 | [radeon-cloud-images#88](https://github.com/AMD-RC-TEAM/radeon-cloud-images/pull/88): the pull request for doodle's image, including its description, the review and the replies. Merged 2026-12-07. | 2026-12-11 |
| radeon-cloud-images README | [AMD-RC-TEAM/radeon-cloud-images](https://github.com/AMD-RC-TEAM/radeon-cloud-images): how to submit, check, review and release an image. | 2026-12-11 |
| doodle's Dockerfile and `smoke.sh` | [`images/doodle/`](https://github.com/AMD-RC-TEAM/radeon-cloud-images/tree/main/images/doodle) | 2026-12-11 |
| doodle's README and code | [`apps/doodle/`](../apps/doodle/) in this repository, imported unchanged from [chejh-amd/demos@4c75ec4](https://github.com/chejh-amd/demos/tree/4c75ec4ba578ab2d5eb9389584134521243d90e9/doodle) | 2026-12-11 |

To re-check, read the primary sources with `gh`, for example:

```bash
gh pr view 88 -R AMD-RC-TEAM/radeon-cloud-images --comments
gh api repos/AMD-RC-TEAM/radeon-cloud-images/contents/images/doodle/Dockerfile --jq .content | base64 -d
gh api repos/AMD-RC-TEAM/radeon-cloud-images/contents/README.md --jq .content | base64 -d
```
