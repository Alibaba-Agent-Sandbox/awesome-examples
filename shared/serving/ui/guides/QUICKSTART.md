# Agents API：Qoder 部署步骤

使用本文提供的镜像，在阿里云控制台创建一个 Sandbox 模板和一个 FC Web 函数，即可打开网页体验 Qoder。以下操作统一使用 **华东 1（杭州）**。

## 第一步：获取 Qoder 个人访问令牌

打开 [Qoder 服务集成页面](https://qoder.com/account/integrations)，登录自己的 Qoder 账号。在「个人访问令牌」区域点击 **「创建个人访问令牌」**，设置权限和有效期，创建后立即复制完整的 **PAT**。关闭创建页面后无法再次查看令牌值。

![Qoder 服务集成页面：点击「创建个人访问令牌」](images/experience/qoder-pat.webp)

保存好这个 PAT，第五步会把它填入 FC 的 `QODER_PAT` 环境变量。它是个人长期凭据，运行时会传给当前会话的 Sandbox；请使用自己的令牌，只运行信任的任务。[Qoder 官方说明](https://docs.qoder.com/cli/sdk/authentication)

## 第二步：登录阿里云并创建 Sandbox 模板

打开 [阿里云登录页面](https://account.aliyun.com/login/login.htm)。如果还没有阿里云账号，先[注册账号](https://account.aliyun.com/register/register.htm)并完成[实名认证](https://help.aliyun.com/zh/account/real-name-authentication)。

登录后，打开 [Sandbox 模板页面](https://console.aliyun.com/sandbox/cn-hangzhou/flash/sandbox-templates)，确认地域为 **华东 1（杭州）**，在左侧选择本次使用的 Team，点击 **「创建模板」→「自定义创建」**。首次进入时，先按页面提示开通服务；使用 RAM 身份且无权限时，请管理员为当前登录身份授权。

### 填写模板名称和规格

模板名称填 `qoder-agents-demo`，vCPU 选 **2 核**，内存选 **4 GB**，磁盘选 **15 GB**。后续步骤使用这个模板名称；也可以自定义，但填写 FC 环境变量时要保持一致。截图用于定位配置项，规格以这里的文字为准。

![Sandbox 自定义创建：填写模板名称、vCPU、内存和磁盘](images/experience/sandbox-basic.png)

### 填写 Sandbox 镜像

待镜像提供方发布 `v0.0.2` 后，沙箱镜像来源选 **「自定义镜像」**，访问类型切换为 **「公网访问」**。将以下完整地址粘贴到「镜像地址」。

```text
fc-e2b-registry.cn-hangzhou.cr.aliyuncs.com/runtime-v2/qoder-agents-apis:v0.0.2
```

**「配置用户名和密码」不勾选**。下图仅用于定位输入框，镜像版本请用上面的 `v0.0.2`。

![Sandbox 公网镜像地址](images/experience/sandbox-image.png)

### 填写启动命令和就绪检查

在「模板构建配置」中，**启动命令**填入

```bash
sudo -n systemctl start agent-api.service
```

**就绪检查**填入

```bash
curl -fsS http://127.0.0.1:8080/health
```

![启动 Qoder 服务并检查 8080 端口](images/experience/sandbox-startup.png)

### 核对高级配置并创建

展开「高级配置」，按下表选择：

| 配置项 | 选择值 |
| --- | --- |
| 日志配置 | 暂不配置 |
| 允许访问 VPC | 关闭 |
| 使用平台默认公网出口 | 开启 |
| 仅允许指定 VPC 访问沙箱 | 关闭 |
| 默认安装存储客户端 | 开启，保留默认值 |

![Sandbox 高级配置：日志、网络和存储选项](images/experience/sandbox-advanced.png)

点击 **「创建」**，等待模板状态变为 **「就绪」**。记住模板名称和所选 Team。到这里模板已准备好，网页发送第一条消息时会自动创建沙箱实例。

## 第三步：获取这个 Team 的 ID 和 API Key

在 [杭州 Sandbox 控制台](https://console.aliyun.com/sandbox/cn-hangzhou/flash/sandbox-templates)，点击左侧「极速版」下方的 Team 下拉框，再点击 **「管理 Team」**。下图中的名称、ID 和凭据已遮挡，请在自己的控制台复制。

![展开极速版 Team 下拉框，点击管理 Team](images/experience/team-menu.png)

**复制 Team ID → 填入 FC 的 `SANDBOX_TEAM_ID`**

在「Team 管理」列表中找到创建模板时选中的 Team。看第一列「Team 名称」，鼠标移到**第二行 ID** 上，点击它右侧的复制图标。不要点上方名称旁的复制图标，也不要填阿里云账号 ID、模板 ID 或角色 ARN。

![复制目标 Team 名称下方的 ID](images/experience/team-id.png)

**复制 Sandbox API Key → 填入 FC 的 `SANDBOX_API_KEY`**

回到左侧下拉框，选中同一个 Team → **「API Keys」**。找到已启用且未过期的 Key，鼠标移到第一列「Access Key」，点击旁边的复制图标取得完整值。若图标未显示，可用 Tab 键移到复制按钮。不要手工选中带星号的掩码。

![复制同一个 Team 下 Access Key 旁的完整值](images/experience/team-key.png)

如果没有可用 Key，请有权限的管理员按[完整版第 2.3 节](TRY-IMAGES.md#23-获取-team-id-和-sandbox-api-key)创建。两个值都在第五步使用，Key 必须属于创建模板的 Team。

## 第四步：创建 FC Web 函数

打开 [FC 函数列表](https://fcnext.console.aliyun.com/cn-hangzhou/functions)，确认地域为 **华东 1（杭州）**，点击 **「创建函数」→「Web 函数」→「创建 Web 函数」**。

### 填写函数名称和规格

| 配置项 | 填写值 |
| --- | --- |
| 函数名称 | `agents-api-demo`。**如果修改了函数名，第五步必须同步修改 `EXAMPLE_NAME`**，包括控制台自动添加的后缀 |
| 实例类型 | 弹性实例 |
| vCPU / 内存 / 磁盘 | `1 vCPU` / `1 GB` / `512 MB` |

![FC Web 函数：填写函数名称和规格](images/experience/fc-basic.png)

在「弹性配置」中，将 **最小实例数设为 `0`**，**单实例并发度设为 `20`**。

![FC 弹性配置：最小实例数和单实例并发度](images/experience/fc-capacity.png)

### 填写 Serving 镜像

运行环境选择 **「自定义镜像」→「使用 ACR 中的镜像」**，在「容器镜像」输入框直接粘贴下面的地址。创建函数前，请确认 FC 可以拉取该镜像。

```text
cap-demo-public-registry.cn-hangzhou.cr.aliyuncs.com/cap-app/qoder:agents-api-serving-20261216-guides-v1
```

若创建时出现 `request to registry is unauthorized`，请镜像提供方确认该标签存在并为体验账号开放拉取。

启动命令选择 **「默认模式」**，监听端口填 **`8080`**，执行超时时间填 **`120` 秒**。

![FC 容器镜像配置：粘贴 Serving 镜像并选择默认启动模式](images/experience/fc-image.png)

### 给函数授权

先看创建页的「函数名称」。已有函数从 **「配置 → 基础配置 → 函数名称」** 复制。选定下表一行，按这一行的名称完成后面 4 步。其他函数名也可自定一组角色名和策略名。

| FC 函数名称与 `EXAMPLE_NAME` | RAM 角色名 | RAM 策略名 |
| --- | --- | --- |
| `agents-api-demo` | `AgentsApiDemoRole` | `AgentsApiDemoPolicy` |
| `agents-api-demo-1` | `AgentsApiDemo1Role` | `AgentsApiDemo1Policy` |

已有两个函数时，给它们分别绑定各自的角色。请勿把带 `-1` 的专用策略挂到原角色上。

#### 1. 在 RAM 创建角色

请有权限的管理员打开 [RAM 控制台](https://ram.console.aliyun.com/) →「身份管理」→「角色」→「创建角色」。信任主体类型选 **「云服务」**，名称选 **「函数计算/FC」**，点击「确定」。角色名称填上表第二列的名字，再点「确定」。

RAM 自动生成信任策略。已信任 FC 就无需编辑。手动设置专用角色时才用 [FC 信任策略 JSON](https://agents-api-examples-hz-7b54e2.oss-cn-hangzhou.aliyuncs.com/qoder/20261224/qoder-role-trust.json)。

**看到 `Role trust policy syntax error resource`？** 取消当前编辑，保留原信任策略。保留权限文件中的 `Resource`，转到下方「创建权限策略」。

![在 RAM 角色基本信息中复制完整 ARN](images/experience/ram-arn.png)

图中「策略 A」的账号数字供手工填写模板时使用。网页生成策略时，建议点右侧「复制」获取**完整 ARN**。

#### 2. 下载一份执行权限策略

- **隔离的活动账号，函数名正好是 `agents-api-demo`**。下载[默认函数权限 JSON](https://agents-api-examples-hz-7b54e2.oss-cn-hangzhou.aliyuncs.com/qoder/20261224/qoder-role-demo.json)，用文本编辑器打开并全选复制。账号位 `*` 匹配任意账号。此策略不包含 `agents-api-demo-1`。
- **函数改过名，或账号里有其他业务**。用网页版或[下载离线指南](https://agents-api-examples-hz-7b54e2.oss-cn-hangzhou.aliyuncs.com/qoder/20261224/agents-api-guides.zip)，解压后打开 `QUICKSTART.html` 第四步。输入实际函数名，粘贴上图的完整角色 ARN，点击「下载权限 JSON」或「复制专用策略」。请勿填密钥。[手工填写方法见完整版第 4.2 节](TRY-IMAGES.md#42-复制函数执行策略)

<!-- qoder-role -->

#### 3. 创建权限策略，授权给角色

1. RAM →「权限管理」→「权限策略」→「创建权限策略」→ **「脚本编辑」**。全选替换默认内容，粘贴上一步的 JSON，点「确定」。策略名填上表第三列的名字，再点「确定」。
2. RAM →「身份管理」→「角色」→ 刚创建的角色 →「权限管理」→ **「新增授权」**。选「账号级别」，确认授权主体是该角色。在「自定义策略」中搜索并勾选刚创建的策略，点击「确认新增授权」。返回角色页面，检查策略已在列表中。

#### 4. 在 FC 绑定角色

新建函数在 **「高级配置 → 权限 → 函数角色」** 选上表第二列对应的角色。已有函数进入「配置」→「高级配置」右侧「编辑」→「权限」→「函数角色」，选好后点「部署」。若提示缺少 `ram:PassRole`，请管理员[按完整版第 4.4 节给部署者授权](TRY-IMAGES.md#44-管理员确认部署者可以创建资源并绑定角色)。

![FC 高级配置内展开权限，选中函数角色，核对下方权限策略](images/experience/fc-role.png)

**「函数角色」填整串 ARN**，从 `acs:ram::` 一直复制到角色名末尾。请勿填账号数字或粘贴策略 JSON。

### 配置网络和其他选项

| 配置项 | 选择值 |
| --- | --- |
| 允许访问 VPC | 关闭 |
| 允许默认网卡访问公网 | 开启 |
| NAS / OSS 挂载 | 均关闭 |
| 日志监控 / 链路追踪 | 均关闭 |
| 实例隔离 / 会话亲和 | 均关闭 |
| 延时释放弹性实例 | 关闭 |
| 资源组 / 标签 / 时区 | 留空 / 留空 / UTC |

保持在创建页面，继续填写下面的环境变量。

## 第五步：填写环境变量并创建函数

**已有函数**　打开 [杭州 FC 函数列表](https://fcnext.console.aliyun.com/cn-hangzhou/functions) → 目标函数 →「配置」。在 **「基础配置 → 函数名称」** 复制完整函数名，粘贴到下方 `EXAMPLE_NAME`。请勿使用触发器网址或 `defaultTrigger`。

![在配置页的基础配置中复制真实函数名称，填入 EXAMPLE_NAME](images/experience/fc-name.png)

点击 **「高级配置」右侧的「编辑」→ 展开「环境变量」→「使用 JSON 格式编辑」**。只改对应字段，保留其他设置。核对后点击「部署」。

![已创建函数的环境变量入口和 JSON 编辑模式](images/experience/fc-env-path.png)

**新建函数**

1. 打开 **「高级配置」→「更多配置」→「环境变量」→「使用 JSON 格式编辑」**。
2. 网页版优先点击下方「复制环境变量 JSON」。PDF 或 Markdown 读者可[下载环境变量 JSON](https://agents-api-examples-hz-7b54e2.oss-cn-hangzhou.aliyuncs.com/qoder/20261222/qoder-image-env.json)，用文本编辑器打开并全选复制。**下载文件使用默认函数名。刷新网页、切换指南或使用下载文件后，请重新核对 `EXAMPLE_NAME`。**
3. 粘贴整段 JSON，点击右上角 **「格式化」**，核对 10 个字段。

```json
{
  "AGENT_ID": "qoder",
  "EXAMPLE_NAME": "agents-api-demo",
  "SANDBOX_REGION": "cn-hangzhou",
  "SANDBOX_TEAM_ID": "REPLACE_TEAM_ID",
  "SANDBOX_TEMPLATE_NAME": "qoder-agents-demo",
  "SANDBOX_API_KEY": "REPLACE_TEAM_API_KEY",
  "MODEL_NAME": "mode-8c1e23a59a97435baf5fb5acd977e18e",
  "QODER_PAT": "REPLACE_YOUR_QODER_PAT",
  "AGENTS_API_UI_ENABLED": "true",
  "AGENTS_API_DOMAIN_ENABLED": "true"
}
```

**对照下图，只改右侧英文双引号里的值，保留左侧字段名。** 第 5、7、9 行必须替换，第 3、6 行核对实际名称。行号按图中顺序标注，实际编辑时以字段名为准。

![FC 环境变量编辑器，按左侧字段名找到要替换的值](images/experience/fc-env.png)

| FC 环境变量 | 从哪里复制 | 在 JSON 右侧替换什么 |
| --- | --- | --- |
| 第 3 行 `EXAMPLE_NAME` | 杭州 FC → 当前 Web 函数 → 「函数名称」。新建时看页面顶部同名输入框 | 核对 `agents-api-demo`，改为实际完整名称，保留后缀。不要用触发器网址前缀 |
| 第 5 行 `SANDBOX_TEAM_ID` | Sandbox → 极速版 → Team 下拉框 → 「管理 Team」→ 模板所属 Team 那一行，复制**名称下方的完整 ID** | 替换 `REPLACE_TEAM_ID`。不要填阿里云账号 ID、Team 名称或模板 ID |
| 第 6 行 `SANDBOX_TEMPLATE_NAME` | 同一 Team → 「沙箱模板」→ 已就绪模板的名称 | 核对 `qoder-agents-demo`，改为实际模板名称。不要填镜像地址或模板 ID |
| 第 7 行 `SANDBOX_API_KEY` | 选回同一 Team →「API Keys」→ 有效 Key 那一行 → 点「Access Key」旁的复制图标 | 替换 `REPLACE_TEAM_API_KEY`。不要复制 Key ID、星号掩码或云账号 AK/SK |
| 第 9 行 `QODER_PAT` | Qoder → Account → Integrations → 创建个人访问令牌成功后复制完整令牌 | 替换 `REPLACE_YOUR_QODER_PAT`。不要填令牌名称或 Sandbox Key |

**函数改名示例**　如果 FC 显示 `agents-api-demo-1`，将第 3 行改为 `"EXAMPLE_NAME": "agents-api-demo-1",`。给这个函数绑定覆盖 `agents-api-demo-1` 及其域名的专用角色，再部署。原有域名绑定不会自动迁移。

确认自己的 Qoder 账号支持基础（Standard）模型。如需换模型，按[完整版第 2.4 节](TRY-IMAGES.md#24-获取-qoder-pat-和模型-id)取得可用模型的 `value`，填入 `MODEL_NAME`。

搜索 `REPLACE_`，确认没有遗留占位符。角色 ARN 只填在第四步的「函数角色」，环境变量无需添加阿里云账号 ID 或云 AK/SK。本例使用 `QODER_PAT`，不要同时配置 `QODER_SERVICE_ACCOUNT_KEY`。点击 **「创建」**。在函数详情中确认「函数角色」已绑定第四步选择的角色，核对 `EXAMPLE_NAME` 与实际函数名称一致，再确认 Team ID、API Key 和模板属于同一个 Team。已有函数修改后点击「部署」。

## 第六步：开启 HTTP 访问

进入函数详情的 **「触发器」** 页签，找到自动创建的 **`defaultTrigger`**，点击右侧 **「编辑」**，按下表修改，**先复制公网地址，再点击「确定」**。

| 配置项 | 选择值 |
| --- | --- |
| 版本或别名 | `LATEST` |
| 请求方法 | 保留全部七项：GET、POST、PUT、DELETE、HEAD、OPTIONS、PATCH |
| 禁用公网访问 URL | 关闭 |
| 认证方式 | 无需认证 |
| CORS | 禁用 |

![FC HTTP 触发器：编辑 defaultTrigger，选择无需认证](images/experience/fc-http-trigger.png)

在上图「公网访问地址」一栏复制以 `https://` 开头、以 `.cn-hangzhou.fcapp.run` 结尾的完整地址。不要复制图中的示例、下方带 `-vpc` 的「内网访问地址」或浏览器地址栏。复制完成后点击「确定」保存。这个体验入口允许访问者创建计费 Sandbox，仅向体验人员分享，结束后关闭入口或删除函数。

## 第七步：取得并打开体验网址

**网页和终端任选一种。** 临时域名仅供本次活动体验，有效期 **24 小时**。

### 用活动网页申请

1. 打开[活动域名申请页](https://event.serverless-sandbox.com/)，把第六步复制的地址原样粘贴到「HTTP 触发器公网地址」，不要加 `/ui` 或 API 路径。
2. 点击 **「生成体验域名」**。仅支持杭州 Qoder 的免认证公网触发器。请勿填写密钥或带签名的链接。
3. 点击 **「打开体验页」** 进入第八步，或点 **「复制网址」** 保存链接。

### 用终端直接申请

只替换命令中的 `TRIGGER_URL`。粘贴第六步的完整地址，保留 `https://`，去掉地址末尾的 `/`，保留命令中的双引号和 `/v1/agents/preview-domain`。选对应系统，整行粘贴，只在末尾按一次回车。

**Windows（PowerShell 或 CMD）**

```powershell
curl.exe -sS -m 120 -X POST "TRIGGER_URL/v1/agents/preview-domain"
```

**Linux / macOS**

```bash
curl -sS -m 120 -X POST "TRIGGER_URL/v1/agents/preview-domain"
```

复制返回 JSON 中的完整 **`url`** 到浏览器打开，保留返回的 `http://` 和 `/ui`。

打开链接应看到 Qoder 在线体验页。在杭州 FC「域名管理」核对路由的函数名和版本 `LATEST`。若申请失败，先查有无绑定，再检查第四步中**实际绑定的角色及其策略里的函数名**。域名到期后可重新申请，云资源需手动释放。[域名与 HTTPS 说明见完整版第 6.2 节](TRY-IMAGES.md#62-申请并绑定域名)

## 第八步：完成两轮 Qoder 对话

打开网页后，进入 **「在线体验」**，确认显示 **「已连接」**，点击 **「试试：分析销售数据」**。页面会准备 `sales.csv`；在「保存产物」填写 `summary.json, report.md, chart.svg`。

在任务框粘贴以下内容，点击 **「发送」**：

```text
读取 inputs/sales.csv，用 Python 计算 units 的合计。
写入 outputs/summary.json，包含 total 和 days 两个整数字段；
写入 outputs/report.md，说明计算过程与合计；
写入 outputs/chart.svg，生成包含合计文字的柱状图。
实际执行代码并保存三个文件，最终用 Markdown 表格展示结果。
```

若发送时提示 `502 · sandbox_control_failed`，按第三步核对 Team ID、Key 和模板，再检查第四步的角色权限。[排查步骤见完整版第 9 节](TRY-IMAGES.md#9-常见问题与检查位置)

等待完成，下载右侧的三个产物：JSON 应为 `total=38`、`days=3`，报告与图表的合计应为 `38`。

保持当前会话和「保存产物」，粘贴以下内容，再点击 **「发送」**：

```text
继续使用当前工作区。在 inputs/sales.csv 中新增第 4 天，units 为 5，
重新执行 Python 计算，更新 outputs/summary.json、outputs/report.md
和 outputs/chart.svg。summary.json 保留 total 和 days 两个整数字段。
最终用 Markdown 表格比较修改前后的结果。
```

下载最新的三个产物，核对 JSON 的 `total=43`、`days=4`，报告与图表的合计为 `43`。下图为同一会话完成第二轮后的实际页面：

![Qoder 第二轮完成：同一工作区继续计算并生成可下载文件](images/experience/qoder-two-turns.png)

## 第九步：保存结果并释放资源

1. 下载需要保留的全部文件；会话数据保存在 Sandbox 内，实例释放后无法继续读取。
2. 对每个体验会话点击 **「释放」** 并确认，到 Sandbox 控制台核对相应实例已释放。
3. 在 FC「域名管理」删除本次域名绑定，再删除本次专用触发器和函数。
4. 在 Sandbox 控制台删除本次专用模板。
5. 本次专用角色、策略、Sandbox API Key 和 Qoder PAT 不再使用时，由其管理员撤销；保留其他应用仍在使用的资源。
