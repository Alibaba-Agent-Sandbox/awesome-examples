# Deployment, customization and cleanup

[中文](DEPLOY.md) · [HTTP API](API.en.md) · [Examples](../README.en.md)

This guide covers building the Sandbox image from source and deploying FC through Serverless Devs. Each deployment uses one agent and one model. API callers only need the deployed HTTPS address to run the [Python client](example.py).

To try Qoder in the console, follow the [illustrated steps](QUICKSTART.md) to create a Sandbox template and an FC web function from the supplied images. The [full deployment guide](TRY-IMAGES.md) lists both image addresses, startup settings, role permissions and a copyable environment template. Both guides are in Chinese.

```mermaid
flowchart LR
    Client[Application client] --> FC[FC: business API, lifecycle, model proxy]
    FC --> Sandbox[One Sandbox per session: native Agent and workspace]
    Sandbox -->|Temporary credential| FC
    FC -->|Upstream key| Model[Model provider]
    FC -->|Qoder only: exchange SA key for SAT| Qoder[Qoder]
    Sandbox -->|Qoder only: inference with PAT or SAT| Qoder
```

## 1. Image and template

Prepare a region and Team supporting generation-two MicroVM, an image registry accessible from that region, Docker Buildx and Node.js 22. Clone the complete repository. Run from its root; replace the example directory for another Agent.

```bash
export DEMO=codex-agents-apis
export IMAGE='your-registry/namespace/agent-api:your-version'
docker login "${IMAGE%%/*}"
docker buildx build --platform linux/amd64 --provenance=false \
  -f "$DEMO/sandbox/Dockerfile" -t "$IMAGE" --push .
```

The build context is the repository root because images reuse `shared/sandbox/`. Native dependencies are pinned. Qoder also verifies the CLI archive checksum; Antigravity installs hashed Python dependencies.

In the Agent Sandbox console select the region, Express edition and Team. Create a generation-two Linux AMD64 custom-image template, provide the complete image address and authorize private-registry pulls. Start with 2 vCPU and 4096 MB, then size for the workload; this is not a verified minimum. The image enables `agent-api.service`; leave the start-command override empty. Wait for ready and record the real template ID, Team ID and region. Obtain an existing Team API key from its administrator; this recipe does not automatically create management keys.

[Console templates](https://help.aliyun.com/zh/agent-sandbox/console-management-custom-templates) · [Generation-two images](https://help.aliyun.com/zh/agent-sandbox/build-and-manage-custom-templates-with-code/) · [Team keys](https://help.aliyun.com/zh/agent-sandbox/api-key-management)

## 2. Deployment identity and permissions

RAM credentials are for Serverless Devs on the deployment machine and console operations. The Team key is for FC's instance lifecycle calls. An AK/SK alone does not grant permissions. A RAM administrator must attach the policy to the actual RAM user or role, then configure the `default` Serverless Devs alias using that identity.

| Task | RAM Action | Resource scope |
| --- | --- | --- |
| Create, read, update, delete FC function | `fc:CreateFunction`, `fc:GetFunction`, `fc:UpdateFunction`, `fc:DeleteFunction` | These FC 2023-03-30 operations currently declare `*` |
| Manage HTTP trigger | `fc:CreateTrigger`, `fc:GetTrigger`, `fc:UpdateTrigger`, `fc:DeleteTrigger`, `fc:ListTriggers` | Currently declared as `*` |
| Select Team and manage template in console | `sandbox:ListTeams`, `sandbox:CreateTemplate`, `sandbox:ListTemplates`, `sandbox:GetTemplate`, `sandbox:DeleteTemplate` | These Sandbox 2026-08-20 operations currently declare `*` |
| FC creates, connects and releases instances | This recipe uses a Team API key | That key's Team; an explicit real template ID |
| Push images and authorize private pulls | Push/pull authorization for the chosen ACR instance | Administrator scopes access to the target repository using that ACR edition |

The following limits Actions to function and template operations. Remove the second statement when using an administrator-managed template. Service activation, registry setup, optional logs, execution roles and networking need their own applicable permissions. This policy does not grant API-key creation or reset. [FC authorization reference](https://api.aliyun.com/document/FC/2023-03-30/ram) · [Sandbox authorization reference](https://api.aliyun.com/document/Sandbox/2026-08-20/ram)

```json
{"Version":"1","Statement":[
  {"Effect":"Allow","Action":["fc:CreateFunction","fc:GetFunction","fc:UpdateFunction","fc:DeleteFunction","fc:CreateTrigger","fc:GetTrigger","fc:UpdateTrigger","fc:DeleteTrigger","fc:ListTriggers"],"Resource":"*"},
  {"Effect":"Allow","Action":["sandbox:ListTeams","sandbox:CreateTemplate","sandbox:ListTemplates","sandbox:GetTemplate","sandbox:DeleteTemplate"],"Resource":"*"}
]}
```

```bash
npm install -g @serverless-devs/s@3.1.10
s config add
cd "$DEMO"
```

Reuse an existing alias if available. For an alias other than `default`, append `-a ALIAS` to subsequent `s` commands. [Serverless Devs credentials](https://docs.serverless-devs.com/user-guide/builtin/config/)

## 3. Service configuration

In the same Bash terminal:

```bash
export EXAMPLE_NAME='my-codex-api'
export SANDBOX_REGION='cn-hangzhou'
export SANDBOX_TEAM_ID='actual-team-id'
export SANDBOX_TEMPLATE_ID='actual-ready-template-id'
export MODEL_BASE_URL='https://api.openai.com'
export MODEL_NAME='your-accessible-model-id'
export AGENTS_API_URL='https://configure-after-deploy.invalid'
read -rsp 'Sandbox Team API key: ' SANDBOX_API_KEY; echo
read -rsp 'Model API key: ' MODEL_API_KEY; echo
export SANDBOX_API_KEY MODEL_API_KEY
```

Serving also accepts `SANDBOX_TEMPLATE_NAME`. Remove `SANDBOX_TEMPLATE_ID` when using a name: exactly one must be configured. Grant the FC execution role `sandbox:ListTemplates` for the target Team (the current policy resource scope is `*`). Serving resolves one matching template before creating a Sandbox; a missing or ambiguous name does not create an instance. The existing Serverless Devs recipes still pass a template ID; update their environment-variable key and value when choosing the name path.


`MODEL_BASE_URL` is the API root before the version path, without `/v1` or `/v1beta`. A Qwen-compatible endpoint may use `https://dashscope.aliyuncs.com/compatible-mode`. The model must handle tool calls and their results; a successful plain-text request is insufficient. Each Agent README identifies its protocol.

For Qoder, configure your personal `QODER_PAT`, or use `QODER_SERVICE_ACCOUNT_KEY` for organization SAT exchange. Do not configure both. Neither `MODEL_BASE_URL` nor `MODEL_API_KEY` is needed. Select an account-accessible `MODEL_NAME`. See [Qoder configuration and credential boundaries](../qoder-agents-apis/README.en.md#configure-qoder).

| Setting | Source and use |
| --- | --- |
| `SANDBOX_REGION/TEAM_ID/TEMPLATE_ID` | Actual console targets in the same region |
| `SANDBOX_API_KEY` | Existing Team key from its administrator; retained in FC for instance management and temporary model credential signing |
| `MODEL_API_KEY` | Model provider credential; FC only, never baked into images or Sandbox environment |
| `QODER_PAT` | Qoder only; created in Account → Integrations and passed to the session Sandbox native SDK at runtime |
| `QODER_SERVICE_ACCOUNT_KEY` | Qoder only, supplied by the organization administrator; FC exchanges it for SATs |
| `AGENTS_API_URL` | Actual HTTPS function URL, also used as the model proxy address |
| `EXAMPLE_NAME` | Unique regional function name and part of deployment identity |

Anyone permitted to read FC configuration can read its environment variables. Protect the deployment terminal and Serverless Devs logs. Use placeholders for builds; never commit function configuration or build artifacts containing credentials.

```bash
SANDBOX_API_KEY=build-only MODEL_API_KEY=build-only \
  QODER_PAT= QODER_SERVICE_ACCOUNT_KEY=build-only s build
s deploy
```

After the first deployment, copy the HTTPS HTTP-trigger URL from FC, set it, and update the same function:

```bash
export AGENTS_API_URL='https://actual-function-public-address'
s deploy
```

The Sandbox's model calls can now return to trusted Serving. Proxy and SAT configurations reject the placeholder address; Qoder PAT mode does not need a model callback. Business APIs and the UI are directly accessible without an application key. The internal model proxy still requires a temporary credential, and the Sandbox's port 8080 remains protected by its traffic token. Do not distribute the Team or upstream model key to API callers.

Visitors can create billable sessions, and a Session ID grants access to its session. Configure endpoint access for your intended audience. When upgrading, remove the old `AGENTS_API_KEY` environment variable; finish active proxy-model turns before updating Serving.

## 4. Call the API

From the repository root, run `python3 shared/example.py`. It creates a billable instance, uploads two CSV revisions, asks the native Agent for three files, independently validates them, then deletes the session. See the [HTTP reference](API.en.md).

## Customization and cleanup

- Change tasks through prompts, CSV inputs, `output_paths` and business assertions. Store business labels in `metadata`; these are not authorization, cloud-resource filtering or billing attribution.
- Install business dependencies in the Agent's Dockerfile. Adjust permitted tools, model and instructions in `shared/sandbox/runners.py` or its two SDK bridges. The recipes intentionally allow unattended file/command work within one trust boundary. Worker, Agent and session records share a Linux user and are not an independent audit domain against hostile tenants.
- Limits live in worker, files and model_proxy: 180 seconds per turn, 32 turns per session, 1 MiB per input/output file, up to eight requested output files and 4 MiB per turn, 32 MiB of stored artifacts. There is no cross-FC-instance request-rate or budget ledger. Proxy credentials can remain usable until expiry after cancellation/deletion; Qoder SATs likewise follow the issuer's expiry.
- FC buffers model responses: at most 4 MiB, with a 60-second upstream read timeout. It is not a realtime SSE proxy. Poll the business progress endpoint.
- Creation sets a 600-second Sandbox lifetime. Existing-session calls use SDK connect to extend it to 600 seconds; continuous polling keeps it alive. Native history, SQLite, inputs and artifacts disappear with the instance. There is no external database or automatic recovery.
- Download first, then `DELETE /v1/agents/sessions/{id}`. Success returns a deletion confirmation; 404 means the target is not currently visible. A timeout or 5xx does not prove deletion. Retain the Session ID for reconciliation or use the real Sandbox ID in the console.
- To retire the application, run `s remove` from its example directory to remove its function and HTTP trigger. Delete owned templates by actual ID in the console, then clean up owned images. Shared Teams, existing keys and shared registries are not automatically deleted.
- When upgrading the original Codex recipe, finish old sessions and download their results before replacing the image and FC code. This version changes the worker protocol and Session signing and uses `MODEL_BASE_URL` without the version path. Old sessions do not resume into the new worker. `Artifact.path` is now relative to the workspace; update clients that interpret that field.

## Browser experience

Enable `AGENTS_API_UI_ENABLED=true` before deploying the same Serving function. The optional domain route completes template → Serving → cURL domain issuance → browser testing. See [UI, domain permissions and local SQLite](PLAYGROUND.en.md).
