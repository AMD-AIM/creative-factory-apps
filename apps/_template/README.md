# 新应用模板

复制这个目录，开始一个新的 Creative Factory 应用。它本身就是一个能跑的最小应用：一个页面、一个接口 `POST api/echo`、一个健康检查 `GET /health`；容器启动时先下载钉住 commit 的模型，再离线提供服务。

应用要满足的平台约定见 [`docs/runtime-contract.md`](../../docs/runtime-contract.md)，提交流程见 [`CONTRIBUTING.md`](../../CONTRIBUTING.md)。

## 从模板开始

在仓库根目录运行，`<应用名>` 用小写英文和连字符，和将来的地址 `/apps/<应用名>/` 一致：

```bash
cp -r apps/_template apps/<应用名>
```

然后依次做这几件事：

1. 改写这份 `README.md`：应用是什么、怎么在本机运行、有哪些环境变量。
2. 在 `download_models.py` 的 `DOWNLOADS` 里列出要用的 Hugging Face 仓库。每个仓库钉一个 40 位的完整 commit，`allow_patterns` 只写应用真正加载的文件。
3. 在 `server.py` 的 `lifespan` 里加载模型并预热一次，再写自己的接口。每个接口都先限制输入的大小，再交给显卡。
4. 在 `requirements.in` 里写直接依赖，按下一节生成带哈希的 `requirements.lock`。
5. 在根目录 `README.md` 的应用表里加一行；在 `CODEOWNERS` 里加一行 `/apps/<应用名>/ @<维护者的 GitHub 账号>`。

## 文件

| 路径 | 作用 |
|---|---|
| `server.py` | FastAPI 服务：页面、接口、健康检查。设 `APP_DEV_CSP=1` 时给响应加上 Creative Factory 的 CSP 和 CORS 头，只在本地自测时用。 |
| `download_models.py` | 把钉了 commit 的模型下载到 `MODELS_DIR`（默认 `/models`）。已经下载完整就跳过，重试 5 次仍失败就非零退出。 |
| `start.sh` | 镜像的启动命令：先下载模型，再设 `HF_HUB_OFFLINE=1` 启动服务，端口默认 7860。 |
| `requirements.in` | 直接依赖。 |
| `static/index.html` | 页面。只用相对路径请求自己的接口，不加载任何外部资源。 |

## 依赖和哈希锁

`requirements.lock` 由 `requirements.in` 生成，每个包都钉死版本并带 `--hash=sha256:`。提交前 `tools/ci_verify.py` 会检查这一点；还没有锁文件的应用只得到提醒。

```bash
cd apps/<应用名>
python3 -m pip install pip-tools
pip-compile --generate-hashes -o requirements.lock requirements.in
```

装依赖时用 `pip install --require-hashes --no-deps -r requirements.lock`。

ROCm 版 PyTorch 来自基础镜像，不要写进 `requirements.in`。如果某个依赖会把 torch 一起带进来，就在基础镜像的容器里生成锁文件，把镜像里已有的 torch、numpy 等包的版本作为约束，确保安装时不会换掉它们。

## 在本机运行

这个模板不需要显卡，可以直接跑起来看效果：

```bash
cd apps/_template
python3 -m venv .venv
.venv/bin/pip install fastapi uvicorn huggingface_hub
MODELS_DIR=models .venv/bin/python download_models.py
.venv/bin/python -m uvicorn server:app --port 7860
```

浏览器打开 `http://127.0.0.1:7860/`，输入一句话点「发送」。

要在 Creative Factory 的 CSP 下自测，启动时加 `APP_DEV_CSP=1`：

```bash
APP_DEV_CSP=1 .venv/bin/python -m uvicorn server:app --port 7860
```

这时页面处在沙箱里，浏览器开发者工具的控制台应该没有报错，发送仍然正常。

`models/`、`.venv/`、`cache/` 已经被 `.gitignore` 忽略，不会进仓库。
