# Agent API 使用参考

[English](API.en.md) · [OpenAPI 3.1](openapi.yaml) · [完整 Python 客户端](example.py) · [部署指南](DEPLOY.md)

这些示例使用相同业务 HTTP 协议，部署时固定原生 Agent。它是本项目的会话服务；相同路径不代表完整 OpenAI Agents API 兼容。Codex 的[官方 OpenAI Python 客户端示例](../codex-agents-apis/example_openai.py)保留部分类型化调用，Session 和提交回执读取原始 JSON；完整的文件及进度扩展使用普通 HTTP。

## 与 OpenAI Agents API 的关系

| 范围 | 本例行为 |
| --- | --- |
| 会话与结果 | 沿用部分 Session、Turn、Item、Artifact 路由；Session 与提交回执需由官方 SDK 读取原始 JSON |
| 执行环境 | 使用本例的 `agent_sandbox`；原生 Agent 循环运行在 Sandbox 中 |
| 进度与输入 | 使用轮询，不提供 SSE、webhook 或 steering；运行中的轮次收到新消息返回 409 |
| 文件与工具进度 | 本例扩展，使用本文和下载的 OpenAPI 合同 |

官方由 OpenAI 运行 Agent harness，可连接自托管执行环境；这与本例的运行方式不同。见[官方架构](https://developers.openai.com/api/docs/guides/agents-api/architecture)和[会话语义](https://developers.openai.com/api/docs/guides/agents-api/sessions)。

Serving handler 的成功和错误响应均包含 `X-Request-ID`；FC 内置 Python handler 使用当前调用的请求 ID，HTTP 容器和本机服务生成独立 ID。FC 入口还可能返回 `X-Fc-Request-Id`。这些是请求标识，不是模型供应商的请求 ID。可在 UI 的「HTTP 请求」抽屉查看。

## 最短调用

调用方只设置 `AGENTS_API_URL`，业务请求无需应用密钥或 Authorization 请求头；JSON 使用 UTF-8。下面需要 curl 与 jq。

```bash
root="${AGENTS_API_URL%/}/v1/agents/sessions"
id=$(curl -fsS -X POST "$root" -H 'Content-Type: application/json' -d '{}' | jq -er .id)
url="$root/$id"
curl -fsS -X POST "$url/files" -H 'Content-Type: application/json' \
  -d '{"path":"sales.csv","content_base64":"ZGF5LHVuaXRzCjEsMTIKMiwxOQozLDcK"}'
turn=$(curl -fsS -X POST "$url/events" -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: sales-1' \
  -d '{"events":[{"type":"agent.session.input.message","input":[{"role":"user","content":[{"type":"input_text","text":"读取 inputs/sales.csv，执行计算，将合计写入 outputs/report.md。"}]}],"output_paths":["report.md"]}]}' | jq -er .id)
curl -fsS "$url/turns/$turn"
curl -fsS "$url/turns/$turn/events?order=asc"
```

提交返回 202，并不表示已经成功。重复查询轮次，直到状态成为 `completed`、`failed` 或 `cancelled`。成功后下载该轮产物；以下命令中的筛选必须命中当前轮次。

```bash
artifact=$(curl -fsS "$url/artifacts?limit=100" |
  jq -er --arg turn "$turn" '.data[] | select(.turn_id == $turn and .path == "outputs/report.md") | .id')
curl -fsS "$url/artifacts/$artifact/content" -o report.md
cat report.md
curl -fsS -X DELETE "$url"
```

## 会话

路径均相对于 `/v1/agents/sessions`。示例中的 ID 是占位；使用实际回执中的值。

| 操作 | 请求 | 成功返回 |
| --- | --- | --- |
| `POST /` | 可省略 JSON 或 `{}`。可选 `agent_id`、`agent`、`environment`、`input`、`metadata`、`stream:false` | 201，Session |
| `GET /{id}` | 无请求体 | 200，Session |
| `POST /{id}` | `{"metadata":{"task":"sales"}}`；整体替换，`null` 清空 | 200，Session |
| `DELETE /{id}` | 无请求体 | 200，`{"id":"实际 ID","object":"agent.session.deleted","deleted":true}` |

`agent_id` 必须是当前部署的 `codex`、`claude-code`、`qwen-code`、`opencode`、`qoder` 或 `antigravity`。省略即采用部署值。`agent` 可写相同字符串，或 `{"model":"部署中配置的模型"}`。不能通过请求换 Agent、模型、实例规格或任意命令。`environment` 只能省略或为 `{"type":"agent_sandbox"}`。`input` 可以是非空字符串或下面的单消息格式；创建后自动开始首轮，可用轮次列表取得轮次 ID。`metadata` 最多 16 对字符串，键长 1–64，值长不超过 512；它不参与授权。

Session 返回字段：`id`、`object:"agent.session"`、`agent:{id,model}`、`environment:{type:"agent_sandbox",id,workspace_directory}`、秒级整数 `created_at/last_active_at`、`status:idle|in_progress`、`metadata`；`required_actions` 当前为 `[]`，`usage/error` 当前为 `null`。Session ID 是部署签发的句柄，不是原生 Agent thread ID。`environment.id` 是真实 Sandbox ID。

创建没有持久幂等账本，明确拒绝 `Idempotency-Key`。创建请求超时后不要自动重放；先在控制台核对该应用创建的实例，或等待实例寿命到期。已收到 Session ID 就保留它用于查询、下载和清理。

## 输入、取消和轮次

`POST /{id}/events` 的 JSON 必须只有一个 `events` 元素。消息形状：

```json
{"events":[{"type":"agent.session.input.message","input":[{"role":"user","content":[{"type":"input_text","text":"分析 inputs/sales.csv，在 outputs/ 下生成结果。"}]}],"output_paths":["summary.json","report.md","chart.svg"]}]}
```

`input` 只能有一条 user 消息和一个 `input_text`；文字非空且最多 16,000 个 UTF-8 字节。消息可显式加 `type:"message"`。不支持图片、任意附件类型或多条消息一起提交。

`output_paths` 是可选的 1–8 个不重复文件名，字符范围为英文字母、数字、点、下划线、连字符；以字母或数字开头，最长 128。它们相对于 `outputs/`，不是绝对路径。指定的文件缺失、非普通文件或超限会使本轮 `failed`。省略时，保存 `outputs/` 下的有限普通文件；同时兼容原 Codex 任务在工作区根目录写的 `result.md`。这是完成时的文件快照，不证明每份文件都在本轮发生过变化。

可带 `Idempotency-Key`（1–256 个可见 ASCII 字符，不能有空格）。同一会话中相同 key 和相同文本/`output_paths` 返回原轮次，冲突返回 409；取消也支持相同 key 重放。幂等记录随实例保存；它不保证外部副作用只执行一次。

取消发送 `{"events":[{"type":"agent.session.input.cancel"}]}`。没有活动轮次返回 409。取消请求返回 202 后应查询轮次确认最终状态；已产生的外部副作用不会回滚。活动轮收到新消息返回 409，不排队、不 steering。

| 操作 | 成功返回 |
| --- | --- |
| `POST /{id}/events` | 202，Turn；消息提交或取消 |
| `GET /{id}/turns` | 200，Turn 分页 |
| `GET /{id}/turns/{turn_id}` | 200，Turn |
| `GET /{id}/turns/{turn_id}/events` | 200，Progress 分页 |
| `GET /{id}/items` | 200，Message 分页 |
| `GET /{id}/turns/{turn_id}/items` | 200，该轮 Message 分页 |
| `GET /{id}/events` | 501，`streaming_not_supported`；此路径不提供 SSE |

Turn 包含 `id/object/agent_id/session_id`，`subagent_id:null`，`created_at/started_at`，可空 `completed_at`，`status:in_progress|completed|failed|cancelled`，可空 `error:{code,message}`，`usage:null`。成功时有 `output_text` 和 `artifacts`（文件路径数组）。`native_usage` 保留原生运行时的用量对象或 `null`；`usage_scope` 是 `native_reported` 或 `null`。不同 Agent、不同原生事件可能使用累计或单次口径，不能直接相加作为账单。

Progress 包含 `id`、`turn_id`、`created_at`、`type:"tool"`、`name`、`status`。每轮最多保留 256 条；不含模型思考、工具参数、完整日志或凭据。它用于观察执行，不是完整 trace。

Message 包含 `id`、`type:"message"`、`turn_id`、`role:user|assistant`、`status:"completed"`、`phase`（user 为 null、assistant 为 `final_answer`）、`content:[{type:input_text|output_text,text}]`。user 消息的 completed 表示输入已记录；任务是否完成应查询 Turn。只有成功轮写入最终 assistant 消息。

## 文件和产物

| 操作 | 请求或成功返回 |
| --- | --- |
| `POST /{id}/files` | JSON `{"path":"sales.csv","content_base64":"..."}` → 201，File 加 `sha256` |
| `GET /{id}/files` | 200，File 分页 |
| `GET /{id}/files/{file_id}` | 200，File |
| `GET /{id}/files/{file_id}/content` | 200，原始上传字节 |
| `DELETE /{id}/files/{file_id}` | 200，`{id,object:"agent.session.file.deleted",deleted:true}` |
| `GET /{id}/artifacts` | 200，Artifact 分页；可选 `environment_id` 精确筛选 |
| `GET /{id}/artifacts/{artifact_id}` | 200，Artifact |
| `GET /{id}/artifacts/{artifact_id}/content` | 200，该轮不可变副本的原始字节 |
| `DELETE /{id}/artifacts/{artifact_id}` | 200，`{id,object:"agent.session.artifact.deleted",deleted:true}`；不删除工作区文件 |
| `GET /{id}/turns/{turn_id}/artifacts/result.md` | 兼容旧 Codex 单文件下载；不存在该路径快照时 404 |

上传 `path` 使用前述安全文件名规则，落在 `inputs/`。同名再次上传替换工作区文件及原上传记录，返回新的 file ID。活动轮禁止上传和删除输入文件（409）。单文件上限 1 MiB，每会话最多 16 个输入文件。下载输入返回上传时保存的字节；Agent 对工作区的修改不会改变该上传副本。

File 字段：`id`、`object:"agent.session.file"`、`path:"inputs/文件名"`、秒级整数 `created_at`、`size_bytes`。上传回执另有内容的十六进制 SHA-256。Artifact 字段：`id`、`object:"agent.session.artifact"`、`session_id`、`environment_id`、`turn_id`、`created_at`、`path`、`size_bytes`。结果按轮次分别保存，相同路径可有多份快照；用 `turn_id` 选择目标。

二进制响应是 `application/octet-stream`、`Content-Disposition: attachment`，客户端自己指定保存文件名。所有响应 `Cache-Control:no-store`。每产物 1 MiB，每轮合计 4 MiB，保存总计 32 MiB。失败/取消轮不新增产物。会话删除或到期会删除全部内容。

## 分页、错误和期限

列表支持 `limit`（1–100，默认 20）、`order`（`asc|desc`，默认 desc）、`after`（上一页 `last_id`）。返回 `{object:"list",data,first_id,last_id,has_more}`，空页两个 ID 都为 null。游标必须仍存在于当前筛选范围，删除后继续用旧游标可能返回 400。只有产物列表支持 `environment_id`。重复或未知 query 返回 400。

错误外形为 `{"error":{"code":"错误码","message":"说明","type":"错误类别","param":null}}`。常见情况：

| HTTP / code | 含义和处理 |
| --- | --- |
| 400 | JSON、文本、路径、选项或游标无效；修正请求。创建幂等头也在此处拒绝 |
| 404 | Session 签名/部署不匹配、资源不存在，或云目标当前不可见 |
| 409 `turn_in_progress` | 等当前轮完成或取消；不能并发修改输入 |
| 409 `idempotency_key_conflict` | 一个 key 被用于不同业务输入 |
| 409 `session_turn_limit` | 本会话已提交 32 轮；下载结果并创建新会话 |
| 409 `model_configuration_changed` | 部署模型与会话创建时不同；保留旧会话用于下载和清理，另建新会话 |
| 413 | 请求体超过 2 MiB，或 worker 请求长度不合法 |
| 422 | worker 收到不合法的请求结构 |
| 502 | 实例/worker/模型链路失败；保留 Session ID，查询状态后决定后续操作 |
| 503 `sandbox_cleanup_pending` | 创建失败且清理失败；错误顶层额外返回 `id` 供重试 DELETE |

轮次中的 `error.message` 可为 `agent_timeout`、`native_turn_failed`、`incomplete_native_result`、`native_session_changed`、`worker_restarted`、`expected_artifact_missing`、`artifact_too_large`、`artifact_not_regular_file`、`artifacts_too_large` 或 `artifact_storage_limit` 等。错误不返回原生 stderr 或上游敏感响应。worker 重启把未完成轮标为 failed，不自动重放。

单轮 180 秒，实例无调用时寿命 600 秒，现有会话的查询也会延长寿命。不要把轮询当作资源自动回收。没有全局会话列表、会话恢复、人工审批、任意 SDK 兼容、全局配额或自动写重试。创建超时和模型副作用均须按实际状态处理。[清理与部署限制](DEPLOY.md#定制和清理)

## 可选 UI 与域名路由

设置 `AGENTS_API_UI_ENABLED=true` 后访问 `/ui`。`POST /v1/agents/preview-domain` 可省略请求体，也可发送空 JSON 对象 `{}`。申请域名需要 `AGENTS_API_DOMAIN_ENABLED=true` 以及 Serving 执行角色的授权。域名将绑定到 `EXAMPLE_NAME` 指定的函数。请先确认它与当前函数的完整名称一致。申请域名不会创建会话。[配置、返回字段与限制](PLAYGROUND.md)。
