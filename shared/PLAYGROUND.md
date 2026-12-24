# 在线体验与临时域名

[English](PLAYGROUND.en.md) · [部署指南](DEPLOY.md) · [完整 HTTP API](API.md)

先部署一个 Sandbox 模板，再部署对应 Agent 的 Serving 函数。在 Serving 环境变量中指定模板名称或 ID、Agent、模型和认证方式。其他 Agent 的模型长期凭据留在 Serving。Qoder PAT 模式会在运行时把个人凭据交给本会话 Sandbox。每个会话仍在独立 Sandbox 中运行，UI 与 API 共用这一个 Serving。

按[配图体验指南](TRY-IMAGES.md)使用两个现成镜像体验 Qoder，分别创建 Sandbox 模板和 FC Web 函数。

## 打开 UI

在控制台部署 Qoder 镜像时，[环境变量模板](https://agents-api-examples-hz-7b54e2.oss-cn-hangzhou.aliyuncs.com/qoder/20261222/qoder-image-env.json)已将 `AGENTS_API_UI_ENABLED` 设为 `true`。用文本编辑器打开 JSON 并全选复制，只在自己的 FC 配置中替换占位值。

从源码部署时，在终端设置以下环境变量，再按配方执行 `s build` 和 `s deploy`。

```bash
export AGENTS_API_UI_ENABLED=true
```

访问 Serving 的 `/ui`（或 `/`）即可直接使用。页面自动读取部署配置并显示当前 Agent，输入任务后发送即可启动 Sandbox，无需登录或填写应用密钥。Sandbox Team Key、模型 Key 和 Qoder PAT 由部署者在 Serving 环境变量中配置。

页面提供三部分：

- **在线体验**：直接输入任务并发送，页面会自动创建 Sandbox、上传暂存文件并开始执行；后续消息复用当前会话。示例卡片会准备 CSV 和任务，点击发送即可生成 JSON、报告和图表。执行中可查看工具进度或取消任务，完成后可下载产物和释放会话。
- **API 文档**：查看每个公开操作的参数、嵌套请求与返回结构，编辑 JSON 并实际发送请求，或复制可直接调用的 cURL。下载的 OpenAPI 与仓库合同一致。

- **最佳实践**：完整说明适用场景、本地与服务化的区别、harness 复用与自研取舍，以及可核查的真实案例；保留可发送的任务草稿。顶部可阅读或下载完整部署指南、深入实践、纯步骤简版 PDF，以及带全部配图的离线文档包。文档随 Serving 打包，阅读和下载不创建 Sandbox。

「新对话」打开空白对话，发送首条消息时才创建计费 Sandbox。文件在发送前暂存于页面，可移除；每个文件最多 1 MiB，每个会话最多 16 个输入文件。创建成功后，即使上传或提交失败，页面也会保留该会话和未发送内容，便于核对或继续操作。

上方会话下拉框可切换本页已创建或连接的会话，并保留各自的未发送草稿；「连接会话」可按 Session ID 找回已有会话。会话入口和草稿仅保存在页面内存，刷新后需要重新连接。新对话和切换不会释放旧实例，请记下 Session ID，下载结果后逐个点击「释放」。

页面占满浏览器高度，对话、文件和文档内容分别滚动；手机通过「文件与进度／返回对话」切换。页面最多展示最近 100 条相应记录；更早记录可在 API 文档里用分页参数查询。当前会话持续轮询，取得终态和完整结果后停止，没有四分钟的页面等待上限。前台约每 2 秒查询，后台约每 5 秒；浏览器可能进一步限制后台计时。临时网络错误、408、429 和服务端错误会自动重试读取，最长间隔 10 秒；读取被拒绝或会话不可用时保留结果并提示处理。切换会话后只同步新选中的会话；返回前台会立即继续同步，点击刷新也可重新查询。轮询会续期实例，关闭页面不会释放它。超时或错误不表示写操作没有生效，页面不会自动重发写入。

右上角「HTTP 请求」打开请求抽屉，列出本页最近 500 条 API 请求。点击一条可查看时间、耗时、方法、路径、查询参数、请求头、请求 JSON、响应状态和返回内容，以及实际返回的 Request ID 和 FC Request ID。二进制响应显示类型与大小；单份文本超过 32000 字符会标明截断，记录只保存在页面内存。

执行进度显示任务开始与结束时间、等待或执行时长、最近查询时间、Turn ID、工具事件时间和 Event ID。提交与状态查询的 Request ID 可点击查看完整请求。工具事件和 Event ID 直接展示，无需展开。查询失败会保留已取得的结果并显示重试或停止原因；会话返回 404 时显示「会话不可用」，不会把旧的执行状态当作仍在运行。

对话支持 Markdown 标题、列表、代码、引用、链接和表格；原始 HTML 仅显示为文本，不加载回复中的图片。任务标题、状态和 Session ID 合并在对话顶部，输入和产物集中在任务文件面板。当前实现通过轮询显示工具进度并自动取得完整回复，不提供逐字 SSE。

API 文档注明本例与 OpenAI Agents API 的兼容范围；下载的 OpenAPI 对应本例服务。

普通入口不需要 UI。省略开关或设置 `AGENTS_API_UI_ENABLED=false` 后，页面、静态资源、文档和 UI 配置路由都返回 404，业务 API 保持可用。

## 申请体验域名

在 FC 自定义镜像中，账号 ID 自动读取平台提供的 `FC_ACCOUNT_ID`，无需在函数环境变量中手填 `ALIBABA_CLOUD_ACCOUNT_ID`。临时凭据来自函数执行角色。

设置 `AGENTS_API_DOMAIN_ENABLED=true`，并为 Serving 配置具备下表权限的 FC 执行角色。在控制台中选择函数角色，使用 Serverless Devs 时将角色 ARN 填入 `props.role`。接口不接收客户端提交的 AK/SK、账号、地域或函数名。它只为当前 `EXAMPLE_NAME` 和 `SANDBOX_REGION` 申请域名。

保存部署后，打开 FC 函数详情，确认「函数角色」已绑定授权的执行角色，`EXAMPLE_NAME` 与「函数名称」完全一致。若函数名称自动加了后缀，例如 `qoder-workshop-1`，请保留 `-1`。不要填触发器网址前缀或其他函数的名称，以免绑定到错误的函数。

在 FC 函数详情的「触发器」中复制 HTTP 触发器的 **HTTPS 公网访问地址**。以下方式任选一种。

### 活动网页

仅限本次活动使用，支持杭州 Qoder 的免认证公网触发器。打开[活动域名申请页](https://event.serverless-sandbox.com/)，粘贴地址，点击 **「生成体验域名」**。成功后点击 **「打开体验页」**，也可点击 **「复制网址」** 保存链接。新加坡活动服务通过 HTTPS 接收该地址，并向你的函数代发申请请求。不要提交密钥或带签名的链接。

### 本机 cURL

将命令中的 `TRIGGER_URL` 替换为完整的 HTTPS 公网地址，去掉末尾的 `/`。示例使用无需认证的 HTTP 触发器，直接向你的函数发起请求。整行粘贴，只在末尾按一次回车。

**Windows（PowerShell 或 CMD）**

```powershell
curl.exe -sS -m 120 -X POST "TRIGGER_URL/v1/agents/preview-domain"
```

**Linux / macOS**

```bash
curl -sS -m 120 -X POST "TRIGGER_URL/v1/agents/preview-domain"
```

请求体可省略，也可传空 JSON 对象 `{}`。如需查看响应头，在申请前将 `-sS` 改为 `-i -sS`，记录 `x-fc-request-id` 和返回的错误码（如有）。

复制返回 JSON 中的完整 **`url`** 到浏览器打开。若申请超时或结果未确认，先在 FC「域名管理」核对绑定，再决定是否重试。

### 有效期和绑定

Serving 按 `fc3-domain` 的流程获取验证挑战，创建临时验证函数，申请 `*.fc.devsapp.net` 域名，删除验证函数并绑定当前 Serving。返回对象包含 `domain_name`、可打开的 `url`、`protocol`、`https_configured` 和 `validity`。签发接口不返回精确到期时间，因此 `expires_at` 为 `null`。

临时域名仅供测试，有效期为 **24 小时**。过期后可重新申请。域名不会自动续期，过期也不会删除你的 Serving。已有域名绑定到其他函数或路径时，接口返回 `domain_binding_conflict`，不会覆盖。[有效期说明](https://help.aliyun.com/en/functioncompute/the-temporary-domain-name-devsapp-net-provided-by-the-serverless-devs-community-has-been-changed-from-30-days-to-1-day) · [fc3-domain 实现](https://github.com/devsapp/fc3-domain/blob/48f49d18eb809959e63b29f7906f5d32761066bc/src/impl/custom_domain.ts)

自动域名流程只配置 HTTP，不会签发 TLS 证书。请按返回的 `protocol` 访问；如需 HTTPS，先为域名配置证书，或使用已有的 HTTPS 应用入口。

临时验证函数清理失败会返回 `domain_helper_cleanup_pending`，并列出待清理的函数。绑定失败返回 `domain_binding_pending` 和域名；先在控制台核对，再显式重试。验证服务 `serverless-devs-check` 可被其他 Serverless Devs 应用共用，不会被本接口删除。

## 域名申请权限

在 RAM 创建信任 `fc.aliyuncs.com` 的执行角色并授予下列权限。在 FC 的「配置 → 高级配置 → 权限 → 函数角色」选择该角色，部署后重新核对。部署者需有该角色 ARN 上的 `ram:PassRole` 权限。[创建、授权、绑定和撤权步骤](TRY-IMAGES.md#4-为模板查询和临时域名准备函数角色)

| 功能 | RAM Action | 杭州最小权限策略的资源范围 |
| --- | --- | --- |
| 确认目标函数 | `fc:GetFunction` | `functions/实际函数名` |
| 查询和创建验证服务 | `fc:GetService`、`fc:CreateService` | `serverless-devs-check` |
| 管理验证函数 | `fc:GetFunction`、`fc:CreateFunction`、`fc:DeleteFunction` | 该服务下的 `functions/domain*` |
| 创建和删除验证触发器 | `fc:CreateTrigger`、`fc:DeleteTrigger` | 上述验证函数的 `triggers/httpTrigger` |
| 查询和绑定域名 | `fc:GetCustomDomain`、`fc:CreateCustomDomain` | 该函数对应的完整体验域名 |
| 按模板名称创建会话 | `sandbox:ListTemplates` | `*`，仅按名称查询时需要，与域名签发无关 |

创建角色时选「云服务 → 函数计算/FC」，由 RAM 自动生成信任策略。手动设置专用角色的信任关系时，可[下载 FC 信任策略 JSON](https://agents-api-examples-hz-7b54e2.oss-cn-hangzhou.aliyuncs.com/qoder/20261224/qoder-role-trust.json)。如遇 `Role trust policy syntax error resource`，取消编辑并核对角色已信任 FC。下面的执行权限 JSON 保留 `Resource`，粘贴到 **「权限管理 → 权限策略 → 创建权限策略 → 脚本编辑」**，保存后在角色的「权限管理」中新增授权。

隔离活动账号使用默认函数名 `agents-api-demo` 时，可直接复制[默认名策略 JSON](https://agents-api-examples-hz-7b54e2.oss-cn-hangzhou.aliyuncs.com/qoder/20261224/qoder-role-demo.json)。账号位为 `*`，杭州业务函数名固定，不覆盖 `agents-api-demo-1`。共用账号或自定义名称请[下载指南](https://agents-api-examples-hz-7b54e2.oss-cn-hangzhou.aliyuncs.com/qoder/20261224/agents-api-guides.zip)，解压后用浏览器打开 `TRY-IMAGES.html` 第 4.2 节，粘贴角色 ARN 并填写函数名，在本地下载或复制专用策略。

手工使用[最小权限策略](https://agents-api-examples-hz-7b54e2.oss-cn-hangzhou.aliyuncs.com/qoder/20261224/qoder-role-minimal.json)时，替换全部 `REPLACE_ACCOUNT_ID` 和 `REPLACE_FUNCTION_NAME`。**修改函数名后同步修改 `EXAMPLE_NAME` 和策略中的函数、域名**。域名中的函数名用小写，且将下划线改为连字符。策略中的阿里云账号 ID 与环境变量 `SANDBOX_TEAM_ID` 分开填写。后者从 Sandbox「管理 Team」复制，必须与 API Key 和模板属于同一 Team。

[活动临时策略](https://agents-api-examples-hz-7b54e2.oss-cn-hangzhou.aliyuncs.com/qoder/20261224/qoder-role-workshop.json)允许读取杭州其他函数的配置并为其他符合条件的体验域名创建绑定。仅在隔离的活动账号中临时选用，结束后撤销授权。域名到期不会撤销权限。

## 本机运行与存储

在准备好部署指南的服务端配置后，也可以在本机运行同一 Serving：

```bash
pip install -r shared/serving/requirements.txt
AGENTS_API_UI_ENABLED=true python shared/serving/serve.py --port 8080
```

打开 `http://127.0.0.1:8080/ui`。本机 Serving 依然调用真实 Sandbox；模型代理地址必须是 Sandbox 可以访问的 HTTPS 地址，不能使用它访问不到的本机环回地址。需要本机申请域名时，另配置官方 RAM 默认凭据链和 `ALIBABA_CLOUD_ACCOUNT_ID`，目标 FC 函数必须已经存在。

当前会话数据库是各 Sandbox 内的 SQLite，文件也保存在该实例内，适合体验测试。实例释放后会话和文件消失。存储扩展方向分为两种：体验模式用 OSS 对象保存会话数据和文件，避免部署数据库；生产模式用 RDS 保存结构化会话数据。OSS 不作为数据库描述。当前这两种后端尚未接入，本例也不要求额外创建数据库。

停用体验时，可关闭两个环境开关；删除资源时先释放会话，再按真实域名在 FC 删除本例绑定，按部署指南删除 Serving 和自己创建的模板。关闭 UI、域名过期和删除 Sandbox 是三个不同操作。
