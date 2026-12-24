# Qoder Agents API

[中文](README.md) · [HTTP API](../shared/API.en.md) · [OpenAPI](../shared/openapi.yaml)

Add Qoder to a backend: upload CSV data, generate and update a report across two turns, poll tool progress, and download JSON, Markdown and SVG files. The real native runtime runs inside one Sandbox and resumes its own conversation and workspace.

| Setting | This example |
| --- | --- |
| Agent ID | `qoder` |
| Pinned native version | CLI 1.1.89 / SDK 1.0.62 |
| Model protocol | Qoder PAT or SAT |

Each deployer provides their own Qoder credential. Create a personal PAT under Account → Integrations and configure Serving through `QODER_PAT`; never put it in code, images or templates. An organization Service Account key with short-lived SAT exchange is also supported.

## Try Qoder in the console

[Online workshop guide (Chinese)](https://event.serverless-sandbox.com/#guide) · [Watch the demo (Chinese)](https://event.serverless-sandbox.com/#video) · [Illustrated steps (Chinese)](../shared/QUICKSTART.md) · [Full guide (Chinese)](../shared/TRY-IMAGES.md) · [Download environment JSON](https://agents-api-examples-hz-7b54e2.oss-cn-hangzhou.aliyuncs.com/qoder/20261222/qoder-image-env.json)

1. Once the image provider publishes `v0.0.2`, create a Sandbox template in Hangzhou using `fc-e2b-registry.cn-hangzhou.cr.aliyuncs.com/runtime-v2/qoder-agents-apis:v0.0.2`. Follow the illustrated steps for the start command and readiness check.
2. Create an FC web function using the container image `cap-demo-public-registry.cn-hangzhou.cr.aliyuncs.com/cap-app/qoder:agents-api-serving-20261216-guides-v1`. Keep the default startup command and set the listening port to `8080`.
3. Open the [workshop](https://event.serverless-sandbox.com/#config), enter your PAT and choose a model after authorizing the lookup, or enter a model ID manually. For lookup only, the Singapore workshop service forwards the PAT to Qoder without saving it. Enter the Team ID and Sandbox API key, check the template and function names and copy the browser-generated JSON into FC. Configure the role and trigger as shown in the guide.
4. Copy the trigger's public HTTPS URL. Paste it into the [event page](https://event.serverless-sandbox.com/#domain) or [request a domain directly with cURL](../shared/PLAYGROUND.en.md#request-a-test-domain). Open the returned URL. The event page is for this event only. The temporary domain is valid for **24 hours**.

## Deploy from source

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
