# 用两个镜像部署 Agents API：Qoder 在线体验指南

本文面向第一次部署和体验 Agents API 的使用者。你只需要准备两个已经制作好的镜像，在控制台完成 **一个 Sandbox 模板和一个 FC Web 函数**的部署，再用一条 cURL 请求取得临时体验域名，即可打开页面，让 Qoder 读取文件、执行 Python、生成报告并继续多轮对话。

本文使用华东 1（杭州）`cn-hangzhou`，以 **Qoder 个人 PAT** 为例。镜像地址、账号、Team、模板 ID、模型 ID 和凭据都由你自己的部署提供。截图中的账号、资源名称和地址仅用于说明位置，不需要照抄。

**控制台入口：**[Sandbox 模板](https://console.aliyun.com/sandbox/cn-hangzhou/flash/sandbox-templates) · [函数计算 FC](https://fcnext.console.aliyun.com/cn-hangzhou/functions)

## 1. 先了解部署后怎样工作

![Agents API 的部署与运行原理](images/experience/architecture.png)

两个镜像有不同用途：

| 镜像 | 填写位置 | 负责什么 |
| --- | --- | --- |
| **Sandbox 镜像** | Sandbox 控制台 → 创建模板 → 镜像地址 | 包含 Qoder 原生运行时、Python、文件工作区和 Agents API worker；每次新建会话时，平台从这个模板创建一台独立 Sandbox |
| **Serving 镜像** | FC 控制台 → 创建 Web 函数 → 容器镜像 | 提供网页、API 文档、业务 API、Sandbox 创建与连接、可选临时域名申请 |

浏览器始终访问同一个 Serving 地址。发送新对话的第一条消息时，页面自动创建 Sandbox、上传暂存的文件并提交任务。后续消息使用同一个 Session ID，继续访问同一工作区。页面持续查询任务状态和工具事件，结束后自动展示完整 Markdown 回复及可下载文件。

个人 PAT 配置在 **FC 环境变量**中，运行时由 Serving 传给该会话 Sandbox 中的 Qoder。它不是临时令牌；不写入代码、镜像或 Sandbox 模板。Sandbox Team Key 仅在 Serving 中使用。每位部署者配置自己的凭据。

当前体验的会话记录使用 **Sandbox 内的 SQLite**，输入和产物也保存在该 Sandbox。实例释放或到期后，这些内容不可再读取。OSS 作为体验对象存储、RDS 作为生产数据库是后续扩展方向，当前镜像尚未提供相应后端或启用开关。

## 2. 开始前准备好这些值

### 2.1 两个镜像

本文假定镜像已经推送到仓库，体验者无需安装 Docker、构建源码或使用 Serverless Devs CLI。向镜像提供者取得两个完整地址，例如：

```text
Sandbox 镜像：registry.cn-hangzhou.aliyuncs.com/你的命名空间/qoder-sandbox:你的版本
Serving 镜像：registry.cn-hangzhou.aliyuncs.com/你的命名空间/agents-api-serving:你的版本
```

这些是格式示例，不是可直接拉取的公共镜像。使用你自己的地址和固定版本标签。

镜像提供者需确认以下内容：

| 项目 | 本文使用的镜像约定 |
| --- | --- |
| CPU 架构 | 两个镜像均为 `linux/amd64` |
| Sandbox 运行方式 | 支持极速版二代 MicroVM；已启用 `agent-api.service`，开机启动 worker；内部监听 `8080` |
| Sandbox 健康检查 | `GET http://127.0.0.1:8080/health` 返回 `{"service":"agents-api/v3","agent":"qoder"}` |
| Serving 默认启动 | 镜像的默认命令为 `python /opt/agents-api/serve.py --host 0.0.0.0 --port 8080` |
| Serving 内容 | 已打包 UI、API 文档、临时域名路由及 Python 依赖 |
| 版本搭配 | 两个镜像使用相同版本的会话协议；不能用普通 Python 或 Node 基础镜像代替 |

本文参数对应[示例源码](https://github.com/Alibaba-Agent-Sandbox/awesome-examples/tree/main/qoder-agents-apis)及[Serving 镜像配方](https://github.com/Alibaba-Agent-Sandbox/awesome-examples/blob/main/shared/serving/Dockerfile)。自定义过镜像路径、端口或启动方式时，使用镜像提供者给出的实际值。

### 2.2 账号、凭据和名称

| 需要准备的值 | 在哪里取得 | 后面填写在哪里 |
| --- | --- | --- |
| 阿里云账号 ID | 控制台右上角账号信息中的数字账号 ID；不是 RAM 用户名称或登录名 | FC 环境变量 `ALIBABA_CLOUD_ACCOUNT_ID` |
| Sandbox Team ID | Sandbox 左侧极速版选择目标 Team，在 Team 信息中复制完整 ID | FC 环境变量 `SANDBOX_TEAM_ID` |
| 该 Team 的已有 API Key | Sandbox 的「API Keys」入口；没有可用值时向该 Team 管理员取得已有授权 Key | FC 环境变量 `SANDBOX_API_KEY` |
| Qoder 个人 PAT | Qoder 的 **Account → Integrations**，由使用者为自己的账号创建 | FC 环境变量 `QODER_PAT` |
| Qoder 模型 ID | 当前 Qoder 账号可用的实际模型标识，由账号配置或镜像提供者确认；不要填展示名称或本教程占位文字 | FC 环境变量 `MODEL_NAME` |
| Sandbox 模板名 | 自己取名，例如 `qoder-agents-demo`，同一 Team 内保持唯一 | 创建模板的「模板名称」 |
| FC 函数名 | 自己取名，例如 `agents-api-demo`，当前地域内保持唯一 | 创建函数的「函数名称」和环境变量 `EXAMPLE_NAME`，两处完全相同 |
| FC 执行角色 ARN | 管理员提供，或按第 4 节准备 | FC「高级配置 → 权限 → 函数角色」 |

本教程选用字母开头、只含小写字母、数字和连字符的函数名，如 `agents-api-demo`。域名申请接口要求函数名长度不超过 63 个字符。模板和函数名称是两项独立配置。

**需要区分的三件事：**Sandbox Team Key 用于管理 Sandbox；Qoder PAT 用于 Qoder 推理；函数角色用于申请和绑定临时域名。页面和普通 Agents API 请求无需额外的应用密钥，不需要 `AGENTS_API_KEY`。

## 3. 部署 Sandbox 模板

### 3.1 打开模板列表

进入 [Sandbox 模板控制台](https://console.aliyun.com/sandbox/cn-hangzhou/flash/sandbox-templates)，确认顶部地域为 **华东 1（杭州）**，左侧极速版选中你准备使用的 Team。点击「创建模板」。

![Sandbox 模板列表与创建模板入口](https://api.agent.run/api/v1/uploads/up-_uhyhcucrqUSKID3Ji_cIA.webp)

### 3.2 填写基础配置和镜像

选择「自定义创建」，填写下面的配置。截图展示的是界面位置；本文体验规格以表格为准。

![自定义创建 Sandbox 模板](https://api.agent.run/api/v1/uploads/up-qMwzcmVZNDtASqDYAo5c5A.webp)

| 页面配置项 | 是否需要填写 | 本教程填写值 | 说明 |
| --- | --- | --- | --- |
| 创建方式 | 必选 | 自定义创建 | 使用已经准备好的 Sandbox 镜像 |
| 模板名称 | 必填 | `qoder-agents-demo`，或你自己的名称 | 创建后用于辨认模板；Serving 使用下一步取得的真实模板 ID |
| 运行时 | 页面提供选项时必选 | 二代 MicroVM、Linux AMD64 | 与本文 Sandbox 镜像匹配；不同控制台版本可能合并展示该选项 |
| vCPU | 必填 | `2 核` | 本教程的体验起点，非最低配置承诺 |
| 内存 | 必填 | `4 GB` | 对应约 `4096 MB` 的控制台配置 |
| 磁盘 | 必填 | `10 GB` | 若当前规格只提供更大值，可选择 `15 GB`；需容纳镜像与工作区 |
| 沙箱镜像来源 | 必选 | 自定义镜像 | 填 Qoder Sandbox 镜像，不能填 Serving 镜像 |
| 访问类型 | 必选 | 公网访问，或镜像实际可达的 VPC 内网访问 | 公网和 VPC 仓库地址需与选择一致；本文按公网可拉取镜像说明 |
| 镜像地址 | 必填 | 你的完整 Sandbox 镜像地址 | 包含仓库、命名空间、镜像名和版本标签 |
| 配置用户名和密码 | 私有仓库按需 | 镜像仓库的拉取用户名、密码 | 这是仓库凭据，不是 Qoder PAT；已有 ACR 拉取授权时按控制台流程选择镜像 |
| 模板预热 | 非必填 | 关闭 | 首次体验可保持关闭；开启与否不改变业务接口 |

### 3.3 模板启动配置

向下滚动到「模板构建配置」。本教程的镜像已经启用 systemd 服务，不依靠镜像 `CMD` 启动 worker。

![Sandbox 镜像访问与模板启动配置](https://api.agent.run/api/v1/uploads/up-NHOaomOYQaq98VCdZ-ZPPA.webp)

| 页面配置项 | 本教程填写值 | 原因 |
| --- | --- | --- |
| 启动命令 | 留空 | 本镜像已启用 `agent-api.service`，避免额外启动第二个 worker |
| 就绪命令 | 若页面提供此项，填写 `curl -fsS http://127.0.0.1:8080/health` | worker 的健康接口成功后才视为服务可用 |
| 环境变量 | 不添加 Qoder PAT、Team Key 或模型 Key | 每位用户的凭据在 Serving 中配置，创建会话时按需要传递 |

提交后等待构建状态变为 **就绪**。打开模板详情，记录以下三项：

```text
SANDBOX_REGION       = cn-hangzhou
SANDBOX_TEAM_ID      = 刚才选中的完整 Team ID
SANDBOX_TEMPLATE_ID  = 模板详情中的真实模板 ID
```

`SANDBOX_TEMPLATE_ID` 不是镜像地址，也不是 `qoder-agents-demo` 这个显示名称。到这里只需要模板就绪，**无需手动点击「创建沙箱实例」**；网页发送首条消息时会自动创建。[控制台模板说明](https://help.aliyun.com/zh/agent-sandbox/console-management-custom-templates)

## 4. 为临时域名准备函数角色

临时域名接口在 Serving 内调用 FC API，因此需要函数的执行角色。已有合适角色可直接复用；仅有控制台登录权限、Sandbox Team Key 或 Qoder PAT 都不能替代这项授权。

### 4.1 管理员准备执行角色

在 RAM 控制台创建或选择一个受信任服务为 **函数计算 `fc.aliyuncs.com`** 的角色，例如 `AgentsApiDemoRole`。信任策略如下：

```json
{
  "Version": "1",
  "Statement": [{
    "Effect": "Allow",
    "Principal": {"Service": ["fc.aliyuncs.com"]},
    "Action": "sts:AssumeRole"
  }]
}
```

创建自定义权限策略并附加到这个角色。下表列出当前域名流程实际需要的操作：

| 功能 | RAM Action | 资源范围 |
| --- | --- | --- |
| 检查目标函数和验证函数；创建、删除验证函数 | `fc:GetFunction`、`fc:CreateFunction`、`fc:DeleteFunction` | 策略中的 `*`，代码只操作当前 Serving 和本次挑战验证函数 |
| 查询或首次创建验证服务 | `fc:GetService`、`fc:CreateService` | `*`；旧 FC API 的 `serverless-devs-check` 服务 |
| 创建和删除验证函数的 HTTP 触发器 | `fc:CreateTrigger`、`fc:DeleteTrigger` | `*`；本次验证函数的触发器 |
| 查询、创建体验域名绑定 | `fc:GetCustomDomain`、`fc:CreateCustomDomain` | `*`；当前部署对应域名 |

可复制的权限策略：

```json
{
  "Version": "1",
  "Statement": [{
    "Effect": "Allow",
    "Action": [
      "fc:GetFunction", "fc:CreateFunction", "fc:DeleteFunction",
      "fc:GetService", "fc:CreateService",
      "fc:CreateTrigger", "fc:DeleteTrigger",
      "fc:GetCustomDomain", "fc:CreateCustomDomain"
    ],
    "Resource": "*"
  }]
}
```

这是按所需 Action 收窄的策略，资源范围仍为 `*`，并非仅授权一台函数。策略绑定后，复制角色 ARN，例如 `acs:ram::你的账号ID:role/agentsapidemorole`，稍后在函数配置中选择该角色。

### 4.2 确认部署者可以创建资源并绑定角色

部署者是操作控制台的 RAM 用户或角色；执行角色是函数运行时的身份。管理员需要把下列部署权限授予**实际登录控制台的身份**，并允许它将上一步的角色传给 FC：

| 功能 | RAM Action | 资源范围 |
| --- | --- | --- |
| 查看 Team、创建和管理本教程模板 | `sandbox:ListTeams`、`sandbox:CreateTemplate`、`sandbox:ListTemplates`、`sandbox:GetTemplate`、`sandbox:DeleteTemplate` | 当前 API 的 `*`；使用已有模板时可只保留读取权限 |
| 创建、配置、查询和删除函数 | `fc:CreateFunction`、`fc:GetFunction`、`fc:ListFunctions`、`fc:UpdateFunction`、`fc:DeleteFunction` | 当前 API 的 `*` |
| 管理 HTTP 触发器 | `fc:CreateTrigger`、`fc:GetTrigger`、`fc:ListTriggers`、`fc:UpdateTrigger`、`fc:DeleteTrigger` | 当前 API 的 `*` |
| 把指定执行角色赋给函数 | `ram:PassRole` | 上一步实际角色的 ARN |

可作为部署者授权起点的策略如下。先把角色 ARN 占位值替换为真实 ARN，再由管理员附加到实际用户或角色：

```json
{
  "Version": "1",
  "Statement": [
    {"Effect": "Allow", "Action": ["sandbox:ListTeams", "sandbox:CreateTemplate", "sandbox:ListTemplates", "sandbox:GetTemplate", "sandbox:DeleteTemplate"], "Resource": "*"},
    {"Effect": "Allow", "Action": ["fc:CreateFunction", "fc:GetFunction", "fc:ListFunctions", "fc:UpdateFunction", "fc:DeleteFunction", "fc:CreateTrigger", "fc:GetTrigger", "fc:ListTriggers", "fc:UpdateTrigger", "fc:DeleteTrigger"], "Resource": "*"},
    {"Effect": "Allow", "Action": ["ram:PassRole"], "Resource": "acs:ram::你的账号ID:role/agentsapidemorole"}
  ]
}
```

此策略不包含新建 RAM 角色、首次开通云产品、创建或重置 Team Key、查看 ACR 镜像列表及私有仓库拉取等权限。相应资源由管理员准备；私有镜像按所在 ACR 实例的授权方式配置。不要通过额外创建长期 AK/SK 来代替函数执行角色。[FC 授权参考](https://api.aliyun.com/document/FC/2023-03-30/ram) · [Sandbox 授权参考](https://api.aliyun.com/document/Sandbox/2026-08-20/ram)

## 5. 部署 Serving Web 函数

### 5.1 选择 Web 函数

打开 [FC 函数列表](https://fcnext.console.aliyun.com/cn-hangzhou/functions)，确认地域为 **华东 1（杭州）**，点击「创建函数」。

![FC 函数列表与创建入口](https://api.agent.run/api/v1/uploads/up-3NaRqxPXo296WSvdyDbkyg.webp)

在函数类型选择框中选择 **Web 函数**，点击「创建 Web 函数」。

![选择 Web 函数](https://api.agent.run/api/v1/uploads/up-Mht_47uqSDjFtxEvoM-5dw.webp)

### 5.2 填写基础和弹性配置

![Web 函数基础配置和弹性配置](https://api.agent.run/api/v1/uploads/up-COyl1MWK8zYJUua3dh2fhw.webp)

| 页面配置项 | 本教程填写值 | 说明 |
| --- | --- | --- |
| 地域 | 华东 1（杭州），`cn-hangzhou` | 与 Sandbox 模板保持一致 |
| 函数名称 | `agents-api-demo`，或你的独立函数名 | 后面 `EXAMPLE_NAME` 必须与它完全一致 |
| 实例类型 | 弹性实例 | 使用普通 CPU Web 函数 |
| vCPU | `1 vCPU` | 体验起点，非最低配置承诺 |
| 内存 | `1 GB` / `1024 MB` | Serving 提供 HTTP 与 UI，Agent 实际运行在 Sandbox |
| 磁盘 | `512 MB` | 当前 Serving 不用本地磁盘保存业务会话 |
| 最小实例数 | `0` | 允许空闲时缩容；希望减少冷启动等待可设置 `1`，保留实例会占用资源 |
| 单实例并发度 | `20` | 页面会并行查询消息、文件和进度；这不是同一会话的并发任务数 |

### 5.3 填写 Serving 镜像和启动参数

在「函数代码」中选择 **自定义镜像**。镜像位于 ACR 时选择「使用 ACR 中的镜像」；其他仓库选择「使用自定义仓库中的镜像」，按页面填写实际拉取凭据。

![选择自定义镜像、启动方式和监听端口](https://api.agent.run/api/v1/uploads/up-PkCIjfcj61Yo5pmw7sHIuA.webp)

| 页面配置项 | 是否必填 | 本教程填写值 |
| --- | --- | --- |
| 容器镜像 | 必填 | 你的 **Serving 镜像**完整地址，不能填 Qoder Sandbox 镜像 |
| 启动命令模式 | 必选 | **默认模式**，使用 Serving 镜像已经设置的启动命令 |
| 启动命令 | 默认模式无需填写 | 若界面要求显式命令，切换「命令模式」，填下方完整命令 |
| 监听端口 | 必填 | `8080` |
| 执行超时时间 | 必填 | `120` 秒；这是每个 Serving HTTP 请求的上限，和 Agent 单轮执行上限不同 |

仅在选择「命令模式」时填写：

```text
python /opt/agents-api/serve.py --host 0.0.0.0 --port 8080
```

此镜像直接运行 HTTP 服务，不填写 Python 内置运行时的 `index.handler`，也不需要上传源码 ZIP。

### 5.4 配置网络、角色和环境变量

创建页能展开「高级配置」时可直接填写；否则先创建函数，再进入 **函数详情 → 配置 → 高级配置 → 编辑**，完成后点击「部署」保存。

| 页面位置 | 填写值 | 用途 |
| --- | --- | --- |
| 权限 → 函数角色 | 第 4 节的实际执行角色 | 供临时域名路由访问 FC API |
| 网络 → 允许默认网卡访问公网 | 开启 | Serving 需要访问 Sandbox API、实例业务地址及域名签发服务 |
| 网络 → VPC | 本文公网体验可不配置 | 私有镜像或其他私网依赖需要时，另按实际网络配置 |
| 凭证注入 | 保留正常注入，确保临时凭据进入**环境变量** | 容器内的官方凭据链从环境读取角色 STS 凭据 |

函数角色的 `ALIBABA_CLOUD_ACCESS_KEY_ID`、`ALIBABA_CLOUD_ACCESS_KEY_SECRET`、`ALIBABA_CLOUD_SECURITY_TOKEN` 由 FC 注入，**不手动填写**。本文额外填写的 `ALIBABA_CLOUD_ACCOUNT_ID` 只是账号 ID，供容器内域名路由定位账号。[环境变量与凭证注入说明](https://help.aliyun.com/zh/functioncompute/environment-variables)

在「环境变量」中逐项添加下表，名称区分大小写，值按字符串填写。表单中不带 `export`，也不要给值额外包一层引号。

| 变量名 | 是否必填 | 填写值或示例 | 从哪里取得、用于什么 |
| --- | --- | --- | --- |
| `AGENT_ID` | 必填 | `qoder` | 选择 Qoder；与 Sandbox 镜像对应 |
| `EXAMPLE_NAME` | 必填 | `agents-api-demo` | 与当前 FC 函数名完全一致；用于会话标识和域名目标 |
| `SANDBOX_REGION` | 必填 | `cn-hangzhou` | 第 3 节模板所在地域 |
| `SANDBOX_TEAM_ID` | 必填 | 你的完整 Team ID | 第 3 节选中的 Team |
| `SANDBOX_TEMPLATE_ID` | 必填 | 已就绪模板的真实 ID | 从模板详情复制，不能填显示名称 |
| `SANDBOX_API_KEY` | 必填，敏感 | 该 Team 已有的完整 API Key | 由 Team 管理员提供；仅保存在 Serving |
| `MODEL_NAME` | 必填 | 你账号可用的 Qoder 模型 ID | 使用实际标识，不能复制本表中的中文说明 |
| `QODER_PAT` | 必填，敏感 | 你自己的 Qoder 个人 PAT | Account → Integrations 创建；部署时填写，不写入镜像 |
| `AGENTS_API_UI_ENABLED` | 本教程必填 | `true` | 打开 `/ui`、在线文档与页面配置接口 |
| `AGENTS_API_DOMAIN_ENABLED` | 申请域名时必填 | `true` | 打开 `POST /v1/agents/preview-domain` |
| `ALIBABA_CLOUD_ACCOUNT_ID` | 容器模式申请域名时必填 | 你的数字账号 ID | 当前 FC 所属账号，不是 Team ID |

如果界面提供「JSON 格式编辑」，可粘贴以下模板并**替换全部 `REPLACE_...` 值**：

```json
{
  "AGENT_ID": "qoder",
  "EXAMPLE_NAME": "agents-api-demo",
  "SANDBOX_REGION": "cn-hangzhou",
  "SANDBOX_TEAM_ID": "REPLACE_TEAM_ID",
  "SANDBOX_TEMPLATE_ID": "REPLACE_TEMPLATE_ID",
  "SANDBOX_API_KEY": "REPLACE_TEAM_API_KEY",
  "MODEL_NAME": "REPLACE_QODER_MODEL_ID",
  "QODER_PAT": "REPLACE_YOUR_QODER_PAT",
  "AGENTS_API_UI_ENABLED": "true",
  "AGENTS_API_DOMAIN_ENABLED": "true",
  "ALIBABA_CLOUD_ACCOUNT_ID": "REPLACE_ACCOUNT_ID"
}
```

这条 **Qoder PAT** 路径不需要配置 `MODEL_API_KEY`、`MODEL_BASE_URL`、`MODEL_PROXY_URL` 或 `QODER_SERVICE_ACCOUNT_KEY`。不要同时配置 PAT 和 Service Account Key；二者会产生配置冲突。此前本地使用过 `QODERTOKEN` 的用户，在函数里仍应使用实际受支持的变量名 **`QODER_PAT`**。

保存或部署后，返回配置页核对变量名称、函数名和角色。不要把填写过真实凭据的 JSON、配置截图或终端输出提交到代码仓库。

### 5.5 配置 HTTP 触发器并复制地址

进入函数详情的「触发器」。如果创建 Web 函数时已经生成 HTTP 触发器，检查已有配置即可；否则点击「创建触发器」。

| 配置项 | 填写值 |
| --- | --- |
| 触发器类型 | HTTP 触发器 |
| 触发器名称 | `agents-http`，或你自己的名称 |
| 版本或别名 | `LATEST` |
| 认证方式 | 无需认证 / 匿名访问 |
| 请求方法 | `GET`、`POST`、`DELETE`；界面允许时也可加入 `HEAD` |

匿名入口用于当前体验：访问者可以创建计费 Sandbox，持有 Session ID 的人可以访问相应会话。按你的体验范围分享地址，体验结束后关闭入口或删除函数。

![HTTP 触发器中的公网访问地址](https://api.agent.run/api/v1/uploads/up-0ydwZ2xv85hRHP9kaU0FyQ.webp)

复制图中「公网访问地址」的 **HTTPS 完整地址**。下文称它为 `AGENTS_API_URL`，例如 `https://你的函数地址.cn-hangzhou.fcapp.run`。它是本机终端变量，不需要再填回本文 PAT 路径的函数环境变量。

## 6. 用 cURL 取得临时体验域名

### 6.1 先确认 Serving 已启动

在本机 Bash、macOS 终端或 WSL 中执行，替换成刚复制的实际地址：

```bash
export AGENTS_API_URL='https://你的函数实际公网地址'
curl --fail-with-body --silent --show-error \
  "$AGENTS_API_URL/ui/config"
```

成功返回 HTTP 200，JSON 中的 `agent` 为 `qoder`，`model` 为你配置的实际模型 ID：

```json
{"agent":"qoder","model":"你配置的实际模型ID"}
```

这是成功结构示例，不是固定输出。该检查只确认 Serving 和配置可读取；首次真实任务才会验证 Team Key、模板和 Qoder 推理。

### 6.2 申请并绑定域名

```bash
curl --fail-with-body --silent --show-error --max-time 120 \
  -X POST "$AGENTS_API_URL/v1/agents/preview-domain" \
  -H 'Content-Type: application/json' \
  --data '{}'
```

请求参数说明：

| 参数或字段 | 填写方式 |
| --- | --- |
| URL | 当前函数 HTTPS 地址后追加 `/v1/agents/preview-domain` |
| HTTP 方法 | `POST` |
| `Content-Type` | `application/json` |
| 请求体 | 空对象 `{}`，不传账号、地域、函数名、AK/SK 或 PAT |
| `Authorization` | 不需要；角色凭据由 Serving 自己取得 |
| cURL 等待时间 | 示例设置 120 秒；请求超时后先到 FC 域名管理核对绑定，不把超时当作没有生效 |

接口按 Serverless Devs `fc3-domain` 的挑战验证流程申请域名、清理本次验证函数，并绑定当前 Serving。客户端不需要安装该组件。

成功返回结构如下，实际域名以你的响应为准：

```json
{
  "domain_name": "agents-api-demo.fcv3.你的账号ID.cn-hangzhou.fc.devsapp.net",
  "url": "http://agents-api-demo.fcv3.你的账号ID.cn-hangzhou.fc.devsapp.net/ui",
  "protocol": "HTTP",
  "expires_at": null,
  "validity": "Temporary test domain; issuer policy is one day. Reissue after expiry.",
  "https_configured": false
}
```

| 响应字段 | 如何使用 |
| --- | --- |
| `domain_name` | 已绑定的域名，可在 FC「域名管理」中核对 |
| `url` | **复制这个完整地址到浏览器打开**，已包含 `/ui` |
| `protocol` | 本流程新建绑定使用 `HTTP` |
| `https_configured` | `false` 表示尚未配置证书；不能自行把返回地址改成 HTTPS |
| `expires_at` | `null`，签发服务未返回精确到期时刻 |
| `validity` | 临时测试用途和续期提示 |

临时域名目前有效期为 **一天**，过期后可再次显式调用同一路由申请。它不会自动续期，也不会因为过期而释放 Sandbox 或删除函数。[临时域名有效期说明](https://help.aliyun.com/en/functioncompute/the-temporary-domain-name-devsapp-net-provided-by-the-serverless-devs-community-has-been-changed-from-30-days-to-1-day)

FC 默认触发器地址可能把 HTML 作为附件下载。因此本教程用它执行 cURL，再用返回的 devs 域名打开网页。需要长期使用或 HTTPS 时，使用自己的域名并在 FC 配置证书。

## 7. 在网页完成一次完整体验

### 7.1 首轮：分析 CSV 并生成文件

打开第 6 节返回的 `url`，确认右上角显示「已连接」。进入「在线体验」，点击 **试试：分析销售数据**。也可以从「最佳实践 → 数据分析与报告 → 试用示例」进入。

这个操作会准备下面的文件，尚不会启动 Sandbox：

```csv
day,units
1,12
2,19
3,7
```

文件名是 `sales.csv`；发送后会上传到 Sandbox 的 `inputs/sales.csv`。

检查页面中的两个输入项：

| 页面位置 | 填写内容 |
| --- | --- |
| 任务输入框 | 使用下方任务，要求实际计算、生成文件并用 Markdown 回复 |
| 保存产物 | `summary.json, report.md, chart.svg`，英文逗号分隔，只填文件名，不加 `outputs/` |

```text
读取 inputs/sales.csv，用 Python 计算 units 的合计。
写入 outputs/summary.json，包含 total 和 days 两个整数字段；
写入 outputs/report.md，说明计算过程与合计；
写入 outputs/chart.svg，生成包含合计文字的柱状图。
实际执行代码并保存这三个文件，最终回复用 Markdown 表格展示结果。
```

点击「发送」。页面会自动完成：创建会话 → 启动 Sandbox → 上传 CSV → 提交任务 → 查询进度和结果。会话顶栏显示任务标题、连接状态和 Session ID。**不需要提前新建实例或填写 Sandbox ID。**

任务执行期间，右侧「执行进度」显示开始时间、等待时间、Turn ID、工具名称与时间、Event ID，以及提交和查询请求的 Request ID。工具事件直接展开。页面持续获取状态；临时网络错误会重试读取，完成后自动展示完整回复。当前使用轮询，不是逐字 SSE 输出；浏览器后台可能限制刷新频率，回到前台后会继续同步。

首轮正确结果应为：

```json
{"total":38,"days":3}
```

到「任务文件 → 输出产物」依次点击文件下载。打开 `summary.json` 检查数值；打开 `report.md` 检查说明；用浏览器打开 `chart.svg` 检查图表。模型生成的文件仍需按这些业务条件核对，任务状态为 `completed` 不代替数值校验。

### 7.2 第二轮：继续使用同一工作区

保留当前会话，不点击「新对话」。在任务框输入：

```text
继续使用当前工作区。在 inputs/sales.csv 中新增第 4 天，units 为 5，
然后重新执行 Python 计算，更新 outputs/summary.json、outputs/report.md
和 outputs/chart.svg。summary.json 仍包含 total 和 days 两个整数字段。
最终用 Markdown 表格比较修改前后的结果，说明实际执行的校验。
```

「保存产物」保持 `summary.json, report.md, chart.svg`，再点击「发送」。第二轮正确结果应为 `total=43`、`days=4`。

每一轮的产物分别保存快照，因此列表中可能有同名文件。页面按新到旧显示；从 API 下载时使用 `turn_id` 区分轮次。Agent 修改的是工作区文件，UI 输入文件列表保留的上传副本仍是首次上传的原始内容。

### 7.3 查看 HTTP 请求、文档和最佳实践

| 页面入口 | 可以做什么 |
| --- | --- |
| 右上角「HTTP 请求」 | 拉出抽屉，点击某条请求，查看方法、URL 路径、时间、耗时、请求参数、响应内容和 Request ID；右上角 × 关闭 |
| 「API 文档」 | 选择接口，查看必填字段、嵌套 JSON、成功与错误返回；修改参数后对当前部署实际调用，也可复制 cURL |
| 「↓ OpenAPI」 | 下载当前部署的接口定义，供自己的应用集成 |
| 「最佳实践」 | 查看数据分析、文件整理、代码生成与验证场景；示例仅准备草稿，点击发送才执行 |
| 会话下拉框 | 切换当前页面已创建或连接的会话，保留各自未发送草稿 |
| 「连接会话」 | 输入完整 Session ID，重新读取仍有效的会话 |
| 「新对话」 | 打开新草稿；发送时创建新的独立 Sandbox，不会释放旧会话 |
| 「停止任务」 | 请求取消当前轮次；仍应查看最终状态，已产生的外部副作用不会回滚 |

会话入口、草稿和 HTTP 请求记录只保存在当前页面内存。刷新页面后若需要继续，请先保存完整 Session ID；可以在请求抽屉的会话创建响应中复制 `id`。手机通过「文件与进度 / 返回对话」切换区域。

## 8. 用 cURL 调用同一套 Agents API

需要本机安装 `curl` 和 `jq`，沿用第 6 节的 `AGENTS_API_URL`。下例会额外创建一个独立 Sandbox，与网页中的会话无关；结束后按本节最后一步释放它。

### 8.1 创建会话、上传文件

```bash
api_root="${AGENTS_API_URL%/}/v1/agents/sessions"
curl --fail-with-body --silent --show-error -X POST "$api_root" \
  -H 'Content-Type: application/json' --data '{}' -o session.json
session_id=$(jq -er '.id' session.json)
session_url="$api_root/$session_id"

curl --fail-with-body --silent --show-error -X POST "$session_url/files" \
  -H 'Content-Type: application/json' \
  --data '{"path":"sales.csv","content_base64":"ZGF5LHVuaXRzCjEsMTIKMiwxOQozLDcK"}'
```

创建成功为 HTTP `201`，`session.json` 中的 `id` 用于后续调用，`environment.id` 是对应的真实 Sandbox ID。上传请求的 `path` 只填文件名；`content_base64` 是前述 CSV 的 Base64，文件实际位于 `inputs/sales.csv`。

### 8.2 提交任务

```bash
curl --fail-with-body --silent --show-error -X POST "$session_url/events" \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: sales-first-turn' \
  --data '{"events":[{"type":"agent.session.input.message","input":[{"role":"user","content":[{"type":"input_text","text":"读取 inputs/sales.csv，用 Python 实际计算 units 的合计。在 outputs/summary.json 保存 total 和 days 两个整数字段，并用 Markdown 回复计算结果。"}]}],"output_paths":["summary.json"]}]}' \
  -o turn.json
turn_id=$(jq -er '.id' turn.json)
```

| 字段 | 本例含义 |
| --- | --- |
| `events` | 数组，本次只提交一个事件 |
| `type` | 固定 `agent.session.input.message` |
| `input` | 一条 `user` 消息，内容类型为 `input_text` |
| `text` | 实际任务文字，明确输入路径、计算要求和输出路径 |
| `output_paths` | 要保存为本轮产物的文件名数组，相对于 `outputs/` |
| `Idempotency-Key` | 当前会话内本轮任务的去重标识；相同 key 和相同输入返回原轮次，下一轮使用新的 key |

提交成功为 HTTP `202`，表示已经接受任务，不表示完成。创建会话的接口不接受这个幂等头；创建超时后不要自动重复创建。

### 8.3 持续查询完整结果

```bash
while true; do
  curl --fail-with-body --silent --show-error \
    "$session_url/turns/$turn_id" -o result.json || break
  turn_status=$(jq -er '.status' result.json) || break
  printf '任务状态：%s\n' "$turn_status"
  case "$turn_status" in
    completed) jq -r '.output_text' result.json; break ;;
    failed|cancelled) jq '{status,error}' result.json; break ;;
  esac
  sleep 2
done
```

查询成功为 HTTP `200`；`status` 为 `in_progress` 时继续等待，为 `completed` 时读取完整 `output_text`。网络失败时上面的简单脚本停止等待，可再次执行查询；不需要重新提交任务。需要工具事件时调用：

```bash
curl --fail-with-body --silent --show-error \
  "$session_url/turns/$turn_id/events?limit=100&order=asc" | jq .
```

### 8.4 下载当前轮次的产物并校验

仅在 `result.json` 的状态为 `completed` 后执行：

```bash
curl --fail-with-body --silent --show-error \
  "$session_url/artifacts?limit=100&order=desc" -o artifacts.json
artifact_id=$(jq -er --arg turn "$turn_id" \
  '.data[] | select(.turn_id == $turn and .path == "outputs/summary.json") | .id' \
  artifacts.json)
curl --fail-with-body --silent --show-error \
  "$session_url/artifacts/$artifact_id/content" -o summary.json
jq -e '.total == 38 and .days == 3' summary.json
```

最后一条输出 `true` 且退出码为 `0`，表示本例的业务数值匹配。后续轮次重复提交任务、查询和下载即可，继续使用 `session_url`，但更换 `Idempotency-Key` 并保存新 `turn_id`。

这些接口只采用部分 OpenAI Agents API 的资源和路由风格，未实现完整官方兼容。当前不提供 SSE、webhook 或运行中引导（steering）；同一会话的活动轮次未结束时追加消息返回 `409`。完整字段见[本例 HTTP API](https://github.com/Alibaba-Agent-Sandbox/awesome-examples/blob/main/shared/API.md)。

## 9. 常见问题与检查位置

| 现象 | 先检查什么 | 下一步 |
| --- | --- | --- |
| Sandbox 模板没有变成就绪 | 镜像地址、AMD64 架构、拉取权限、二代兼容性、worker 服务是否已启用 | 在模板详情查看构建状态和错误；修复后等到就绪再配置函数 |
| `/ui/config` 为 404 | `AGENTS_API_UI_ENABLED` 是否为 `true`，是否已点击部署保存 | 核对实际函数和访问地址，再重新请求 |
| 函数启动失败或访问 502 | 是否填了 Serving 镜像，监听端口是否为 8080，命令路径是否匹配镜像 | 查看 FC 函数日志；先让 `/ui/config` 正常返回 |
| 域名申请为 404 | `AGENTS_API_DOMAIN_ENABLED` 是否为 `true` | 保存配置后再显式调用 |
| 域名申请失败 | `EXAMPLE_NAME`、`SANDBOX_REGION`、`ALIBABA_CLOUD_ACCOUNT_ID`，函数角色及环境变量凭证注入 | 核对当前函数身份和第 4 节权限；记录响应 Request ID |
| `domain_binding_conflict` | 同名域名是否已有不同函数、版本或路径绑定 | 在 FC 域名管理核对；接口不会覆盖已有不同绑定 |
| `domain_binding_pending` | 域名可能已签发，但绑定未完成 | 按返回的 `domain_name` 在 FC 查询实际绑定后再处理 |
| `domain_helper_cleanup_pending` | 返回的 `helper_service`、`helper_function` 与待清理项 | 在 FC 删除本次验证函数及其触发器；保留其他应用共用的验证服务 |
| 页面能打开，但创建会话失败 | Team ID、Team Key、模板 ID 是否匹配，模板是否就绪 | 在 HTTP 抽屉查看创建响应；按返回信息核对 Sandbox 控制台 |
| Qoder 轮次失败 | PAT 是否有效、模型 ID 是否可用，是否误配了 Service Account Key，Sandbox 是否能出网 | 核对 Qoder 账号配置；查看 Turn 的 `error`，不要把 PAT 放入提示词排查 |
| 显示 `in_progress` | 最近查询时间是否更新，HTTP 抽屉是否有失败请求，工具事件是否变化 | 页面会重试临时读取失败；可点击刷新，或按 Session ID 和 Turn ID 直接查询 |
| 轮次 `failed`，错误为 `agent_timeout` | 单轮是否超过 180 秒 | 缩小任务、减少文件和输出；浏览器继续等待不会延长服务端期限 |
| 已完成但没有目标文件 | 「保存产物」与提示词文件名是否一致，Agent 是否实际生成普通文件 | 下载并核对产物列表；缺少指定产物可导致 `expected_artifact_missing` |
| 会话查询为 404 | 是否已释放、到期，是否使用了另一部署的 Session ID | 记录无法继续读取的事实；创建新会话，旧实例内容不自动恢复 |
| HTTP 抽屉看不到某些历史请求 | 是否刷新了页面，是否超过最近 500 条 | 记录仅保存在页面内存；业务列表较多时用 API 分页 |

体验限制：每会话最多 32 轮；单轮最长 180 秒；输入文件单个最多 1 MiB、最多 16 个；每轮最多指定 8 个输出文件，单文件最多 1 MiB、当轮合计最多 4 MiB。实例创建时寿命为 600 秒，持续查询会续期；关闭页面后不会立即释放实例。

## 10. 保存结果和释放资源

只结束当前体验、以后还要继续使用页面时：

1. 下载需要保留的回复和文件，记录必要的业务结果。
2. 网页切换到每个仍保留的会话，点击「释放」，确认删除；新建对话不会自动释放旧会话。
3. cURL 创建的会话执行下面的删除请求，检查返回 `deleted:true`。在 Sandbox 控制台按 `session.json` 中的 `environment.id` 核对实例已终止或不再存在。

```bash
curl --fail-with-body --silent --show-error -X DELETE "$session_url"
```

如果只是暂时关闭网页体验，在 FC 把 `AGENTS_API_UI_ENABLED` 和 `AGENTS_API_DOMAIN_ENABLED` 改为 `false` 并部署。前者关闭 UI，后者关闭新的域名申请，**普通业务 API 及已有域名绑定仍然存在**。

完全停用本部署时，在确认会话结果已保存后，依次在控制台删除本例的域名绑定、FC 函数及触发器、你创建的 Sandbox 模板；自有镜像不再需要时再按仓库归属清理。不要删除共用 Team、已有 Team Key、其他应用使用的角色或共享镜像。删除超时或报错时先按实际资源 ID 查询，不能仅凭请求失败就认定资源已释放。
