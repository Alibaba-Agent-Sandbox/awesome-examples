# Codex session HTTP API reference

Use the public FC endpoint to create Codex sessions, submit text over multiple turns, read results and download artifacts. The 14 operations below make up the public application API.

[Deployment and quick start](README.en.md) · [OpenAPI 3.1 file](openapi.yaml) · [中文](API.md)

## Endpoints

| Operation | HTTP | Full path | Success |
| --- | --- | --- | --- |
| [Create a session](#createsession) | `POST` | `/v1/agents/sessions` | 201 · `Session` |
| [Retrieve a session](#getsession) | `GET` | `/v1/agents/sessions/{session_id}` | 200 · `Session` |
| [Replace session metadata](#updatesession) | `POST` | `/v1/agents/sessions/{session_id}` | 200 · `Session` |
| [Delete a session and release its instance](#deletesession) | `DELETE` | `/v1/agents/sessions/{session_id}` | 200 · `agent.session.deleted` |
| [Submit a message or cancel the active turn](#submitevent) | `POST` | `/v1/agents/sessions/{session_id}/events` | 202 · `Turn` |
| [List turns in a session](#listturns) | `GET` | `/v1/agents/sessions/{session_id}/turns` | 200 · `Page<Turn>` |
| [Retrieve a turn and its result](#getturn) | `GET` | `/v1/agents/sessions/{session_id}/turns/{turn_id}` | 200 · `Turn` |
| [List messages in a session](#listsessionitems) | `GET` | `/v1/agents/sessions/{session_id}/items` | 200 · `Page<Message>` |
| [List messages in a turn](#listturnitems) | `GET` | `/v1/agents/sessions/{session_id}/turns/{turn_id}/items` | 200 · `Page<Message>` |
| [List artifacts in a session](#listartifacts) | `GET` | `/v1/agents/sessions/{session_id}/artifacts` | 200 · `Page<Artifact>` |
| [Retrieve artifact metadata](#getartifact) | `GET` | `/v1/agents/sessions/{session_id}/artifacts/{artifact_id}` | 200 · `Artifact` |
| [Download a file by artifact ID](#downloadartifact) | `GET` | `/v1/agents/sessions/{session_id}/artifacts/{artifact_id}/content` | 200 · `application/octet-stream` |
| [Download result.md by turn ID](#downloadturnartifact) | `GET` | `/v1/agents/sessions/{session_id}/turns/{turn_id}/artifacts/result.md` | 200 · `application/octet-stream` |
| [Delete a published artifact](#deleteartifact) | `DELETE` | `/v1/agents/sessions/{session_id}/artifacts/{artifact_id}` | 200 · `agent.session.artifact.deleted` |

Field reference · [Session](#session-fields) · [Turn](#turn-fields) · [Message](#message-fields) · [Artifact](#artifact-fields) · [Pagination](#page-fields) · [HTTP errors](#http-errors) · [OpenAI SDK](#openai-sdk)

## Base URL, authentication and example variables

Set `AGENTS_API_URL` to the public FC trigger URL from deployment, ending at the host, without `/v1`. Use the application access key configured on that function for `AGENTS_API_KEY`. The examples use Bash and curl.

```bash
base="${AGENTS_API_URL%/}"
```

| Request header | When to send | Value |
| --- | --- | --- |
| `Authorization` | Required on every call | `Bearer <AGENTS_API_KEY>` |
| `Content-Type` | With JSON bodies | `application/json` |
| `OpenAI-Beta` | Optional | May be `agents=v1`. Omitting it uses the same API. |
| `Idempotency-Key` | Optional for event submission only | 1–256 visible ASCII characters from `!` through `~`, excluding spaces. |

Request bodies are UTF-8 JSON objects of at most 32,768 bytes. The three operations with bodies accept only their documented fields, including nested fields. Four list operations accept query parameters, each at most once. Query parameters on other operations return `400 invalid_query`. Responses carry `Cache-Control: no-store`. JSON uses `application/json`, successful downloads use `application/octet-stream`.

A session belongs to a time-limited instance. Creation requests 600 seconds. Reconnecting through FC to read the session, submit an event, poll or download renews the lifetime. Releasing the instance removes its history and artifacts.

| Example variable | Where to get the value |
| --- | --- |
| `SESSION_ID` | The create response’s `id`, scoped to the issuing deployment. |
| `ENVIRONMENT_ID` | The same response’s `environment.id`. |
| `TURN_ID` | The event receipt’s `id`, or `data[].id` from the turns list. |
| `ARTIFACT_ID` | An artifact list entry’s `id`. Use `turn_id` to select the desired copy. |

The request bodies, query values and responses below come from one session on the public endpoint. The curl command uses an example idempotency key. IDs such as `SESSION`, `TURN_1`, `MSG_1`, `ART_1` and `ENVIRONMENT` have been redacted. Set the shell variables to the actual returned values. The sections are organized by endpoint. For an executable sequence, see the [two-turn example](example.py).

<a id="createsession"></a>

## 1. Create a session

`POST /v1/agents/sessions`

Allocates a dedicated Sandbox. Initial `input` starts the first turn asynchronously. Creation returns a Session. List turns to discover the first turn ID. Each successful create allocates another instance, even with the same `Idempotency-Key`. If the response is lost, check the application name and creation time in the Sandbox console before retrying.

No path or query parameters.

**Request body**  All top-level fields are optional. The smallest JSON body is `{}`. An empty HTTP body also creates an idle session.

| Field | Type / presence | Meaning and constraints |
| --- | --- | --- |
| `agent_id` | optional · string | Only `"codex"`, also the default. |
| `agent` | optional · string or object | Alternative selector from the original example. Send `"codex"` or an object containing only `model`. Defaults to the deployed Codex agent. |
| `agent.model` | required in object · string | Must exactly match the deployed `MODEL_NAME`. If both `agent` and `agent_id` are supplied, both must be valid. |
| `environment` | optional · object | Uses the deployment’s Sandbox template. When supplied, the only property is `type`. |
| `environment.type` | required in object · string | Exactly `"agent_sandbox"`. |
| `input` | optional · string, array or null | Initial input. Omit or send `null` to start idle. Supply nonblank text or an array containing one user message. Both forms allow up to 16,000 UTF-8 bytes of text. |
| `input[].role` | required in message · string | Exactly `"user"`. |
| `input[].type` | optional in message · string | Only `"message"`, also the default. |
| `input[].content` | required in message · array | Exactly one text part. |
| `input[].content[].type` | required in part · string | Exactly `"input_text"`. |
| `input[].content[].text` | required in part · string | Must contain a non-whitespace character. The UTF-8 byte limit includes surrounding whitespace. |
| `metadata` | optional · object or null | Defaults to `{}`. Up to 16 string pairs. Keys are 1–64 Unicode characters, values 0–512 characters. `null` becomes `{}`. |
| `stream` | optional · boolean | Only `false`, also the default. |

**Example request**

```bash
curl -sS -X POST "${base}/v1/agents/sessions" \
  -H "Authorization: Bearer $AGENTS_API_KEY" \
  -H 'Content-Type: application/json' \
  --data-binary @- <<'JSON'
{
  "agent_id": "codex",
  "metadata": {"run": "e2e"},
  "input": "Use Python to add 12 and 19. Write just the decimal sum followed by one newline to result.md in the current directory. Reply briefly."
}
JSON
```

**Success**　HTTP 201, `application/json`. Returns a [Session](#session-fields).

```json
{
  "id": "SESSION",
  "object": "agent.session",
  "agent": {"id": "codex", "model": "deepseek-v4-pro"},
  "environment": {
    "type": "agent_sandbox",
    "id": "ENVIRONMENT",
    "workspace_directory": "/var/lib/codex-agent/codex-agents/workspace"
  },
  "created_at": 1796365701,
  "last_active_at": 1796365702,
  "status": "in_progress",
  "metadata": {"run": "e2e"},
  "required_actions": [],
  "usage": null,
  "error": null
}
```

**Error statuses**　HTTP 400 / 401 / 404 / 409 / 413 / 422 / 502 / 503. [Error fields and handling](#http-errors)

| HTTP | Operation-specific `error.code` |
| --- | --- |
| 400 | `invalid_json`, `expected_object`, `unsupported_session_option`, `streaming_not_supported`, `expected_codex_agent`, `unsupported_environment`, `invalid_metadata`, `expected_one_text_message`, `text_too_long`, `invalid_unicode` |
| 409 | `session_already_initialized` |
| 413 | `body_too_large`, `invalid_body_length` |
| 422 | `invalid_request` |
| 502 | `sandbox_worker_not_ready` |
| 503 | `invalid_model_endpoint`, `sandbox_cleanup_pending` |

<a id="getsession"></a>

## 2. Retrieve a session

`GET /v1/agents/sessions/{session_id}`

Reads current configuration, metadata and activity. Retrieve a particular turn to find out whether its execution succeeded, failed or was cancelled.

| Parameter | Location, type and presence | Value |
| --- | --- | --- |
| `session_id` | path · string, required | The complete `Session.id` issued by this deployment, including the suffix after the dot. |

No query parameters or request body.

**Example request**

```bash
curl -sS -X GET "${base}/v1/agents/sessions/${SESSION_ID}" \
  -H "Authorization: Bearer $AGENTS_API_KEY"
```

**Success**　HTTP 200, `application/json`. Returns a [Session](#session-fields).

```json
{
  "id": "SESSION",
  "object": "agent.session",
  "agent": {"id": "codex", "model": "deepseek-v4-pro"},
  "environment": {
    "type": "agent_sandbox",
    "id": "ENVIRONMENT",
    "workspace_directory": "/var/lib/codex-agent/codex-agents/workspace"
  },
  "created_at": 1796365701,
  "last_active_at": 1796365702,
  "status": "in_progress",
  "metadata": {"run": "e2e"},
  "required_actions": [],
  "usage": null,
  "error": null
}
```

**Error statuses**　HTTP 400 / 401 / 404 / 502 / 503. [Error fields and handling](#http-errors)

<a id="updatesession"></a>

## 3. Replace session metadata

`POST /v1/agents/sessions/{session_id}`

Replaces the complete `metadata` map. In the example, the old `run` key disappears and only `purpose` remains.

| Parameter | Location, type and presence | Value |
| --- | --- | --- |
| `session_id` | path · string, required | The complete `Session.id` issued by this deployment, including the suffix after the dot. |

No query parameters.

**Request body**  Required UTF-8 JSON object.

| Field | Type / presence | Meaning and constraints |
| --- | --- | --- |
| `metadata` | required · object or null | Replaces the entire map. Up to 16 pairs, with string keys of 1–64 characters and string values of 0–512 characters. Both `{"metadata":{}}` and `{"metadata":null}` clear it. |

**Example request**

```bash
curl -sS -X POST "${base}/v1/agents/sessions/${SESSION_ID}" \
  -H "Authorization: Bearer $AGENTS_API_KEY" \
  -H 'Content-Type: application/json' \
  --data-binary @- <<'JSON'
{"metadata": {"purpose": "sales"}}
JSON
```

**Success**　HTTP 200, `application/json`. Returns a [Session](#session-fields).

```json
{
  "id": "SESSION",
  "object": "agent.session",
  "agent": {"id": "codex", "model": "deepseek-v4-pro"},
  "environment": {
    "type": "agent_sandbox",
    "id": "ENVIRONMENT",
    "workspace_directory": "/var/lib/codex-agent/codex-agents/workspace"
  },
  "created_at": 1796365701,
  "last_active_at": 1796365703,
  "status": "in_progress",
  "metadata": {"purpose": "sales"},
  "required_actions": [],
  "usage": null,
  "error": null
}
```

**Error statuses**　HTTP 400 / 401 / 404 / 413 / 422 / 502 / 503. [Error fields and handling](#http-errors)

| HTTP | Operation-specific `error.code` |
| --- | --- |
| 400 | `invalid_json`, `expected_object`, `expected_metadata_update`, `invalid_metadata`, `invalid_unicode` |
| 413 | `body_too_large`, `invalid_body_length` |
| 422 | `invalid_request` |

<a id="deletesession"></a>

## 4. Delete a session and release its instance

`DELETE /v1/agents/sessions/{session_id}`

Releases the session’s Sandbox and removes its workspace, history and artifacts. Download anything you intend to keep first. Reading or deleting the released session again returns 404.

| Parameter | Location, type and presence | Value |
| --- | --- | --- |
| `session_id` | path · string, required | The complete `Session.id` issued by this deployment, including the suffix after the dot. |

No query parameters or request body.

**Example request**

```bash
curl -sS -X DELETE "${base}/v1/agents/sessions/${SESSION_ID}" \
  -H "Authorization: Bearer $AGENTS_API_KEY"
```

**Success**　HTTP 200, `application/json`. All three fields are required.

| Field | Type | Value |
| --- | --- | --- |
| `id` | string | ID of the deleted session. |
| `object` | string | `"agent.session.deleted"` |
| `deleted` | boolean | Always `true`. |

```json
{"id": "SESSION", "deleted": true, "object": "agent.session.deleted"}
```

**Error statuses**　HTTP 400 / 401 / 404 / 502 / 503. [Error fields and handling](#http-errors)

<a id="submitevent"></a>

## 5. Submit a message or cancel the active turn

`POST /v1/agents/sessions/{session_id}/events`

Submits one event. A message starts a turn in an idle session. Subsequent turns continue the same Codex thread and workspace. A new message during an active turn returns `409 turn_in_progress`. Cancellation targets the active turn. Poll until its status is `cancelled`. Files already written may persist in the workspace. A cancelled turn publishes no artifact.

| Parameter | Location, type and presence | Value |
| --- | --- | --- |
| `session_id` | path · string, required | The complete `Session.id` issued by this deployment, including the suffix after the dot. |
| `Idempotency-Key` | header · string, optional | 1–256 visible ASCII characters, excluding spaces. Scoped to the session. Reuse with the same text or cancellation to get the original turn’s current state and 202. Reuse with different text or a different operation returns 409. Omitting the key submits a new event. |

No query parameters.

**Request body**  Required UTF-8 JSON object.

| Field | Type / presence | Meaning and constraints |
| --- | --- | --- |
| `events` | required · array | Exactly one event. |
| `events[].type` | required · string | `"agent.session.input.message"` submits text. `"agent.session.input.cancel"` cancels the active turn and is the only field in a cancellation event. |
| `events[].input` | required for message · array | Exactly one user message. A bare string here returns 400. |
| `events[].input[].role` | required · string | Exactly `"user"`. |
| `events[].input[].type` | optional · string | Only `"message"`, also the default. |
| `events[].input[].content` | required · array | Exactly one text part. |
| `events[].input[].content[].type` | required · string | Exactly `"input_text"`. |
| `events[].input[].content[].text` | required · string | Must contain a non-whitespace character, up to 16,000 UTF-8 bytes including surrounding whitespace. |

**Example request**

```bash
curl -sS -X POST "${base}/v1/agents/sessions/${SESSION_ID}/events" \
  -H "Authorization: Bearer $AGENTS_API_KEY" \
  -H 'Idempotency-Key: append-seven' \
  -H 'Content-Type: application/json' \
  --data-binary @- <<'JSON'
{
  "events": [
    {
      "type": "agent.session.input.message",
      "input": [
        {
          "type": "message",
          "role": "user",
          "content": [
            {
              "type": "input_text",
              "text": "Read the existing result.md with Python. Append the sum of its first line and 7, as a decimal number followed by one newline. Keep the first line. Reply briefly."
            }
          ]
        }
      ]
    }
  ]
}
JSON
```

**Success**　HTTP 202, `application/json`. Returns a [Turn](#turn-fields).

```json
{
  "object": "agent.session.turn",
  "id": "TURN_2",
  "agent_id": "codex",
  "session_id": "SESSION",
  "subagent_id": null,
  "usage": null,
  "created_at": 1796365730,
  "started_at": 1796365730,
  "completed_at": null,
  "status": "in_progress",
  "error": null
}
```

**Cancellation example**　The session identifies the active turn. Send a single cancellation event. The recorded 202 receipt still says `in_progress`. A subsequent GET for the same ID returned `cancelled`.

```bash
curl -sS -X POST "${base}/v1/agents/sessions/${SESSION_ID}/events" \
  -H "Authorization: Bearer $AGENTS_API_KEY" \
  -H 'Content-Type: application/json' \
  --data-binary @- <<'JSON'
{"events": [{"type": "agent.session.input.cancel"}]}
JSON
```

```json
{
  "object": "agent.session.turn",
  "id": "TURN_3",
  "agent_id": "codex",
  "session_id": "SESSION",
  "subagent_id": null,
  "usage": null,
  "created_at": 1796365759,
  "started_at": 1796365759,
  "completed_at": null,
  "status": "in_progress",
  "error": null
}
```

**Error statuses**　HTTP 400 / 401 / 404 / 409 / 413 / 422 / 502 / 503. [Error fields and handling](#http-errors)

| HTTP | Operation-specific `error.code` |
| --- | --- |
| 400 | `invalid_json`, `expected_object`, `expected_one_event`, `unsupported_event`, `invalid_idempotency_key`, `expected_one_text_message`, `text_too_long`, `invalid_unicode` |
| 409 | `turn_in_progress`, `no_active_turn`, `idempotency_key_conflict` |
| 413 | `body_too_large`, `invalid_body_length` |
| 422 | `invalid_request` |
| 503 | `invalid_model_endpoint` |

<a id="listturns"></a>

## 6. List turns in a session

`GET /v1/agents/sessions/{session_id}/turns`

Orders by creation time and then by ID for ties. The example reads one turn and returns `has_more: true`. To read the next page, add `after` to the same query using this page’s `last_id`.

| Parameter | Location, type and presence | Value |
| --- | --- | --- |
| `session_id` | path · string, required | The complete `Session.id` issued by this deployment, including the suffix after the dot. |
| `limit` | query · integer, optional | 1–100 items per page, default 20. Use decimal digits without a sign or leading zeros. |
| `order` | query · string, optional | `asc` for ascending or `desc` for descending. Defaults to `desc`. |
| `after` | query · string, optional | Starts at the first page if omitted. Use the preceding page’s `last_id` from this collection. The cursor is exclusive. Keep the same order and filters. |

No request body.

**Example request**

```bash
curl -sS -X GET "${base}/v1/agents/sessions/${SESSION_ID}/turns?order=asc&limit=1" \
  -H "Authorization: Bearer $AGENTS_API_KEY"
```

**Success**　HTTP 200, `application/json`. All envelope fields are defined in [Page](#page-fields). Each `data[]` entry has the complete [Turn](#turn-fields) shape.

```json
{
  "object": "list",
  "data": [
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
      "artifacts": ["result.md"]
    }
  ],
  "first_id": "TURN_1",
  "last_id": "TURN_1",
  "has_more": true
}
```

In this session the second page returned `first_id="TURN_2"`, `last_id="TURN_2"` and `has_more=false`. Request that page with

```bash
curl -sS -X GET "${base}/v1/agents/sessions/${SESSION_ID}/turns?order=asc&limit=1&after=${LAST_ID}" \
  -H "Authorization: Bearer $AGENTS_API_KEY"
```

Set `LAST_ID` to the preceding response’s `last_id`. The recorded HTTP 200 response was

```json
{
  "object": "list",
  "data": [
    {
      "object": "agent.session.turn",
      "id": "TURN_2",
      "agent_id": "codex",
      "session_id": "SESSION",
      "subagent_id": null,
      "usage": null,
      "created_at": 1796365730,
      "started_at": 1796365730,
      "completed_at": 1796365749,
      "status": "completed",
      "error": null,
      "output_text": "Done — `result.md` now has `31` on line 1 and `38` on line 2.",
      "artifacts": ["result.md"]
    }
  ],
  "first_id": "TURN_2",
  "last_id": "TURN_2",
  "has_more": false
}
```

**Error statuses**　HTTP 400 / 401 / 404 / 502 / 503. [Error fields and handling](#http-errors)

| HTTP | Operation-specific `error.code` |
| --- | --- |
| 400 | `invalid_cursor` |

<a id="getturn"></a>

## 7. Retrieve a turn and its result

`GET /v1/agents/sessions/{session_id}/turns/{turn_id}`

Poll until `status` is `completed`, `failed` or `cancelled`. Only `completed` includes final text and artifact filenames. A turn has a 180-second execution deadline. Looking up a failed turn still returns HTTP 200. Read `error.message` to learn why it failed.

| Parameter | Location, type and presence | Value |
| --- | --- | --- |
| `session_id` | path · string, required | The complete `Session.id` issued by this deployment, including the suffix after the dot. |
| `turn_id` | path · string, required | The returned `Turn.id` from this session, formatted as `turn_` and 32 lowercase hexadecimal digits. |

No query parameters or request body.

**Example request**

```bash
curl -sS -X GET "${base}/v1/agents/sessions/${SESSION_ID}/turns/${TURN_ID}" \
  -H "Authorization: Bearer $AGENTS_API_KEY"
```

**Success**　HTTP 200, `application/json`. Returns a [Turn](#turn-fields).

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
  "artifacts": ["result.md"]
}
```

**Error statuses**　HTTP 400 / 401 / 404 / 502 / 503. [Error fields and handling](#http-errors)

| HTTP | Operation-specific `error.code` |
| --- | --- |
| 404 | `turn_not_found` |

<a id="listsessionitems"></a>

## 8. List messages in a session

`GET /v1/agents/sessions/{session_id}/items`

Reads recorded messages across the whole session. The user message appears on acceptance and the final assistant message on successful completion. This example returns four messages from two turns.

| Parameter | Location, type and presence | Value |
| --- | --- | --- |
| `session_id` | path · string, required | The complete `Session.id` issued by this deployment, including the suffix after the dot. |
| `limit` | query · integer, optional | 1–100 items per page, default 20. Use decimal digits without a sign or leading zeros. |
| `order` | query · string, optional | `asc` for ascending or `desc` for descending. Defaults to `desc`. |
| `after` | query · string, optional | Starts at the first page if omitted. Use the preceding page’s `last_id` from this collection. The cursor is exclusive. Keep the same order and filters. |

No request body.

**Example request**

```bash
curl -sS -X GET "${base}/v1/agents/sessions/${SESSION_ID}/items?order=asc" \
  -H "Authorization: Bearer $AGENTS_API_KEY"
```

**Success**　HTTP 200, `application/json`. All envelope fields are defined in [Page](#page-fields). Each `data[]` entry has the complete [Message](#message-fields) shape.

```json
{
  "object": "list",
  "data": [
    {
      "id": "MSG_1",
      "type": "message",
      "turn_id": "TURN_1",
      "role": "user",
      "status": "completed",
      "phase": null,
      "content": [
        {
          "type": "input_text",
          "text": "Use Python to add 12 and 19. Write just the decimal sum followed by one newline to result.md in the current directory. Reply briefly."
        }
      ]
    },
    {
      "id": "MSG_2",
      "type": "message",
      "turn_id": "TURN_1",
      "role": "assistant",
      "status": "completed",
      "phase": "final_answer",
      "content": [{"type": "output_text", "text": "Done — `result.md` contains `31`."}]
    },
    {
      "id": "MSG_3",
      "type": "message",
      "turn_id": "TURN_2",
      "role": "user",
      "status": "completed",
      "phase": null,
      "content": [
        {
          "type": "input_text",
          "text": "Read the existing result.md with Python. Append the sum of its first line and 7, as a decimal number followed by one newline. Keep the first line. Reply briefly."
        }
      ]
    },
    {
      "id": "MSG_4",
      "type": "message",
      "turn_id": "TURN_2",
      "role": "assistant",
      "status": "completed",
      "phase": "final_answer",
      "content": [{"type": "output_text", "text": "Done — `result.md` now has `31` on line 1 and `38` on line 2."}]
    }
  ],
  "first_id": "MSG_1",
  "last_id": "MSG_4",
  "has_more": false
}
```

**Error statuses**　HTTP 400 / 401 / 404 / 502 / 503. [Error fields and handling](#http-errors)

| HTTP | Operation-specific `error.code` |
| --- | --- |
| 400 | `invalid_cursor` |

<a id="listturnitems"></a>

## 9. List messages in a turn

`GET /v1/agents/sessions/{session_id}/turns/{turn_id}/items`

Reads messages for one turn. With `order=asc`, the user input precedes the final reply on success. A running, failed or cancelled turn may contain only the user message.

| Parameter | Location, type and presence | Value |
| --- | --- | --- |
| `session_id` | path · string, required | The complete `Session.id` issued by this deployment, including the suffix after the dot. |
| `turn_id` | path · string, required | The returned `Turn.id` from this session, formatted as `turn_` and 32 lowercase hexadecimal digits. |
| `limit` | query · integer, optional | 1–100 items per page, default 20. Use decimal digits without a sign or leading zeros. |
| `order` | query · string, optional | `asc` for ascending or `desc` for descending. Defaults to `desc`. |
| `after` | query · string, optional | Starts at the first page if omitted. Use the preceding page’s `last_id` from this collection. The cursor is exclusive. Keep the same order and filters. |

No request body.

**Example request**

```bash
curl -sS -X GET "${base}/v1/agents/sessions/${SESSION_ID}/turns/${TURN_ID}/items?order=asc" \
  -H "Authorization: Bearer $AGENTS_API_KEY"
```

**Success**　HTTP 200, `application/json`. All envelope fields are defined in [Page](#page-fields). Each `data[]` entry has the complete [Message](#message-fields) shape.

```json
{
  "object": "list",
  "data": [
    {
      "id": "MSG_3",
      "type": "message",
      "turn_id": "TURN_2",
      "role": "user",
      "status": "completed",
      "phase": null,
      "content": [
        {
          "type": "input_text",
          "text": "Read the existing result.md with Python. Append the sum of its first line and 7, as a decimal number followed by one newline. Keep the first line. Reply briefly."
        }
      ]
    },
    {
      "id": "MSG_4",
      "type": "message",
      "turn_id": "TURN_2",
      "role": "assistant",
      "status": "completed",
      "phase": "final_answer",
      "content": [{"type": "output_text", "text": "Done — `result.md` now has `31` on line 1 and `38` on line 2."}]
    }
  ],
  "first_id": "MSG_3",
  "last_id": "MSG_4",
  "has_more": false
}
```

**Error statuses**　HTTP 400 / 401 / 404 / 502 / 503. [Error fields and handling](#http-errors)

| HTTP | Operation-specific `error.code` |
| --- | --- |
| 400 | `invalid_cursor` |
| 404 | `turn_not_found` |

<a id="listartifacts"></a>

## 10. List artifacts in a session

`GET /v1/agents/sessions/{session_id}/artifacts`

Orders by publication time, then by ID for ties. Each successful turn can publish one regular workspace-root file named `result.md`. A missing file, symlink, nonregular file or file larger than 256 KiB yields no artifact for that turn. The example filters by the `environment.id` returned on session creation.

| Parameter | Location, type and presence | Value |
| --- | --- | --- |
| `session_id` | path · string, required | The complete `Session.id` issued by this deployment, including the suffix after the dot. |
| `limit` | query · integer, optional | 1–100 items per page, default 20. Use decimal digits without a sign or leading zeros. |
| `order` | query · string, optional | `asc` for ascending or `desc` for descending. Defaults to `desc`. |
| `after` | query · string, optional | Starts at the first page if omitted. Use the preceding page’s `last_id` from this collection. The cursor is exclusive. Keep the same order and filters. |
| `environment_id` | query · string, optional | Exact match on `Session.environment.id`. Omit for all artifacts in the session. A nonmatch without a cursor returns an empty page. |

No request body.

**Example request**

```bash
curl -sS -X GET "${base}/v1/agents/sessions/${SESSION_ID}/artifacts?environment_id=${ENVIRONMENT_ID}" \
  -H "Authorization: Bearer $AGENTS_API_KEY"
```

**Success**　HTTP 200, `application/json`. All envelope fields are defined in [Page](#page-fields). Each `data[]` entry has the complete [Artifact](#artifact-fields) shape.

```json
{
  "object": "list",
  "data": [
    {
      "object": "agent.session.artifact",
      "id": "ART_2",
      "session_id": "SESSION",
      "environment_id": "ENVIRONMENT",
      "turn_id": "TURN_2",
      "created_at": 1796365749,
      "path": "/var/lib/codex-agent/codex-agents/workspace/result.md",
      "size_bytes": 6
    },
    {
      "object": "agent.session.artifact",
      "id": "ART_1",
      "session_id": "SESSION",
      "environment_id": "ENVIRONMENT",
      "turn_id": "TURN_1",
      "created_at": 1796365727,
      "path": "/var/lib/codex-agent/codex-agents/workspace/result.md",
      "size_bytes": 3
    }
  ],
  "first_id": "ART_2",
  "last_id": "ART_1",
  "has_more": false
}
```

**Error statuses**　HTTP 400 / 401 / 404 / 502 / 503. [Error fields and handling](#http-errors)

| HTTP | Operation-specific `error.code` |
| --- | --- |
| 400 | `invalid_cursor` |

<a id="getartifact"></a>

## 11. Retrieve artifact metadata

`GET /v1/agents/sessions/{session_id}/artifacts/{artifact_id}`

Reads the original path, size and ownership of one published copy. The second turn’s copy in this example is six bytes long.

| Parameter | Location, type and presence | Value |
| --- | --- | --- |
| `session_id` | path · string, required | The complete `Session.id` issued by this deployment, including the suffix after the dot. |
| `artifact_id` | path · string, required | The returned `Artifact.id` from this session, formatted as `art_` and 32 lowercase hexadecimal digits. |

No query parameters or request body.

**Example request**

```bash
curl -sS -X GET "${base}/v1/agents/sessions/${SESSION_ID}/artifacts/${ARTIFACT_ID}" \
  -H "Authorization: Bearer $AGENTS_API_KEY"
```

**Success**　HTTP 200, `application/json`. Returns a [Artifact](#artifact-fields).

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

**Error statuses**　HTTP 400 / 401 / 404 / 502 / 503. [Error fields and handling](#http-errors)

| HTTP | Operation-specific `error.code` |
| --- | --- |
| 404 | `artifact_not_found` |

<a id="downloadartifact"></a>

## 12. Download a file by artifact ID

`GET /v1/agents/sessions/{session_id}/artifacts/{artifact_id}/content`

Saves the published bytes to a local file. Later edits to the workspace file leave this copy intact. The example downloads the second turn’s result.

| Parameter | Location, type and presence | Value |
| --- | --- | --- |
| `session_id` | path · string, required | The complete `Session.id` issued by this deployment, including the suffix after the dot. |
| `artifact_id` | path · string, required | The returned `Artifact.id` from this session, formatted as `art_` and 32 lowercase hexadecimal digits. |

No query parameters or request body.

**Example request**

```bash
curl -fsS -X GET "${base}/v1/agents/sessions/${SESSION_ID}/artifacts/${ARTIFACT_ID}/content" \
  -H "Authorization: Bearer $AGENTS_API_KEY" \
  --output result.md
```

**Success**　HTTP 200, `Content-Type: application/octet-stream`, `Content-Disposition: attachment; filename="result.md"`. The body contains the raw file, 0–262,144 bytes. Error responses use JSON.

This download contains 6 bytes, including its trailing newline. Inspect the file with `od -An -tx1` to see these hexadecimal bytes.

```text
33 31 0a 33 38 0a
```

The UTF-8 text is `"31\n38\n"`.

**Error statuses**　HTTP 400 / 401 / 404 / 502 / 503. [Error fields and handling](#http-errors)

| HTTP | Operation-specific `error.code` |
| --- | --- |
| 404 | `artifact_not_found` |
| 502 | `unexpected_artifact_response` |

<a id="downloadturnartifact"></a>

## 13. Download result.md by turn ID

`GET /v1/agents/sessions/{session_id}/turns/{turn_id}/artifacts/result.md`

Reads the snapshot for this turn using its ID and the fixed filename. This example reads the first turn after a later turn edited the file, and still receives the original three bytes.

| Parameter | Location, type and presence | Value |
| --- | --- | --- |
| `session_id` | path · string, required | The complete `Session.id` issued by this deployment, including the suffix after the dot. |
| `turn_id` | path · string, required | The returned `Turn.id` from this session, formatted as `turn_` and 32 lowercase hexadecimal digits. |

No query parameters or request body.

**Example request**

```bash
curl -fsS -X GET "${base}/v1/agents/sessions/${SESSION_ID}/turns/${TURN_ID}/artifacts/result.md" \
  -H "Authorization: Bearer $AGENTS_API_KEY" \
  --output first-result.md
```

**Success**　HTTP 200, `Content-Type: application/octet-stream`, `Content-Disposition: attachment; filename="result.md"`. The body contains the raw file, 0–262,144 bytes. Error responses use JSON.

This download contains 3 bytes, including its trailing newline. Inspect the file with `od -An -tx1` to see these hexadecimal bytes.

```text
33 31 0a
```

The UTF-8 text is `"31\n"`.

**Error statuses**　HTTP 400 / 401 / 404 / 502 / 503. [Error fields and handling](#http-errors)

| HTTP | Operation-specific `error.code` |
| --- | --- |
| 404 | `artifact_not_found` |
| 502 | `unexpected_artifact_response` |

<a id="deleteartifact"></a>

## 14. Delete a published artifact

`DELETE /v1/agents/sessions/{session_id}/artifacts/{artifact_id}`

Removes the published snapshot for one turn. Its metadata and both download paths then return 404, and the turn’s `artifacts` becomes `[]`. The workspace file and other turns’ copies remain available. The example deletes the first turn’s artifact.

| Parameter | Location, type and presence | Value |
| --- | --- | --- |
| `session_id` | path · string, required | The complete `Session.id` issued by this deployment, including the suffix after the dot. |
| `artifact_id` | path · string, required | The returned `Artifact.id` from this session, formatted as `art_` and 32 lowercase hexadecimal digits. |

No query parameters or request body.

**Example request**

```bash
curl -sS -X DELETE "${base}/v1/agents/sessions/${SESSION_ID}/artifacts/${ARTIFACT_ID}" \
  -H "Authorization: Bearer $AGENTS_API_KEY"
```

**Success**　HTTP 200, `application/json`. All three fields are required.

| Field | Type | Value |
| --- | --- | --- |
| `id` | string | ID of the deleted artifact. |
| `object` | string | `"agent.session.artifact.deleted"` |
| `deleted` | boolean | Always `true`. |

```json
{"object": "agent.session.artifact.deleted", "id": "ART_1", "deleted": true}
```

**Error statuses**　HTTP 400 / 401 / 404 / 502 / 503. [Error fields and handling](#http-errors)

| HTTP | Operation-specific `error.code` |
| --- | --- |
| 404 | `artifact_not_found` |

## Response field reference

Creation, retrieval and list results share these shapes. All fields are present except those explicitly marked conditional. `null`, an empty array and an absent field have distinct meanings. Timestamps are Unix seconds.

<a id="session-fields"></a>

### Session

| Field | Type / presence | Meaning and constraints |
| --- | --- | --- |
| `id` | string | Session ID. Pass it unchanged as `{session_id}` on this deployment. |
| `object` | string | Always `"agent.session"`. |
| `agent` | object | Agent running in this session. |
| `agent.id` | string | Always `"codex"`. |
| `agent.model` | string | Model name selected by the deployment. |
| `environment` | object | Sandbox used by this session. |
| `environment.type` | string | Always `"agent_sandbox"`. |
| `environment.id` | string | Sandbox instance ID. Accepted by the artifact list’s `environment_id` filter. |
| `environment.workspace_directory` | string | Absolute directory inside the Sandbox. |
| `created_at` | integer | Session initialization time in Unix seconds. |
| `last_active_at` | integer | Last state change in Unix seconds, such as a metadata replacement, accepted event, turn completion or artifact deletion. Reads leave it unchanged. |
| `status` | string | `"in_progress"` while a turn runs, otherwise `"idle"`. |
| `metadata` | object | Current string-to-string map. `{}` when empty. |
| `required_actions` | array | Always `[]`. |
| `usage` | null | Always `null`. |
| `error` | null | Always `null`. Turn execution failures are recorded on the Turn. |

<a id="turn-fields"></a>

### Turn

| Field | Type / presence | Meaning and constraints |
| --- | --- | --- |
| `object` | string | Always `"agent.session.turn"`. |
| `id` | string | Turn ID for `{turn_id}`. |
| `agent_id` | string | Always `"codex"`. |
| `session_id` | string | Owning `Session.id`. |
| `subagent_id` | null | Always `null`. |
| `usage` | null | Always `null`. |
| `created_at` | integer | Unix seconds when accepted. |
| `started_at` | integer | Start time, currently equal to `created_at`. |
| `completed_at` | integer or null | `null` while running. Unix seconds at termination for completed, failed and cancelled turns. |
| `status` | string | `"in_progress"`, `"completed"`, `"failed"` or `"cancelled"`. |
| `error` | object or null | An object when `failed`, otherwise `null`. |
| `error.code` | string | Always `"server_error"` in a failure object. |
| `error.message` | string | `"codex_failed"` for an execution or final-output failure, `"codex_timeout"` for the 180-second deadline, or `"worker_restarted"` for a worker restart during execution. |
| `output_text` | string · completed only | Final assistant reply, up to 65,536 UTF-8 bytes. Absent on other states. |
| `artifacts` | array<string> · completed only | `["result.md"]` while the published copy exists, otherwise `[]`. Elements are filenames. Get artifact IDs from the artifact list. |

<a id="message-fields"></a>

### Message

| Field | Type / presence | Meaning and constraints |
| --- | --- | --- |
| `id` | string | Message ID. Can be used as a cursor in its items list. |
| `type` | string | Always `"message"`. |
| `turn_id` | string | Owning turn ID. |
| `role` | string | `"user"` or `"assistant"`. |
| `status` | string | Always `"completed"` for this message. The Turn carries execution status. |
| `phase` | string or null | `null` for the user, `"final_answer"` for the assistant. |
| `content` | array | Exactly one text part. |
| `content[].type` | string | `"input_text"` for the user, `"output_text"` for the assistant. |
| `content[].text` | string | Full user text (up to 16,000 UTF-8 bytes) or final assistant reply (up to 65,536 UTF-8 bytes). |

<a id="artifact-fields"></a>

### Artifact

| Field | Type / presence | Meaning and constraints |
| --- | --- | --- |
| `object` | string | Always `"agent.session.artifact"`. |
| `id` | string | Artifact ID for retrieving, downloading or deleting this copy. |
| `session_id` | string | Owning `Session.id`. |
| `environment_id` | string | Publishing Sandbox instance ID, equal to `Session.environment.id`. |
| `turn_id` | string | ID of the turn that published the file. |
| `created_at` | integer | Publication time in Unix seconds, equal to the turn’s `completed_at`. |
| `path` | string | Original absolute workspace path. Retrieve the bytes with a download endpoint. |
| `size_bytes` | integer | Snapshot length in bytes, 0–262,144 inclusive. |

<a id="page-fields"></a>

### Page

| Field | Type / presence | Meaning and constraints |
| --- | --- | --- |
| `object` | string | Always `"list"`. |
| `data` | array | Items on this page. The operation specifies Turn, Message or Artifact. `[]` on an empty page. |
| `first_id` | string or null | ID of the first item, or `null` on an empty page. |
| `last_id` | string or null | ID of the last item, or `null` on an empty page. |
| `has_more` | boolean | `true` if another item follows in the requested order at query time. Pass this page’s `last_id` as `after`. |

An empty collection or a page past the final item returns HTTP 200 and the complete object below. A stale or unrelated cursor returns `400 invalid_cursor`.

```json
{"object": "list", "data": [], "first_id": null, "last_id": null, "has_more": false}
```

<a id="http-errors"></a>

## Common HTTP errors

| Field | Type / presence | Meaning and constraints |
| --- | --- | --- |
| `error` | object | Details of the unsuccessful HTTP request. |
| `error.code` | string | Machine-readable code. Applicable values are listed for each operation. |
| `error.message` | string | Readable message. Currently the code with underscores replaced by spaces. |
| `error.type` | string | `"invalid_request_error"` for 400, 413 and 422, `"authentication_error"` for 401, `"not_found_error"` for 404, `"conflict_error"` for 409 and `"server_error"` for 5xx. |
| `error.param` | null | Always `null`. |
| `id` | string · conditional | Top-level session ID present only on `503 sandbox_cleanup_pending`. Use it to retry session deletion. |

For example, submitting different text with an already-used key returned HTTP 409.

```json
{
  "error": {
    "code": "idempotency_key_conflict",
    "message": "idempotency key conflict",
    "type": "conflict_error",
    "param": null
  }
}
```

| HTTP | `error.code` | Meaning / action |
| --- | --- | --- |
| 400 | `invalid_query` | Unexpected, repeated or malformed query parameter, or invalid list option. |
| 400 | `invalid_cursor` | The cursor is stale or outside this session, turn, list or filtered collection. Use a returned `last_id` from the same collection. |
| 400 | `invalid_json`, `expected_object` | Body cannot be decoded, or the JSON root is not an object. Check UTF-8, quoting and the outer braces. |
| 400 | `expected_codex_agent`, `unsupported_environment`, `unsupported_session_option`, `streaming_not_supported` | Check the selected agent/model, environment, top-level create fields and `stream`. Omit optional selectors to use deployment defaults. |
| 400 | `invalid_metadata`, `expected_metadata_update` | Check map types and bounds. An update must have exactly one top-level field, `metadata`. |
| 400 | `expected_one_event`, `unsupported_event`, `expected_one_text_message` | Check the event type, array lengths, user role, text part and any extra fields. |
| 400 | `text_too_long`, `invalid_unicode`, `invalid_idempotency_key` | Check the 16,000-byte text limit, Unicode encoding and the idempotency key’s ASCII and length requirements. |
| 401 | `unauthorized` | Missing or incorrect application Bearer key. Use the deployment’s `AGENTS_API_KEY`. |
| 404 | `session_not_found`, `sandbox_or_template_not_found`, `not_found` | Invalid or foreign session handle, expired or deleted instance, missing template, or unrecognized method, path or child ID format. |
| 404 | `turn_not_found`, `artifact_not_found`, `session_not_initialized` | Missing turn, missing published snapshot or uninitialized target session. A deleted snapshot also produces `artifact_not_found`. |
| 409 | `turn_in_progress`, `no_active_turn`, `idempotency_key_conflict` | A new message while running, cancellation while idle, or different input under a used key. Wait for a terminal state, check the current turn, or use a fresh key for a new operation. |
| 409 | `session_already_initialized` | The worker already has a session during creation. Check the template and startup state. |
| 413 | `body_too_large`, `invalid_body_length` | The public JSON exceeds 32 KiB, or the worker rejected the forwarded body length. |
| 422 | `invalid_request` | The worker could not process the forwarded request. If the public request is valid, check the deployed worker and Serving versions. |
| 502 | `sandbox_control_failed`, `serving_request_failed` | Sandbox control failed or Serving could not complete the request. Check the function logs and deployment. |
| 502 | `protected_sandbox_route_unavailable`, `sandbox_worker_not_ready`, `sandbox_worker_unavailable`, `unexpected_artifact_response` | Check the protected ingress and worker readiness. The last code indicates an unexpected media type during a download. |
| 503 | `serving_auth_not_configured`, `invalid_model_endpoint` | Check the deployed application key (at least 32 characters) and the HTTPS model endpoint. |
| 503 | `sandbox_cleanup_pending` | Creation failed and instance cleanup is unconfirmed. Use the top-level `id` to retry session deletion. |

An SSE subscription via `GET /v1/agents/sessions/{session_id}/events` returns `501 streaming_not_supported`. Poll turns for progress. The global session list `GET /v1/agents/sessions` returns `404 not_found`.

<a id="openai-sdk"></a>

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
