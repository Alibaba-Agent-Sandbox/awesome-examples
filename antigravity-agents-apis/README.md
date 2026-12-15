# Google Antigravity Agents API

[English](README.en.md) · [HTTP API](../shared/API.md) · [OpenAPI](../shared/openapi.yaml)

把 Google Antigravity 接到自己的后端：上传 CSV，连续两轮生成与更新报告，查询工具执行进度，下载 JSON、Markdown 和 SVG。通过官方 Python SDK 运行本地 Antigravity harness，持久化原生 conversation；不是调用 IDE 界面。

| 配置 | 本示例 |
| --- | --- |
| Agent ID | `antigravity` |
| 固定原生版本 | SDK 0.1.24 |
| 模型协议 | Gemini GenerateContent |
| `MODEL_BASE_URL` 示例 | `https://generativelanguage.googleapis.com`（不追加 `/v1`） |

模型服务必须支持 Gemini GenerateContent 的工具调用。真实模型 API Key 只配置在 FC；沙箱获得 240 秒临时代理令牌。

1. 按[部署指南](../shared/DEPLOY.md)构建本目录的 [Dockerfile](sandbox/Dockerfile)，在控制台创建二代 Sandbox 模板。
2. 填写本 Agent 的模型配置，使用本目录的 [s.yaml](s.yaml) 部署 FC。
3. 在仓库根目录设置 `AGENTS_API_URL`、`AGENTS_API_KEY` 后运行：

```bash
python3 shared/example.py
```

[完整客户端](../shared/example.py)会分别校验两天合计 31、三天合计 38，检查 JSON 字段、报告内容和 SVG，再释放会话。模型输出不确定；断言失败表示业务结果未通过，不能以轮次 `completed` 代替结果校验。

会话一次只运行一个轮次，单轮 180 秒，单会话最多 32 轮。文件与历史随 Sandbox 释放；调用方应先下载结果。当前使用轮询进度，不提供 SSE、steering 或人工审批流。入口由同一应用密钥保护，适合一个信任范围内的后端；不提供多租户权限隔离或账户级预算限流。[用法与限制](../shared/API.md) · [配置定制及清理](../shared/DEPLOY.md#定制和清理)

[原生产品文档](https://antigravity.google/docs/sdk/authentication/) · [公共会话服务源码](../shared/serving/index.py) · [原生适配](../shared/sandbox/runners.py)
