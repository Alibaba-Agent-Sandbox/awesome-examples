# Qoder Agents API

[中文](README.md) · [HTTP API](../shared/API.en.md) · [OpenAPI](../shared/openapi.yaml)

Add Qoder to a backend: upload CSV data, generate and update a report across two turns, poll tool progress, and download JSON, Markdown and SVG files. The real native runtime runs inside one Sandbox and resumes its own conversation and workspace.

| Setting | This example |
| --- | --- |
| Agent ID | `qoder` |
| Pinned native version | CLI 1.1.89 / SDK 1.0.62 |
| Model protocol | Qoder SAT |
| Example `MODEL_BASE_URL` | `https://openapi.qoder.sh` (without `/v1`) |

Qoder requires an organization Service Account key. Serving exchanges it through the official endpoint and passes only a SAT lasting at most 240 seconds. A PAT or cached workstation login is not a replacement.

1. Follow the [deployment guide](../shared/DEPLOY.en.md): build this [Dockerfile](sandbox/Dockerfile) and create a generation-two Sandbox template in the console.
2. Configure this Agent's model and deploy FC using this directory's [s.yaml](s.yaml).
3. Set `AGENTS_API_URL` and `AGENTS_API_KEY`, then run from the repository root:

```bash
python3 shared/example.py
```

The [complete client](../shared/example.py) independently checks totals of 31 and 38, JSON fields, report text and SVG, then releases the session. Model output is nondeterministic; a completed turn alone does not prove a correct business result.

Each session runs one turn at a time, with a 180-second turn deadline and 32-turn maximum. Download results before deleting the session: files and history live with its Sandbox. Progress is polled; SSE, steering and human approval are not implemented. One application key covers one trust boundary. This is not a multi-tenant authorization or account-budget service. [API and limits](../shared/API.en.md) · [Customization and cleanup](../shared/DEPLOY.en.md#customization-and-cleanup)

[Native documentation](https://docs.qoder.com/cli/sdk/authentication) · [Serving source](../shared/serving/index.py) · [Native adapters](../shared/sandbox/runners.py)
