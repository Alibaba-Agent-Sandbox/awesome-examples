# Qoder Agents API

[中文](README.md) · [HTTP API](../shared/API.en.md) · [OpenAPI](../shared/openapi.yaml)

Add Qoder to a backend: upload CSV data, generate and update a report across two turns, poll tool progress, and download JSON, Markdown and SVG files. The real native runtime runs inside one Sandbox and resumes its own conversation and workspace.

| Setting | This example |
| --- | --- |
| Agent ID | `qoder` |
| Pinned native version | CLI 1.1.89 / SDK 1.0.62 |
| Model protocol | Qoder PAT or SAT |

Each deployer provides their own Qoder credential. Create a personal PAT under Account → Integrations and configure Serving through `QODER_PAT`; never put it in code, images or templates. An organization Service Account key with short-lived SAT exchange is also supported.

1. Follow the [deployment guide](../shared/DEPLOY.en.md): build this [Dockerfile](sandbox/Dockerfile) and create a generation-two Sandbox template in the console.
2. Configure this Agent's model and deploy FC using this directory's [s.yaml](s.yaml).
3. Set `AGENTS_API_URL`, then run from the repository root:

```bash
python3 shared/example.py
```

The [complete client](../shared/example.py) independently checks totals of 31 and 38, JSON fields, report text and SVG, then releases the session. Model output is nondeterministic; a completed turn alone does not prove a correct business result.

Each session runs one turn at a time, with a 180-second turn deadline and 32-turn maximum. Download results before deleting the session: files and history live with its Sandbox. Progress is polled; SSE, steering and human approval are not implemented. Business routes are directly accessible within the deployment's trust boundary. This is not a multi-tenant authorization or account-budget service. [API and limits](../shared/API.en.md) · [Customization and cleanup](../shared/DEPLOY.en.md#customization-and-cleanup)

[Native documentation](https://docs.qoder.com/cli/sdk/authentication) · [Serving source](../shared/serving/index.py) · [Native adapters](../shared/sandbox/runners.py)

## Configure Qoder

Read your own PAT in the deployment terminal, then follow the build and deploy guide:

```bash
read -rsp 'Qoder personal PAT: ' QODER_PAT; echo
export QODER_PAT
unset QODER_SERVICE_ACCOUNT_KEY
export MODEL_NAME='a-model-id-available-to-your-account'
export AGENTS_API_UI_ENABLED=true
```

Use the official SDK's `getAvailableModels()` to query the available models. Set `MODEL_NAME` to an entry's `value`; `displayName` is a display label. See [listing models](https://docs.qoder.com/cli/sdk/model-policy#runtime-operations).

Serving passes the PAT over the protected HTTPS worker interface to the session Sandbox, then through process stdin to the official SDK's `accessToken()`. This example does not write it to workspace files, command arguments or business logs. It remains a long-lived personal credential available to the native runtime; it is not a temporary token or isolated from code in the same Sandbox. Run trusted tasks only. Update Serving after expiry or revocation. Qoder account limits apply to PAT automation.

To keep long-lived credentials in Serving, clear `QODER_PAT` and configure `QODER_SERVICE_ACCOUNT_KEY` from your organization administrator. Serving exchanges it for a SAT lasting at most 240 seconds, delivered through the native host callback. Configure exactly one credential; supplying both is rejected. Select a model ID from the account's available models rather than assuming a shared alias.

Open the browser and start using the UI; the deployer configures the PAT through Serving environment variables. See [UI, temporary domains and local startup](../shared/PLAYGROUND.en.md).
