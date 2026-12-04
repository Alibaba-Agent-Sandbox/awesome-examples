# Codex 会话 HTTP API

[部署与快速上手](README.md) · [English](API.en.md)

把 FC 公网地址作为主机。下文用 `S` 表示以下完整路径，`{sid}`、`{tid}`、`{aid}` 分别取自服务返回的会话、轮次和产物 ID。所有时间都是 Unix 秒。

```text
S = /v1/agents/sessions/{sid}
```

每次调用发送 `Authorization: Bearer <应用访问密钥>`。请求体使用 UTF-8 JSON 对象，上限 32 KiB。可附加 `OpenAI-Beta: agents=v1`。成功时返回 JSON，下载接口返回文件字节。会话内操作需要同一部署签发的 ID。列表以外的操作不接受查询参数。Sandbox 的 8080 端口由实例流量令牌保护，业务客户端只调用 FC。

## 创建、查询和删除会话

| 方法与路径 | 请求 | 成功响应 |
| --- | --- | --- |
| `POST /v1/agents/sessions` | 下表中的可选字段，最小请求为 `{}` | **201 Session**。分配独占实例，等待 worker 就绪。有初始输入时异步启动第一轮。用 `GET S/turns` 找到它。 |
| `GET S` | 无请求体 | **200 Session**。返回应用会话当前状态。 |
| `POST S` | 必须提供 `{"metadata":{"customer":"example"}}`。替换整张表，传 `{}` 作为 metadata 值或传 `null` 可清空。 | **200 Session**，含更新后的 metadata。 |
| `DELETE S` | 无请求体 | **200**，形如 `{"id":"…","object":"agent.session.deleted","deleted":true}`。释放实例，工作区、历史和产物随之删除。 |

| 创建字段 | 类型及含义 |
| --- | --- |
| `agent_id` | 字符串，支持已配置的 `"codex"`。亦接受原示例的 `"agent":"codex"`，或 `"agent":{"model":"部署时配置的模型名"}`。模型端点和凭据由部署方控制。 |
| `environment` | 可省略。显式值为 `{"type":"agent_sandbox"}`，对应部署方预先注册的 MicroVM 模板。 |
| `input` | 非空文本，或后文所示的一元素用户消息数组，最多 16,000 个 UTF-8 字节。省略或传 `null` 创建空闲会话。 |
| `metadata` | 字符串到字符串的映射，默认 `{}`。最多 16 对，每个键 1–64 个字符，每个值最多 512 个字符。也可传 `null`。 |
| `stream` | 可省略或传 `false`。传 `true` 返回 400。 |

Session 含 `id`、固定的 `object="agent.session"`、`agent={id,model}`、`environment={type,id,workspace_directory}`、`metadata`、`created_at` 和 `last_active_at`。环境 ID 对应实例，工作目录是实例内的绝对路径。会话状态 `status` 为 `idle` 或 `in_progress`。本示例返回 `required_actions=[]`、`usage=null`、`error=null`，单轮失败详情见 Turn。创建请求每次分配实例，响应丢失时按应用名和创建时间在 Sandbox 控制台核对，避免重复创建。

## 提交消息和取消

`POST S/events` 每次提交一个事件。消息请求示例如下。`type:"message"` 可省略。

```json
{"events":[{"type":"agent.session.input.message","input":[{"role":"user","type":"message","content":[{"type":"input_text","text":"用 Python 计算 12+19，将结果写入 result.md。"}]}]}]}
```

- 空闲会话接受一条用户消息，每条含一个 `input_text`，文本限制同创建接口。运行中的新消息返回 **409** `turn_in_progress`。等当前轮结束后可以继续同一原生 Codex 对话。
- 取消使用 `{"events":[{"type":"agent.session.input.cancel"}]}`。服务向当前轮请求取消，轮次终态为 `cancelled` 后可以继续。取消前已经写入工作区的文件可能仍在。该轮不会发布新产物。没有活动轮时返回 **409** `no_active_turn`。
- 两类事件均返回 **202 Turn**，响应中的 `id` 用于后续轮询。可选请求头 `Idempotency-Key` 支持 1–256 个可见 ASCII 字符（不含空格）。在同一会话内重发相同键和相同文本或取消事件，会返回同一轮的当前状态。使用相同键提交另一输入返回 **409** `idempotency_key_conflict`。缺省时，每次请求都作为新事件处理。

## 轮次、消息和产物

以下 GET 与 DELETE 均无请求体。读列表使用下一节的分页参数。

| 方法与路径 | 查询参数 | 成功响应 |
| --- | --- | --- |
| `GET S/turns` | 分页 | **200 Page<Turn>**，按创建时间排列。 |
| `GET S/turns/{tid}` | 无 | **200 Turn**，包括执行状态、终态时间及可用结果。 |
| `GET S/items` | 分页 | **200 Page<Message>**，整个会话的用户文本及助手最终回答，按记录顺序排列。 |
| `GET S/turns/{tid}/items` | 分页 | **200 Page<Message>**，仅该轮的消息。未知轮次返回 404。 |
| `GET S/artifacts` | 分页，可选字符串 `environment_id` 精确过滤 | **200 Page<Artifact>**，按发布时间排列。没有匹配时返回空页。 |
| `GET S/artifacts/{aid}` | 无 | **200 Artifact**，含原路径及字节数。 |
| `GET S/artifacts/{aid}/content` | 无 | **200 application/octet-stream**，下载时名为 `result.md`，响应体即原始字节。 |
| `DELETE S/artifacts/{aid}` | 无 | **200**，形如 `{"object":"agent.session.artifact.deleted","id":"…","deleted":true}`。删除该轮发布的副本。工作区文件和其他轮次的副本保留。 |
| `GET S/turns/{tid}/artifacts/result.md` | 无 | **200 application/octet-stream**。原示例的下载地址，读取同一份副本，删除后同样返回 404。 |

**Turn** 包含 `object="agent.session.turn"`、`id`、`session_id`、`agent_id="codex"`、`status`、`created_at`、`started_at`、`completed_at`、`error`、`subagent_id=null`、`usage=null`。执行中 `status="in_progress"`、`completed_at=null`。终态是 `completed`、`cancelled` 或 `failed`。成功时附加 `output_text` 和 `artifacts`（文件名数组）。失败时 `error={"code":"server_error","message":"codex_failed"}`，也可能是 `codex_timeout` 或 `worker_restarted`。其他状态的 `error` 为 `null`。单轮最长 180 秒，最终回复上限 65,536 UTF-8 字节。

**Message** 包含 `id`、`type="message"`、`turn_id`、`role`、`status="completed"`、`phase` 和 `content`。用户消息的 `role="user"`、`phase=null`，其内容形如 `[{"type":"input_text","text":"…"}]`。助手最终消息的 `role="assistant"`、`phase="final_answer"`，内容使用 `output_text` 类型。取消或失败的轮次可只有已接收的用户消息。

**Artifact** 包含 `object="agent.session.artifact"`、`id`、`session_id`、`turn_id`、`environment_id`、`created_at`、`path`（Sandbox 内绝对路径）及 `size_bytes`（整数）。成功的每轮最多发布一个文件，即结束时工作区根目录的常规文件 `result.md`，最大 256 KiB。文件不存在、为符号链接或超限时，该轮的产物列表为空。后来改写工作区文件不会改变已发布的字节。

## 实际返回示例

下面是一次由 FC 返回的创建响应和第一轮完成响应，只替换了资源 ID。可以用 Session 的 `id` 接着查询轮次，再用 Turn 的 `id` 查询这轮的消息。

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

在第二轮的产物详情中，`size_bytes` 为 6；从其 `/content` 下载的原始内容是 `31\n38\n`。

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

## 分页和错误

列表支持 `limit`（整数 1–100，默认 20）、`order`（`asc` 或默认的 `desc`）、`after`（上一页的 `last_id`，不含该条）。后续请求复用相同顺序和过滤参数。例如 `GET S/turns?limit=1&order=asc`。响应形如以下空页，有条目时首尾 ID 为字符串，`has_more` 表示有下一页。

```json
{"object":"list","data":[],"first_id":null,"last_id":null,"has_more":false}
```

HTTP 级错误统一使用 `{"error":{"code":"…","type":"…","message":"…","param":null}}`。已经受理的轮次即使执行失败，查询仍返回 HTTP 200 和该轮的 `status="failed"`。

| HTTP | 调用方可如何处理 |
| --- | --- |
| 400 / 413 | 查看 `error.code`。检查 JSON、输入和字段范围、分页游标、请求大小、流式选项及环境类型。游标须属于本次列表和过滤条件，重复或未知查询参数会被拒绝。 |
| 401 | 使用部署时设置的应用 Bearer 密钥。 |
| 404 | 检查路径、ID 和归属。会话已释放或过期、模板不存在、产物尚未发布或已删除均可能返回 404。 |
| 409 | 按事件规则处理进行中的工作、空闲会话的取消或幂等键冲突。 |
| 501 | `GET S/events` 的 SSE 订阅尚不可用。通过轮次和消息列表读取进度与结果。 |
| 502 / 503 | 检查 FC 配置、Team 权限、Sandbox 入口和 worker。若错误为 `sandbox_cleanup_pending`，响应顶层的 `id` 可用于重试删除会话。 |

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
