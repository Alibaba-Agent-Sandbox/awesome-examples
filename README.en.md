# Agent Sandbox application examples

[中文](README.md)

Deploy a native coding agent behind an HTTP API. Each example contains a pinned native runtime, Sandbox image recipe, FC configuration and usage guide.

| Example | Model interface |
| --- | --- |
| [Codex](codex-agents-apis/README.en.md) | Responses |
| [Claude Code](claude-code-agents-apis/README.en.md) | Anthropic Messages |
| [Qwen Code CLI](qwen-code-agents-apis/README.en.md) | Chat Completions |
| [OpenCode](opencode-agents-apis/README.en.md) | Chat Completions |
| [Qoder](qoder-agents-apis/README.en.md) | Qoder PAT / SAT |
| [Google Antigravity](antigravity-agents-apis/README.en.md) | Gemini GenerateContent |

Clone this repository, select an example and follow its guide. The shared client uploads CSV data, updates a report in two native turns, downloads JSON/Markdown/SVG, checks the result, and deletes the session. Each session owns one Sandbox. Other Agents keep upstream keys in FC and use temporary proxy credentials. Qoder supports a personal PAT passed to the session Sandbox at runtime, or a Service Account with short-lived SATs.

[HTTP API](shared/API.en.md) · [Deployment and cleanup](shared/DEPLOY.en.md) · [Complete client](shared/example.py) · [Contributing](CONTRIBUTING.md) · [Issues](https://github.com/Alibaba-Agent-Sandbox/awesome-examples/issues)

Deploy a template and Serving function, then enable the built-in documentation and online testing UI with `AGENTS_API_UI_ENABLED=true`. See [UI and temporary domains](shared/PLAYGROUND.en.md).

With prepared Sandbox and Serving images, follow the [illustrated console guide (Chinese)](shared/TRY-IMAGES.md) for field-by-field configuration, permissions, domain issuance, two-turn tasks and downloads.

Read [when to use Agents API](shared/BEST-PRACTICES.md) or the [steps-only quickstart](shared/QUICKSTART.md), both in Chinese. The built-in Guide includes the full article, three PDF downloads and an offline bundle with Markdown, HTML and images.
