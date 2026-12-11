# 怎么提交

这份说明写给每一位贡献者，也写给替贡献者干活的 AI 工具：从头到尾照着做，就能把一个改动合进 `main`。除非另外说明，命令都在仓库根目录运行。

## 先知道三件事

1. **`main` 上的 commit 会被上游镜像钉住。** 所以 `main` 只能通过 PR 合入，不强推，不改写历史，原因见下面「为什么 `main` 不能强推」。
2. **每个应用一个目录 `apps/<应用名>/`，谁做的谁维护。** 应用不限数量，有写权限的人都可以加。每个应用的维护者写在 [`CODEOWNERS`](CODEOWNERS) 里，改这个应用的 PR 由他们评审。一个 PR 只改一个应用；公用文件（根目录的文件、`docs/`、`tools/`、`.github/`）的改动单独开 PR。只有一个例外：加新应用的 PR 可以同时改根目录 `README.md` 的应用表和 `CODEOWNERS`。
3. **本仓库是公开的。** 不提交密钥、内部信息和 AI 工具的配置，详见 [`SECURITY.md`](SECURITY.md)。

## 准备

- 你的 GitHub 账号要有本仓库的写权限。没有的话，请维护者把你加为协作者；也可以先 fork 本仓库，在自己的 fork 里建分支，再向本仓库提 PR，后面的步骤相同。
- 本机要有 git 和 Python 3.10 或更高版本。开 PR 可以用 GitHub 网页，也可以用 GitHub CLI（`gh`）。下面的命令用的是 `gh`。

## 第一步：拿到最新的 `main`

第一次：

```bash
git clone https://github.com/AMD-AIM/creative-factory-apps.git
cd creative-factory-apps
```

以后每次开始新的改动之前：

```bash
git switch main
git pull --ff-only
```

## 第二步：新建分支

分支名写成 `<类型>/<应用名>-<主题>`，全部小写，单词之间用连字符，例如 `feat/doodle-growth-replay`、`fix/doodle-queue-limit`、`campaign/doodle-xmas-edition`。

| 类型 | 用在 |
|---|---|
| `feat` | 新功能 |
| `fix` | 修问题 |
| `perf` | 提速、省显存 |
| `campaign` | 节日或活动限定的主题 |
| `docs` | 只改文档 |
| `chore` | 工具、CI、仓库结构这类不改变应用行为的改动 |

只改公用文件、不涉及某个应用时，省掉应用名，例如 `chore/ci-lock-check`。

```bash
git switch -c feat/doodle-growth-replay
```

## 第三步：改代码，自测

- **新应用**从模板开始：`cp -r apps/_template apps/<应用名>`，再按 [`apps/_template/README.md`](apps/_template/README.md) 往下做。平台的约定见 [`docs/runtime-contract.md`](docs/runtime-contract.md)。
- **改了依赖**：重新生成 `requirements.lock`，命令见 [`apps/_template/README.md`](apps/_template/README.md) 的「依赖和哈希锁」。
- **改了页面**：在 Creative Factory 的 CSP 下自测，浏览器控制台不能有报错。doodle 用 `DOODLE_DEV_CSP=1` 启动，从模板来的应用用 `APP_DEV_CSP=1`。
- **改了后端、模型或启动流程**：在 AMD 显卡上实测，记下 PR 模板「实测」表里的四项。

然后运行检查：

```bash
python3 tools/ci_verify.py
```

它检查的是所有已跟踪和将要提交的文件（被 `.gitignore` 忽略的不查）。每个问题一行，格式是 `<文件>:<行号>: <问题>`；以 `warning:` 开头的是提醒，不算失败。**最后一行是 `ci_verify: 0 issue(s), ...` 才能继续。** 报了问题时这样改：

| 报告里的问题 | 怎么改 |
|---|---|
| `AI-tool, editor or .env file must not be committed` | 这类文件不进仓库。已经被 git 跟踪的，用 `git rm -r --cached <路径>` 取消跟踪，本地文件会保留 |
| `private network address matched`、`developer home path matched` | 换成占位写法，例如 `<机器IP>`、`~/`，或者改成相对路径 |
| `secret: ... matched` | 删掉，改成从环境变量读取。如果已经推送过，先吊销这个密钥 |
| `uses an API or element the Creative Factory sandbox blocks` | 去掉 `localStorage`、`sessionStorage`、IndexedDB、cookie、`window.open` 或 iframe 的用法，原因见 [`docs/runtime-contract.md`](docs/runtime-contract.md) 第五节 |
| `loads an external resource` | 把这个文件下载到应用的 `static/` 目录，用相对路径引用；第三方文件同时放上它的许可证 |
| `requirement is not pinned with ==`、`requirement has no --hash=sha256:` | 重新生成 `requirements.lock`，不要手改 |
| `does not compile` | 修好这个 Python 文件的语法错误 |

## 第四步：提交

提交说明用英文，格式是 [Conventional Commits](https://www.conventionalcommits.org/)：`<类型>(<应用名>): <一句话>`。类型和分支名用的一样；一句话用祈使语气、小写开头、不加句号，整行不超过 72 个字符。需要解释原因时，空一行再写正文。

```text
feat(doodle): add in-page preview for saving artwork
fix(doodle): reject sketches larger than 2048x2048
chore: check requirements.lock hashes in ci_verify
```

```bash
git status                                         # 确认只有你要提交的文件
git add apps/doodle/server.py apps/doodle/static/  # 写出具体的路径
git commit -m "feat(doodle): add in-page preview for saving artwork"
```

不要用 `git add -A` 或 `git add .`，它们会把本地别的文件一起带进来。

## 第五步：推送，开 PR

```bash
git push -u origin feat/doodle-growth-replay
```

PR 的说明按模板 [`.github/pull_request_template.md`](.github/pull_request_template.md) 填写。在网页上开 PR 时模板会自动出现；用 `gh` 时先复制一份填好，再传进去：

```bash
cp .github/pull_request_template.md /tmp/pr-body.md   # 编辑这份文件，把每一节填好
gh pr create --base main \
  --title "feat(doodle): add in-page preview for saving artwork" \
  --body-file /tmp/pr-body.md
```

**PR 标题用提交说明的格式。** 合并时整个 PR 会压成一个提交，PR 标题就是 `main` 上的提交说明。

## 第六步：通过检查和评审

每个 PR 要过三道关：

1. **自动检查 `ci-verify` 变绿。** 它由 [`.github/workflows/ci-verify.yml`](.github/workflows/ci-verify.yml) 在每个 PR 上运行，内容就是 `python3 tools/ci_verify.py`。用 `gh pr checks` 查看结果；失败时打开详情，问题会标在对应的文件和行上。
2. **PR 模板里「自查」的每一项都勾上**，涉及后端的填好「实测」表。
3. **对应目录的维护者批准。** GitHub 会按 [`CODEOWNERS`](CODEOWNERS) 自动向维护者发出评审请求。

要修改时，在同一个分支上继续提交、推送，PR 会自动更新：

```bash
git add <路径>
git commit -m "fix(doodle): address review comments"
git push
```

`main` 在这期间有了新提交、和你的改动冲突时，把 `main` 合并进来，解决冲突后照常提交、推送：

```bash
git fetch origin
git merge origin/main
```

不需要强推，也不要强推：合并时这些提交都会压成一个。

## 第七步：合并

维护者用 **Squash and merge** 合并，整个 PR 压成 `main` 上的一个提交。这样 `main` 上每个 commit 都对应一个完整、可以上线的状态，上游镜像钉哪一个都说得清。

```bash
gh pr merge <PR 编号> --squash --delete-branch
```

合并以后清理本地分支。squash 以后原分支上的提交不在 `main` 的历史里，所以要用 `-D`：

```bash
git switch main
git pull --ff-only
git branch -D feat/doodle-growth-replay
```

## 为什么 `main` 不能强推

上游的 [radeon-cloud-images](https://github.com/AMD-RC-TEAM/radeon-cloud-images) 构建镜像时，按一个 40 位完整 commit 下载本仓库的源码包。强推或改写 `main` 的历史以后，已经被镜像钉住的 commit 就不在分支上了，GitHub 之后可能把它清理掉。那时这个镜像既不能重新构建，也没人能再核对线上跑的是什么代码。

所以：不强推 `main`，不改写它的历史，不删除用来上线的标签。要撤销一个已经合并的改动，用 `git revert <commit>` 新开一个 PR。

## 上线：在上游镜像仓库提 PR

改动合并进 `main` 以后，要让 Creative Factory 用上新版本，还要在 radeon-cloud-images 提一个 PR，把镜像钉到新的 commit。

**1. 找到要上线的 commit，打标签。**

```bash
git switch main
git pull --ff-only
git log -1 --format=%H -- apps/<应用名>   # 最后一次改动这个应用的完整 commit
git tag <应用名>-v<版本> <commit>          # 例如 doodle-v1.1.0
git push origin <应用名>-v<版本>
```

**2. 在 radeon-cloud-images 里改镜像定义。** 没有它的写权限时先 fork：

```bash
gh repo fork AMD-RC-TEAM/radeon-cloud-images --clone
cd radeon-cloud-images
git switch -c <应用名>-v<版本>
```

在 `images/<应用名>/Dockerfile` 里把源码的 commit 改成上一步的那个。一个应用第一次从本仓库上线时，源码的仓库名和目录也要改。以 doodle 为例，原来从 `chejh-amd/demos` 的 `doodle/` 目录取代码，改成从本仓库的 `apps/doodle/` 取：

```dockerfile
ARG DOODLE_COMMIT=<本仓库的 40 位 commit>

COPY requirements.txt fetch_src.py /tmp/rc/
RUN python3 /tmp/rc/fetch_src.py tar AMD-AIM/creative-factory-apps ${DOODLE_COMMIT} /tmp/rc/src \
 && mv /tmp/rc/src/apps/doodle /app && chmod 755 /app/start.sh \
 ...
```

依赖有变化时，同时更新 `images/<应用名>/` 里的依赖清单。

**3. 在本地检查**（照 radeon-cloud-images 的 README）：

```bash
python3 tools/release.py <应用名> --dry-run && test -x images/<应用名>/smoke.sh
docker build --build-arg PIP_INDEX_URL=https://pypi.org/simple -t local/<应用名> images/<应用名>
```

有 AMD 显卡时，再按那份 README 在镜像里跑 `smoke.sh`，最后一行要是 `SMOKE PASS`。

**4. 提 PR。**

```bash
git add images/<应用名>/
git commit -m "<应用名>: build from AMD-AIM/creative-factory-apps@<commit 前 12 位>"
git push -u origin <应用名>-v<版本>
gh pr create -R AMD-RC-TEAM/radeon-cloud-images --base main
```

说明里写清改了什么、为什么、构建时运行了哪些步骤，附上实测数字。把本仓库那个 PR 里的「上游镜像升级卡片」贴进去。上游的评审会逐条看构建时运行的每一步，[#88](https://github.com/AMD-RC-TEAM/radeon-cloud-images/pull/88) 是一个很好的范本。

**5. 等上游合并和发布。** 上游 PR 的 CI 跑 `validate` 和 `smoke`，code owner 批准后合并；合并后发布流程再跑一次冒烟测试，通过后发布新版本，Creative Factory 再按新镜像的 digest 部署。

## 新应用要多做的事

- 在根目录 [`README.md`](README.md) 的应用表里加一行。
- 在 [`CODEOWNERS`](CODEOWNERS) 里加一行 `/apps/<应用名>/ @<你的账号>`。这个应用以后由你维护。
- 第一次上线时，要在 radeon-cloud-images 新建 `images/<应用名>/`：从它的 `docs/image-template/` 开始，可以对照现有的 `images/doodle/` 写。约定见 [`docs/runtime-contract.md`](docs/runtime-contract.md)。

## 不要提交的东西

- 模型权重、虚拟环境、缓存、日志：`.gitignore` 已经忽略了 `models/`、`.venv/`、`cache/` 等目录。
- `.env` 和任何密钥。需要配置时只提交 `.env.example`。
- AI 工具和编辑器的配置：`.cursor/`、`.claude/`、`.vscode/`、`AGENTS.md`、`CLAUDE.md` 等。
- 内网地址、内部服务器的名字、个人目录、内部讨论。
- 用户的输入和作品。
