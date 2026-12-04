# Codex 会话 HTTP API 参考

通过一个 FC 公网地址创建 Codex 会话、提交多轮文本任务、读取执行结果并下载产物。以下 14 个操作均为对外业务接口。

[部署与快速上手](README.md) · [OpenAPI 3.1 文件](openapi.yaml) · [English](API.en.md)

## 接口目录

| 操作 | HTTP | 完整路径 | 成功返回 |
| --- | --- | --- | --- |
| [创建会话](#createsession) | `POST` | `/v1/agents/sessions` | 201 · `Session` |
| [查询会话](#getsession) | `GET` | `/v1/agents/sessions/{session_id}` | 200 · `Session` |
| [替换会话元数据](#updatesession) | `POST` | `/v1/agents/sessions/{session_id}` | 200 · `Session` |
| [删除会话并释放实例](#deletesession) | `DELETE` | `/v1/agents/sessions/{session_id}` | 200 · `agent.session.deleted` |
| [提交消息或取消活动轮次](#submitevent) | `POST` | `/v1/agents/sessions/{session_id}/events` | 202 · `Turn` |
| [列出会话轮次](#listturns) | `GET` | `/v1/agents/sessions/{session_id}/turns` | 200 · `Page<Turn>` |
| [查询轮次状态与结果](#getturn) | `GET` | `/v1/agents/sessions/{session_id}/turns/{turn_id}` | 200 · `Turn` |
| [列出会话消息](#listsessionitems) | `GET` | `/v1/agents/sessions/{session_id}/items` | 200 · `Page<Message>` |
| [列出指定轮次的消息](#listturnitems) | `GET` | `/v1/agents/sessions/{session_id}/turns/{turn_id}/items` | 200 · `Page<Message>` |
| [列出会话产物](#listartifacts) | `GET` | `/v1/agents/sessions/{session_id}/artifacts` | 200 · `Page<Artifact>` |
| [查询产物详情](#getartifact) | `GET` | `/v1/agents/sessions/{session_id}/artifacts/{artifact_id}` | 200 · `Artifact` |
| [按产物 ID 下载文件](#downloadartifact) | `GET` | `/v1/agents/sessions/{session_id}/artifacts/{artifact_id}/content` | 200 · `application/octet-stream` |
| [按轮次下载 result.md](#downloadturnartifact) | `GET` | `/v1/agents/sessions/{session_id}/turns/{turn_id}/artifacts/result.md` | 200 · `application/octet-stream` |
| [删除一个已发布的产物](#deleteartifact) | `DELETE` | `/v1/agents/sessions/{session_id}/artifacts/{artifact_id}` | 200 · `agent.session.artifact.deleted` |

字段速查　[Session](#session-fields) · [Turn](#turn-fields) · [Message](#message-fields) · [Artifact](#artifact-fields) · [分页](#page-fields) · [HTTP 错误](#http-errors) · [OpenAI SDK](#openai-sdk)

## 地址、认证和示例变量

`AGENTS_API_URL` 取部署输出中的 FC 公网触发器地址（到主机名，不含 `/v1`）。`AGENTS_API_KEY` 是部署者为该函数设置的应用访问密钥。示例命令使用 Bash 和 curl。

```bash
base="${AGENTS_API_URL%/}"
```

| 请求头 | 使用条件 | 值 |
| --- | --- | --- |
| `Authorization` | 每次必填 | `Bearer <AGENTS_API_KEY>` |
| `Content-Type` | 发送 JSON 时 | `application/json` |
| `OpenAI-Beta` | 可省略 | 可传 `agents=v1`，省略时使用相同接口。 |
| `Idempotency-Key` | 仅提交事件时可选 | 1–256 个可见 ASCII 字符，范围 `!` 到 `~`，不含空格。 |

请求体为 UTF-8 JSON 对象，总大小上限 32,768 字节。三个带请求体的操作只接受各自列出的字段，包括嵌套字段。四个列表接口接受查询参数，每个键只能给一次。其他操作带查询参数返回 `400 invalid_query`。服务返回 `Cache-Control: no-store`。JSON 使用 `application/json`，下载成功时使用 `application/octet-stream`。

会话绑定一个有时限的实例。创建时指定 600 秒，通过 FC 连接实例读取会话、提交事件、轮询或下载时会续期。实例释放后，历史和产物随之清除。

| 示例中的变量 | 从哪里取得 |
| --- | --- |
| `SESSION_ID` | 创建返回的 `id`，仅用于签发它的部署。 |
| `ENVIRONMENT_ID` | 同一响应的 `environment.id`。 |
| `TURN_ID` | 提交事件返回的 `id`，或轮次列表中的 `data[].id`。 |
| `ARTIFACT_ID` | 产物列表中的 `data[].id`，按 `turn_id` 选要读取或删除的那一份。 |

下文请求体、查询参数和响应取自同一次公网会话。curl 使用示例幂等键。响应中的 `SESSION`、`TURN_1`、`MSG_1`、`ART_1`、`ENVIRONMENT` 等是脱敏 ID。实际调用时，把服务返回的原值赋给上表变量。要按执行顺序运行，请使用[两轮任务示例](example.py)。

<a id="createsession"></a>

## 1. 创建会话

`POST /v1/agents/sessions`

分配一个独占 Sandbox。传 `input` 会异步启动首轮，创建响应是 Session。用轮次列表取得第一轮的 ID。每次成功创建都会分配新实例，`Idempotency-Key` 对创建无效。响应丢失时，可按应用名和创建时间到 Sandbox 控制台核对。

路径参数和查询参数均无。

**请求体**  所有顶层字段均可省略。最小 JSON 为 `{}`，空请求体也可创建空闲会话。

| 字段 | 类型 / 条件 | 含义和约束 |
| --- | --- | --- |
| `agent_id` | 可省略 · string | 取值 `"codex"`，省略时相同。 |
| `agent` | 可省略 · string 或 object | 兼容原示例的写法。传 `"codex"` 或只含 `model` 的对象。省略时使用已部署的 Codex。 |
| `agent.model` | 对象内必填 · string | 必须完全等于部署时的 `MODEL_NAME`。同时传 `agent_id` 和 `agent` 时，两者都须有效。 |
| `environment` | 可省略 · object | 使用部署时选择的 Sandbox 模板。显式传值时只能包含 `type`。 |
| `environment.type` | 对象内必填 · string | 固定为 `"agent_sandbox"`。 |
| `input` | 可省略 · string、数组或 null | 首轮输入。省略或 `null` 创建空闲会话。可直接传非空白字符串，或传一个用户消息组成的数组。两种形式的文本均不超过 16,000 个 UTF-8 字节。 |
| `input[].role` | 消息内必填 · string | 固定为 `"user"`。 |
| `input[].type` | 消息内可省略 · string | 固定为 `"message"`，省略时相同。 |
| `input[].content` | 消息内必填 · array | 恰好一个文本块。 |
| `input[].content[].type` | 块内必填 · string | 固定为 `"input_text"`。 |
| `input[].content[].text` | 块内必填 · string | 至少一个非空白字符。长度含首尾空白，按 UTF-8 字节计算。 |
| `metadata` | 可省略 · object 或 null | 默认为 `{}`。最多 16 对字符串键值，键 1–64 个 Unicode 字符，值 0–512 个字符。传 `null` 得到 `{}`。 |
| `stream` | 可省略 · boolean | 只接受 `false`，也是默认值。 |

**请求示例**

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

**成功响应**　HTTP 201，`application/json`。返回对象的字段见 [Session](#session-fields)。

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

**错误状态**　HTTP 400 / 401 / 404 / 409 / 413 / 422 / 502 / 503。[错误响应字段和处理方式](#http-errors)

| HTTP | 此接口的相关 `error.code` |
| --- | --- |
| 400 | `invalid_json`、`expected_object`、`unsupported_session_option`、`streaming_not_supported`、`expected_codex_agent`、`unsupported_environment`、`invalid_metadata`、`expected_one_text_message`、`text_too_long`、`invalid_unicode` |
| 409 | `session_already_initialized` |
| 413 | `body_too_large`、`invalid_body_length` |
| 422 | `invalid_request` |
| 502 | `sandbox_worker_not_ready` |
| 503 | `invalid_model_endpoint`、`sandbox_cleanup_pending` |

<a id="getsession"></a>

## 2. 查询会话

`GET /v1/agents/sessions/{session_id}`

读取当前配置、元数据和活动状态。要判断某次执行成功、失败或取消，用该轮次的查询接口。

| 参数 | 位置、类型与必填性 | 取值 |
| --- | --- | --- |
| `session_id` | 路径 · string，必填 | 取本部署签发的完整 `Session.id`，含句点后的签名。 |

查询参数和请求体均无。

**请求示例**

```bash
curl -sS -X GET "${base}/v1/agents/sessions/${SESSION_ID}" \
  -H "Authorization: Bearer $AGENTS_API_KEY"
```

**成功响应**　HTTP 200，`application/json`。返回对象的字段见 [Session](#session-fields)。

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

**错误状态**　HTTP 400 / 401 / 404 / 502 / 503。[错误响应字段和处理方式](#http-errors)

<a id="updatesession"></a>

## 3. 替换会话元数据

`POST /v1/agents/sessions/{session_id}`

替换整个 `metadata` 映射。示例中原有的 `run` 键被移除，更新后只剩 `purpose`。

| 参数 | 位置、类型与必填性 | 取值 |
| --- | --- | --- |
| `session_id` | 路径 · string，必填 | 取本部署签发的完整 `Session.id`，含句点后的签名。 |

查询参数无。

**请求体**  必填，UTF-8 JSON 对象。

| 字段 | 类型 / 条件 | 含义和约束 |
| --- | --- | --- |
| `metadata` | 必填 · object 或 null | 用整张新表替换原表。最多 16 对，键为 1–64 个字符的字符串，值为 0–512 个字符的字符串。`{"metadata":{}}` 和 `{"metadata":null}` 均清空元数据。 |

**请求示例**

```bash
curl -sS -X POST "${base}/v1/agents/sessions/${SESSION_ID}" \
  -H "Authorization: Bearer $AGENTS_API_KEY" \
  -H 'Content-Type: application/json' \
  --data-binary @- <<'JSON'
{"metadata": {"purpose": "sales"}}
JSON
```

**成功响应**　HTTP 200，`application/json`。返回对象的字段见 [Session](#session-fields)。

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

**错误状态**　HTTP 400 / 401 / 404 / 413 / 422 / 502 / 503。[错误响应字段和处理方式](#http-errors)

| HTTP | 此接口的相关 `error.code` |
| --- | --- |
| 400 | `invalid_json`、`expected_object`、`expected_metadata_update`、`invalid_metadata`、`invalid_unicode` |
| 413 | `body_too_large`、`invalid_body_length` |
| 422 | `invalid_request` |

<a id="deletesession"></a>

## 4. 删除会话并释放实例

`DELETE /v1/agents/sessions/{session_id}`

释放该会话的 Sandbox 并移除工作区、历史和产物。先下载要保留的文件。删除后的查询或重复删除返回 404。

| 参数 | 位置、类型与必填性 | 取值 |
| --- | --- | --- |
| `session_id` | 路径 · string，必填 | 取本部署签发的完整 `Session.id`，含句点后的签名。 |

查询参数和请求体均无。

**请求示例**

```bash
curl -sS -X DELETE "${base}/v1/agents/sessions/${SESSION_ID}" \
  -H "Authorization: Bearer $AGENTS_API_KEY"
```

**成功响应**　HTTP 200，`application/json`。下列三个字段均必返。

| 字段 | 类型 | 值 |
| --- | --- | --- |
| `id` | string | 已删除会话的 ID。 |
| `object` | string | `"agent.session.deleted"` |
| `deleted` | boolean | 固定为 `true`。 |

```json
{"id": "SESSION", "deleted": true, "object": "agent.session.deleted"}
```

**错误状态**　HTTP 400 / 401 / 404 / 502 / 503。[错误响应字段和处理方式](#http-errors)

<a id="submitevent"></a>

## 5. 提交消息或取消活动轮次

`POST /v1/agents/sessions/{session_id}/events`

每次提交一个事件。空闲时可以开始新轮次，后续消息沿用同一 Codex 对话和工作区。一轮执行期间提交另一条新消息会返回 `409 turn_in_progress`。取消事件作用于当前活动轮，受理后要轮询 Turn 直到 `cancelled`。已写入工作区的内容可能保留，取消的轮次不会发布产物。

| 参数 | 位置、类型与必填性 | 取值 |
| --- | --- | --- |
| `session_id` | 路径 · string，必填 | 取本部署签发的完整 `Session.id`，含句点后的签名。 |
| `Idempotency-Key` | 请求头 · string，可省略 | 1–256 个可见 ASCII 字符（不含空格）。作用域为本会话。相同键加相同文本或同一个取消操作，返回原轮次当前状态及 202。相同键换输入或操作返回 409。省略时每次按新事件处理。 |

查询参数无。

**请求体**  必填，UTF-8 JSON 对象。

| 字段 | 类型 / 条件 | 含义和约束 |
| --- | --- | --- |
| `events` | 必填 · array | 恰好一个事件。 |
| `events[].type` | 必填 · string | `"agent.session.input.message"` 提交输入，`"agent.session.input.cancel"` 取消正在执行的轮次。取消事件只传这个字段。 |
| `events[].input` | 消息事件必填 · array | 恰好一条用户消息。此处须传数组，直接传字符串会返回 400。 |
| `events[].input[].role` | 必填 · string | 固定为 `"user"`。 |
| `events[].input[].type` | 可省略 · string | 固定为 `"message"`，省略时相同。 |
| `events[].input[].content` | 必填 · array | 恰好一个文本块。 |
| `events[].input[].content[].type` | 必填 · string | 固定为 `"input_text"`。 |
| `events[].input[].content[].text` | 必填 · string | 至少一个非空白字符，最多 16,000 个 UTF-8 字节，含首尾空白。 |

**请求示例**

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

**成功响应**　HTTP 202，`application/json`。返回对象的字段见 [Turn](#turn-fields)。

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

**取消示例**　活动轮次由会话确定，请求体只需一个取消事件。下面的 202 回执仍为 `in_progress`。随后查询同一 ID 得到 `cancelled`。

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

**错误状态**　HTTP 400 / 401 / 404 / 409 / 413 / 422 / 502 / 503。[错误响应字段和处理方式](#http-errors)

| HTTP | 此接口的相关 `error.code` |
| --- | --- |
| 400 | `invalid_json`、`expected_object`、`expected_one_event`、`unsupported_event`、`invalid_idempotency_key`、`expected_one_text_message`、`text_too_long`、`invalid_unicode` |
| 409 | `turn_in_progress`、`no_active_turn`、`idempotency_key_conflict` |
| 413 | `body_too_large`、`invalid_body_length` |
| 422 | `invalid_request` |
| 503 | `invalid_model_endpoint` |

<a id="listturns"></a>

## 6. 列出会话轮次

`GET /v1/agents/sessions/{session_id}/turns`

按创建时间排序，同秒创建的轮次按 ID 排序。本例每页取一条，`has_more` 为 `true`。下一页在原查询上追加 `after`，值取本页的 `last_id`。

| 参数 | 位置、类型与必填性 | 取值 |
| --- | --- | --- |
| `session_id` | 路径 · string，必填 | 取本部署签发的完整 `Session.id`，含句点后的签名。 |
| `limit` | 查询 · integer，可省略 | 每页 1–100 项，默认 20。使用十进制整数，不加正号或前导零。 |
| `order` | 查询 · string，可省略 | `asc` 升序或 `desc` 降序，默认 `desc`。 |
| `after` | 查询 · string，可省略 | 缺省从第一页开始。使用当前集合上一页的 `last_id`，不含游标本身。沿用原顺序和过滤条件。 |

请求体无。

**请求示例**

```bash
curl -sS -X GET "${base}/v1/agents/sessions/${SESSION_ID}/turns?order=asc&limit=1" \
  -H "Authorization: Bearer $AGENTS_API_KEY"
```

**成功响应**　HTTP 200，`application/json`。外层的全部字段见[分页对象](#page-fields)，`data[]` 的全部字段见 [Turn](#turn-fields)。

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

这个示例的第二页实际返回 `first_id="TURN_2"`、`last_id="TURN_2"`、`has_more=false`。下一页的请求为

```bash
curl -sS -X GET "${base}/v1/agents/sessions/${SESSION_ID}/turns?order=asc&limit=1&after=${LAST_ID}" \
  -H "Authorization: Bearer $AGENTS_API_KEY"
```

其中 `LAST_ID` 取上一次响应的 `last_id`。本次 HTTP 200 响应为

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

**错误状态**　HTTP 400 / 401 / 404 / 502 / 503。[错误响应字段和处理方式](#http-errors)

| HTTP | 此接口的相关 `error.code` |
| --- | --- |
| 400 | `invalid_cursor` |

<a id="getturn"></a>

## 7. 查询轮次状态与结果

`GET /v1/agents/sessions/{session_id}/turns/{turn_id}`

轮询本接口，直到 `status` 为 `completed`、`failed` 或 `cancelled`。只有 `completed` 包含最终文本和产物文件名。单轮执行时限为 180 秒。查询失败轮次本身仍可返回 HTTP 200，此时读取 `error.message`。

| 参数 | 位置、类型与必填性 | 取值 |
| --- | --- | --- |
| `session_id` | 路径 · string，必填 | 取本部署签发的完整 `Session.id`，含句点后的签名。 |
| `turn_id` | 路径 · string，必填 | 取该会话的 `Turn.id`，格式为 `turn_` 加 32 位小写十六进制字符。 |

查询参数和请求体均无。

**请求示例**

```bash
curl -sS -X GET "${base}/v1/agents/sessions/${SESSION_ID}/turns/${TURN_ID}" \
  -H "Authorization: Bearer $AGENTS_API_KEY"
```

**成功响应**　HTTP 200，`application/json`。返回对象的字段见 [Turn](#turn-fields)。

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

**错误状态**　HTTP 400 / 401 / 404 / 502 / 503。[错误响应字段和处理方式](#http-errors)

| HTTP | 此接口的相关 `error.code` |
| --- | --- |
| 404 | `turn_not_found` |

<a id="listsessionitems"></a>

## 8. 列出会话消息

`GET /v1/agents/sessions/{session_id}/items`

按记录顺序查询整个会话的消息。用户输入在轮次受理后可见，助手最终消息在轮次成功后可见。示例返回了两轮的四条消息。

| 参数 | 位置、类型与必填性 | 取值 |
| --- | --- | --- |
| `session_id` | 路径 · string，必填 | 取本部署签发的完整 `Session.id`，含句点后的签名。 |
| `limit` | 查询 · integer，可省略 | 每页 1–100 项，默认 20。使用十进制整数，不加正号或前导零。 |
| `order` | 查询 · string，可省略 | `asc` 升序或 `desc` 降序，默认 `desc`。 |
| `after` | 查询 · string，可省略 | 缺省从第一页开始。使用当前集合上一页的 `last_id`，不含游标本身。沿用原顺序和过滤条件。 |

请求体无。

**请求示例**

```bash
curl -sS -X GET "${base}/v1/agents/sessions/${SESSION_ID}/items?order=asc" \
  -H "Authorization: Bearer $AGENTS_API_KEY"
```

**成功响应**　HTTP 200，`application/json`。外层的全部字段见[分页对象](#page-fields)，`data[]` 的全部字段见 [Message](#message-fields)。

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

**错误状态**　HTTP 400 / 401 / 404 / 502 / 503。[错误响应字段和处理方式](#http-errors)

| HTTP | 此接口的相关 `error.code` |
| --- | --- |
| 400 | `invalid_cursor` |

<a id="listturnitems"></a>

## 9. 列出指定轮次的消息

`GET /v1/agents/sessions/{session_id}/turns/{turn_id}/items`

只查询指定轮次的消息。`order=asc` 先返回用户输入，再返回成功时的助手最终回复。执行中、失败或取消的轮次可以只有一条用户消息。

| 参数 | 位置、类型与必填性 | 取值 |
| --- | --- | --- |
| `session_id` | 路径 · string，必填 | 取本部署签发的完整 `Session.id`，含句点后的签名。 |
| `turn_id` | 路径 · string，必填 | 取该会话的 `Turn.id`，格式为 `turn_` 加 32 位小写十六进制字符。 |
| `limit` | 查询 · integer，可省略 | 每页 1–100 项，默认 20。使用十进制整数，不加正号或前导零。 |
| `order` | 查询 · string，可省略 | `asc` 升序或 `desc` 降序，默认 `desc`。 |
| `after` | 查询 · string，可省略 | 缺省从第一页开始。使用当前集合上一页的 `last_id`，不含游标本身。沿用原顺序和过滤条件。 |

请求体无。

**请求示例**

```bash
curl -sS -X GET "${base}/v1/agents/sessions/${SESSION_ID}/turns/${TURN_ID}/items?order=asc" \
  -H "Authorization: Bearer $AGENTS_API_KEY"
```

**成功响应**　HTTP 200，`application/json`。外层的全部字段见[分页对象](#page-fields)，`data[]` 的全部字段见 [Message](#message-fields)。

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

**错误状态**　HTTP 400 / 401 / 404 / 502 / 503。[错误响应字段和处理方式](#http-errors)

| HTTP | 此接口的相关 `error.code` |
| --- | --- |
| 400 | `invalid_cursor` |
| 404 | `turn_not_found` |

<a id="listartifacts"></a>

## 10. 列出会话产物

`GET /v1/agents/sessions/{session_id}/artifacts`

按发布时间排序，同秒发布时按 ID 排序。成功轮次最多发布一份工作区根目录下的 `result.md`。文件不存在、为符号链接、非常规文件或超过 256 KiB 时，该轮没有产物。示例按创建会话时返回的 `environment.id` 过滤。

| 参数 | 位置、类型与必填性 | 取值 |
| --- | --- | --- |
| `session_id` | 路径 · string，必填 | 取本部署签发的完整 `Session.id`，含句点后的签名。 |
| `limit` | 查询 · integer，可省略 | 每页 1–100 项，默认 20。使用十进制整数，不加正号或前导零。 |
| `order` | 查询 · string，可省略 | `asc` 升序或 `desc` 降序，默认 `desc`。 |
| `after` | 查询 · string，可省略 | 缺省从第一页开始。使用当前集合上一页的 `last_id`，不含游标本身。沿用原顺序和过滤条件。 |
| `environment_id` | 查询 · string，可省略 | 与 `Session.environment.id` 精确匹配，缺省返回本会话所有产物。无匹配且不带游标时返回空页。 |

请求体无。

**请求示例**

```bash
curl -sS -X GET "${base}/v1/agents/sessions/${SESSION_ID}/artifacts?environment_id=${ENVIRONMENT_ID}" \
  -H "Authorization: Bearer $AGENTS_API_KEY"
```

**成功响应**　HTTP 200，`application/json`。外层的全部字段见[分页对象](#page-fields)，`data[]` 的全部字段见 [Artifact](#artifact-fields)。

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

**错误状态**　HTTP 400 / 401 / 404 / 502 / 503。[错误响应字段和处理方式](#http-errors)

| HTTP | 此接口的相关 `error.code` |
| --- | --- |
| 400 | `invalid_cursor` |

<a id="getartifact"></a>

## 11. 查询产物详情

`GET /v1/agents/sessions/{session_id}/artifacts/{artifact_id}`

查询指定已发布副本的原始路径、大小和归属。示例中的第二轮副本有 6 个字节。

| 参数 | 位置、类型与必填性 | 取值 |
| --- | --- | --- |
| `session_id` | 路径 · string，必填 | 取本部署签发的完整 `Session.id`，含句点后的签名。 |
| `artifact_id` | 路径 · string，必填 | 取该会话的 `Artifact.id`，格式为 `art_` 加 32 位小写十六进制字符。 |

查询参数和请求体均无。

**请求示例**

```bash
curl -sS -X GET "${base}/v1/agents/sessions/${SESSION_ID}/artifacts/${ARTIFACT_ID}" \
  -H "Authorization: Bearer $AGENTS_API_KEY"
```

**成功响应**　HTTP 200，`application/json`。返回对象的字段见 [Artifact](#artifact-fields)。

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

**错误状态**　HTTP 400 / 401 / 404 / 502 / 503。[错误响应字段和处理方式](#http-errors)

| HTTP | 此接口的相关 `error.code` |
| --- | --- |
| 404 | `artifact_not_found` |

<a id="downloadartifact"></a>

## 12. 按产物 ID 下载文件

`GET /v1/agents/sessions/{session_id}/artifacts/{artifact_id}/content`

将已发布副本的原始字节写入本地文件。后续轮次改写同一工作区文件，不会改变这份副本。示例下载第二轮的结果。

| 参数 | 位置、类型与必填性 | 取值 |
| --- | --- | --- |
| `session_id` | 路径 · string，必填 | 取本部署签发的完整 `Session.id`，含句点后的签名。 |
| `artifact_id` | 路径 · string，必填 | 取该会话的 `Artifact.id`，格式为 `art_` 加 32 位小写十六进制字符。 |

查询参数和请求体均无。

**请求示例**

```bash
curl -fsS -X GET "${base}/v1/agents/sessions/${SESSION_ID}/artifacts/${ARTIFACT_ID}/content" \
  -H "Authorization: Bearer $AGENTS_API_KEY" \
  --output result.md
```

**成功响应**　HTTP 200，`Content-Type: application/octet-stream`，`Content-Disposition: attachment; filename="result.md"`。响应体是原始文件字节，长度为 0–262,144 字节。错误响应使用 JSON。

本次下载为 6 字节，包含最后的换行。用 `od -An -tx1` 查看文件可见以下十六进制字节。

```text
33 31 0a 33 38 0a
```

对应文本为 `"31\n38\n"`。

**错误状态**　HTTP 400 / 401 / 404 / 502 / 503。[错误响应字段和处理方式](#http-errors)

| HTTP | 此接口的相关 `error.code` |
| --- | --- |
| 404 | `artifact_not_found` |
| 502 | `unexpected_artifact_response` |

<a id="downloadturnartifact"></a>

## 13. 按轮次下载 result.md

`GET /v1/agents/sessions/{session_id}/turns/{turn_id}/artifacts/result.md`

通过轮次 ID 和固定文件名读取该轮发布的副本。示例在第二轮写入新内容后读取第一轮，仍下载到最初的三个字节。

| 参数 | 位置、类型与必填性 | 取值 |
| --- | --- | --- |
| `session_id` | 路径 · string，必填 | 取本部署签发的完整 `Session.id`，含句点后的签名。 |
| `turn_id` | 路径 · string，必填 | 取该会话的 `Turn.id`，格式为 `turn_` 加 32 位小写十六进制字符。 |

查询参数和请求体均无。

**请求示例**

```bash
curl -fsS -X GET "${base}/v1/agents/sessions/${SESSION_ID}/turns/${TURN_ID}/artifacts/result.md" \
  -H "Authorization: Bearer $AGENTS_API_KEY" \
  --output first-result.md
```

**成功响应**　HTTP 200，`Content-Type: application/octet-stream`，`Content-Disposition: attachment; filename="result.md"`。响应体是原始文件字节，长度为 0–262,144 字节。错误响应使用 JSON。

本次下载为 3 字节，包含最后的换行。用 `od -An -tx1` 查看文件可见以下十六进制字节。

```text
33 31 0a
```

对应文本为 `"31\n"`。

**错误状态**　HTTP 400 / 401 / 404 / 502 / 503。[错误响应字段和处理方式](#http-errors)

| HTTP | 此接口的相关 `error.code` |
| --- | --- |
| 404 | `artifact_not_found` |
| 502 | `unexpected_artifact_response` |

<a id="deleteartifact"></a>

## 14. 删除一个已发布的产物

`DELETE /v1/agents/sessions/{session_id}/artifacts/{artifact_id}`

删除指定轮次已发布的副本。删除后，该产物的详情和两种下载路径均返回 404，轮次的 `artifacts` 变为 `[]`。工作区文件及其他轮次的副本仍可使用。请求示例删除第一轮的产物。

| 参数 | 位置、类型与必填性 | 取值 |
| --- | --- | --- |
| `session_id` | 路径 · string，必填 | 取本部署签发的完整 `Session.id`，含句点后的签名。 |
| `artifact_id` | 路径 · string，必填 | 取该会话的 `Artifact.id`，格式为 `art_` 加 32 位小写十六进制字符。 |

查询参数和请求体均无。

**请求示例**

```bash
curl -sS -X DELETE "${base}/v1/agents/sessions/${SESSION_ID}/artifacts/${ARTIFACT_ID}" \
  -H "Authorization: Bearer $AGENTS_API_KEY"
```

**成功响应**　HTTP 200，`application/json`。下列三个字段均必返。

| 字段 | 类型 | 值 |
| --- | --- | --- |
| `id` | string | 已删除产物的 ID。 |
| `object` | string | `"agent.session.artifact.deleted"` |
| `deleted` | boolean | 固定为 `true`。 |

```json
{"object": "agent.session.artifact.deleted", "id": "ART_1", "deleted": true}
```

**错误状态**　HTTP 400 / 401 / 404 / 502 / 503。[错误响应字段和处理方式](#http-errors)

| HTTP | 此接口的相关 `error.code` |
| --- | --- |
| 404 | `artifact_not_found` |

## 响应字段字典

这些对象在创建、查询和列表中使用同一组字段。除表中注明的条件字段外，所有字段都出现在响应里。`null`、空数组与缺省字段含义不同。所有时间戳均为 Unix 秒。

<a id="session-fields"></a>

### Session

| 字段 | 类型 / 条件 | 含义和约束 |
| --- | --- | --- |
| `id` | string | 会话 ID。原样传入本部署路径中的 `{session_id}`。 |
| `object` | string | 固定为 `"agent.session"`。 |
| `agent` | object | 此会话运行的 Agent。 |
| `agent.id` | string | 固定为 `"codex"`。 |
| `agent.model` | string | 部署指定的模型名。 |
| `environment` | object | 会话使用的 Sandbox。 |
| `environment.type` | string | 固定为 `"agent_sandbox"`。 |
| `environment.id` | string | 底层实例 ID。可用作产物列表的 `environment_id`。 |
| `environment.workspace_directory` | string | 工作区在 Sandbox 内的绝对目录。 |
| `created_at` | integer | 会话初始化时间，Unix 秒。 |
| `last_active_at` | integer | 最近一次会话状态变更的 Unix 秒，例如替换元数据、受理事件、轮次结束或删除产物。只读查询不会更新此值。 |
| `status` | string | 有活动轮次时为 `"in_progress"`，其余时间为 `"idle"`。 |
| `metadata` | object | 当前完整字符串映射。未设置时为 `{}`。 |
| `required_actions` | array | 固定为空数组 `[]`。 |
| `usage` | null | 固定为 `null`。 |
| `error` | null | 固定为 `null`。执行失败的原因在对应 Turn 的 `error` 中。 |

<a id="turn-fields"></a>

### Turn

| 字段 | 类型 / 条件 | 含义和约束 |
| --- | --- | --- |
| `object` | string | 固定为 `"agent.session.turn"`。 |
| `id` | string | 轮次 ID，作为 `{turn_id}` 使用。 |
| `agent_id` | string | 固定为 `"codex"`。 |
| `session_id` | string | 所属会话的 `Session.id`。 |
| `subagent_id` | null | 固定为 `null`。 |
| `usage` | null | 固定为 `null`。 |
| `created_at` | integer | 轮次受理时的 Unix 秒。 |
| `started_at` | integer | 开始时间，当前等于 `created_at`。 |
| `completed_at` | integer 或 null | 执行中为 `null`。成功、失败和取消后均为结束时的 Unix 秒。 |
| `status` | string | `"in_progress"`、`"completed"`、`"failed"` 或 `"cancelled"`。 |
| `error` | object 或 null | 仅 `failed` 为对象，其余状态均为 `null`。 |
| `error.code` | string | 失败对象中固定为 `"server_error"`。 |
| `error.message` | string | `"codex_failed"` 表示执行或最终回复校验失败，`"codex_timeout"` 表示超过 180 秒，`"worker_restarted"` 表示执行中 worker 重启。 |
| `output_text` | string · 仅成功时存在 | 最终助手回复，最多 65,536 个 UTF-8 字节。其余状态省略此字段。 |
| `artifacts` | array<string> · 仅成功时存在 | 当前还有该轮副本时为 `["result.md"]`，否则为 `[]`。元素为文件名，产物 ID 从产物列表取得。 |

<a id="message-fields"></a>

### Message

| 字段 | 类型 / 条件 | 含义和约束 |
| --- | --- | --- |
| `id` | string | 消息 ID，可作当前消息列表的分页游标。 |
| `type` | string | 固定为 `"message"`。 |
| `turn_id` | string | 所属轮次 ID。 |
| `role` | string | `"user"` 或 `"assistant"`。 |
| `status` | string | 固定为 `"completed"`，描述这条消息。轮次执行状态见 Turn。 |
| `phase` | string 或 null | 用户消息为 `null`，助手回复为 `"final_answer"`。 |
| `content` | array | 恰好一个文本块。 |
| `content[].type` | string | 用户为 `"input_text"`，助手为 `"output_text"`。 |
| `content[].text` | string | 完整用户文本（最多 16,000 个 UTF-8 字节）或助手最终回复（最多 65,536 个 UTF-8 字节）。 |

<a id="artifact-fields"></a>

### Artifact

| 字段 | 类型 / 条件 | 含义和约束 |
| --- | --- | --- |
| `object` | string | 固定为 `"agent.session.artifact"`。 |
| `id` | string | 产物 ID，用于查询、下载和删除这一份副本。 |
| `session_id` | string | 所属 `Session.id`。 |
| `environment_id` | string | 发布文件的 Sandbox 实例 ID，等于 `Session.environment.id`。 |
| `turn_id` | string | 发布该文件的轮次 ID。 |
| `created_at` | integer | 发布时的 Unix 秒，等于该轮 `completed_at`。 |
| `path` | string | 工作区中的绝对文件路径。获取内容时调用下载接口。 |
| `size_bytes` | integer | 已发布副本的字节数，0–262,144，含两端。 |

<a id="page-fields"></a>

### Page

| 字段 | 类型 / 条件 | 含义和约束 |
| --- | --- | --- |
| `object` | string | 固定为 `"list"`。 |
| `data` | array | 当前页的条目。每个接口指定元素类型（Turn、Message 或 Artifact）。空页为 `[]`。 |
| `first_id` | string 或 null | 本页第一项的 ID。空页为 `null`。 |
| `last_id` | string 或 null | 本页最后一项的 ID。空页为 `null`。 |
| `has_more` | boolean | 本次查询时，按相同顺序还有下一项即为 `true`。用本页 `last_id` 作为下页 `after`。 |

当查询集合为空或游标之后没有数据时，返回 HTTP 200 和以下完整对象。失效游标返回 `400 invalid_cursor`。

```json
{"object": "list", "data": [], "first_id": null, "last_id": null, "has_more": false}
```

<a id="http-errors"></a>

## 通用 HTTP 错误

| 字段 | 类型 / 条件 | 含义和约束 |
| --- | --- | --- |
| `error` | object | HTTP 请求失败的详情。 |
| `error.code` | string | 机器可读的错误码。可选值见各接口的错误条目和本节对照表。 |
| `error.message` | string | 可读消息。当前将 `error.code` 的下划线替换为空格。 |
| `error.type` | string | 400、413、422 为 `"invalid_request_error"`，401 为 `"authentication_error"`，404 为 `"not_found_error"`，409 为 `"conflict_error"`，5xx 为 `"server_error"`。 |
| `error.param` | null | 固定为 `null`。 |
| `id` | string · 有条件 | 仅 `503 sandbox_cleanup_pending` 返回这个顶层字段。用它重试删除会话。 |

例如，同一幂等键提交不同消息的实际响应为 HTTP 409。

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

| HTTP | `error.code` | 含义 / 处理 |
| --- | --- | --- |
| 400 | `invalid_query` | 不接受查询的接口带了查询参数，列表收到重复、未知或格式错误的参数，或分页取值超出范围。 |
| 400 | `invalid_cursor` | `after` 已失效，或不属于当前会话、轮次、列表或过滤结果。用同一集合返回的 `last_id`。 |
| 400 | `invalid_json`、`expected_object` | 解码失败，或 JSON 顶层不是对象。检查 UTF-8、引号和最外层花括号。 |
| 400 | `expected_codex_agent`、`unsupported_environment`、`unsupported_session_option`、`streaming_not_supported` | 检查创建时的 Agent、模型、环境、顶层字段及 `stream`。省略可选项可采用部署默认值。 |
| 400 | `invalid_metadata`、`expected_metadata_update` | 检查键值类型与长度。更新的顶层对象必须只有 `metadata`。 |
| 400 | `expected_one_event`、`unsupported_event`、`expected_one_text_message` | 检查事件类型、数组长度、用户角色、文本块和额外字段。 |
| 400 | `text_too_long`、`invalid_unicode`、`invalid_idempotency_key` | 检查 16,000 字节文本上限、有效 Unicode、幂等键的长度和可见 ASCII 要求。 |
| 401 | `unauthorized` | 缺少或错误的应用 Bearer 密钥。使用部署方提供的 `AGENTS_API_KEY`。 |
| 404 | `session_not_found`、`sandbox_or_template_not_found`、`not_found` | 句柄无效或来自其他部署、实例已过期或删除、模板不存在，或方法、路径、子资源 ID 格式不受支持。 |
| 404 | `turn_not_found`、`artifact_not_found`、`session_not_initialized` | 没有对应轮次或已发布副本，或目标会话尚未初始化。已删除的副本也返回 `artifact_not_found`。 |
| 409 | `turn_in_progress`、`no_active_turn`、`idempotency_key_conflict` | 运行中提交新消息、空闲时取消、复用同一键提交不同事件。分别等待终态、查看当前轮、为新操作使用新键。 |
| 409 | `session_already_initialized` | 新建时目标 worker 已有会话。检查 Sandbox 模板及启动状态。 |
| 413 | `body_too_large`、`invalid_body_length` | 公网 JSON 超过 32 KiB，或 worker 拒绝转发请求的长度。 |
| 422 | `invalid_request` | worker 未能解析转发请求。若请求符合本页格式，核对已部署的 worker 与 Serving 版本。 |
| 502 | `sandbox_control_failed`、`serving_request_failed` | Sandbox 控制请求或 Serving 请求处理失败。检查函数日志和部署配置。 |
| 502 | `protected_sandbox_route_unavailable`、`sandbox_worker_not_ready`、`sandbox_worker_unavailable`、`unexpected_artifact_response` | 检查受保护入口和 worker 的就绪状态。最后一个错误表示下载时未收到预期的二进制响应。 |
| 503 | `serving_auth_not_configured`、`invalid_model_endpoint` | 检查已部署的应用密钥（至少 32 个字符）和模型 HTTPS 端点配置。 |
| 503 | `sandbox_cleanup_pending` | 创建失败且实例清理未确认。使用响应顶层 `id` 调用删除会话接口。 |

受支持的 14 项操作之外，`GET /v1/agents/sessions/{session_id}/events` 的 SSE 订阅返回 `501 streaming_not_supported`。读取进度请轮询轮次。`GET /v1/agents/sessions` 没有全局会话列表，返回 `404 not_found`。

<a id="openai-sdk"></a>

## 对齐范围

会话、轮次、消息、产物采用 OpenAI Agents API 的资源路径、主要字段和分页外形。创建支持初始输入，事件支持异步消息和取消，删除返回 200 和删除确认。部署方式、环境类型 `agent_sandbox`、精简 Session 配置、事件响应中的轮次回执、Turn 的 `output_text`/`artifacts` 及按轮次文件名下载是本示例的约定。[OpenAI 会话资源](https://developers.openai.com/api/reference/resources/beta/subresources/agents/subresources/sessions) · [官方运行与续接语义](https://developers.openai.com/api/docs/guides/agents-api/sessions)

OpenAI 的托管运行时与本示例有不同的执行位置。本示例在自有 Sandbox 内运行 Codex。当前提供轮询和文本输入，尚未提供运行中引导（steering）、SSE、全局会话列表、托管 Agent/Environment 管理、上传输入文件、客户端工具结果、审批、子 Agent、trace、webhook 或计量。官方 SDK 的可用性按具体资源判断，创建的自定义环境不能用官方强类型的托管环境模型表示。[官方架构](https://developers.openai.com/api/docs/guides/agents-api/architecture)

### 使用官方 Python SDK

安装 `openai==3.52.0`，沿用部署指南里的 `AGENTS_API_URL` 和 `AGENTS_API_KEY`。示例将 SDK 的 `base_url` 指向 FC 地址加 `/v1`。创建时使用 `sessions.with_raw_response.create(...)` 并读取 `.http_response.json()`。事件同样可从原始 **202** JSON 读取轮次 ID，官方事件方法的类型化返回值为 `None`。随后可直接调用类型化的 Turns、Items、Artifacts 和会话删除方法。

```bash
python3 -m pip install 'openai==3.52.0'
python3 example_openai.py
```

程序创建一个独立会话，让 Codex 写文件，使用官方 SDK 的 `Turn`、`AgentSessionMessage` 和 `SessionArtifact` 读取结果，并检查下载值为 `b"SDK\n"`。严格解析创建响应为官方 `AgentSession` 会得到 `APIResponseValidationError`。[完整 Python 调用](example_openai.py)

升级原示例时，先下载已有会话的文件并结束会话，再部署配套的新镜像和 FC。调用方将轮询状态 `running` 改为 `in_progress`，会话状态读取 `status`，删除会话时解析 200 JSON。事件幂等重放返回 202。HTTP 错误码读取 `error.code`。
