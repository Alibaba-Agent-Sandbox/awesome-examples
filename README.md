# Agent Sandbox 应用示例

[English](README.en.md)

面向把编码 Agent 接入自己应用的后端开发者。每个示例提供固定原生运行时、Sandbox 镜像、FC 配置和完整 HTTP 调用。先选 Agent，再按该目录的指南部署。

| 示例 | 模型接入 |
| --- | --- |
| [Codex](codex-agents-apis/README.md) | Responses |
| [Claude Code](claude-code-agents-apis/README.md) | Anthropic Messages |
| [Qwen Code CLI](qwen-code-agents-apis/README.md) | Chat Completions |
| [OpenCode](opencode-agents-apis/README.md) | Chat Completions |
| [Qoder](qoder-agents-apis/README.md) | Qoder PAT / SAT |
| [Google Antigravity](antigravity-agents-apis/README.md) | Gemini GenerateContent |

```bash
git clone https://github.com/Alibaba-Agent-Sandbox/awesome-examples.git
cd awesome-examples
```

共同示例任务是上传 CSV，连续两轮生成、修改报告和图表，下载并独立校验结果。每个 Session 独占一个 Sandbox。其他 Agent 的长期模型凭据留在 FC，通过代理提供临时凭据。Qoder 可选择个人 PAT（运行时交给本会话 Sandbox）或 Service Account 的短期 SAT。

[业务 HTTP API](shared/API.md) · [部署、定制和清理](shared/DEPLOY.md) · [完整 Python 客户端](shared/example.py) · [贡献与验证](CONTRIBUTING.md) · [反馈](https://github.com/Alibaba-Agent-Sandbox/awesome-examples/issues)

部署模板和 Serving 函数后，用 `AGENTS_API_UI_ENABLED=true` 打开内置文档与在线测试页面。见[在线体验与临时域名](shared/PLAYGROUND.md)。

已有 Sandbox 和 Serving 两个镜像时，直接按[配图体验指南](shared/TRY-IMAGES.md)在控制台部署。文档逐项说明参数、权限、域名申请、两轮任务及结果下载。

[什么时候适合 Agents API：深入实践](shared/BEST-PRACTICES.md) · [纯步骤部署简版](shared/QUICKSTART.md)。内置「最佳实践」可以阅读全文，下载三篇 PDF 或带配图的离线文档包。
