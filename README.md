# creative-factory-apps

Source code of the interactive apps on [Creative Factory](https://creative.oneclickamd.ai). Each app lives in its own directory under `apps/`, runs on AMD Radeon GPUs, and is served at `https://creative.oneclickamd.ai/apps/<name>/` once it is released.

Images are not built here. The image for an app is defined in [AMD-RC-TEAM/radeon-cloud-images](https://github.com/AMD-RC-TEAM/radeon-cloud-images) under `images/<name>/`, and its build downloads this repository at one full commit SHA. Any commit on `main` may therefore be pinned by an image, which is why `main` is never force-pushed. See [CONTRIBUTING.md](CONTRIBUTING.md).

## Apps

| App | What it does | Maintainer | Origin |
|---|---|---|---|
| [doodle](apps/doodle/) | Turns a sketch into a picture. Visitors draw a few strokes and pick a style, and the GPU paints it. | [@chejh-amd](https://github.com/chejh-amd) | The live version, imported unchanged from [chejh-amd/demos@4c75ec4](https://github.com/chejh-amd/demos/tree/4c75ec4ba578ab2d5eb9389584134521243d90e9/doodle) |

Whoever builds an app maintains it. Anyone with write access can add apps, as many as they like; we care more about quality than about count. To add one, create `apps/<name>/` and add a row to this table.

## What an app must do

There are two rules.

1. **An app is self-contained in `apps/<name>/`.** Its image needs nothing outside that directory.
2. **It meets the platform's external contract** in [docs/runtime-contract.md](docs/runtime-contract.md): port 7860, `GET /health`, a non-root user, models downloaded at start-up, and a page that works inside the Creative Factory sandbox.

Everything inside the directory is up to the app: the web framework, the file layout, how dependencies are declared. `apps/doodle/` is a working example, not a template to copy.

## Run an app locally

```bash
git clone https://github.com/AMD-AIM/creative-factory-apps.git
cd creative-factory-apps/apps/<name>
```

Then follow the README in that directory.

doodle needs an AMD Radeon GPU with ROCm. Its files, including its README (in Chinese), were imported exactly as they are in the original repository. Where that README says `git clone https://github.com/chejh-amd/demos.git` and `cd demos/doodle`, use the two commands above instead.

Model weights, virtual environments and caches stay on the computer that runs the app. They are not committed.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). In short: open a pull request, make sure `python3 tools/ci_verify.py` prints `0 issue(s)`, and never rewrite `main`.

## Security

Please do not report security vulnerabilities in public issues or pull requests. Email the AMD Product Security team at [psirt@amd.com](mailto:psirt@amd.com).

## License

[MIT](LICENSE)
