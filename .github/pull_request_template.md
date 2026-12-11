<!-- PR 标题用提交说明的格式，例如 feat(doodle): add in-page preview for saving artwork。squash 合并以后它就是 main 上的提交说明。 -->

## 改了什么、为什么

<!-- 几句话说清楚。改了页面的，附一张截图。 -->

## 影响的应用

<!-- 例如 apps/doodle/。只改了公用文件就写「无」。 -->

## 自查

- [ ] 在仓库根目录运行了 `python3 tools/ci_verify.py`，最后一行是 `0 issue(s)`
- [ ] 依赖有变化时，重新生成了带 `--hash=sha256:` 的 `requirements.lock`
- [ ] 模型有变化时，每个 Hugging Face 仓库都钉了 40 位完整 commit，镜像构建时不下载模型
- [ ] 改了页面时，在 Creative Factory 的 CSP 下自测过（见 `docs/runtime-contract.md` 第五节），控制台没有报错
- [ ] 不含密钥、内网地址、个人目录、内部讨论和用户数据

## 实测

<!-- 改了后端、模型或启动流程时必填；只改文档或页面样式时写「不涉及」。 -->

| 项目 | 结果 |
|---|---|
| 显卡型号 | |
| 首次启动，从空的模型目录到 `/health` 返回 200 | |
| 再次启动，跳过下载到 `/health` 返回 200 | |
| 单次请求耗时 | |

## 上游镜像升级卡片

<!-- 这个 PR 合并后要上线时填写，然后照 CONTRIBUTING.md 的「上线」一节去 radeon-cloud-images 提 PR。不上线就删掉这一节。 -->

- 应用目录：`apps/<应用名>`
- 本仓库的 commit（合并后填 `main` 上的 40 位完整 SHA）：
- 模型仓库和 commit：
- 首次启动、再次启动的耗时：
- 端口：7860
- 显卡卡数有没有变化：
