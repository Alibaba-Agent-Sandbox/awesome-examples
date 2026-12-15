"""Upload sales data, use two native turns, verify three outputs, and release the Sandbox."""

import base64
import json
import os
from pathlib import Path
import re
import sys
import time
import urllib.error
import urllib.request
import uuid
import xml.etree.ElementTree as ET


BASE = os.environ["AGENTS_API_URL"].rstrip("/") + "/v1/agents/sessions"
KEY = os.environ["AGENTS_API_KEY"]


def call(method, url, value=None, *, key=None, binary=False):
    headers = {"Authorization": "Bearer " + KEY, "Content-Type": "application/json"}
    if key:
        headers["Idempotency-Key"] = key
    request = urllib.request.Request(url, None if value is None else json.dumps(value).encode(),
                                     headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            content = response.read()
            return content if binary else json.loads(content)
    except urllib.error.HTTPError as error:
        raise RuntimeError(f"HTTP {error.code}: {error.read(4096).decode(errors='replace')}") from None


def run_turn(session, text):
    turn = call("POST", session + "/events", {"events": [{"type": "agent.session.input.message",
        "input": [{"role": "user", "content": [{"type": "input_text", "text": text}]}],
        "output_paths": ["summary.json", "report.md", "chart.svg"]}]}, key=uuid.uuid4().hex)
    path = session + "/turns/" + turn["id"]
    deadline, cursor = time.monotonic() + 240, None
    while turn["status"] == "in_progress":
        query = "?order=asc&limit=100" + ("&after=" + cursor if cursor else "")
        progress = call("GET", path + "/events" + query)
        for event in progress["data"]:
            print(event["name"], event["status"])
        cursor = progress["last_id"] or cursor
        if time.monotonic() > deadline:
            raise TimeoutError("Turn deadline reached; the finally block releases this session.")
        time.sleep(2)
        turn = call("GET", path)
    if turn["status"] != "completed":
        raise RuntimeError(f"Turn {turn['status']}: {turn['error']}")
    print(turn["output_text"])
    return turn


def main():
    session = None
    try:
        created = call("POST", BASE, {"metadata": {"task": "sales-report"}})
        session = BASE + "/" + created["id"]
        print("Session:", created["id"])
        for units in ((12, 19), (12, 19, 7)):
            csv = "day,units\n" + "".join(f"{day},{count}\n" for day, count in enumerate(units, 1))
            call("POST", session + "/files", {"path": "sales.csv", "content_base64": base64.b64encode(csv.encode()).decode()})
            turn = run_turn(session,
                "Read inputs/sales.csv. Use Python to independently add all units. "
                "Write outputs/summary.json with exactly the integer fields total and days; "
                "outputs/report.md with the total; and outputs/chart.svg containing a bar chart "
                "and a visible text element with the decimal total. "
                "Update the existing files if present. Execute the calculation; do not estimate. "
                "Reply briefly when all three files have been written.")
            artifacts = call("GET", session + "/artifacts?limit=100")["data"]
            current = {a["path"]: a for a in artifacts if a["turn_id"] == turn["id"]}
            output = Path("agent-results")
            output.mkdir(exist_ok=True)
            values = {}
            for name in ("summary.json", "report.md", "chart.svg"):
                artifact = current["outputs/" + name]
                content = call("GET", session + "/artifacts/" + artifact["id"] + "/content", binary=True)
                assert len(content) == artifact["size_bytes"]
                values[name] = content
                (output / name).write_bytes(content)
            expected = sum(units)
            assert json.loads(values["summary.json"]) == {"total": expected, "days": len(units)}
            assert re.search(rf"\b{expected}\b", values["report.md"].decode())
            chart = ET.fromstring(values["chart.svg"])
            assert chart.tag.rsplit("}", 1)[-1] == "svg"
            assert str(expected) in "".join(chart.itertext())
            print(f"Verified {len(units)} days, total {expected}; files in {output}")
    finally:
        if session:
            try:
                call("DELETE", session)
                print("Session released.")
            except Exception as error:
                print(f"Cleanup failed for {session}: {error}", file=sys.stderr)
                raise


if __name__ == "__main__":
    main()
