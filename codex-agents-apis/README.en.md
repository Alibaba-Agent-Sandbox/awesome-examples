# Serve Codex over HTTP with Function Compute and Agent Sandbox

[中文](README.md)

Give a trusted application one HTTPS endpoint for multi-turn coding tasks. Each session owns one Alibaba Cloud Agent Sandbox. A user can ask Codex to write a sales report, send another message to update the same file, and download either turn's copy. The client needs the function URL and an application key.

The [FC handler](serving/index.py) authenticates requests and uses a pinned [Agent Sandbox Python SDK](https://github.com/Alibaba-Agent-Sandbox/agent-sandbox-python-sdk/tree/606ef9c7edb05fe6469350ce542203f3a4e838cd) to create, reconnect to and release the instance. The [worker](sandbox/worker.py) runs Codex, keeps its native thread and stores turn results inside the instance. FC can scale between requests. The HTTP operations below define the example's API.

## Prepare the Sandbox template

Use a region and Team with the second-generation MicroVM runtime enabled. You need access to a container registry the region can pull from and Docker Buildx with Linux AMD64 support. From the repository root, choose a fresh tag in your own registry.

```bash
cd codex-agents-apis
export IMAGE='your-registry.example.com/your-namespace/codex-agents:v1'
docker login "${IMAGE%%/*}"
docker buildx build --platform linux/amd64 --provenance=false -t "$IMAGE" --push ./sandbox
```

1. In the Agent Sandbox console, select the region, then **Express → your Team → Sandbox templates → Create template**.
2. Choose a second-generation Linux AMD64 MicroVM and the custom image you pushed. Authorize the registry pull if it is private. Start with 2 vCPU and 4 GB of memory, and allow disk space for the image, workspace and session history.
3. Leave the startup command empty. The image enables the `codex-agents.service` systemd unit on port 8080. If the console offers a readiness command, use `curl -fsS http://127.0.0.1:8080/health`. Wait for the template to become ready and copy its ID, Team ID and region.
4. Obtain a Team API key from the same Team's **API Keys** page. FC uses this key when a client creates or accesses a session. Template setup uses the console, and Codex is installed inside the image. [Dockerfile](sandbox/Dockerfile) · [Template console](https://help.aliyun.com/zh/agent-sandbox/console-management-custom-templates) · [MicroVM image and startup requirements](https://help.aliyun.com/zh/agent-sandbox/build-and-manage-custom-templates-with-code/) · [Team API keys](https://help.aliyun.com/zh/agent-sandbox/api-key-management)

## Deploy the function

Use Docker, Node.js and Python 3 on the development machine. Install Serverless Devs. For the first deployment, configure the `default` Alibaba Cloud access alias using a RAM identity allowed to manage the function and its HTTP trigger. Reuse an existing alias if available. For a different alias, add `-a ALIAS` to build, deploy and remove. [Serverless Devs credentials](https://docs.serverless-devs.com/user-guide/builtin/config/)

```bash
npm install -g @serverless-devs/s@3.1.10
s config add
```

In the same Bash terminal, choose a function name unique within your region. Set the model provider's HTTPS API root, an accessible model that supports streamed Responses with tool calls, and the API key issued by that provider. Keep the generated application key for subsequent deployments and provide it only to trusted clients.

```bash
export EXAMPLE_NAME='my-codex-agents'
export SANDBOX_REGION='cn-hangzhou'
export SANDBOX_TEAM_ID='your-team-id'
export SANDBOX_TEMPLATE_ID='your-ready-template-id'
export MODEL_BASE_URL='https://api.openai.com/v1'
export MODEL_NAME='your-model-id'
read -rsp 'Sandbox Team API key: ' SANDBOX_API_KEY && echo
read -rsp 'Model API key: ' MODEL_API_KEY && echo
export SANDBOX_API_KEY MODEL_API_KEY
export AGENTS_API_KEY="$(python3 -c 'import secrets; print(secrets.token_hex(32))')"

SANDBOX_API_KEY=build-only MODEL_API_KEY=build-only AGENTS_API_KEY=build-only s build
s deploy
```

The build uses the FC Python runtime image. The build command supplies placeholders because build logs can show resolved configuration. Deployment sets the real function environment variables. Restrict access to function configuration and deployment logs. Copy the trigger's HTTPS public URL from the deployment output or from **Triggers** in the FC console. The function checks the client Bearer key. The instance endpoint requires its own platform-issued traffic token. [FC configuration](s.yaml) · [FC3 builds](https://docs.serverless-devs.com/user-guide/aliyun/fc3/build/) · [HTTP triggers](https://help.aliyun.com/en/functioncompute/http-trigger-invoking-function)

## Run a two-turn task

```bash
export AGENTS_API_URL='https://your-function-url'
python3 example.py
```

The [standard-library Python client](example.py) writes a two-day sales report, adds day three, downloads the Markdown for the final turn and releases the instance in a `finally` block. It checks that the downloaded report ends with the total of 38 books. The [Chinese guide](README.md) shows a report from an actual run.

For direct HTTP access, use `curl` and `jq` in the same shell.

```bash
root="${AGENTS_API_URL%/}/v1/agents/sessions"
auth="Authorization: Bearer $AGENTS_API_KEY"
sid=$(curl -fsS -X POST "$root" -H "$auth" -H 'Content-Type: application/json' \
  -d '{"agent":"codex"}' | jq -er .id)
url="$root/$sid"
turn=$(curl -fsS -X POST "$url/events" -H "$auth" -H 'Idempotency-Key: report-first' \
  -H 'Content-Type: application/json' \
  -d '{"events":[{"type":"agent.session.input.message","input":[{"role":"user","content":[{"type":"input_text","text":"Write a short report to result.md in the current directory."}]}]}]}' | jq -er .id)
curl -fsS "$url/turns/$turn" -H "$auth"
# Poll until completed. If artifacts includes result.md, download it.
curl -fsS "$url/turns/$turn/artifacts/result.md" -H "$auth" -o result.md
curl -fsS -X DELETE "$url" -H "$auth" -o /dev/null -w '%{http_code}\n'
```

| Operation | Result |
| --- | --- |
| `POST /v1/agents/sessions` with `{"agent":"codex"}` or `{}` | 201 and a session ID. Each call creates a new instance. If the reply is lost, use the function name in the instance's `application` metadata and the creation time to identify the resource, or let it expire. |
| `GET /v1/agents/sessions/{id}` | 200 with the instance's `sandbox_state`. |
| `POST /v1/agents/sessions/{id}/events` | 202 and a turn ID. Submit one user text message, up to 16,000 UTF-8 bytes. Reuse the same `Idempotency-Key` when retrying that message. Another input with the same key or another turn while one is running returns 409. |
| `GET /v1/agents/sessions/{id}/turns/{turn_id}` | `running`, `completed` with `output_text` and `artifacts`, or `failed` with an error code. Turns have a 180-second deadline. |
| `GET /v1/agents/sessions/{id}/turns/{turn_id}/artifacts/result.md` | The regular file named `result.md` at the workspace root when that turn finished, up to 256 KiB. Later edits preserve earlier snapshots. |
| `DELETE /v1/agents/sessions/{id}` | 204. Releases the instance and ends any running turn. Download needed artifacts first. |

Each deployment serves one trusted client group. Holders of the application key can create billable instances. The model key reaches the session's Sandbox during execution. Codex uses workspace-write permissions with networking disabled for its shell tools. Sessions start with a 600-second lifetime. Submitting, polling and downloading renew it when the backend reconnects. Reading the session's basic state does not renew it. Rotating the Team key invalidates existing session handles. Their instances remain manageable in the Sandbox console. [OpenAI Docs on non-interactive Codex](https://learn.chatgpt.com/docs/non-interactive-mode)

For `sandbox_worker_not_ready`, check the MicroVM template, image, systemd unit, Team and port 8080. For `sandbox_cleanup_pending`, retry DELETE with the ID in the error. For `codex_failed`, check model access, outbound connectivity and streamed Responses tool support. To take the example down, release active sessions, run `s remove` from this directory and confirm the function and region. Remove an exclusively owned template and image tag from their respective consoles. Shared Team resources stay under their owners' control.
