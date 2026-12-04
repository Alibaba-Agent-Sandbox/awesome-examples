"""Exercise the deployed HTTP API. Requires AGENTS_API_URL and AGENTS_API_KEY.

Creates a billable Sandbox session, invokes the configured model, and deletes the session.
Prints one JSON record per HTTP exchange. Session/resource IDs are replaced with stable labels.
"""

import json
import os
import time
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen
from uuid import uuid4


ROOT = "/v1/agents/sessions"
FIRST = ("Use Python to add 12 and 19. Write just the decimal sum followed by one newline "
         "to result.md in the current directory. Reply briefly.")
SECOND = ("Read the existing result.md with Python. Append the sum of its first line and 7, "
          "as a decimal number followed by one newline. Keep the first line. Reply briefly.")


def message(text):
    return {"events": [{"type": "agent.session.input.message", "input": [
        {"type": "message", "role": "user", "content": [{"type": "input_text", "text": text}]}
    ]}]}


class Probe:
    def __init__(self):
        self.base = os.environ["AGENTS_API_URL"].rstrip("/")
        self.key = os.environ["AGENTS_API_KEY"]
        self.labels = {}

    def label(self, value):
        if isinstance(value, dict):
            if value.get("object") == "agent.session":
                self.labels[value["id"]] = "SESSION"
                self.labels[value["environment"]["id"]] = "ENVIRONMENT"
            for v in value.values():
                self.label(v)
        elif isinstance(value, list):
            for v in value:
                self.label(v)
        elif isinstance(value, str) and value.startswith(("turn_", "msg_", "art_")) and len(value.split("_", 1)[1]) == 32:
            self.labels.setdefault(value, value.split("_", 1)[0].upper() + "_" + str(1 + sum(
                i.startswith(value.split("_", 1)[0] + "_") for i in self.labels)))

    def call(self, step, method, path, expected, body=None, *, key=None, anonymous=False, binary=False):
        headers = {"OpenAI-Beta": "agents=v1"}
        if not anonymous:
            headers["Authorization"] = "Bearer " + self.key
        if key:
            headers["Idempotency-Key"] = key
        payload = None
        if body is not None:
            payload = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        req = Request(self.base + path, data=payload, headers=headers, method=method)
        try:
            response = urlopen(req, timeout=115)
        except HTTPError as e:
            response = e
        with response:
            raw = response.read()
            mime = response.headers.get_content_type()
            status = response.status
        if binary and status == 200:
            value = raw
            view = {"content_type": mime, "utf8": raw.decode(), "bytes": len(raw)}
        else:
            view = value = json.loads(raw)
        self.label(view)
        record = json.dumps({"step": step, "method": method, "path": path, "request": body,
                             "http": status, "response": view}, ensure_ascii=False)
        for ident in sorted(self.labels, key=len, reverse=True):
            record = record.replace(ident, self.labels[ident])
        print(record, flush=True)
        if status != expected:
            raise RuntimeError(f"{step}: HTTP {status}, expected {expected}")
        if binary and mime != "application/octet-stream":
            raise ValueError(f"{step}: unexpected content type {mime}")
        return value

    def wait(self, session, turn_id, target):
        deadline = time.monotonic() + 210
        while time.monotonic() < deadline:
            result = self.call("poll turn", "GET", session + "/turns/" + turn_id, 200)
            if result["status"] == target:
                return result
            if result["status"] != "in_progress":
                raise ValueError(f"Expected {target}, received {result['status']}: {result['error']}")
            time.sleep(2)
        raise TimeoutError("Turn did not reach " + target)

    def run(self):
        self.call("authentication", "POST", ROOT, 401, {}, anonymous=True)
        self.call("unsupported stream", "POST", ROOT, 400, {"stream": True})
        created = self.call("create with initial input", "POST", ROOT, 201,
                            {"agent_id": "codex", "metadata": {"run": "e2e"}, "input": FIRST})
        session = ROOT + "/" + created["id"]
        try:
            self.exercise(session)
        finally:
            deleted = self.call("delete session", "DELETE", session, 200)
            assert deleted == {"object": "agent.session.deleted", "id": created["id"], "deleted": True}
        self.call("read after session deletion", "GET", session, 404)

    def exercise(self, session):
        info = self.call("get session", "GET", session, 200)
        assert info["metadata"] == {"run": "e2e"}
        updated = self.call("replace metadata", "POST", session, 200, {"metadata": {"purpose": "sales"}})
        assert updated["metadata"] == {"purpose": "sales"}
        turns = self.call("initial turn", "GET", session + "/turns", 200)
        first = turns["data"][0]["id"]
        result1 = self.wait(session, first, "completed")
        assert result1["session_id"] == info["id"] and result1["output_text"]
        first_art = self.call("list first artifact", "GET", session + "/artifacts", 200)["data"][0]
        assert first_art["turn_id"] == first and first_art["size_bytes"] == 3
        key = uuid4().hex
        submitted = self.call("continue session", "POST", session + "/events", 202, message(SECOND), key=key)
        second = submitted["id"]
        replay = self.call("replay the request", "POST", session + "/events", 202, message(SECOND), key=key)
        assert replay["id"] == second
        self.call("reject different input for same key", "POST", session + "/events", 409,
                  message("different"), key=key)
        result2 = self.wait(session, second, "completed")
        assert result2["output_text"] and first != second
        page1 = self.call("first turn page", "GET", session + "/turns?order=asc&limit=1", 200)
        assert page1["has_more"] and page1["first_id"] == first
        page2 = self.call("second turn page", "GET", session + "/turns?order=asc&limit=1&after=" +
                          quote(page1["last_id"]), 200)
        assert not page2["has_more"] and page2["first_id"] == second
        all_items = self.call("session message history", "GET", session + "/items?order=asc", 200)["data"]
        items = self.call("second turn messages", "GET", session + "/turns/" + second + "/items?order=asc", 200)["data"]
        assert len(all_items) == 4 and all_items[-2:] == items
        assert items[0]["content"][0]["text"] == SECOND and items[1]["content"][0]["text"] == result2["output_text"]
        arts = self.call("list artifacts for environment", "GET", session + "/artifacts?environment_id=" +
                         quote(info["environment"]["id"]), 200)["data"]
        assert len(arts) == 2
        art = next(a for a in arts if a["turn_id"] == second)
        base = session + "/artifacts/"
        assert self.call("artifact metadata", "GET", base + art["id"], 200) == art
        assert self.call("download final artifact", "GET", base + art["id"] + "/content", 200, binary=True) == b"31\n38\n"
        old = session + "/turns/" + first + "/artifacts/result.md"
        assert self.call("original immutable bytes", "GET", old, 200, binary=True) == b"31\n"
        deleted = self.call("delete first artifact", "DELETE", base + first_art["id"], 200)
        assert deleted["deleted"] and deleted["id"] == first_art["id"]
        self.call("read deleted artifact", "GET", base + first_art["id"] + "/content", 404)
        slow = self.call("start cancellable turn", "POST", session + "/events", 202,
                         message("Run sleep 30 before replying. Do not write any files."))["id"]
        self.call("active input rejected", "POST", session + "/events", 409, message("Another question."))
        cancelled = self.call("cancel the active turn", "POST", session + "/events", 202,
                              {"events": [{"type": "agent.session.input.cancel"}]})
        assert cancelled["id"] == slow
        self.wait(session, slow, "cancelled")
        assert self.call("idle after cancellation", "GET", session, 200)["status"] == "idle"


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O so the response and artifact checks execute.")
    Probe().run()
