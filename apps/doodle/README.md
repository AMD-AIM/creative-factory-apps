# 涂鸦 demo

访客在页面上画几笔，选一个风格，AMD Radeon 显卡把涂鸦变成图。可以在一台机器上直接运行，也可以打成镜像作为 Creative Factory 的应用上线。

本机运行时，日志里出现 `ready` 之后，用这台机器的 IP 打开，例如 `http://<机器IP>:7860`。程序打印的 `http://0.0.0.0:7860` 表示在所有网卡上监听，不是给别人访问的地址。

## 仓库里有什么

| 路径 | 作用 |
|---|---|
| `run.sh` | 在本机启动服务。缓存目录、模型目录、显卡和监听地址都在这里设置。 |
| `start.sh` | 镜像的启动命令：先下载模型，再离线启动服务。 |
| `server.py` | 网页接口：页面、出图、健康检查 `/health`。 |
| `engine.py` | 出图。风格提示词和线条约束在这里。 |
| `labels.py` | 涂鸦主题词表。 |
| `gpu.py` | 没设 `DOODLE_GPU` 时，按显存占用挑一张空闲的卡。 |
| `static/index.html` | 页面。 |
| `download_models.py` | 把钉了 commit 的权重下载到 `MODELS_DIR`（默认 `/models`），已经下载完整就跳过。 |
| `requirements.txt` | Python 依赖。不含 PyTorch。 |

`models/`、`.venv/`、`cache/` 不进仓库。克隆之后在本机准备。

## 在本机运行

本机需要先有：

- 同代 ROCm，包括显卡驱动、`/opt/rocm`，以及系统里的 `amdsmi`。
- `/usr/bin/python3.12`。
- 能在这张 Radeon 上运行的 PyTorch。本机测试用的是 `torch 2.12.1+rocm7.1`。

多卡机器上用 `HIP_VISIBLE_DEVICES` 指定一张显存够用的卡，不要同时设置 `HSA_VISIBLE_DEVICES`。显卡编号以启动日志里的显卡名字和 `pci bus` 为准。

```bash
git clone https://github.com/chejh-amd/demos.git
cd demos/doodle
python3 -m venv .venv
.venv/bin/pip install --upgrade pip
# 先装好 ROCm 版 PyTorch，再装其余依赖，避免 pip 换上默认的 PyTorch。
.venv/bin/pip install -r requirements.txt
MODELS_DIR=models .venv/bin/python download_models.py
./run.sh
```

`download_models.py` 会下载这些文件，每个仓库都钉在脚本里写的 commit 上：

- `ByteDance/SDXL-Lightning` 的 `sdxl_lightning_4step_unet.safetensors`
- `xinsir/controlnet-scribble-sdxl-1.0`
- `madebyollin/sdxl-vae-fp16-fix`
- `openai/clip-vit-large-patch14`
- `stabilityai/stable-diffusion-xl-base-1.0` 的文本编码器、分词器和配置

SDXL 底模里那份不参与出图的 UNet 权重不会下载。一共约 10 GB。

端口被占用时：

```bash
PORT=7861 ./run.sh
```

## 作为 Creative Factory 应用运行

镜像在 [radeon-cloud-images](https://github.com/AMD-RC-TEAM/radeon-cloud-images) 的 `images/doodle/` 里构建，按 commit 拉取这个目录的代码。镜像里不含模型，容器启动时由 `start.sh` 下载。

- 端口 7860，健康检查 `GET /health`，预热完成后才返回 200。
- 模型下载到 `/models`（持久卷），下载地址由 `HF_ENDPOINT` 决定。再次启动时跳过下载。
- 加 `DOODLE_DEV_CSP=1` 会给响应加上 Creative Factory 的 CSP 和 CORS 头，只在本地自测时使用。

## 一次出图怎么走

浏览器在抬笔、撤销、换风格或换种子时，把画布交给 `POST api/generate`。`server.py` 接收图片，`engine.py` 用 4 步 UNet 和涂鸦 ControlNet 出图。CLIP 只猜画的是什么，不参与出图。