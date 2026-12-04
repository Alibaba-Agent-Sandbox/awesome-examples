# Codex session HTTP API

[Deployment and quick start](README.en.md) · [中文](API.md)

Use the public FC trigger as the host. In the paths below, `S` is the full path shown here. Use the session, turn and artifact IDs returned by the service for `{sid}`, `{tid}` and `{aid}`. Timestamps are Unix seconds.

```text
S = /v1/agents/sessions/{sid}
```

Send `Authorization: Bearer <application key>` on every request. Bodies are UTF-8 JSON objects, up to 32 KiB. Clients can send `OpenAI-Beta: agents=v1`. Successful responses contain JSON except for binary downloads. Session IDs are scoped to the deployment that issued them. Only lists accept query parameters. The Sandbox worker on port 8080 requires an instance traffic token. Business clients call FC.

## Manage a session

| Method and path | Input | Success |
| --- | --- | --- |
| `POST /v1/agents/sessions` | Optional fields below. The smallest body is `{}`. | **201 Session** after the dedicated instance and worker are ready. Initial input starts an asynchronous turn. Discover its ID with `GET S/turns`. |
| `GET S` | No body | **200 Session** with the current application session state. |
| `POST S` | Required `{"metadata":{"customer":"example"}}`. Replace the entire map. Set its value to `{}` or `null` to clear it. | **200 Session** with the updated metadata. |
| `DELETE S` | No body | **200**, e.g. `{"id":"…","object":"agent.session.deleted","deleted":true}`. Releases the instance and removes its workspace, history and artifacts. |

| Create field | Type and meaning |
| --- | --- |
| `agent_id` | String. Use the configured `"codex"` agent. The example also accepts its original `"agent":"codex"` or `"agent":{"model":"the configured model name"}`. The deployment owns the model endpoint and key. |
| `environment` | Omit or pass `{"type":"agent_sandbox"}` to use the deployment's MicroVM template. |
| `input` | Nonblank text or a one-element user message array as shown below. Maximum 16,000 UTF-8 bytes. Omit or pass `null` to create an idle session. |
| `metadata` | String map, defaults to `{}`. Up to 16 pairs, keys of 1–64 characters and values up to 512 characters. Also accepts `null`. |
| `stream` | Omit or pass `false`. A value of `true` returns 400. |

A Session includes `id`, `object="agent.session"`, `agent={id,model}`, `environment={type,id,workspace_directory}`, `metadata`, `created_at` and `last_active_at`. The environment ID identifies the actual instance and the workspace directory is its absolute in-guest path. The session `status` is `idle` or `in_progress`. The example returns `required_actions=[]`, `usage=null` and `error=null`. Turn failures appear on the Turn. Every create allocates an instance. If the response is lost, check the function's `application` metadata and creation time in the Sandbox console before retrying.

## Send a message or cancel

`POST S/events` takes one event. The nested `type:"message"` is optional.

```json
{"events":[{"type":"agent.session.input.message","input":[{"role":"user","type":"message","content":[{"type":"input_text","text":"Use Python to add 12 and 19. Save the sum in result.md."}]}]}]}
```

- An idle session accepts one user message containing one text part, with the same byte limit as initial input. New input during a turn receives **409** `turn_in_progress`. After completion, the next message continues the same native Codex thread.
- To cancel, send `{"events":[{"type":"agent.session.input.cancel"}]}`. Poll until the active turn reaches `cancelled`. Files already written in the workspace may persist. The cancelled turn publishes no new artifact. Cancelling an idle session returns **409** `no_active_turn`.
- Both events return **202 Turn**. Poll using its `id`. The optional `Idempotency-Key` header accepts 1–256 visible ASCII characters, excluding spaces. Repeating the same key and text or cancellation within a session returns the same turn in its current state. Reusing that key for different input returns **409** `idempotency_key_conflict`. Omitting the key submits a new event each time.

## Read turns and messages and manage artifacts

These GET and DELETE requests take no body. List options are described below.

| Method and path | Query | Success |
| --- | --- | --- |
| `GET S/turns` | Pagination | **200 Page<Turn>**, ordered by creation time. |
| `GET S/turns/{tid}` | None | **200 Turn** with execution state, terminal time and available result. |
| `GET S/items` | Pagination | **200 Page<Message>** of user inputs and final assistant replies in recording order. |
| `GET S/turns/{tid}/items` | Pagination | **200 Page<Message>** for that turn. Unknown turns return 404. |
| `GET S/artifacts` | Pagination and optional string `environment_id` for an exact match | **200 Page<Artifact>**, ordered by publication time. No matches produce an empty page. |
| `GET S/artifacts/{aid}` | None | **200 Artifact**, including the original path and byte count. |
| `GET S/artifacts/{aid}/content` | None | **200 application/octet-stream**, raw bytes with download filename `result.md`. |
| `DELETE S/artifacts/{aid}` | None | **200**, e.g. `{"object":"agent.session.artifact.deleted","id":"…","deleted":true}`. Deletes this published copy. The workspace file and other turns' copies survive. |
| `GET S/turns/{tid}/artifacts/result.md` | None | **200 application/octet-stream**. The example's original download path reads the same published copy, including returning 404 after deletion. |

A **Turn** has `object="agent.session.turn"`, `id`, `session_id`, `agent_id="codex"`, `status`, `created_at`, `started_at`, `completed_at`, `error`, `subagent_id=null` and `usage=null`. While executing, `status="in_progress"` and `completed_at=null`. Terminal states are `completed`, `cancelled` and `failed`. Completed turns add `output_text` and `artifacts` (an array of filenames). A failed turn includes an error such as `{"code":"server_error","message":"codex_failed"}`. The message can also be `codex_timeout` or `worker_restarted`. Other states have `error=null`. A turn has a 180-second deadline and a final reply limit of 65,536 UTF-8 bytes.

A **Message** has `id`, `type="message"`, `turn_id`, `role`, `status="completed"`, `phase` and `content`. A user message has `role="user"`, `phase=null` and content such as `[{"type":"input_text","text":"…"}]`. A final assistant message has `role="assistant"`, `phase="final_answer"` and an `output_text` content part. A failed or cancelled turn can contain just the accepted user message.

An **Artifact** has `object="agent.session.artifact"`, `id`, `session_id`, `turn_id`, `environment_id`, `created_at`, `path` (absolute in the Sandbox) and integer `size_bytes`. A successful turn publishes up to one file, the regular `result.md` at the workspace root, up to 256 KiB. A missing, oversized or symlinked file produces no artifact. Later workspace edits preserve the published bytes.

## Example responses

These are the creation response and the completed first turn from a deployed FC trigger. Only resource IDs have been replaced. Use the session ID to list turns and the turn ID to read its messages.

```json
{
  "id": "SESSION",
  "object": "agent.session",
  "agent": {
    "id": "codex",
    "model": "deepseek-v4-pro"
  },
  "environment": {
    "type": "agent_sandbox",
    "id": "ENVIRONMENT",
    "workspace_directory": "/var/lib/codex-agent/codex-agents/workspace"
  },
  "created_at": 1796365701,
  "last_active_at": 1796365702,
  "status": "in_progress",
  "metadata": {
    "run": "e2e"
  },
  "required_actions": [],
  "usage": null,
  "error": null
}
```

```json
{
  "object": "agent.session.turn",
  "id": "TURN_1",
  "agent_id": "codex",
  "session_id": "SESSION",
  "subagent_id": null,
  "usage": null,
  "created_at": 1796365702,
  "started_at": 1796365702,
  "completed_at": 1796365727,
  "status": "completed",
  "error": null,
  "output_text": "Done — `result.md` contains `31`.",
  "artifacts": [
    "result.md"
  ]
}
```

The second turn published the following six-byte artifact. Its `/content` endpoint returned the bytes `31\n38\n`.

```json
{
  "object": "agent.session.artifact",
  "id": "ART_2",
  "session_id": "SESSION",
  "environment_id": "ENVIRONMENT",
  "turn_id": "TURN_2",
  "created_at": 1796365749,
  "path": "/var/lib/codex-agent/codex-agents/workspace/result.md",
  "size_bytes": 6
}
```

## Pagination and errors

Lists accept integer `limit` (1–100, default 20), `order` (`asc` or the default `desc`) and exclusive `after` (the previous page's `last_id`). Continue with the same order and filters. For example, use `GET S/turns?limit=1&order=asc`. Nonempty pages have string first and last IDs. An empty page looks like this.

```json
{"object":"list","data":[],"first_id":null,"last_id":null,"has_more":false}
```

HTTP errors have the shape `{"error":{"code":"…","type":"…","message":"…","param":null}}`. Reading a turn that failed after acceptance returns HTTP 200 with `status="failed"`.

| HTTP | Interpretation |
| --- | --- |
| 400 / 413 | Inspect `error.code`. Check JSON, input types and lengths, cursor, body size, streaming and environment options. The cursor must belong to the filtered list. Repeated or unknown query parameters are rejected. |
| 401 | Supply the Bearer application key configured for this deployment. |
| 404 | Check path, ownership and ID. A missing template, expired or deleted session, or unpublished or deleted artifact can produce 404. |
| 409 | The event conflicts with active work, an idle session cannot be cancelled, or the idempotency key has different input. |
| 501 | SSE subscriptions via `GET S/events` are unavailable. Poll turns and read their messages. |
| 502 / 503 | Check FC configuration, Team permissions, Sandbox ingress and the worker. For `sandbox_cleanup_pending`, retry session deletion using the top-level `id` in the error response. |

## Relationship to the OpenAI Agents API

The example follows the upstream resource paths, common fields, and cursor page shapes for sessions, turns, messages and artifacts. Session creation accepts initial input, events accept messages and cancellation asynchronously, and deletion returns a 200 confirmation. The `agent_sandbox` environment, compact Session configuration, Turn receipt on event submission, Turn convenience fields and filename-based download are example-specific. [OpenAI session reference](https://developers.openai.com/api/reference/resources/beta/subresources/agents/subresources/sessions) · [Official session behavior](https://developers.openai.com/api/docs/guides/agents-api/sessions)

Codex executes inside your Sandbox. This deployment supports polling and text input. It has no active-turn steering, SSE, global session index, hosted Agent or Environment management, file inputs, client tool results, approvals, subagents, traces, webhooks or usage metering. Official SDK support depends on the resource. The custom execution environment cannot be represented by the SDK's strictly typed hosted environment models. [OpenAI architecture](https://developers.openai.com/api/docs/guides/agents-api/architecture)

### Use the official Python SDK

Install `openai==3.52.0` and reuse `AGENTS_API_URL` and `AGENTS_API_KEY` from the deployment guide. Set the client's `base_url` to the FC URL followed by `/v1`. For session creation, use `sessions.with_raw_response.create(...)` and read `.http_response.json()`. Read the turn ID from the raw **202** JSON on event submission. The generated event method's typed return is `None`. Use the typed methods for turns, items, artifacts and session deletion.

```bash
python3 -m pip install 'openai==3.52.0'
python3 example_openai.py
```

The example creates a dedicated session, asks Codex to write a file, reads `Turn`, `AgentSessionMessage` and `SessionArtifact` results and checks that the download equals `b"SDK\n"`. Strict parsing of the create response as the upstream `AgentSession` raises `APIResponseValidationError`. [Runnable Python client](example_openai.py)

When upgrading from the original example, download existing results and finish those sessions before switching both the worker image and FC. Clients should poll for `in_progress` in place of `running`, read session `status`, parse the 200 JSON session deletion confirmation, handle a 202 event replay, and use `error.code` for HTTP error codes.
