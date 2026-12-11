# creative-factory-apps

[Creative Factory](https://creative.oneclickamd.ai) 上各个互动应用的源码。每个应用一个目录，在 AMD Radeon 显卡上运行，上线后挂在 `https://creative.oneclickamd.ai/apps/<应用名>/`。

应用的镜像不在这里构建。镜像定义在 [AMD-RC-TEAM/radeon-cloud-images](https://github.com/AMD-RC-TEAM/radeon-cloud-images) 的 `images/<应用名>/` 里，构建时按一个完整的 commit 下载本仓库的源码；镜像经过评审和冒烟测试后发布，再由 Creative Factory 部署。所以本仓库 `main` 上的每一个 commit 都可能被镜像钉住，详见 [`CONTRIBUTING.md`](CONTRIBUTING.md)。

## 已收录的应用

| 应用 | 内容 | 维护者 | 来源 |
|---|---|---|---|
| [doodle](apps/doodle/) | 涂鸦变成图。访客画几笔、选一个风格，显卡把涂鸦画成画。 | [@chejh-amd](https://github.com/chejh-amd) | 线上版，原样迁自 [chejh-amd/demos@4c75ec4](https://github.com/chejh-amd/demos/tree/4c75ec4ba578ab2d5eb9389584134521243d90e9/doodle) |

## 谁可以加应用

有写权限的人都可以加新应用，数量不限；我们更看重质量，宁可少而好。每个应用由做它的人维护：在加应用的那个 PR 里，往上面的表格和 [`CODEOWNERS`](CODEOWNERS) 各加一行，写上自己。

根目录的文件、`docs/`、`tools/`、`.github/` 和模板 `apps/_template/` 是公用的，由仓库的维护者 [@Jasdfgh](https://github.com/Jasdfgh) 和 [@chejh-amd](https://github.com/chejh-amd) 共同评审。

## 目录结构

```text
creative-factory-apps/
├── README.md                 # 本文件
├── CONTRIBUTING.md           # 怎么提交：分支、提交说明、PR、检查、合并、上线
├── SECURITY.md               # 怎么报告安全问题，以及本仓库的安全底线
├── CODEOWNERS                # 每个应用由谁维护，公用文件由谁评审
├── LICENSE                   # MIT
├── docs/
│   └── runtime-contract.md   # Creative Factory 应用的运行约定
├── tools/
│   └── ci_verify.py          # 每个 PR 都要通过的检查，只用 Python 标准库
├── .github/
│   ├── pull_request_template.md
│   └── workflows/ci-verify.yml
└── apps/
    ├── _template/            # 新应用的最小模板
    └── doodle/               # 涂鸦变成图
```

每个应用目录自成一体：有自己的 `README.md`、代码、启动脚本和依赖清单，镜像只需要这一个目录。

## 在本机运行一个应用

```bash
git clone https://github.com/AMD-AIM/creative-factory-apps.git
cd creative-factory-apps/apps/<应用名>
```

然后按这个目录里的 `README.md` 操作。

- **doodle** 需要一张 AMD Radeon 显卡和 ROCm，步骤见 [`apps/doodle/README.md`](apps/doodle/README.md)。那份说明是从原仓库原样迁过来的，其中的 `git clone https://github.com/chejh-amd/demos.git` 和 `cd demos/doodle` 在本仓库里对应上面两条命令，其余步骤不变。
- **_template** 不需要显卡，几条命令就能跑起来，见 [`apps/_template/README.md`](apps/_template/README.md)。

模型、虚拟环境和缓存留在运行的那台机器上，不进仓库。

## 参与贡献

先读 [`CONTRIBUTING.md`](CONTRIBUTING.md)，里面每一步都给了命令。提交之前在仓库根目录运行：

```bash
python3 tools/ci_verify.py
```

最后一行显示 `0 issue(s)` 才能提交。新应用从 [`apps/_template/`](apps/_template/) 开始，平台约定见 [`docs/runtime-contract.md`](docs/runtime-contract.md)。

安全问题不要开公开 issue，按 [`SECURITY.md`](SECURITY.md) 报告。

## 许可证

[MIT](LICENSE)。
