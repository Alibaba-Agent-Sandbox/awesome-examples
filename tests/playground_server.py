"""Browser-test fixture: real HTTP/worker/storage, deterministic local agent, no cloud."""

import asyncio
import json
import os
import signal
import sys
import threading
from pathlib import Path
from unittest.mock import patch

from test_sessions import SessionTests

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "shared/serving"))
import serve
import worker


async def model(agent, workspace, home, request, previous, remember, progress):
    remember(previous or "browser-native-fixture")
    progress("tool", "fixture_write", "running")
    if request["text"] == "wait for cancellation":
        await asyncio.sleep(60)
    else:
        await asyncio.sleep(0.2)
    if request["text"] == "fail this turn":
        raise worker.AgentFailure("fixture_failure")
    for name in request.get("output_paths", []):
        (workspace / "outputs" / name).write_bytes(b"browser-result\x00\xff")
    (workspace / "result.md").write_text("fixture result")
    progress("tool", "fixture_write", "completed")
    return '<img src=x onerror="window.injected=true"> local fixture result', {"input_tokens": 3}


if __name__ == "__main__":
    os.environ["AGENTS_API_UI_ENABLED"] = "true"
    os.environ["AGENT_ID"] = "codex"
    fixture = SessionTests()
    fixture.setUp()
    fixture.enter(patch.object(worker, "run_agent", side_effect=model))
    server = serve.ThreadingHTTPServer(("127.0.0.1", 0), serve.Handler)
    signal.signal(signal.SIGTERM, lambda *_: threading.Thread(target=server.shutdown).start())
    print(json.dumps({"port": server.server_port}), flush=True)
    try:
        server.serve_forever()
    finally:
        server.server_close()
        fixture.doCleanups()
