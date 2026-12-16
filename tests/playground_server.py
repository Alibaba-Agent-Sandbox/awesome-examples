"""Browser-test fixture: real HTTP/worker/storage, deterministic local agent, no cloud."""

import asyncio
import json
import os
import signal
import sys
import threading
import tempfile
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

import httpx

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "shared" / name) for name in ("serving", "sandbox")]
import index
import serve
import worker


async def model(agent, workspace, home, request, previous, remember, progress):
    remember(previous or "browser-native-fixture")
    progress("tool", "fixture_write", "running")
    if request["text"] == "wait for cancellation":
        await asyncio.sleep(60)
    elif request["text"] == "complete while hidden":
        await asyncio.sleep(3)
    else:
        await asyncio.sleep(0.2)
    if request["text"] == "fail this turn":
        raise worker.AgentFailure("fixture_failure")
    if request["text"] == "Write a report":
        assert (workspace / "inputs/data.csv").read_bytes() == b"units\n38\n"
        assert (workspace / "inputs/sales.csv").read_bytes() == b"day,units\n1,12\n2,19\n3,7\n"
    for name in request.get("output_paths", []):
        (workspace / "outputs" / name).write_bytes(b"browser-result\x00\xff")
    (workspace / "result.md").write_text("fixture result")
    progress("tool", "fixture_write", "completed")
    if request["text"] == "Markdown reply":
        return """## 分析结果

**总计：38**，请核对下面的表格。

| 日期 | 数量 |
| --- | --- |
| 1 | 12 |
| 2 | 26 |

- 已执行计算
- 已检查文件

```python
print(38)
```

> 这是测试结果。

[文档](https://example.com/guide) [bad](javascript:alert(1))
<img src=x onerror="window.injected=true">
<svg onload="window.injected=true"></svg>
![external](https://example.com/tracker.png)
<iframe src="https://example.com"></iframe>
""", {"input_tokens": 3}
    text = 'visible result after hidden task' if request["text"] == "complete while hidden" else 'local fixture result'
    return '<img src=x onerror="window.injected=true"> ' + text, {"input_tokens": 3}


class BrowserFixture:
    """Each created Sandbox gets a distinct real worker, SQLite store and file tree."""

    def __init__(self):
        self.stack = ExitStack()
        self.instances = {}
        env = {"SANDBOX_API_KEY": "tenant-key",
               "EXAMPLE_NAME": "example", "SANDBOX_TEAM_ID": "team", "SANDBOX_REGION": "cn-hangzhou",
               "SANDBOX_TEMPLATE_ID": "template", "MODEL_BASE_URL": "https://model.example",
               "MODEL_PROXY_URL": "https://serving.example", "MODEL_API_KEY": "model-key",
               "MODEL_NAME": "example-model", "AGENTS_API_UI_ENABLED": "true", "AGENT_ID": "codex"}
        self.stack.enter_context(patch.dict(os.environ, env, clear=True))
        cloud = Mock(create=self.create, connect=self.connect, kill=self.kill)
        self.stack.enter_context(patch.object(index, "cloud", return_value=cloud))
        self.stack.enter_context(patch.object(index.httpx, "request", side_effect=self.relay))
        self.stack.enter_context(patch.object(worker, "run_agent", side_effect=model))

    def create(self, **kwargs):
        number = len(self.instances) + 1
        sid = f"test-sandbox-{number}"
        directory = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        runtime = worker.Worker(directory)
        self.stack.callback(runtime.db.close)
        server = worker.ThreadingHTTPServer(("127.0.0.1", 0), worker.Handler)
        server.worker = runtime
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.stack.callback(server.server_close)
        self.stack.callback(server.shutdown)
        host = f"8080-{sid}.cn-hangzhou.e2b.fc.aliyuncs.com"
        sb = SimpleNamespace(sandbox_id=sid, traffic_access_token="traffic-" + sid,
                             get_host=lambda port: host, kill=lambda: self.kill(sid))
        self.instances[sid] = {"sb": sb, "host": host, "port": server.server_port, "deleted": False}
        return sb

    def connect(self, sid, **kwargs):
        item = self.instances.get(sid)
        if not item or item["deleted"]:
            raise index.ApiError(404, "sandbox_or_template_not_found")
        return item["sb"]

    def kill(self, sid, **kwargs):
        self.instances[sid]["deleted"] = True

    def relay(self, method, url, **options):
        parsed = urlsplit(url)
        item = next(i for i in self.instances.values() if i["host"] == parsed.netloc)
        assert options["headers"] == {"e2b-traffic-access-token": item["sb"].traffic_access_token}
        assert not options["follow_redirects"]
        local = url.replace("https://" + item["host"], f"http://127.0.0.1:{item['port']}")
        body = options["json"]
        req = Request(local, None if body is None else json.dumps(body).encode(), method=method)
        try:
            response = urlopen(req, timeout=options["timeout"])
        except HTTPError as exc:
            response = exc
        with response:
            return httpx.Response(response.status, content=response.read(), headers=dict(response.headers))


if __name__ == "__main__":
    fixture = BrowserFixture()
    server = serve.ThreadingHTTPServer(("127.0.0.1", 0), serve.Handler)
    signal.signal(signal.SIGTERM, lambda *_: threading.Thread(target=server.shutdown).start())
    print(json.dumps({"port": server.server_port}), flush=True)
    try:
        server.serve_forever()
    finally:
        server.server_close()
        fixture.stack.close()
