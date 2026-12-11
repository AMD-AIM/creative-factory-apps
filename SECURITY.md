# 安全

## 报告安全问题

**不要通过公开的 issue、讨论或 PR 报告安全漏洞。**

请发邮件给 AMD 产品安全团队 [psirt@amd.com](mailto:psirt@amd.com)。AMD 处理漏洞披露的流程见 [AMD Product Security](https://www.amd.com/en/resources/product-security.html)。

报告里请写明：

- 受影响的应用目录（`apps/<应用名>/`）和 commit；
- 漏洞是什么，可能造成什么影响；
- 复现步骤，或者概念验证。

只有 `main` 分支上的最新代码会得到修复。

## 本仓库的安全底线

本仓库是公开的，Creative Factory 上的应用也是公开访问的。每个 PR 都要守住下面几条，其中能自动检查的部分由 [`tools/ci_verify.py`](tools/ci_verify.py) 在 CI 里检查。

- **不提交任何密钥。** 令牌、密码、私钥、带凭据的地址都不行。需要配置时只提交 `.env.example` 模板。万一提交了，先吊销那个密钥，再告诉维护者；只删掉文件不够，它还留在 git 历史里。
- **不提交内部信息。** 内网地址、内部服务器的名字、开发机上的个人目录、内部讨论的内容都不进仓库。
- **不提交 AI 工具和编辑器的配置。** 例如 `.cursor/`、`.claude/`、`.vscode/`、`AGENTS.md`、`CLAUDE.md`。
- **依赖钉死。** Python 依赖写进带 `--hash=sha256:` 的 `requirements.lock`；模型按 Hugging Face 仓库的完整 commit 钉住；镜像构建时不运行应用自己的代码。
- **不留存用户数据。** 服务端日志不记录用户的身份信息，不把用户的输入和作品写进磁盘。
- **限制每个请求的大小。** 解码图片或交给显卡之前，先检查请求体和图片尺寸，超出就拒绝。
