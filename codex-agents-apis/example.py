"""Run two turns and download their final report using the public HTTP API."""

import json
import os
import re
import sys
import time
from urllib.request import Request, urlopen
from uuid import uuid4


FIRST_MESSAGE = (
    "新建 sales.json，保存第一、二天的销量 [12, 19]。用 Python 读取它并计算总数，"
    "把每日销量和总数写入当前目录 result.md。报告最后单独一行写「合计：数字 本」，不要加引号。"
)
SECOND_MESSAGE = (
    "用 Python 读取刚才的 sales.json，保留前两天的数据，将第三天的销量设为 7。"
    "保存这三天的数据，用 sum 重新计算并更新 result.md，最后一行仍写「合计：数字 本」。"
)


def call(method, path, body=None, *, key=None, file=False):
    headers = {"Authorization": "Bearer " + os.environ["AGENTS_API_KEY"]}
    if key:
        headers["Idempotency-Key"] = key
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    request = Request(os.environ["AGENTS_API_URL"].rstrip("/") + path,
                      data=data, headers=headers, method=method)
    with urlopen(request, timeout=110) as response:
        value = response.read()
    return value if file or not value else json.loads(value)


def run_turn(session, text):
    body = {"events": [{"type": "agent.session.input.message", "input": [
        {"role": "user", "content": [{"type": "input_text", "text": text}]}
    ]}]}
    turn = call("POST", session + "/events", body, key=uuid4().hex)
    path = session + "/turns/" + turn["id"]
    deadline = time.monotonic() + 210
    while turn["status"] == "in_progress" and time.monotonic() < deadline:
        time.sleep(2)
        turn = call("GET", path)
    if turn["status"] != "completed":
        raise RuntimeError(f"Turn {turn['id']} ended with {turn.get('error') or turn['status']}")
    print(turn["output_text"], flush=True)
    return turn["id"]


def main():
    root = "/v1/agents/sessions"
    session = root + "/" + call("POST", root, {"agent_id": "codex"})["id"]
    print("会话", session, flush=True)
    try:
        run_turn(session, FIRST_MESSAGE)
        turn = run_turn(session, SECOND_MESSAGE)
        artifacts = call("GET", session + "/artifacts")["data"]
        artifact = next(a for a in artifacts if a["turn_id"] == turn)
        report = call("GET", session + "/artifacts/" + artifact["id"] + "/content", file=True)
        print("\n下载的 result.md", flush=True)
        sys.stdout.buffer.write(report + b"\n")
        if not re.search(r"^合计[：:]\s*38\s*本\s*\Z", report.decode(), re.MULTILINE):
            raise ValueError("下载的报告未包含预期的最终合计 38 本")
    finally:
        call("DELETE", session)


if __name__ == "__main__":
    main()
