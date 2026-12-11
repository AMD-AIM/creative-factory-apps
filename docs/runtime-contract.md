# Creative Factory 应用的运行约定

一个应用要在 Creative Factory 上线，它的镜像、服务和页面需要满足的约定。

- 本文只收录公开来源里能查到的内容，每条后面注明出处，出处的链接在文末。Creative Factory 平台方另有接入说明，两者不一致时以平台方为准。
- 文中的例子大多来自第一个上线的应用 doodle，它的代码就在 [`apps/doodle/`](../apps/doodle/)。
- 最后核对：2026-12-11。上游的仓库会变，动手前按文末的方法重新核对一遍，并更新这里的日期。

## 一、应用挂在哪里

- 每个应用挂在 `https://creative.oneclickamd.ai/apps/<应用名>/` 下。（出处：#88）
- 访客登录以后才能使用，Creative Factory 的入口会做限流。（出处：#88）
- 入口给每个响应加一条 CSP（内容安全策略，浏览器据此限制页面能做什么，见第五节），并负责处理 CORS。（出处：#88）

## 二、容器

- 服务监听 **7860** 端口。（出处：#88、doodle 的 README）
- **以非 root 用户运行。** doodle 用 uid 10001。它还要能在一个没有 `/etc/passwd` 条目的任意 uid 下运行，为此 doodle 的镜像设了 `USER`，并把 `TORCHINDUCTOR_CACHE_DIR` 等缓存目录指到可写的位置。（出处：#88、doodle 的 Dockerfile）
- **可写目录是 `/models` 和 `/cache`**，Creative Factory 在这两处挂卷。`/models` 是持久卷，容器重启以后模型还在。（出处：#88）doodle 把 `HF_HOME`、`TORCH_HOME`、`XDG_CACHE_HOME`、`MIOPEN_USER_DB_PATH` 等缓存目录都设在 `/cache` 下。（出处：doodle 的 Dockerfile）
- **非 root 用户访问显卡**，靠给容器加 video 和 render 两个组。在 radeon-cloud-images 的 CI 显卡节点上，这两个组的 gid 是 44 和 993，Creative Factory 的部署用的是同一组设置。（出处：#88）

## 三、健康检查

- 提供 `GET /health`，模型下载和预热完成以后才返回 200。（出处：doodle 的 README）
- FastAPI 应用在 `lifespan` 里加载模型并预热，uvicorn 要等这一步结束才开始应答，`/health` 自然在预热之后才通。doodle 和 [`apps/_template/`](../apps/_template/) 都是这样写的。

## 四、模型和镜像

- **镜像里不放模型。** 容器启动时才下载：每个 Hugging Face 仓库钉一个 commit，经环境变量 `HF_ENDPOINT` 给出的地址下载到 `/models`。（出处：#88）
- **已经下载完整就跳过。** doodle 用一个标记文件 `.complete` 记录钉住的 commit 和文件清单，再次启动时两者都一致就不再下载。（出处：#88）
- **下载失败要能看出来。** 重试几次仍然失败就非零退出，不要带着残缺的模型启动。（出处：doodle 的 `download_models.py`）
- **下载完以后离线运行。** 设 `HF_HUB_OFFLINE=1` 再启动服务，运行中不再联网下载。（出处：#88）
- **首次启动要留足时间。** doodle 的模型约 11 GB，在集群网络上首次启动约 3 分钟；经公网下载曾用 1352 秒。平台的启动探针和部署超时要容得下这段时间。（出处：#88）
- **基础镜像按 digest 钉住。** Dockerfile 的 `FROM` 写成 `<公开的上游镜像>:<标签>@sha256:<digest>`。（出处：radeon-cloud-images 的 README）doodle 用的是和 `images/comfyui` 相同的 `rocm/pytorch` 镜像，并设 `TORCH_BLAS_PREFER_HIPBLASLT=0`，让 W7900D（gfx1100）上的 torch 矩阵乘法走 rocBLAS。（出处：doodle 的 Dockerfile、#88）
- **构建时不运行应用自己的代码。** 镜像构建时按 40 位完整 commit 下载应用仓库的 GitHub 源码包并解压，应用的脚本和服务只在容器启动时才运行。（出处：#88）因此本仓库必须是公开的，否则构建时下载不到源码包。
- **依赖钉死。** doodle 的镜像把全部依赖用 `==` 钉死版本，用 `pip install --no-deps` 安装，不做依赖解析；评审建议以后再按哈希钉。（出处：#88）本仓库要求每个应用提供带 `--hash=sha256:` 的 `requirements.lock`，做法见 [`apps/_template/README.md`](../apps/_template/README.md)。

## 五、页面

Creative Factory 的入口给每个响应加的 CSP 是：（出处：doodle 的 [`server.py`](../apps/doodle/server.py)）

```text
sandbox allow-scripts allow-forms; default-src 'self'; img-src 'self' data: blob:;
style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; connect-src 'self';
frame-src 'none'; form-action 'self'
```

按浏览器对这些指令的规定，页面里下面这些做不到。这是从上面这条 CSP 推出来的，不是另外的要求：

- `sandbox` 里没有 `allow-same-origin`，页面的来源是不透明的。所以 `localStorage`、`sessionStorage`、IndexedDB 和 cookie 都用不了；页面请求自己的接口也算跨域请求，响应要带 CORS 头，JSON 的 POST 还会先发一次预检，这些由入口应答。（跨域和预检的出处：#88）
- 没有 `allow-popups`：`window.open` 打不开新窗口。
- 没有 `allow-downloads`：`<a download>` 这类下载不会触发。想让访客保存作品，就在页面里显示图片，让访客自己长按或右键保存。
- `default-src 'self'` 和 `connect-src 'self'`：不能加载外部的脚本、样式、字体和图片，也不能请求别的站点。
- `frame-src 'none'`：不能嵌入 iframe。

另外两点：

- 应用挂在 `/apps/<应用名>/` 这个子路径下。doodle 的页面用相对路径请求自己的接口，例如 `fetch("api/generate")`。（出处：doodle 的 `static/index.html`）
- 本地自测：doodle 设 `DOODLE_DEV_CSP=1` 时，会给响应加上同一条 CSP 和 CORS 头，模拟入口的行为（出处：doodle 的 README）。模板里对应的开关是 `APP_DEV_CSP=1`。

其中存储、cookie、`window.open`、外部资源和 iframe 这几项，[`tools/ci_verify.py`](../tools/ci_verify.py) 会在每个 PR 上检查 `apps/*/static/` 里的文件；下载和跨域请求要在浏览器里自测。

## 六、接口

应用是公开访问的接口。#88 的评审对 doodle 提了两条建议：

- **解码之前先限制请求的大小。** 拒绝超过几 MB 的请求体；`Image.open` 之后、做任何转换之前检查图片尺寸，例如不超过 2048×2048，并相应设置 `Image.MAX_IMAGE_PIXELS`。
- **给排队设上限。** 同步接口在 FastAPI 的线程池里运行，所有请求都等同一把显卡锁。等待的请求超过一定数量时直接返回 429，一张卡才不会被一阵突发请求拖住。

评审同意在入口已经要求登录并限流的前提下，把这两条放到后续改动里做。（出处：#88）

## 七、冒烟测试和上线

- 每个镜像有一个 `smoke.sh`，在一张 GPU 上于镜像内运行，最后一行打印 `SMOKE PASS`。radeon-cloud-images 只在 gfx1100（例如 W7900D）上跑冒烟测试。（出处：radeon-cloud-images 的 README）
- doodle 的冒烟测试按 Creative Factory 的运行方式来：以镜像的非 root 用户运行 `start.sh`，从空的模型目录启动，等 `/health` 返回 200，调一次真实的出图接口检查输出不是空白，再启动一次确认跳过了下载。新应用可以照着写。（出处：#88、doodle 的 `smoke.sh`）
- 向 radeon-cloud-images 提 PR 以后，CI 跑 `validate` 和 `smoke` 两项检查，都要通过，再由一位 code owner 批准才能合并。合并后发布流程再跑一次冒烟测试，通过后发布为这个镜像的新版本，旧版本保留，可以回滚。（出处：radeon-cloud-images 的 README）
- Creative Factory 按镜像的 digest 部署，例如 `rc/doodle@<digest>`。（出处：#88）

具体怎么操作，见 [`CONTRIBUTING.md`](../CONTRIBUTING.md) 的「上线」一节。

## 来源与复查方法

| 简称 | 来源 | 读到的日期 |
|---|---|---|
| #88 | [radeon-cloud-images#88](https://github.com/AMD-RC-TEAM/radeon-cloud-images/pull/88)：doodle 镜像的 PR，包括描述、评审意见和回复，2026-12-07 合并 | 2026-12-11 |
| radeon-cloud-images 的 README | [AMD-RC-TEAM/radeon-cloud-images](https://github.com/AMD-RC-TEAM/radeon-cloud-images)：提交、检查、评审和发布流程 | 2026-12-11 |
| doodle 的 Dockerfile、`smoke.sh` | [`images/doodle/`](https://github.com/AMD-RC-TEAM/radeon-cloud-images/tree/main/images/doodle) | 2026-12-11 |
| doodle 的 README 和代码 | 本仓库的 [`apps/doodle/`](../apps/doodle/)，原样迁自 [chejh-amd/demos@4c75ec4](https://github.com/chejh-amd/demos/tree/4c75ec4ba578ab2d5eb9389584134521243d90e9/doodle) | 2026-12-11 |

复查时用 `gh` 读一手材料，例如：

```bash
gh pr view 88 -R AMD-RC-TEAM/radeon-cloud-images --comments
gh api repos/AMD-RC-TEAM/radeon-cloud-images/contents/images/doodle/Dockerfile --jq .content | base64 -d
gh api repos/AMD-RC-TEAM/radeon-cloud-images/contents/README.md --jq .content | base64 -d
```
