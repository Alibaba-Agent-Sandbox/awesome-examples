# 部署、定制和清理

[English](DEPLOY.en.md) · [业务 HTTP API](API.md) · [示例目录](../README.md)

本文介绍从源码构建 Sandbox 镜像并通过 Serverless Devs 部署 FC。每个部署使用一种 Agent 和一个模型。业务调用方取得部署后的 HTTPS 地址，即可运行 [Python 客户端](example.py)。

在控制台体验 Qoder 时，按[图文步骤](QUICKSTART.md)使用现成的 Sandbox 镜像和 Serving 镜像创建模板和 FC Web 函数。[完整部署指南](TRY-IMAGES.md)列出两个镜像地址、启动命令、角色权限和可复制的环境变量。

```mermaid
flowchart LR
    Client[业务客户端] --> FC[FC：业务 API、实例管理、模型代理]
    FC --> Sandbox[每会话独占 Sandbox：原生 Agent、工作区]
    Sandbox -->|短期凭据| FC
    FC -->|服务端模型 Key| Model[模型服务]
    FC -->|仅 Qoder：用 SA Key 换短期 SAT| Qoder[Qoder]
    Sandbox -->|仅 Qoder：使用 PAT 或 SAT 推理| Qoder
```

## 1. 镜像与模板

准备支持极速版二代 MicroVM 的地域、Team、可推送且该地域能拉取的镜像仓库、Docker Buildx、Node.js 22。先克隆完整仓库。在仓库根目录执行，下面以 Codex 为例；其他 Agent 替换目录名。

```bash
export DEMO=codex-agents-apis
export IMAGE='你的仓库域名/命名空间/agent-api:你的版本标签'
docker login "${IMAGE%%/*}"
docker buildx build --platform linux/amd64 --provenance=false \
  -f "$DEMO/sandbox/Dockerfile" -t "$IMAGE" --push .
```

构建上下文是仓库根目录，因为镜像复用 `shared/sandbox/`。每个 Dockerfile 固定原生依赖版本。Qoder 另外校验 CLI 下载摘要，Antigravity 安装带哈希的 Python 依赖。

在 Agent Sandbox 控制台选择地域、极速版、目标 Team，创建二代 Linux AMD64 自定义镜像模板。填写完整镜像地址并授权私有仓库拉取。可从 2 vCPU、4096 MB 开始，按任务调整规格；这不是已验证的最低资源。镜像已启用 `agent-api.service`，保留启动命令为空。等待模板就绪，记下真实模板 ID、Team ID、地域。向 Team 管理员取得已有可用 API Key，不需要为本例自动创建管理 Key。

[控制台模板](https://help.aliyun.com/zh/agent-sandbox/console-management-custom-templates) · [二代镜像与启动](https://help.aliyun.com/zh/agent-sandbox/build-and-manage-custom-templates-with-code/) · [Team Key](https://help.aliyun.com/zh/agent-sandbox/api-key-management)

## 2. 部署身份和权限

RAM 凭据用于开发机上的 Serverless Devs 和控制台；Team Key 用于 FC 中的实例生命周期。持有 AK/SK 不代表已经获得授权。RAM 管理员应把策略附加到实际使用的 RAM 用户或角色，再用该身份配置 `s config add` 的 `default` 别名。

| 功能 | RAM Action | 资源范围 |
| --- | --- | --- |
| 创建、查看、更新、删除 FC 函数 | `fc:CreateFunction`、`fc:GetFunction`、`fc:UpdateFunction`、`fc:DeleteFunction` | 当前 FC 2023-03-30 对这些操作声明 `*` |
| 创建、查看、更新、删除 HTTP 触发器 | `fc:CreateTrigger`、`fc:GetTrigger`、`fc:UpdateTrigger`、`fc:DeleteTrigger`、`fc:ListTriggers` | 当前声明 `*` |
| 控制台选择 Team、创建及管理模板 | `sandbox:ListTeams`、`sandbox:CreateTemplate`、`sandbox:ListTemplates`、`sandbox:GetTemplate`、`sandbox:DeleteTemplate` | 当前 Sandbox 2026-08-20 对这些操作声明 `*` |
| FC 创建、连接、释放实例 | 本配方使用 Team API Key | Key 所属 Team；使用已知真实模板 ID |
| 推送镜像、配置私有镜像拉取 | 所选 ACR 实例的仓库推送和拉取授权 | 管理员限定到目标仓库；按所用 ACR 版本配置 |

以下是函数和模板操作的精简 Action 策略。使用已有模板时可移除第二个 Statement；只部署 FC、由管理员管理模板时同样可移除。首次开通服务、镜像仓库、额外日志/角色/网络配置的权限另按实际使用授予。此策略不授予 API Key 创建或重置权限。[FC 授权参考](https://api.aliyun.com/document/FC/2023-03-30/ram) · [Sandbox API 参考](https://api.aliyun.com/document/Sandbox/2026-08-20/ram)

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

已有别名可复用；不是 `default` 时给后续 `s` 命令追加 `-a 别名`。[Serverless Devs 配置](https://docs.serverless-devs.com/user-guide/builtin/config/)

## 3. 服务配置

在同一个 Bash 终端设置：

```bash
export EXAMPLE_NAME='my-codex-api'
export SANDBOX_REGION='cn-hangzhou'
export SANDBOX_TEAM_ID='实际 Team ID'
export SANDBOX_TEMPLATE_ID='已就绪模板的实际 ID'
export MODEL_BASE_URL='https://api.openai.com'
export MODEL_NAME='你的可用模型 ID'
export AGENTS_API_URL='https://configure-after-deploy.invalid'
read -rsp 'Sandbox Team API Key: ' SANDBOX_API_KEY; echo
read -rsp '模型 API Key: ' MODEL_API_KEY; echo
export SANDBOX_API_KEY MODEL_API_KEY
```

Serving 也支持 `SANDBOX_TEMPLATE_NAME`。使用名称时，删除 `SANDBOX_TEMPLATE_ID`，将完整模板名称填入 `SANDBOX_TEMPLATE_NAME`；两者必须且只能配置一项。函数执行角色需有目标 Team 的 `sandbox:ListTemplates` 读取权限（当前策略资源范围 `*`）。Serving 先查找该 Team 内唯一匹配的模板，再创建实例；名称不存在或匹配不唯一时不会创建。现有 Serverless Devs 配方仍传入模板 ID；选择名称方式时需同步替换配方中的环境变量键和值。


`MODEL_BASE_URL` 是协议版本路径之前的 API 根地址，不带 `/v1` 或 `/v1beta`；例如 Qwen 兼容服务可用 `https://dashscope.aliyuncs.com/compatible-mode`。模型必须能完成工具回合，仅能返回普通文本不够。每个 Agent 的 README 列出所需协议。

Qoder 设置 `QODER_PAT` 为自己的个人 PAT，或设置 `QODER_SERVICE_ACCOUNT_KEY` 使用组织短期 SAT；两者不能同时配置。无需 `MODEL_BASE_URL`、`MODEL_API_KEY`。`MODEL_NAME` 填账号可用的实际模型 ID。[Qoder 配置和凭据边界](../qoder-agents-apis/README.md#配置-qoder)。

| 配置 | 来源、用途 |
| --- | --- |
| `SANDBOX_REGION/TEAM_ID/TEMPLATE_ID` | 控制台中的真实目标；地域与模板相同 |
| `SANDBOX_API_KEY` | Team 管理员提供；只留在 FC，管理该 Team 的实例并签发临时模型凭据 |
| `MODEL_API_KEY` | 模型供应商签发；只留在 FC，不能写入镜像、模板或 Sandbox 环境 |
| `QODER_PAT` | 仅 Qoder；Account → Integrations 创建，运行时交给本会话 Sandbox 的原生 SDK |
| `QODER_SERVICE_ACCOUNT_KEY` | 仅 Qoder；组织管理员提供，只留在 FC 交换 SAT |
| `AGENTS_API_URL` | 实际 FC HTTPS 地址，同时作为临时模型凭据的代理地址 |
| `EXAMPLE_NAME` | 地域内独立函数名，也是部署身份的一部分 |

FC 环境变量对有函数配置读取权限的身份可见。保护 Serverless Devs 的本机日志和部署终端；构建时使用占位密钥。部署产物与函数配置均不得提交 Git。

```bash
SANDBOX_API_KEY=build-only MODEL_API_KEY=build-only \
  QODER_PAT= QODER_SERVICE_ACCOUNT_KEY=build-only s build
s deploy
```

首次部署后，从 FC 控制台的 HTTP 触发器复制完整 HTTPS 地址，再设置并更新同一函数：

```bash
export AGENTS_API_URL='https://实际函数的公网地址'
s deploy
```

这一步使沙箱内的模型请求能回到可信 Serving。使用模型代理或 SAT 的部署不能用占位地址创建会话；Qoder PAT 模式不需要模型代理回调。业务 API 和 UI 可直接访问，无需应用密钥；内部模型代理仍要求短期模型令牌，Sandbox 8080 入口由实例 traffic token 保护。不要向业务调用方分发 Team Key 或模型 Key。

业务入口允许访问者创建计费会话，持有 Session ID 可操作对应会话。按你的体验范围配置入口访问权限。升级此版本后可删除原有的 `AGENTS_API_KEY` 环境变量；正在执行的代理模型任务应先完成，再更新 Serving。

## 4. 调用与定制

回到仓库根目录执行 `python3 shared/example.py`。它会创建计费实例，上传两份先后版本的 CSV，用原生 Agent 计算和生成三份产物，独立校验后删除会话。业务调用方式见 [HTTP API](API.md)。

## 定制和清理

- 修改任务：更改客户端提示词、输入 CSV、`output_paths` 和业务断言。用 `metadata` 保存任务/客户的业务标签；它不用于授权、云资源筛选或账单归属。
- 修改能力：在对应 Dockerfile 安装业务依赖，在 `shared/sandbox/runners.py` 或两个 SDK bridge 中调整允许的工具、模型及系统提示。每个配方有意允许无人值守的文件/命令操作，只接收同一信任范围内的任务。沙箱内的 worker、Agent 与会话记录使用同一 Linux 用户，不能当作对敌对租户的独立审计域。
- 修改限制：常量位于 worker、files 和 model_proxy。当前每轮 180 秒、每会话 32 轮、每输入/产物文件 1 MiB、每轮最多 8 份指定产物且总计 4 MiB、持久产物总计 32 MiB。没有跨 FC 副本的请求速率或预算账本；短期令牌在取消/删除后仍可能使用至到期。Qoder 的 SAT 也以官方到期时间为准。
- 模型请求通过 FC HTTP handler 缓冲转发，单次上游响应最多 4 MiB、读取超时 60 秒；这不是实时 SSE 代理。业务进度通过轮询读取。
- 会话创建设置 600 秒寿命；现有会话请求会通过 SDK connect 将其延长至 600 秒。持续轮询会保活。实例终止后，原生会话、数据库、输入和产物一起消失，没有外部数据库或自动恢复。
- 先下载结果，再 `DELETE /v1/agents/sessions/{id}`。接口成功返回删除确认；404 表示当前目标不可见。超时或 5xx 不证明删除成功，应保留 Session ID 核对或在控制台按 Sandbox ID 清理。
- 停用应用时，在该示例目录运行 `s remove` 删除本例函数和 HTTP 触发器。在控制台按真实 ID 删除自己创建的 Sandbox 模板，再按实际归属清理镜像。共享 Team、已有 Key 与共享仓库不属于本例自动清理范围。
- 从旧 Codex 配方升级时，先完成旧会话并下载结果，再更新镜像和 FC。此版改变 worker 协议与 Session 签名，并将 `MODEL_BASE_URL` 改为不含版本路径的 API 根地址；旧 Session 不续接到新 worker。`Artifact.path` 现在是工作区相对路径，解析该字段的客户端需相应调整。

## 浏览器体验

部署同一个 Serving 时设置 `AGENTS_API_UI_ENABLED=true`。可选域名路由承接「模板 → Serving → cURL 申请域名 → 浏览器测试」的流程。见 [UI、域名权限与本地 SQLite](PLAYGROUND.md)。
