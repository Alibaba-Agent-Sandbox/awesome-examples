# Agent API reference

[中文](API.md) · [OpenAPI 3.1](openapi.yaml) · [Complete Python client](example.py) · [Deployment](DEPLOY.en.md)

All examples expose the same HTTP contract, with one native agent fixed at deployment. This is this project's session service; matching paths do not imply full OpenAI Agents API compatibility. The Codex [OpenAI Python client example](../codex-agents-apis/example_openai.py) retains partial typed calls and reads Session and submission receipts as raw JSON. Use ordinary HTTP for the file and progress extensions.

## OpenAI Agents API compatibility

| Area | This example |
| --- | --- |
| Sessions and results | Reuses some Session, Turn, Item and Artifact routes; the official SDK reads Session and submission receipts as raw JSON |
| Execution environment | Uses this example's `agent_sandbox`; the native agent loop runs inside the Sandbox |
| Progress and input | Polling, without SSE, webhooks or steering; input during an active turn returns 409 |
| Files and tool progress | Example extensions described here and in the downloadable OpenAPI |

OpenAI runs its agent harness and can connect it to self-hosted compute; this example has a different execution topology. See the official [architecture](https://developers.openai.com/api/docs/guides/agents-api/architecture) and [session semantics](https://developers.openai.com/api/docs/guides/agents-api/sessions).

Successful and error responses from the Serving handler include `X-Request-ID`: the invocation ID in the native FC Python handler, or a generated ID in the HTTP container/local server. The FC endpoint may also return `X-Fc-Request-Id`. These identify HTTP requests, not upstream model-provider requests. Inspect them in the UI's HTTP request drawer.

## First request

Clients need only `AGENTS_API_URL`. Business requests require no application key or Authorization header. JSON is UTF-8. These commands require curl and jq.

```bash
root="${AGENTS_API_URL%/}/v1/agents/sessions"
id=$(curl -fsS -X POST "$root" -H 'Content-Type: application/json' -d '{}' | jq -er .id)
url="$root/$id"
curl -fsS -X POST "$url/files" -H 'Content-Type: application/json' \
  -d '{"path":"sales.csv","content_base64":"ZGF5LHVuaXRzCjEsMTIKMiwxOQozLDcK"}'
turn=$(curl -fsS -X POST "$url/events" -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: sales-1' \
  -d '{"events":[{"type":"agent.session.input.message","input":[{"role":"user","content":[{"type":"input_text","text":"Read inputs/sales.csv, calculate the total, and write it to outputs/report.md."}]}],"output_paths":["report.md"]}]}' | jq -er .id)
curl -fsS "$url/turns/$turn"
curl -fsS "$url/turns/$turn/events?order=asc"
```

HTTP 202 means accepted. Poll the turn until `completed`, `failed` or `cancelled`. After completion, download the artifact belonging to that turn:

```bash
artifact=$(curl -fsS "$url/artifacts?limit=100" |
  jq -er --arg turn "$turn" '.data[] | select(.turn_id == $turn and .path == "outputs/report.md") | .id')
curl -fsS "$url/artifacts/$artifact/content" -o report.md
cat report.md
curl -fsS -X DELETE "$url"
```

## Sessions

Paths below are relative to `/v1/agents/sessions`. Use the IDs returned by actual requests.

| Operation | Request | Success |
| --- | --- | --- |
| `POST /` | Empty body or `{}`; optional `agent_id`, `agent`, `environment`, `input`, `metadata`, `stream:false` | 201, Session |
| `GET /{id}` | No body | 200, Session |
| `POST /{id}` | `{"metadata":{"task":"sales"}}`; replaces the whole map, `null` clears it | 200, Session |
| `DELETE /{id}` | No body | 200, `{"id":"actual ID","object":"agent.session.deleted","deleted":true}` |

`agent_id` must match the deployment: `codex`, `claude-code`, `qwen-code`, `opencode`, `qoder` or `antigravity`; omission uses that value. `agent` accepts the same string or `{"model":"configured model"}`. Requests cannot change the agent, model, instance size or launch command. Omit `environment` or use `{"type":"agent_sandbox"}`. `input` accepts a nonempty string or the single-message form below, and starts the first turn automatically; list turns to obtain its ID. `metadata` accepts up to 16 string pairs, with keys of 1–64 characters and values of at most 512 characters. Metadata does not authorize access.

Session fields: `id`, `object:"agent.session"`, `agent:{id,model}`, `environment:{type:"agent_sandbox",id,workspace_directory}`, integer Unix seconds `created_at/last_active_at`, `status:idle|in_progress`, and `metadata`. `required_actions` is currently `[]`; `usage/error` are `null`. A Session ID is a deployment-issued handle, not the native agent's thread ID. `environment.id` is the actual Sandbox ID.

Creation has no persistent idempotency ledger and rejects `Idempotency-Key`. Do not automatically replay a timed-out creation request. Check the application's instances in the console or wait for instance expiry. Keep a returned Session ID for status, downloads and deletion.

## Input, cancellation and turns

`POST /{id}/events` requires exactly one event:

```json
{"events":[{"type":"agent.session.input.message","input":[{"role":"user","content":[{"type":"input_text","text":"Analyze inputs/sales.csv and write the results under outputs/."}]}],"output_paths":["summary.json","report.md","chart.svg"]}]}
```

`input` must contain one user message with one `input_text`. Text must be nonblank and at most 16,000 UTF-8 bytes. The message may include `type:"message"`. Images, arbitrary attachments and multi-message submissions are unsupported.

Optional `output_paths` contains 1–8 distinct filenames, using letters, digits, dots, underscores or hyphens, starting with a letter or digit, at most 128 characters. Names are relative to `outputs/`. Missing, nonregular or oversized requested files fail the turn. When omitted, the worker captures the bounded files directly under `outputs/`, plus the original Codex example's optional workspace-root `result.md`. These are completion-time snapshots; capture does not prove every file changed during the turn.

An optional `Idempotency-Key` contains 1–256 visible ASCII characters without spaces. Within a session, the same key and text/`output_paths` return the original turn; conflicting input returns 409. Cancellation also supports replay. Records live with the instance and do not guarantee exactly-once external side effects.

Cancel with `{"events":[{"type":"agent.session.input.cancel"}]}`. No active turn returns 409. After a 202 cancellation receipt, poll for the final state. External side effects are not rolled back. New input during an active turn returns 409; the service neither queues nor steers it.

| Operation | Success |
| --- | --- |
| `POST /{id}/events` | 202, Turn; submit input or cancel |
| `GET /{id}/turns` | 200, Turn page |
| `GET /{id}/turns/{turn_id}` | 200, Turn |
| `GET /{id}/turns/{turn_id}/events` | 200, Progress page |
| `GET /{id}/items` | 200, Message page |
| `GET /{id}/turns/{turn_id}/items` | 200, messages for this turn |
| `GET /{id}/events` | 501, `streaming_not_supported`; this endpoint does not provide SSE |

Turn fields include `id/object/agent_id/session_id`, `subagent_id:null`, `created_at/started_at`, nullable `completed_at`, `status:in_progress|completed|failed|cancelled`, nullable `error:{code,message}`, and `usage:null`. Completed turns include `output_text` and `artifacts` (file paths). `native_usage` contains the native runtime's usage object or `null`; `usage_scope` is `native_reported` or `null`. Native agents and events may report cumulative or per-call values. Do not sum these as a billing record.

Progress contains `id`, `turn_id`, `created_at`, `type:"tool"`, `name`, and `status`. At most 256 entries are retained per turn. Progress excludes reasoning, tool arguments, raw logs and credentials; it is not a complete trace.

Message fields: `id`, `type:"message"`, `turn_id`, `role:user|assistant`, `status:"completed"`, `phase` (null for user, `final_answer` for assistant), and `content:[{type:input_text|output_text,text}]`. A completed user message means its input was recorded. Read the Turn for execution status. Only successful turns add a final assistant message.

## Files and artifacts

| Operation | Request or success |
| --- | --- |
| `POST /{id}/files` | JSON `{"path":"sales.csv","content_base64":"..."}` → 201, File plus `sha256` |
| `GET /{id}/files` | 200, File page |
| `GET /{id}/files/{file_id}` | 200, File |
| `GET /{id}/files/{file_id}/content` | 200, original uploaded bytes |
| `DELETE /{id}/files/{file_id}` | 200, `{id,object:"agent.session.file.deleted",deleted:true}` |
| `GET /{id}/artifacts` | 200, Artifact page; optional exact `environment_id` filter |
| `GET /{id}/artifacts/{artifact_id}` | 200, Artifact |
| `GET /{id}/artifacts/{artifact_id}/content` | 200, immutable bytes captured for that turn |
| `DELETE /{id}/artifacts/{artifact_id}` | 200, `{id,object:"agent.session.artifact.deleted",deleted:true}`; workspace file is retained |
| `GET /{id}/turns/{turn_id}/artifacts/result.md` | Original Codex download path; 404 when that snapshot does not exist |

Upload `path` follows the filename rule above and is written under `inputs/`. Reuploading the same name replaces both the workspace file and its upload record, returning a new file ID. Upload and input deletion during a turn return 409. Each file is at most 1 MiB; a session holds at most 16 inputs. Input downloads return original uploaded bytes, unaffected by subsequent agent edits in the workspace.

File fields: `id`, `object:"agent.session.file"`, `path:"inputs/filename"`, integer Unix seconds `created_at`, and `size_bytes`. Upload receipts also include the content's hexadecimal SHA-256. Artifact fields: `id`, `object:"agent.session.artifact"`, `session_id`, `environment_id`, `turn_id`, `created_at`, `path`, and `size_bytes`. The same path may have multiple snapshots; select by `turn_id`.

Binary responses use `application/octet-stream` and `Content-Disposition: attachment`; the client chooses a local filename. Every response has `Cache-Control:no-store`. Limits are 1 MiB per artifact, 4 MiB per turn and 32 MiB stored in total. Failed or cancelled turns add no artifacts. Deletion or instance expiry removes all content.

## Pagination, errors and time limits

Lists accept `limit` (1–100, default 20), `order` (`asc|desc`, default desc) and `after` (the preceding page's `last_id`). Responses contain `{object:"list",data,first_id,last_id,has_more}`; empty pages have null IDs. A cursor must still exist within the selected collection; using a deleted cursor may return 400. Only artifact lists accept `environment_id`. Duplicate or unknown query parameters return 400.

Errors have the form `{"error":{"code":"error_code","message":"description","type":"category","param":null}}`.

| HTTP / code | Meaning and response |
| --- | --- |
| 400 | Invalid JSON, text, path, option or cursor; correct the request. Creation idempotency headers are also rejected here |
| 404 | Session signature/deployment mismatch, missing resource or currently invisible cloud target |
| 409 `turn_in_progress` | Wait for or cancel the turn; inputs cannot be changed concurrently |
| 409 `idempotency_key_conflict` | One key was used for different inputs |
| 409 `session_turn_limit` | 32 turns have been submitted; download results and create a new session |
| 409 `model_configuration_changed` | Deployment model differs from the session's original model; keep the old session for downloads/deletion and create a new one |
| 413 | Body exceeds 2 MiB or invalid worker request length |
| 422 | Invalid worker request structure |
| 502 | Instance, worker or model failure; keep the Session ID and inspect state before deciding the next action |
| 503 `sandbox_cleanup_pending` | Creation and cleanup both failed; the top-level `id` allows retrying DELETE |

Turn `error.message` may be `agent_timeout`, `native_turn_failed`, `incomplete_native_result`, `native_session_changed`, `worker_restarted`, `expected_artifact_missing`, `artifact_too_large`, `artifact_not_regular_file`, `artifacts_too_large` or `artifact_storage_limit`, among others. Native stderr and sensitive upstream responses are not returned. A worker restart marks unfinished turns failed without replaying them.

A turn has 180 seconds; instances expire after 600 seconds without calls. Reads of an existing session also extend its lifetime. Polling is not resource cleanup. There is no global session list, recovery after expiry, human approval, full SDK compatibility, global quota or automatic write retry. Treat uncertain creation and model side effects according to their actual state. See [deployment and cleanup limits](DEPLOY.en.md#customization-and-cleanup).

## Optional UI and domain route

Enable `AGENTS_API_UI_ENABLED=true` to open `/ui`. `POST /v1/agents/preview-domain` accepts either no body or an empty JSON object `{}`. The route requires `AGENTS_API_DOMAIN_ENABLED=true` and the Serving execution role permissions. It binds the domain to the function named by `EXAMPLE_NAME`. Verify that this value matches the full name of the deployed function first. It does not create a session. See [setup, response fields and limits](PLAYGROUND.en.md).
