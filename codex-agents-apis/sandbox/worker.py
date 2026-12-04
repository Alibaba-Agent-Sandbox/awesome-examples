"""One private HTTP worker per Sandbox. Uses Python's standard library."""

import asyncio
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import sqlite3
import stat
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


ARTIFACT_LIMIT = 256 * 1024
TURN_TIMEOUT = 180


def snapshot(workspace):
    """Capture only a bounded regular file at the fixed artifact name."""
    try:
        fd = os.open(workspace / "result.md", os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError:
        return None
    try:
        info = os.fstat(fd)
        if stat.S_ISREG(info.st_mode) and info.st_size <= ARTIFACT_LIMIT:
            with os.fdopen(fd, "rb", closefd=False) as file:
                data = file.read(ARTIFACT_LIMIT + 1)
            if len(data) <= ARTIFACT_LIMIT:
                return data
    finally:
        os.close(fd)
    return None


async def run_codex(workspace, codex_home, request, previous_thread, remember):
    args = [
        "codex", "exec", "--json", "--skip-git-repo-check", "--ignore-user-config",
        "--sandbox", "workspace-write", "-c", 'approval_policy="never"',
        "-c", 'shell_environment_policy.inherit="none"',
        "-c", 'shell_environment_policy.set.PATH="/usr/local/bin:/usr/bin:/bin"',
        "-c", 'shell_environment_policy.set.LANG="C.UTF-8"',
        "-c", 'sandbox_workspace_write.network_access=false',
        "-c", 'model_provider="serving"', "-c", 'model_providers.serving.name="Serving"',
        "-c", "model_providers.serving.base_url=" + json.dumps(request["base_url"]),
        "-c", 'model_providers.serving.env_key="CODEX_MODEL_KEY"',
        "-c", 'model_providers.serving.wire_api="responses"', "--model", request["model"],
    ]
    if previous_thread:
        args.extend(["resume", previous_thread])
    args.append("-")
    env = {"PATH": os.environ["PATH"], "HOME": str(codex_home.parent),
           "CODEX_HOME": str(codex_home), "LANG": "C.UTF-8",
           "CODEX_MODEL_KEY": request["model_key"]}
    proc = await asyncio.create_subprocess_exec(
        *args, cwd=workspace, env=env, start_new_session=True, limit=2 * 1024 * 1024,
        stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
    )
    try:
        proc.stdin.write(request["text"].encode())
        await proc.stdin.drain()
        proc.stdin.close()
        thread_id, final, completed = None, None, False
        async for line in proc.stdout:
            event = json.loads(line)
            kind = event.get("type")
            if kind == "thread.started":
                thread_id = str(uuid.UUID(event["thread_id"]))
                if previous_thread and thread_id != previous_thread:
                    raise RuntimeError("unexpected Codex thread")
                remember(thread_id)
            elif kind == "item.completed" and event["item"]["type"] == "agent_message":
                final = event["item"]["text"]
            elif kind == "turn.completed":
                completed = True
            elif kind == "turn.failed":
                raise RuntimeError("Codex turn failed")
        if await proc.wait() or not completed or not thread_id or not isinstance(final, str):
            raise RuntimeError("incomplete Codex result")
        if len(final.encode()) > 65536:
            raise ValueError("reply too large")
        return final
    finally:
        if proc.returncode is None:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            # Drain the pipe after cancellation so a full buffer cannot block wait().
            await proc.communicate()


class Worker:
    def __init__(self, directory):
        self.workspace = directory / "workspace"
        self.home = directory / "codex-home"
        self.workspace.mkdir(parents=True, exist_ok=True)
        self.home.mkdir(mode=0o700, exist_ok=True)
        self.lock = threading.Lock()
        self.db = sqlite3.connect(directory / "turns.db", check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        with self.db:
            self.db.executescript("""
                CREATE TABLE IF NOT EXISTS turns (
                    id TEXT PRIMARY KEY, request_key TEXT UNIQUE, digest TEXT, status TEXT,
                    output TEXT, error TEXT, artifact BLOB
                );
                CREATE TABLE IF NOT EXISTS session (singleton INTEGER PRIMARY KEY, thread_id TEXT);
                UPDATE turns SET status='failed', error='worker_restarted' WHERE status='running';
            """)

    def submit(self, request):
        digest = hashlib.sha256(request["text"].encode()).hexdigest()
        with self.lock, self.db:
            row = self.db.execute("SELECT * FROM turns WHERE request_key=?", (request["key"],)).fetchone()
            if row:
                if row["digest"] != digest:
                    return 409, {"error": "idempotency_key_conflict"}
                return (202 if row["status"] == "running" else 200), self.summary(row)
            if self.db.execute("SELECT 1 FROM turns WHERE status='running'").fetchone():
                return 409, {"error": "turn_in_progress"}
            turn = "turn_" + uuid.uuid4().hex
            self.db.execute("INSERT INTO turns(id,request_key,digest,status) VALUES(?,?,?,'running')",
                            (turn, request["key"], digest))
            threading.Thread(target=self.execute, args=(turn, request), daemon=True).start()
        return 202, {"id": turn, "status": "running"}

    def remember(self, thread_id):
        with self.lock, self.db:
            self.db.execute("INSERT OR REPLACE INTO session VALUES(1,?)", (thread_id,))

    def execute(self, turn, request):
        with self.lock:
            previous = self.db.execute("SELECT thread_id FROM session WHERE singleton=1").fetchone()
        output = artifact = error = None
        try:
            run = run_codex(self.workspace, self.home, request, previous[0] if previous else None,
                            self.remember)
            output = asyncio.run(asyncio.wait_for(run, TURN_TIMEOUT))
            artifact = snapshot(self.workspace)
        except asyncio.TimeoutError:
            error = "codex_timeout"
        except Exception:
            error = "codex_failed"
        with self.lock, self.db:
            self.db.execute("UPDATE turns SET status=?, output=?, error=?, artifact=? WHERE id=?",
                            ("failed" if error else "completed", output, error, artifact, turn))

    @staticmethod
    def summary(row):
        data = {"id": row["id"], "status": row["status"]}
        if row["status"] == "completed":
            data.update(output_text=row["output"], artifacts=["result.md"] if row["artifact"] is not None else [])
        if row["error"]:
            data["error"] = row["error"]
        return data

    def read(self, turn, file):
        with self.lock:
            row = self.db.execute("SELECT * FROM turns WHERE id=?", (turn,)).fetchone()
        if row is None:
            return 404, {"error": "turn_not_found"}
        if file:
            if row["artifact"] is None:
                return 404, {"error": "artifact_not_found"}
            return 200, row["artifact"]
        return 200, self.summary(row)


class Handler(BaseHTTPRequestHandler):
    def send(self, status, value):
        binary = isinstance(value, bytes)
        body = value if binary else json.dumps(value, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/octet-stream" if binary else "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health":
            return self.send(200, {"service": "codex-agents/v1"})
        match = re.fullmatch(r"/turns/(turn_[0-9a-f]{32})(/artifacts/result\.md)?", self.path)
        if match:
            return self.send(*self.server.worker.read(match[1], bool(match[2])))
        self.send(404, {"error": "not_found"})

    def do_POST(self):
        if self.path != "/turns":
            return self.send(404, {"error": "not_found"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 64 * 1024:
                return self.send(413, {"error": "invalid_body_length"})
            request = json.loads(self.rfile.read(length))
            fields = {"key", "text", "model", "base_url", "model_key"}
            if not isinstance(request, dict) or request.keys() != fields:
                raise ValueError()
            if not all(isinstance(v, str) and v.strip() for v in request.values()):
                raise ValueError()
        except (ValueError, UnicodeError, RecursionError):
            return self.send(422, {"error": "invalid_turn"})
        self.send(*self.server.worker.submit(request))

    def log_message(self, *args):
        pass  # Requests may contain prompts and model credentials.


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", 8080), Handler)
    server.worker = Worker(Path.home() / "codex-agents")
    server.serve_forever()
