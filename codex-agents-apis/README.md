# 用 FC 和 Agent Sandbox 提供 Codex Agents API

[English](README.en.md)

为内部工具提供一个可以持续对话、操作文件的 Codex HTTP 服务。业务客户端只需要 FC 的地址和应用访问密钥。例如，第一轮让 Codex 把两天的销量写成报告，第二轮让它读取同一份文件、补上第三天的数据，再通过 HTTP 下载。

```text
业务客户端 ──HTTPS──▶ FC Serving ──Python SDK──▶ 创建 / 连接 / 释放会话专属 Sandbox
                         │
                         └──受保护的业务端口──▶ Sandbox worker ──Codex──▶ Responses 模型端点
                                                   └──工作区、对话和每轮产物
```

[Serving 源码](serving/index.py) 通过固定版本的 Python SDK 管理实例并处理业务鉴权。[Sandbox 源码](sandbox/worker.py) 在独立 Linux 用户下运行 Codex，同一会话复用原生 Codex thread 和工作区。FC 可以在不同实例上处理前后两次请求。这个示例提供下文列出的会话、文本输入、轮次查询和产物下载接口。接入使用普通 HTTP，协议范围以本页为准。[使用的 Python SDK](https://github.com/Alibaba-Agent-Sandbox/agent-sandbox-python-sdk/tree/606ef9c7edb05fe6469350ce542203f3a4e838cd)

## 1. 准备 Sandbox 模板

需要已开通极速版二代 MicroVM 的地域与 Team、该地域可拉取的镜像仓库，以及可构建 `linux/amd64` 的 Docker Buildx。从仓库根目录进入示例。把下面的镜像地址替换为自己仓库中新建的版本标签。

```bash
cd codex-agents-apis
export IMAGE='你的镜像仓库域名/命名空间/codex-agents:第一个版本标签'
docker login "${IMAGE%%/*}"
docker buildx build --platform linux/amd64 --provenance=false -t "$IMAGE" --push ./sandbox
```

1. 打开 Agent Sandbox 控制台，选择地域，进入 **极速版 → 目标 Team → 沙箱模板 → 创建模板**。
2. 选择二代 MicroVM、Linux AMD64 和自定义镜像，填写刚推送的完整镜像地址。私有仓库按控制台提示授权拉取。可以从 2 vCPU、4 GB 内存开始，磁盘需容纳镜像、工作区和 Codex 会话。
3. 镜像已经启用 `codex-agents.service`，保持启动命令为空。若页面提供就绪检查，可填 `curl -fsS http://127.0.0.1:8080/health`。等待模板就绪，记下 **模板 ID、Team ID 和地域**。
4. 从同一 Team 的 **API Keys** 获取一个可用的 Team API Key，供 FC 创建、连接和释放实例。首次运行由 FC 创建实际实例。开发机上只需构建镜像和使用控制台。

镜像通过 systemd 启动 Python worker，预装固定版本 Codex。模型密钥在单轮执行时才传给实例；镜像和模板可以在同一个 Team 中复用。[镜像定义](sandbox/Dockerfile) · [阿里云控制台管理模板](https://help.aliyun.com/zh/agent-sandbox/console-management-custom-templates) · [二代镜像和启动要求](https://help.aliyun.com/zh/agent-sandbox/build-and-manage-custom-templates-with-code/) · [Team API Key](https://help.aliyun.com/zh/agent-sandbox/api-key-management)

## 2. 部署 FC Serving

在有 Docker 和 Node.js 的开发机上安装 Serverless Devs。已经配置阿里云访问别名的用户可以复用。首次使用时，运行交互配置，为具有目标 FC 函数和 HTTP 触发器管理权限的 RAM 身份设置别名 `default`。这些部署凭据只供 Serverless Devs 使用。[Serverless Devs 凭据配置](https://docs.serverless-devs.com/user-guide/builtin/config/)

```bash
npm install -g @serverless-devs/s@3.1.10
s config add
```

继续在 `codex-agents-apis/` 目录下的同一个 Bash 终端设置参数。函数名应在目标地域内唯一。选用你账户可调用、支持流式 Responses 和函数工具回合的模型。使用 OpenAI 时保留下方的 API 根地址，使用兼容服务时替换为其 HTTPS API 根地址。

```bash
export EXAMPLE_NAME='my-codex-agents'
export SANDBOX_REGION='cn-hangzhou'
export SANDBOX_TEAM_ID='替换为 Team ID'
export SANDBOX_TEMPLATE_ID='替换为已就绪的模板 ID'
export MODEL_BASE_URL='https://api.openai.com/v1'
export MODEL_NAME='替换为可用的模型 ID'

read -rsp 'Sandbox Team API Key: ' SANDBOX_API_KEY && echo
read -rsp '模型服务 API Key: ' MODEL_API_KEY && echo
export SANDBOX_API_KEY MODEL_API_KEY
export AGENTS_API_KEY="$(python3 -c 'import secrets; print(secrets.token_hex(32))')"
```

`MODEL_API_KEY` 由模型服务签发，只用于 Codex 推理。`AGENTS_API_KEY` 是你为这个应用生成的访问密钥，供后端调用方作为 Bearer 使用。将它保存在密钥管理系统中，更新部署时复用。此示例使用 FC 函数环境变量保存运行配置，能读取函数配置的身份也能读取这些值。构建日志会显示解析后的函数配置，因此在构建命令中使用临时占位值。部署时使用受控终端，保护本机的 Serverless Devs 日志。

```bash
SANDBOX_API_KEY=build-only MODEL_API_KEY=build-only AGENTS_API_KEY=build-only s build
s deploy
```

`s build` 使用 FC 运行时构建依赖，`s deploy` 部署函数和 HTTP 触发器。若使用其他凭据别名，两条命令均追加 `-a 别名`。从部署输出或 FC 控制台的 **触发器 → 公网访问地址** 复制 HTTPS 地址。函数内检查 Bearer，Sandbox 业务端口由平台的实例流量令牌保护。调用方只配置以下地址和前面生成的 `AGENTS_API_KEY`。[部署配置](s.yaml) · [FC3 构建说明](https://docs.serverless-devs.com/user-guide/aliyun/fc3/build/) · [FC HTTP 触发器](https://help.aliyun.com/zh/functioncompute/http-trigger-invoking-function)

```bash
export AGENTS_API_URL='https://替换为这个函数的公网访问地址'
python3 example.py
```

[Python 客户端](example.py) 仅使用标准库。它创建会话，提交两轮销量报告任务，等待完成，打印回答和下载的文件，并校验最终合计，再释放会话。一次实际运行下载的 `result.md` 如下，排版可能随模型变化。

```markdown
# 销量统计

第1天：12 本
第2天：19 本
第3天：7 本

合计：38 本
```

## 3. 用 curl 调用

下面的命令需要 `curl`、`jq` 和上一节的两个应用变量。

```bash
root="${AGENTS_API_URL%/}/v1/agents/sessions"
auth="Authorization: Bearer $AGENTS_API_KEY"
session=$(curl -fsS -X POST "$root" -H "$auth" -H 'Content-Type: application/json' \
  -d '{"agent":"codex"}' | jq -er .id)
url="$root/$session"
curl -fsS "$url" -H "$auth"

submit() {
  jq -n --arg text "$2" '{events:[{type:"agent.session.input.message",
    input:[{role:"user",content:[{type:"input_text",text:$text}]}]}]}' |
  curl -fsS -X POST "$url/events" -H "$auth" -H 'Content-Type: application/json' \
    -H "Idempotency-Key: $1" --data-binary @- | jq -er .id
}
turn=$(submit report-day-two '把两天的销量 12、19 和合计写入当前目录的 result.md。')
curl -fsS "$url/turns/$turn" -H "$auth"
```

提交成功返回 HTTP 202。重复最后一条 GET，直到 `status` 从 `running` 变为 `completed` 或 `failed`。成功时读取 `output_text` 和 `artifacts`，失败时读取 `error`。待第一轮完成后继续。

```bash
turn=$(submit report-day-three '读取刚才的报告，第三天又售出 7 本，请补上第三天并更新总计。')
curl -fsS "$url/turns/$turn" -H "$auth"
# 等到 completed 且 artifacts 包含 result.md 后执行
curl -fsS "$url/turns/$turn/artifacts/result.md" -H "$auth" -o result.md
cat result.md
curl -fsS -X DELETE "$url" -H "$auth" -o /dev/null -w '%{http_code}\n'
```

| 操作 | 返回与重试行为 |
| --- | --- |
| `POST /v1/agents/sessions`，请求 `{"agent":"codex"}` 或 `{}` | 201，返回 `id`。每次调用分配一个实例。若响应丢失，在控制台按函数名对应的 `application` 元数据和创建时间核对实例，或等待超时回收。 |
| `GET /v1/agents/sessions/{id}` | 200，`sandbox_state` 是实例的生命周期状态。 |
| `POST /v1/agents/sessions/{id}/events` | 每次提交一条不超过 16,000 UTF-8 字节的文本消息。重试同一输入时复用同一 `Idempotency-Key`，可找回同一轮。Key 已用于另一条输入，或上一轮仍在执行时，返回 409。 |
| `GET /v1/agents/sessions/{id}/turns/{turn_id}` | 200，返回轮次状态和结果。单轮最长 180 秒。 |
| `GET /v1/agents/sessions/{id}/turns/{turn_id}/artifacts/result.md` | 下载该轮完成时工作区根目录下 `result.md` 的副本，最大 256 KiB。该路径需为普通文件。后续改写不影响早先副本。 |
| `DELETE /v1/agents/sessions/{id}` | 204，释放实例，一并终止正在运行的工作。此后会话、原生对话和产物均不可读。 |

## 运行和清理

- 一个部署供同一信任范围内的后端使用，持有应用密钥的调用方可以创建计费实例。会话 ID 限定到签发它的部署。模型密钥会进入该会话的 Sandbox，适合处理本团队信任的任务。Codex 使用 `workspace-write`，模型生成的 shell 命令禁用网络。[OpenAI Docs 非交互运行](https://learn.chatgpt.com/docs/non-interactive-mode)
- 实例创建时设置 600 秒寿命，提交输入、查询轮次或下载产物时重新连接并续期。仅查询会话基本信息不会续期。模型回复和文件在 Sandbox 中保留到删除或过期。先下载要保留的文件，再删除会话。更换 Team Key 后，旧会话可在 Sandbox 控制台按真实实例清理。
- 创建时返回 `sandbox_worker_not_ready`，请检查二代模板的镜像版本、systemd 服务、8080 端口和 Team。如果返回 `sandbox_cleanup_pending`，用响应中的 `id` 再调用 DELETE。轮次返回 `codex_failed` 时，请检查所选模型的调用权限、Sandbox 到模型端点的出网，以及该端点的流式 Responses 和工具调用支持。
- 下线示例时，先结束仍在使用的会话，再在示例目录运行 `s remove`，确认函数名和地域。最后在 Sandbox 控制台删除这个示例专用的模板，并按需在镜像仓库删除专用镜像标签。共享的 Team、Key、模板和镜像由其拥有者管理。
