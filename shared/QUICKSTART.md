# Agents API：Qoder 部署步骤

## 第一步：准备账号与凭据

1. 向管理员取得杭州 Sandbox、FC 的部署权限、私有镜像拉取权限，以及[完整指南第 4 节](TRY-IMAGES.md#4-为模板查询和临时域名准备函数角色)所需的函数执行角色 ARN。
2. 打开 [Sandbox 控制台](https://console.aliyun.com/sandbox/cn-hangzhou/flash/sandbox-templates)，选择「华东 1（杭州）」。
3. 左侧 Team 下拉框 →「管理 Team」→ 复制目标 Team 名称下方的完整 ID。
4. 选中同一 Team →「API Keys」→ 点击有效 Key 旁的复制按钮，保存完整 Key。
5. 打开 [Qoder 服务集成](https://qoder.com/account/integrations) →「个人访问令牌」→「创建个人访问令牌」→ 设置权限、有效期 → 创建并立即复制完整 PAT。
6. 向镜像提供者取得私有仓库的拉取用户名和密码。

![Qoder：服务集成 → 创建个人访问令牌](images/experience/qoder-pat.webp)

## 第二步：创建 Sandbox 模板

1. 在 [Sandbox 模板列表](https://console.aliyun.com/sandbox/cn-hangzhou/flash/sandbox-templates)点击「创建模板」→「自定义创建」。
2. 按下表填写。

| 配置项 | 填写值 |
| --- | --- |
| 模板名称 | `qoder-agents-demo` |
| vCPU / 内存 / 磁盘 | `2 核` / `4 GB` / `15 GB` |
| 沙箱镜像来源 | 自定义镜像 |
| 访问类型 | 公网访问 |
| 镜像地址 | 复制下方 Sandbox 镜像 |
| 配置用户名和密码 | 勾选，填写镜像提供者给出的拉取凭据 |
| 启动命令 | 留空 |
| 就绪检查 | `curl -fsS http://127.0.0.1:8080/health` |
| 日志 | 暂不配置 |
| 允许访问 VPC / 仅允许指定 VPC 访问 | 均关闭 |
| 使用平台默认公网出口 | 开启 |
| 默认安装存储客户端 | 开启 |

```text
registry.cn-hangzhou.aliyuncs.com/serverless-sandbox-test/qoder:agents-api-preview-20261216-b6e750b
```

3. 点击「创建」，等待状态变为「就绪」。无需手动创建沙箱实例。

## 第三步：创建 FC Web 函数

1. 打开 [FC 函数列表](https://fcnext.console.aliyun.com/cn-hangzhou/functions) →「创建函数」→「Web 函数」。
2. 按下表填写。

| 配置项 | 填写值 |
| --- | --- |
| 地域 / 函数名称 | 杭州 / `agents-api-demo` |
| 实例类型 | 弹性实例 |
| vCPU / 内存 / 磁盘 | `1 vCPU` / `1 GB` / `512 MB` |
| 最小实例数 / 单实例并发度 | `0` / `20` |
| 运行环境 | 自定义镜像 → 使用 ACR 中的镜像 |
| 容器镜像 | 直接粘贴下方 Serving 镜像 |
| 启动命令 | 选择「默认模式」，不填命令 |
| 监听端口 / 执行超时 | `8080` / `120` 秒 |
| 函数角色 | 粘贴第一步准备的完整角色 ARN，按 Enter |
| 允许访问 VPC | 关闭 |
| 允许默认网卡访问公网 | 开启 |
| NAS / OSS 挂载、日志、链路追踪、亲和性、延迟释放 | 均关闭 |

```text
registry.cn-hangzhou.aliyuncs.com/serverless-sandbox-test/qoder:agents-api-serving-20261216-guides-v1
```

## 第四步：填写环境变量并创建函数

1. 展开「更多配置」→「环境变量」→「使用 JSON 格式编辑」。
2. 粘贴下方 JSON，替换三处 `REPLACE_...`。修改过模板名或函数名时，同步修改对应名称。确认账号支持下列模型 ID；需要更换时按[完整指南第 2.4 节](TRY-IMAGES.md#24-获取-qoder-pat-和模型-id)查询并填写模型的 `value`。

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

3. 点击「创建」。

## 第五步：配置触发器并取得网页地址

1. 函数详情 →「触发器」→ 编辑 `defaultTrigger`。
2. 版本保留 `LATEST`，方法保留全部七项；关闭「禁用公网访问 URL」；认证选择「无需认证」；禁用 CORS；保存。
3. 仅向体验人员分享入口，复制 HTTPS 公网访问地址，在 Bash、macOS 终端或 WSL 执行：

```bash
export AGENTS_API_URL='https://替换为函数实际公网地址'
curl --fail-with-body --silent --show-error "$AGENTS_API_URL/ui/config"
curl --fail-with-body --silent --show-error --max-time 120 \
  -X POST "$AGENTS_API_URL/v1/agents/preview-domain" \
  -H 'Content-Type: application/json' --data '{}'
```

4. 复制第二条请求返回的完整 `url` 到浏览器打开，保留返回的 `http://`。请求超时时，先到 FC「域名管理」核对绑定。

## 第六步：发送第一轮任务

1. 进入「在线体验」，确认「已连接」，点击「试试：分析销售数据」。
2. 在「保存产物」填写 `summary.json, report.md, chart.svg`。
3. 在任务框粘贴下方内容，点击「发送」。

```text
读取 inputs/sales.csv，用 Python 计算 units 的合计。
写入 outputs/summary.json，包含 total 和 days 两个整数字段；
写入 outputs/report.md，说明计算过程与合计；
写入 outputs/chart.svg，生成包含合计文字的柱状图。
实际执行代码并保存三个文件，最终用 Markdown 表格展示结果。
```

4. 等待完成，点击右侧三个产物下载；打开 JSON，核对 `total=38`、`days=3`；打开报告和图表，核对合计 `38`。

## 第七步：继续第二轮任务

1. 保持当前会话和「保存产物」，粘贴下方内容，点击「发送」。

```text
继续使用当前工作区。在 inputs/sales.csv 中新增第 4 天，units 为 5，
重新执行 Python 计算，更新 outputs/summary.json、outputs/report.md
和 outputs/chart.svg。summary.json 保留 total 和 days 两个整数字段。
最终用 Markdown 表格比较修改前后的结果。
```

2. 下载最新三个产物，核对 JSON 的 `total=43`、`days=4`，报告与图表合计为 `43`。
3. 进入「最佳实践」，下载完整指南、深入分析或本步骤文档。

## 第八步：保存结果并释放资源

1. 下载需要保留的全部文件。
2. 对每个体验会话点击「释放」并确认；到 Sandbox 控制台确认相应实例已释放。
3. 在 FC「域名管理」删除本次域名绑定；删除本次专用触发器和函数。
4. 在 Sandbox 控制台删除本次专用模板。
5. 本次专用角色、策略和 PAT 不再使用时，由其管理员撤销；保留仍被其他应用使用的资源。
