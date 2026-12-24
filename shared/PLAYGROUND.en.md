# Playground and temporary domain

[简体中文](PLAYGROUND.md) · [Deployment](DEPLOY.en.md) · [HTTP API](API.en.md)

Deploy one Sandbox template, then the selected agent's Serving function. Configure the template name or ID, agent, model and authentication in Serving. Other Agents keep long-lived model keys in Serving; Qoder PAT mode passes the personal credential to the session Sandbox at runtime. Each session runs in its own Sandbox; the UI and API use the same Serving deployment.

For Qoder, the [illustrated console guide (Chinese)](TRY-IMAGES.md) shows how to create a Sandbox template and an FC web function from the supplied images.

## Enable the UI

The [environment template](https://agents-api-examples-hz-7b54e2.oss-cn-hangzhou.aliyuncs.com/qoder/20261222/qoder-image-env.json) for the Qoder image already sets `AGENTS_API_UI_ENABLED` to `true`. Open the JSON in a text editor and copy the entire file. Replace the placeholders only in your own FC configuration.

For a source deployment, set the following in your terminal before running `s build` and `s deploy`.

```bash
export AGENTS_API_UI_ENABLED=true
```

Open `/ui` (or `/`) on Serving and start using it immediately. The page loads deployment configuration and displays the current Agent; sending your first task starts a Sandbox. No login or application key is required. The deployer configures the Sandbox Team Key, model key and Qoder PAT through Serving environment variables. The current UI uses Chinese labels.

- Send a task directly: the playground creates a Sandbox, uploads staged files and starts execution. Later messages reuse that session. The sample prepares a CSV and a task producing JSON, a report and a chart; press Send to start. You can inspect progress, cancel work, download artifacts and release sessions.
- The reference shows each operation's parameters, nested input and response schemas, allows real requests, and copies ready-to-run cURL. The downloadable OpenAPI follows the repository contract.

- Best practices (「最佳实践」) includes the full Chinese article on suitability, local versus service usage, harness reuse and verifiable real cases, plus staged sample tasks. It offers the deployment guide, detailed article and steps-only guide as PDFs, and an offline Markdown/HTML/image bundle. All documents ship with Serving; reading or downloading them creates no Sandbox.

New conversation (「新对话」) opens a blank draft; its billable Sandbox starts only when you send the first message. Files are staged in page memory until send and can be removed beforehand. Each file is limited to 1 MiB, with up to 16 input files per session. Once creation succeeds, an upload or submission failure retains the session and unsent content for inspection or a later explicit attempt.

The session selector switches between sessions created or connected in this page and preserves their unsent drafts. Connect session (「连接会话」) accepts an existing Session ID. The selector and drafts live only in page memory; reconnect after a reload. Starting or switching conversations does not release older instances. Keep their IDs, download outputs and release each session explicitly.

The workspace fills the viewport with independently scrolling conversation, file and reference panels. On mobile, use 「文件与进度／返回对话」 to switch between the inspector and conversation. Each collection shows the latest 100 records; use the reference's pagination inputs for older records. Polling continues until the terminal state and complete results have been retrieved, without a four-minute browser deadline. Reads run roughly every two seconds in the foreground and five seconds in the background, subject to browser throttling. Transient network failures, 408, 429 and server errors retry with a delay capped at ten seconds. Rejected reads or unavailable sessions retain results and report the problem. Switching sessions synchronizes the selected session only; returning to the foreground resumes immediately, and manual refresh also checks again. Polling renews the Sandbox lifetime. Closing the page does not release it. A timeout does not prove a write failed; the UI does not replay writes automatically.

The top-right HTTP requests button opens a drawer of the latest 500 API requests from this page. Select a request to inspect its timestamp, duration, method, path, query, headers, JSON, response and actual Request ID / FC Request ID. Binary responses show type and size; text longer than 32000 characters is explicitly truncated. History stays in page memory.

Progress shows start/end times, elapsed time, last query time, Turn ID and timestamped tool events with Event IDs. Submission and status-query request IDs link to their request details. Tool events and Event IDs are shown inline. Failed queries retain received results and show their retry or stop reason. A session returning 404 is shown as unavailable rather than still executing.

Conversation replies support sanitized Markdown headings, lists, code, quotes, links and tables. Raw HTML is shown literally and reply images are not loaded. The task title, status and Session ID share one conversation header; inputs and outputs share the task files panel. Polling retrieves tool progress and the complete final response, not token-by-token SSE.

The API reference explains partial OpenAI Agents API compatibility; the downloadable OpenAPI describes this service.

Omit the variable or set `AGENTS_API_UI_ENABLED=false` to return 404 for all UI assets, documentation and configuration routes while keeping business APIs available.

## Request a test domain

In an FC custom container, the account ID is read from the platform-provided `FC_ACCOUNT_ID`; do not add `ALIBABA_CLOUD_ACCOUNT_ID` to the function environment. Temporary credentials come from the execution role.

Set `AGENTS_API_DOMAIN_ENABLED=true` and assign an FC execution role with the permissions below. Choose the role in the console or set `props.role` to the role ARN in Serverless Devs. The route accepts no caller-supplied cloud credentials, account, region or function. Its target is the deployment's `EXAMPLE_NAME` in `SANDBOX_REGION`.

After deployment, open the function details in FC. Verify that the execution role with the required permissions is assigned to this function and that `EXAMPLE_NAME` exactly matches the function name. Include any suffix added by FC, such as `-1` in `qoder-workshop-1`. Do not infer the name from the trigger URL or use another function's name. The domain could point to the wrong function.

Open the function's **Triggers** tab in FC. Copy the HTTP trigger's **public HTTPS URL** and choose one of the following methods.

### Event page

The [event page](https://event.serverless-sandbox.com/) is for this event only. It supports public Qoder HTTP triggers in Hangzhou with authentication disabled. Paste the URL and click **生成体验域名** (Generate a test domain). Choose **打开体验页** to open the result or **复制网址** to copy it. The event service in Singapore receives the URL over HTTPS and submits the request to your function. Do not submit credentials or signed URLs.

### Local cURL

Replace `TRIGGER_URL` with the full public HTTPS URL without a trailing slash. These commands call your function directly and assume a trigger with authentication disabled. Paste the entire command and press Enter once at the end.

**Windows (PowerShell or Command Prompt)**

```powershell
curl.exe -sS -m 120 -X POST "TRIGGER_URL/v1/agents/preview-domain"
```

**Linux / macOS**

```bash
curl -sS -m 120 -X POST "TRIGGER_URL/v1/agents/preview-domain"
```

You can omit the request body or send an empty JSON object `{}`. To see response headers, replace `-sS` with `-i -sS` before submitting. Record the `x-fc-request-id` header and any error code.

Open the full **`url`** from the JSON response in your browser. If the request times out or the result is uncertain, check the domain binding in FC before retrying.

### Validity and binding

Following `fc3-domain`, the route obtains a challenge, creates a temporary verification function, requests a `*.fc.devsapp.net` domain, deletes the helper and binds the current Serving. It returns `domain_name`, `url`, `protocol`, `https_configured`, `validity` and `expires_at`. The issuer provides no precise expiry timestamp, so `expires_at` is `null`.

The temporary domain is valid for **24 hours** for testing only. Request it again after expiry. Expiry does not renew the domain or delete Serving. An existing binding to another function or path returns `domain_binding_conflict` without overwriting it. [Validity policy](https://help.aliyun.com/en/functioncompute/the-temporary-domain-name-devsapp-net-provided-by-the-serverless-devs-community-has-been-changed-from-30-days-to-1-day) · [fc3-domain implementation](https://github.com/devsapp/fc3-domain/blob/48f49d18eb809959e63b29f7906f5d32761066bc/src/impl/custom_domain.ts)

Automatic issuance configures HTTP only; it does not issue a TLS certificate. Use the returned protocol. To use HTTPS, configure a certificate first or use an existing HTTPS application endpoint.

Failed helper cleanup returns `domain_helper_cleanup_pending` with the remaining function identity. Failed binding returns `domain_binding_pending` with the domain. Inspect those resources before an explicit retry. The shared `serverless-devs-check` service is retained because other Serverless Devs applications may use it.

## Domain permissions

Create an execution role in RAM that trusts `fc.aliyuncs.com` and grant the permissions below. In the FC console, select it under **Configuration → Advanced Settings → Permissions → Function Role**, deploy, and verify the saved role. The deployer needs `ram:PassRole` on that role's ARN. See the [role setup and removal instructions in Chinese](TRY-IMAGES.md#4-为模板查询和临时域名准备函数角色).

| Purpose | RAM action | Scope of the minimal Hangzhou policy |
| --- | --- | --- |
| Check the target function | `fc:GetFunction` | The exact Serving function |
| Inspect and create the verification service | `fc:GetService`, `fc:CreateService` | `serverless-devs-check` |
| Manage verification functions | `fc:GetFunction`, `fc:CreateFunction`, `fc:DeleteFunction` | `functions/domain*` in that service |
| Create and remove verification triggers | `fc:CreateTrigger`, `fc:DeleteTrigger` | `triggers/httpTrigger` on those verification functions |
| Inspect and bind the domain | `fc:GetCustomDomain`, `fc:CreateCustomDomain` | The exact preview domain for this function |
| Resolve a template name during session creation | `sandbox:ListTemplates` | `*`. Only needed for lookup by name, independent of domain issuance |

Select **Cloud Service → Function Compute** when creating the role. RAM generates its trust policy. Use the [FC trust JSON](https://agents-api-examples-hz-7b54e2.oss-cn-hangzhou.aliyuncs.com/qoder/20261224/qoder-role-trust.json) only for manual trust setup on a dedicated role. If RAM reports `Role trust policy syntax error resource`, cancel the edit and verify that the role already trusts FC. Keep `Resource` in the execution policy. Paste it under **Permissions → Policies → Create Policy → JSON**, then attach the policy to the role.

For an isolated workshop account using exactly `agents-api-demo`, paste the [default-name policy](https://agents-api-examples-hz-7b54e2.oss-cn-hangzhou.aliyuncs.com/qoder/20261224/qoder-role-demo.json) as supplied. The account field is a wildcard. The Hangzhou business function name is fixed, so it excludes `agents-api-demo-1`. For a shared account or a different name, [download the guides](https://agents-api-examples-hz-7b54e2.oss-cn-hangzhou.aliyuncs.com/qoder/20261224/agents-api-guides.zip), extract the ZIP and open section 4.2 of `TRY-IMAGES.html` in a browser. Provide the role ARN and actual function name to download or copy a locally generated, scoped policy.

To fill in the [minimal policy](https://agents-api-examples-hz-7b54e2.oss-cn-hangzhou.aliyuncs.com/qoder/20261224/qoder-role-minimal.json) manually, replace every `REPLACE_ACCOUNT_ID` and `REPLACE_FUNCTION_NAME`. **Whenever the function name changes, update `EXAMPLE_NAME` and both the function and domain in the policy.** Lowercase the name and replace underscores with hyphens only in the domain. The policy uses the Alibaba Cloud account ID. For `SANDBOX_TEAM_ID`, copy the ID from Manage Teams in Sandbox. The template and API key must belong to that Team.

The [temporary workshop policy](https://agents-api-examples-hz-7b54e2.oss-cn-hangzhou.aliyuncs.com/qoder/20261224/qoder-role-workshop.json) can read other Hangzhou functions' configurations and create bindings for other matching preview domains. Use it only in an isolated event account. Revoke the grant afterwards. Domain expiry leaves grants in place.

## Local Serving and storage

With the server configuration from the deployment guide:

```bash
pip install -r shared/serving/requirements.txt
AGENTS_API_UI_ENABLED=true python shared/serving/serve.py --port 8080
```

Open `http://127.0.0.1:8080/ui`. Local Serving still calls real Sandbox resources. The model proxy must have an HTTPS address reachable from the Sandbox, not the workstation's loopback address. For local domain issuance, also configure the official RAM credential chain and `ALIBABA_CLOUD_ACCOUNT_ID`; the target FC function must already exist.

Session SQLite and files currently reside inside each Sandbox and disappear when it is released. The planned choices are OSS objects for experience-mode session data and files without deploying a database, and RDS for production structured session data. OSS is an object store, not a database. Neither backend is implemented yet.

To stop the experience, disable both switches. To remove resources, release sessions, delete this deployment's FC domain binding by its real name, then remove Serving and owned templates using the deployment guide. Disabling UI, domain expiry and Sandbox deletion are separate operations.
