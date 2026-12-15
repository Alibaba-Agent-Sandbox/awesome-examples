# Agent Sandbox application examples

[中文](README.md)

Deploy a native coding agent behind an HTTP API. Each example contains a pinned native runtime, Sandbox image recipe, FC configuration and usage guide.

| Example | Model interface |
| --- | --- |
| [Codex](codex-agents-apis/README.en.md) | Responses |
| [Claude Code](claude-code-agents-apis/README.en.md) | Anthropic Messages |
| [Qwen Code CLI](qwen-code-agents-apis/README.en.md) | Chat Completions |
| [OpenCode](opencode-agents-apis/README.en.md) | Chat Completions |
| [Qoder](qoder-agents-apis/README.en.md) | Qoder SAT |
| [Google Antigravity](antigravity-agents-apis/README.en.md) | Gemini GenerateContent |

Clone this repository, select an example and follow its guide. The shared client uploads CSV data, updates a report in two native turns, downloads JSON/Markdown/SVG, checks the result, and deletes the session. Each session owns one Sandbox. Long-lived model credentials remain in FC; Sandboxes receive temporary credentials. Qoder uses official SATs; the other examples use a model proxy.

[HTTP API](shared/API.en.md) · [Deployment and cleanup](shared/DEPLOY.en.md) · [Complete client](shared/example.py) · [Contributing](CONTRIBUTING.md) · [Issues](https://github.com/Alibaba-Agent-Sandbox/awesome-examples/issues)
