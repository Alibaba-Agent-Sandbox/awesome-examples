# Qoder Agents API 现场部署指南

打开活动页 [https://event.serverless-sandbox.com/#config](https://event.serverless-sandbox.com/#config)，边操作边填，第八步复制 JSON。请勿刷新。

[观看演示视频](https://event.serverless-sandbox.com/#video) · [下载环境变量 JSON](https://agents-api-examples-hz-7b54e2.oss-cn-hangzhou.aliyuncs.com/qoder/20261222/qoder-image-env.json) · 下方是填写示例，`MODEL_NAME` 以第一步的选择为准。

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

## 第一步　获取 Qoder 令牌并选择模型

登录 [Qoder 服务集成](https://qoder.com/account/integrations)，点击 **创建个人访问令牌**。复制创建时显示的完整令牌，供会话中的 Sandbox 使用。

![在个人访问令牌区域点击创建个人访问令牌](images/experience/qoder-pat.webp)

回到活动页，将令牌粘贴到 **个人访问令牌**（`QODER_PAT`）。点击 **授权并查询模型**，在下拉列表选择模型，页面自动填入 `MODEL_NAME`。查询时 PAT 经新加坡活动服务发给 Qoder，服务不保存令牌。

![点击授权并查询模型，然后在下拉列表选择模型](images/experience/event-models.png)

## 第二步　登录阿里云，选择 Team

[登录阿里云](https://account.aliyun.com/login/login.htm)。没有账号请先[注册](https://account.aliyun.com/register/register.htm)并完成[实名认证](https://help.aliyun.com/zh/account/real-name-authentication)。本次活动使用独立体验账号，地域统一选 **华东 1（杭州）**。

打开 [Sandbox 模板](https://console.aliyun.com/sandbox/cn-hangzhou/flash/sandbox-templates)，首次使用按提示开通服务。点击左侧「极速版」下的下拉框，选好本次使用的 Team。

![在极速版下拉框选择 Team，然后点击创建模板](images/experience/sandbox-entry.png)

---

## 第三步　创建 Sandbox 模板

点击 [创建模板](https://console.aliyun.com/sandbox/cn-hangzhou/flash/sandbox-templates/create)，选择 **自定义创建**。模板名称填 `qoder-agents-demo`，规格选 **2 核、4 GB 内存、15 GB 磁盘**。

回到活动页核对 **模板名称**（`SANDBOX_TEMPLATE_NAME`），如有改名，填实际模板名。

![选择自定义创建，填写模板名称并调整资源规格](images/experience/sandbox-form.png)

选 **自定义镜像 → 公网访问**，不勾选「配置用户名和密码」。将整行粘贴到「镜像地址」。

```text
fc-e2b-registry.cn-hangzhou.cr.aliyuncs.com/runtime-v2/qoder-agents-apis:v0.0.2
```

![选择公网访问并粘贴 Sandbox 镜像地址](images/experience/sandbox-mirror.png)

**模板构建配置 → 启动命令**

```bash
sudo -n systemctl start agent-api.service
```

**模板构建配置 → 就绪检查**

```bash
curl -fsS http://127.0.0.1:8080/health
```

在「高级配置」中开启 **使用平台默认公网出口**，其余保持默认。点击 **创建**，等待模板显示 **就绪**。

---

## 第四步　复制同一个 Team 的 ID 和 API Key

打开 [极速版 → Team 管理](https://console.aliyun.com/sandbox/cn-hangzhou/flash/teams)，找到第二步使用的 Team。**第一行是名称，第二行是 ID**。点击第二行右侧的复制图标。若图标没有显示，点一下 ID，再按一次 Tab 键。

回到活动页，将完整 ID 粘贴到 **Team ID**（`SANDBOX_TEAM_ID`）。

![在 Team 名称下方第二行复制完整 Team ID](images/experience/team-id-live.png)

打开 [极速版 → API Keys](https://console.aliyun.com/sandbox/cn-hangzhou/flash/sandbox-api-keys)，确认左侧选中同一个 Team。

- 已有可用的 Key，点击 **Access Key** 右侧的复制图标，即可复制完整值。
- 首次使用，点击 **创建 API Key**，描述填 `Qoder 体验`，过期时间选在活动结束后。来源 IP 和 VPC 均选「不限制」，点击 **创建**，复制完整值。

回到活动页，将完整 Key 粘贴到 **Sandbox API Key**（`SANDBOX_API_KEY`）。

![在 API Keys 页创建 API Key 或复制已有的 Access Key](images/experience/team-key-live.png)

---

## 第五步　在 RAM 创建权限策略和角色

**1．[权限管理 → 权限策略 → 创建权限策略](https://ram.console.aliyun.com/policies/create)**

[下载活动权限 JSON](https://agents-api-examples-hz-7b54e2.oss-cn-hangzhou.aliyuncs.com/qoder/20261224/qoder-role-event.json)，用文本编辑器全选复制。在 **脚本编辑** 中替换全部内容，点「确定」，策略名称填 `QoderEventPolicy`，再点「确定」。

这份 JSON 只粘贴到权限策略。它允许创建和删除账号内的函数与触发器，仅用于独立体验账号。

![切换到脚本编辑，粘贴活动权限 JSON 后点确定](images/experience/ram-policy.png)

**2．[身份管理 → 角色 → 创建角色](https://ram.console.aliyun.com/roles/create)**

信任主体类型选 **云服务**，在「信任主体名称」中搜索 `fc`，选择 **函数计算 / FC**（`fc.aliyuncs.com`）。点「确定」，角色名称填 `QoderEventRole`，再点「确定」。信任策略由控制台自动生成。

**重做实验时**，如果已删除原角色，请用新名字创建角色，后续授权和 FC 配置都选这个新角色。

![选择云服务，搜索 fc 并选中函数计算 / FC](images/experience/ram-create.png)

---

## 第六步　把权限策略授予角色

打开 [身份管理 → 角色](https://ram.console.aliyun.com/roles)，搜索 `QoderEventRole`，点击该行右侧的 **新增授权**。

![搜索 QoderEventRole 并在角色行点击新增授权](images/experience/ram-roles.png)

资源范围选 **账号级别**。在「权限策略」选择 **自定义策略**，搜索并勾选 `QoderEventPolicy`，点击 **确认新增授权**。图中策略已授权，因此显示为灰色。

![选择自定义策略并勾选 QoderEventPolicy](images/experience/ram-grant.png)

返回 [角色列表](https://ram.console.aliyun.com/roles)，点击 `QoderEventRole`。在 **权限管理** 看到 `QoderEventPolicy` 即已授权。

![在角色的权限管理中核对已授权的自定义策略](images/experience/ram-confirm.png)

---

## 第七步　创建 FC Web 函数

打开杭州 [函数计算 → 创建 Web 函数](https://fcnext.console.aliyun.com/cn-hangzhou/functions/create?type=web)，按下表填写。

| 配置项 | 填写或选择 |
| --- | --- |
| 函数名称 | `agents-api-demo`，自定义时用字母开头，最长 63 个字符 |
| 实例规格 | 弹性实例，1 vCPU、1 GB 内存、512 MB 磁盘 |
| 弹性配置 | 最小实例数 **0**，单实例并发度 **20** |
| 运行环境 | 自定义镜像 → **使用自定义仓库中的镜像**（最后一项） |
| 启动命令 / 监听端口 / 执行超时 | 默认模式 / **8080** / **120 秒** |

回到活动页核对 **函数名称**（`EXAMPLE_NAME`）。若 FC 中改名或多了后缀，请同步修改。

![选择自定义镜像，再点右侧最后一项使用自定义仓库中的镜像](images/experience/fc-runtime.png)

在 **容器镜像** 输入框粘贴下方完整地址。

```text
cap-demo-public-registry.cn-hangzhou.cr.aliyuncs.com/cap-app/qoder:agents-api-serving-20261216-guides-v1
```

**高级配置 → 权限 → 函数角色** 选 `QoderEventRole`。在「网络」开启 **允许默认网卡访问公网**。

![在高级配置中展开权限并选择函数角色](images/experience/fc-role-live.png)

## 第八步　把填好的环境变量粘贴到 FC

回到活动页，保留 **开启体验页** 和 **允许申请域名** 两项勾选，点击 **复制环境变量 JSON**。

![核对开关并复制完整 JSON](images/experience/event-copy.png)

展开 **高级配置 → 更多配置 → 环境变量**。选 **使用 JSON 格式编辑**，全选替换 `{}`，点 **格式化 → 创建**。

![选择使用 JSON 格式编辑，粘贴环境变量后点格式化](images/experience/fc-json.png)

---

## 第九步　复制 HTTP 触发器公网地址

打开 [函数列表](https://fcnext.console.aliyun.com/cn-hangzhou/functions)，点击刚创建的函数名，进入 **触发器 → defaultTrigger → 编辑**。使用默认函数名可[直达触发器](https://fcnext.console.aliyun.com/cn-hangzhou/functions/agents-api-demo?tab=detail&section=triggers)。版本选 `LATEST`，勾选全部请求方法。

关闭「禁用公网访问 URL」，认证方式选 **无需认证**，CORS 选「禁用」。仅向现场参与者分享网址。

复制自己函数的 **公网访问地址**（`https://…cn-hangzhou.fcapp.run`），点 **确定**。图中网址仅作示例。

![复制公网访问地址并选择无需认证](images/experience/fc-trigger-live.png)

## 第十步　打开体验页并运行示例

回到活动页，点击 [申请体验域名](https://event.serverless-sandbox.com/#domain)，原样粘贴公网地址。点击 **生成体验域名 → 打开体验页**。域名有效期 **24 小时**。

![在活动页面粘贴 HTTP 触发器公网地址](images/experience/event-issue.png)

1. 点击 **试试：分析销售数据**，再点 **发送**。首条消息会自动启动 Sandbox。
2. 等待任务完成，下载 `summary.json`，核对合计 **38**、天数 **3**。
3. 保存结果后点 **释放**。活动结束后，删除本次的[域名绑定](https://fcnext.console.aliyun.com/cn-hangzhou/custom-domains)、[函数](https://fcnext.console.aliyun.com/cn-hangzhou/functions)和[模板](https://console.aliyun.com/sandbox/cn-hangzhou/flash/sandbox-templates)，解除[活动角色](https://ram.console.aliyun.com/roles)的授权。
