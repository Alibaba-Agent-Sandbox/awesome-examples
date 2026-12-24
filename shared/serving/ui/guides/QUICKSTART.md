# Qoder Agents API 现场部署指南

**[先下载环境变量 JSON](https://agents-api-examples-hz-7b54e2.oss-cn-hangzhou.aliyuncs.com/qoder/20261222/qoder-image-env.json)**，用本地纯文本编辑器打开。接下来都在这份文件里填写环境变量。

每拿到一个值，就替换对应字段右侧双引号里的内容。保留引号和逗号，第六步再整份粘贴到 FC。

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

## 第一步　获取 Qoder 个人访问令牌

登录 [Qoder 服务集成](https://qoder.com/account/integrations)，点击 **创建个人访问令牌**。复制自己的完整令牌，供会话中的 Sandbox 使用。

**填入本地 JSON**　找到 `QODER_PAT`，将 `REPLACE_YOUR_QODER_PAT` 替换为刚复制的令牌。

![在个人访问令牌区域点击创建个人访问令牌](images/experience/qoder-pat.webp)

## 第二步　创建 Sandbox 模板

[登录阿里云](https://account.aliyun.com/login/login.htm)。没有账号请先[注册](https://account.aliyun.com/register/register.htm)并完成[实名认证](https://help.aliyun.com/zh/account/real-name-authentication)。本次活动使用独立体验账号，地域统一选 **华东 1（杭州）**。

打开 [Sandbox 模板](https://console.aliyun.com/sandbox/cn-hangzhou/flash/sandbox-templates)，首次使用按提示开通服务。选好 Team，点击 **创建模板 → 自定义创建**。

模板名称填 `qoder-agents-demo`，规格选 **2 核、4 GB 内存、15 GB 磁盘**。

**核对本地 JSON**　`SANDBOX_TEMPLATE_NAME` 已填 `qoder-agents-demo`。如有改名，填实际模板名。

选 **自定义镜像 → 公网访问**，不勾选「配置用户名和密码」。将整行粘贴到「镜像地址」。

```text
fc-e2b-registry.cn-hangzhou.cr.aliyuncs.com/runtime-v2/qoder-agents-apis:v0.0.2
```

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

## 第三步　复制同一个 Team 的 ID 和 API Key

在 [Sandbox 控制台](https://console.aliyun.com/sandbox/cn-hangzhou/flash/sandbox-templates) 左侧展开「极速版」的 Team 下拉框，点击 **管理 Team**。

![点击管理 Team](images/experience/team-menu.png)

**Team ID**　找到创建模板时选的 Team，复制 **名称下方第二行的 ID**。

**填入本地 JSON**　找到 `SANDBOX_TEAM_ID`，将 `REPLACE_TEAM_ID` 替换为刚复制的 ID。

![点击名称下方 ID 右侧的复制图标](images/experience/team-id.png)

**API Key**　选回同一 Team，打开 **API Keys**，点 **Access Key** 旁的复制图标。

没有可用的 Key 时，点 **创建 API Key**，描述填 `Qoder 体验`，过期时间选活动结束后。

创建时，来源 IP 和 VPC 均选「不限制」，点击 **创建** 并复制完整值。

**填入本地 JSON**　找到 `SANDBOX_API_KEY`，将 `REPLACE_TEAM_API_KEY` 替换为完整的 Key。

![点击 Access Key 右侧的复制图标](images/experience/team-key.png)

## 第四步　创建函数角色

**[下载活动权限 JSON](https://agents-api-examples-hz-7b54e2.oss-cn-hangzhou.aliyuncs.com/qoder/20261224/qoder-role-event.json)**，在新窗口打开并全选复制。**这份文件只用于 RAM，无需填入环境变量。**

函数改名也可使用同一份权限。它可创建和删除账号内的函数与触发器，仅用于独立活动账号。

1. 打开 [RAM 控制台](https://ram.console.aliyun.com/)，进入 **权限管理 → 权限策略 → 创建权限策略 → 脚本编辑**。全选替换为刚复制的 JSON，点「确定」，策略名填 `QoderEventPolicy`，再点「确定」。
2. 进入 **身份管理 → 角色 → 创建角色**。信任主体类型选 **云服务**，名称选 **函数计算/FC**，点「确定」。角色名称填 `QoderEventRole`，点「确定」。信任策略自动生成，无需编辑。
3. 在角色详情中点击 **权限管理 → 新增授权**。选「账号级别」，在「自定义策略」中搜索并勾选 `QoderEventPolicy`，点击 **确认新增授权**。

---

## 第五步　创建 FC Web 函数

打开 [杭州函数计算控制台](https://fcnext.console.aliyun.com/cn-hangzhou/functions)，点击 **创建函数 → Web 函数 → 创建 Web 函数**。

| 配置项 | 填写或选择 |
| --- | --- |
| 函数名称 | `agents-api-demo`，自定义时用字母开头，最长 63 个字符 |
| 实例规格 | 弹性实例，1 vCPU、1 GB 内存、512 MB 磁盘 |
| 弹性配置 | 最小实例数 **0**，单实例并发度 **20** |
| 运行环境 | 自定义镜像 → 使用 ACR 中的镜像 |
| 启动命令 / 监听端口 / 执行超时 | 默认模式 / **8080** / **120 秒** |

**核对本地 JSON**　`EXAMPLE_NAME` 已填 `agents-api-demo`。若与页面顶部「函数名称」不同，复制实际函数名（含自动添加的后缀），替换 `EXAMPLE_NAME` 的值。

在 **容器镜像** 输入框直接粘贴整行地址。

```text
cap-demo-public-registry.cn-hangzhou.cr.aliyuncs.com/cap-app/qoder:agents-api-serving-20261216-guides-v1
```

展开 **高级配置 → 权限 → 函数角色**，选择 `QoderEventRole`。在网络配置中开启 **允许默认网卡访问公网**。

![在高级配置中展开权限并选择函数角色](images/experience/fc-role.png)

## 第六步　把填好的环境变量粘贴到 FC

1. 回到开头下载的 **环境变量文件**。搜索 `REPLACE_`，确认没有剩余占位符。
2. 在编辑器中全选复制整份 JSON，包含开头的 `{` 和结尾的 `}`。
3. 回到 FC 创建页，展开 **高级配置 → 更多配置 → 环境变量 → 使用 JSON 格式编辑**。
4. 粘贴刚复制的内容，点击 **格式化**。确认 `EXAMPLE_NAME` 和函数名称相同，点击 **创建**。

---

## 第七步　复制 HTTP 触发器公网地址

在函数详情页打开 **触发器 → defaultTrigger → 编辑**。版本选 `LATEST`，勾选全部请求方法。

关闭「禁用公网访问 URL」，认证方式选 **无需认证**，CORS 选「禁用」。仅向现场参与者分享网址。

复制 **公网访问地址** 中以 `https://` 开头、以 `.cn-hangzhou.fcapp.run` 结尾的完整网址，再点 **确定**。

![复制公网访问地址并选择无需认证](images/experience/fc-http-trigger.png)

## 第八步　打开体验页并运行示例

打开 [活动域名申请页](https://event.serverless-sandbox.com/)，原样粘贴公网地址。点击 **生成体验域名 → 打开体验页**。域名有效期 **24 小时**。

![在活动页面粘贴 HTTP 触发器公网地址](images/experience/event-domain.png)

1. 点击 **试试：分析销售数据**，再点 **发送**。首条消息会自动启动 Sandbox。
2. 等待任务完成，下载 `summary.json`，核对合计 **38**、天数 **3**。
3. 保存结果后点击 **释放**。活动结束后，删除本次创建的域名绑定、函数和模板，解除活动角色的授权。
