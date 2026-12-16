# Qoder Agents API

[English](README.en.md) · [HTTP API](../shared/API.md) · [OpenAPI](../shared/openapi.yaml)

把 Qoder 接到自己的后端：上传 CSV，连续两轮生成与更新报告，查询工具执行进度，下载 JSON、Markdown 和 SVG。沙箱内使用真实 Qoder 运行时，后续轮次续接同一个原生会话和工作区。

| 配置 | 本示例 |
| --- | --- |
| Agent ID | `qoder` |
| 固定原生版本 | CLI 1.1.89 / SDK 1.0.62 |
| 模型协议 | Qoder PAT 或 SAT |

每位部署者使用自己的 Qoder 凭据。在 Account → Integrations 创建个人 PAT，通过 Serving 的 `QODER_PAT` 环境变量配置；不写入代码、镜像或模板。也可以使用组织 Service Account Key 换取短期 SAT。

1. 按[部署指南](../shared/DEPLOY.md)构建本目录的 [Dockerfile](sandbox/Dockerfile)，在控制台创建二代 Sandbox 模板。
2. 填写本 Agent 的模型配置，使用本目录的 [s.yaml](s.yaml) 部署 FC。
3. 在仓库根目录设置 `AGENTS_API_URL`、`AGENTS_API_KEY` 后运行：

```bash
python3 shared/example.py
```

[完整客户端](../shared/example.py)会分别校验两天合计 31、三天合计 38，检查 JSON 字段、报告内容和 SVG，再释放会话。模型输出不确定；断言失败表示业务结果未通过，不能以轮次 `completed` 代替结果校验。

会话一次只运行一个轮次，单轮 180 秒，单会话最多 32 轮。文件与历史随 Sandbox 释放；调用方应先下载结果。当前使用轮询进度，不提供 SSE、steering 或人工审批流。入口由同一应用密钥保护，适合一个信任范围内的后端；不提供多租户权限隔离或账户级预算限流。[用法与限制](../shared/API.md) · [配置定制及清理](../shared/DEPLOY.md#定制和清理)

[原生产品文档](https://docs.qoder.com/cli/sdk/authentication) · [公共会话服务源码](../shared/serving/index.py) · [原生适配](../shared/sandbox/runners.py)

## 配置 Qoder

在部署终端读取自己的 PAT，再执行部署指南中的构建与部署：

```bash
read -rsp 'Qoder personal PAT: ' QODER_PAT; echo
export QODER_PAT
unset QODER_SERVICE_ACCOUNT_KEY
export MODEL_NAME='该账号可用模型列表中的实际 ID'
export AGENTS_API_UI_ENABLED=true
```

可用模型可通过官方 SDK 的 `getAvailableModels()` 查询；把返回的 `value` 填入 `MODEL_NAME`，`displayName` 仅用于展示。[查询模型列表](https://docs.qoder.com/cli/sdk/model-policy#runtime-operations)。

PAT 从 Serving 经受保护的 HTTPS worker 接口进入本会话 Sandbox，再通过进程标准输入交给官方 SDK 的 `accessToken()`。本例不把它写入工作区文件、命令参数或业务日志。它仍是长期个人凭据，Sandbox 中的原生运行时可以使用它；本例不把它描述为临时令牌，也不保证同一 Sandbox 内的代码无法读取它。仅运行自己信任的任务；到期或撤销后需更新 Serving 配置。PAT 自动化用量受 Qoder 账号限制。

如需长期凭据始终留在 Serving，清空 `QODER_PAT`，改为配置组织管理员提供的 `QODER_SERVICE_ACCOUNT_KEY`。Serving 用官方交换接口获取最长 240 秒的 SAT，原生 Qoder 通过宿主回调取得 SAT。两种凭据只能配置一种，不能同时填写。模型 ID 从该账号的模型列表取得，不假定所有账号支持相同别名。

浏览器只输入 `AGENTS_API_KEY`，不输入 PAT。[在线 UI、临时域名与本机启动](../shared/PLAYGROUND.md)。
