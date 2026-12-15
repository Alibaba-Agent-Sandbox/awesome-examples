# Agent Sandbox 应用示例

[English](README.en.md)

面向把编码 Agent 接入自己应用的后端开发者。每个示例提供固定原生运行时、Sandbox 镜像、FC 配置和完整 HTTP 调用。先选 Agent，再按该目录的指南部署。

| 示例 | 模型接入 |
| --- | --- |
| [Codex](codex-agents-apis/README.md) | Responses |
| [Claude Code](claude-code-agents-apis/README.md) | Anthropic Messages |
| [Qwen Code CLI](qwen-code-agents-apis/README.md) | Chat Completions |
| [OpenCode](opencode-agents-apis/README.md) | Chat Completions |
| [Qoder](qoder-agents-apis/README.md) | Qoder SAT |
| [Google Antigravity](antigravity-agents-apis/README.md) | Gemini GenerateContent |

```bash
git clone https://github.com/Alibaba-Agent-Sandbox/awesome-examples.git
cd awesome-examples
```

共同示例任务是上传 CSV，连续两轮生成、修改报告和图表，下载并独立校验结果。每个 Session 独占一个 Sandbox。长期模型凭据留在 FC，沙箱只接收临时凭据；Qoder 使用官方 SAT，其余示例通过模型代理。

[业务 HTTP API](shared/API.md) · [部署、定制和清理](shared/DEPLOY.md) · [完整 Python 客户端](shared/example.py) · [贡献与验证](CONTRIBUTING.md) · [反馈](https://github.com/Alibaba-Agent-Sandbox/awesome-examples/issues)
