# Google Antigravity Agents API

[中文](README.md) · [HTTP API](../shared/API.en.md) · [OpenAPI](../shared/openapi.yaml)

Add Google Antigravity to a backend: upload CSV data, generate and update a report across two turns, poll tool progress, and download JSON, Markdown and SVG files. The real native runtime runs inside one Sandbox and resumes its own conversation and workspace. This example uses the official Python SDK and local Antigravity harness, not the IDE UI.

| Setting | This example |
| --- | --- |
| Agent ID | `antigravity` |
| Pinned native version | SDK 0.1.24 |
| Model protocol | Gemini GenerateContent |
| Example `MODEL_BASE_URL` | `https://generativelanguage.googleapis.com` (without `/v1`) |

The model endpoint must support Gemini GenerateContent tool calls. Keep the upstream API key in FC; the Sandbox receives a proxy token valid for 240 seconds.

1. Follow the [deployment guide](../shared/DEPLOY.en.md): build this [Dockerfile](sandbox/Dockerfile) and create a generation-two Sandbox template in the console.
2. Configure this Agent's model and deploy FC using this directory's [s.yaml](s.yaml).
3. Set `AGENTS_API_URL`, then run from the repository root:

```bash
python3 shared/example.py
```

The [complete client](../shared/example.py) independently checks totals of 31 and 38, JSON fields, report text and SVG, then releases the session. Model output is nondeterministic; a completed turn alone does not prove a correct business result.

Each session runs one turn at a time, with a 180-second turn deadline and 32-turn maximum. Download results before deleting the session: files and history live with its Sandbox. Progress is polled; SSE, steering and human approval are not implemented. Business routes are directly accessible within the deployment's trust boundary. This is not a multi-tenant authorization or account-budget service. [API and limits](../shared/API.en.md) · [Customization and cleanup](../shared/DEPLOY.en.md#customization-and-cleanup)

[Native documentation](https://antigravity.google/docs/sdk/authentication/) · [Serving source](../shared/serving/index.py) · [Native adapters](../shared/sandbox/runners.py)
