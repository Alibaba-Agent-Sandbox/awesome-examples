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
import time
import uuid
from urllib.parse import parse_qs, urlsplit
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


TURN = r"turn_[0-9a-f]{32}"
ARTIFACT = r"art_[0-9a-f]{32}"
TURN_FIELDS = "id, created_at, completed_at, status, output, error, length(artifact) AS size"


class Problem(Exception):
    def __init__(self, status, code):
        self.status = status
        self.code = code


class Worker:
    def __init__(self, directory):
        self.workspace = directory / "workspace"
        self.home = directory / "codex-home"
        self.workspace.mkdir(parents=True, exist_ok=True)
        self.home.mkdir(mode=0o700, exist_ok=True)
        self.lock = threading.Lock()
        self.active_task = None
        self.cancel_requested = None
        self.db = sqlite3.connect(directory / "turns.db", check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        with self.db:
            self.db.executescript("""
                CREATE TABLE IF NOT EXISTS session (
                    singleton INTEGER PRIMARY KEY, id TEXT, environment_id TEXT, model TEXT,
                    metadata TEXT, created_at INTEGER, last_active_at INTEGER, thread_id TEXT
                );
                CREATE TABLE IF NOT EXISTS turns (
                    id TEXT PRIMARY KEY, created_at INTEGER, completed_at INTEGER,
                    status TEXT, output TEXT, error TEXT, artifact BLOB
                );
                CREATE TABLE IF NOT EXISTS items (
                    id TEXT PRIMARY KEY, turn_id TEXT NOT NULL, role TEXT, text TEXT
                );
                CREATE TABLE IF NOT EXISTS requests (
                    key TEXT PRIMARY KEY, digest TEXT, turn_id TEXT
                );
                UPDATE turns SET status='failed', error='worker_restarted', completed_at=CAST(strftime('%s','now') AS INTEGER)
                  WHERE status='in_progress';
            """)

    def session(self):
        row = self.db.execute("SELECT * FROM session WHERE singleton=1").fetchone()
        if row is None:
            raise Problem(404, "session_not_initialized")
        return row

    def session_info(self):
        row = self.session()
        busy = self.db.execute("SELECT 1 FROM turns WHERE status='in_progress'").fetchone()
        return {"id": row["id"], "object": "agent.session",
                "agent": {"id": "codex", "model": row["model"]},
                "environment": {"type": "agent_sandbox", "id": row["environment_id"],
                                "workspace_directory": str(self.workspace)},
                "created_at": row["created_at"], "last_active_at": row["last_active_at"],
                "status": "in_progress" if busy else "idle", "metadata": json.loads(row["metadata"]),
                "required_actions": [], "usage": None, "error": None}

    def initialize(self, data):
        with self.lock, self.db:
            if self.db.execute("SELECT 1 FROM session").fetchone():
                raise Problem(409, "session_already_initialized")
            now = int(time.time())
            self.db.execute("""INSERT INTO session
                (singleton,id,environment_id,model,metadata,created_at,last_active_at)
                VALUES(1,?,?,?,?,?,?)""", (data["id"], data["environment_id"], data["model"],
                                           json.dumps(data["metadata"]), now, now))
            return 201, self.session_info()

    def touch(self):
        self.db.execute("UPDATE session SET last_active_at=?", (int(time.time()),))

    def turn(self, turn_id):
        row = self.db.execute(f"SELECT {TURN_FIELDS} FROM turns WHERE id=?", (turn_id,)).fetchone()
        if row is None:
            raise Problem(404, "turn_not_found")
        return row

    def turn_info(self, row):
        result = {"object": "agent.session.turn", "id": row["id"], "agent_id": "codex",
                  "session_id": self.session()["id"], "subagent_id": None, "usage": None,
                  "created_at": row["created_at"], "started_at": row["created_at"],
                  "completed_at": row["completed_at"], "status": row["status"], "error": None}
        if row["error"]:
            result["error"] = {"code": "server_error", "message": row["error"]}
        if row["status"] == "completed":
            result.update(output_text=row["output"], artifacts=["result.md"] if row["size"] is not None else [])
        return result

    def submit(self, data):
        key = data.get("key")
        cancel = data.get("cancel") is True
        digest = "cancel" if cancel else hashlib.sha256(data["text"].encode()).hexdigest()
        with self.lock, self.db:
            session = self.session()
            saved = self.db.execute("SELECT * FROM requests WHERE key=?", (key,)).fetchone()
            if saved:
                if saved["digest"] != digest:
                    raise Problem(409, "idempotency_key_conflict")
                return 202, self.turn_info(self.turn(saved["turn_id"]))
            active = self.db.execute("SELECT id FROM turns WHERE status='in_progress'").fetchone()
            if cancel:
                if not active:
                    raise Problem(409, "no_active_turn")
                turn_id = active["id"]
                self.cancel_requested = turn_id
                if self.active_task:
                    loop, task = self.active_task
                    loop.call_soon_threadsafe(task.cancel)
            else:
                if active:
                    raise Problem(409, "turn_in_progress")
                turn_id = "turn_" + uuid.uuid4().hex
                self.db.execute("INSERT INTO turns(id,created_at,status) VALUES(?,?,'in_progress')",
                                (turn_id, int(time.time())))
                self.add_item(turn_id, "user", data["text"])
                threading.Thread(target=self.execute, args=(turn_id, data, session["thread_id"]),
                                 daemon=True).start()
            if key:
                self.db.execute("INSERT INTO requests VALUES(?,?,?)", (key, digest, turn_id))
            self.touch()
            return 202, self.turn_info(self.turn(turn_id))

    def add_item(self, turn_id, role, text):
        self.db.execute("INSERT INTO items VALUES(?,?,?,?)",
                        ("msg_" + uuid.uuid4().hex, turn_id, role, text))

    def remember(self, thread_id):
        with self.lock, self.db:
            self.db.execute("UPDATE session SET thread_id=?", (thread_id,))

    def execute(self, turn_id, data, previous):
        async def run():
            with self.lock:
                if self.cancel_requested == turn_id:
                    raise asyncio.CancelledError
                self.active_task = (asyncio.get_running_loop(), asyncio.current_task())
            try:
                return await asyncio.wait_for(
                    run_codex(self.workspace, self.home, data, previous, self.remember), TURN_TIMEOUT)
            finally:
                with self.lock:
                    self.active_task = None

        output = artifact = error = None
        try:
            output = asyncio.run(run())
            artifact = snapshot(self.workspace)
        except asyncio.CancelledError:
            pass
        except asyncio.TimeoutError:
            error = "codex_timeout"
        except Exception:
            error = "codex_failed"
        with self.lock, self.db:
            if self.cancel_requested == turn_id:
                status = "cancelled"
                self.cancel_requested = output = artifact = error = None
            elif error:
                status = "failed"
            else:
                status = "completed"
                self.add_item(turn_id, "assistant", output)
            self.db.execute("""UPDATE turns SET status=?,completed_at=?,output=?,error=?,artifact=?
                               WHERE id=?""", (status, int(time.time()), output, error, artifact, turn_id))
            self.touch()

    def artifact_info(self, row):
        s = self.session()
        return {"object": "agent.session.artifact", "id": "art_" + row["id"][5:],
                "session_id": s["id"], "environment_id": s["environment_id"], "turn_id": row["id"],
                "created_at": row["completed_at"], "path": str(self.workspace / "result.md"),
                "size_bytes": row["size"]}

    @staticmethod
    def item_info(row):
        user = row["role"] == "user"
        return {"id": row["id"], "type": "message", "turn_id": row["turn_id"], "role": row["role"],
                "status": "completed", "phase": None if user else "final_answer",
                "content": [{"type": "input_text" if user else "output_text", "text": row["text"]}]}

    def page(self, route, query):
        allowed = {"limit", "after", "order"}
        if route == "/artifacts":
            allowed.add("environment_id")
        if set(query) - allowed or any(len(v) != 1 for v in query.values()):
            raise Problem(400, "invalid_query")
        order = query.get("order", ["desc"])[0]
        limit = query.get("limit", ["20"])[0]
        if order not in ("asc", "desc") or not re.fullmatch(r"[1-9][0-9]?|100", limit):
            raise Problem(400, "invalid_query")
        after = query.get("after", [None])[0]
        # Each projection exposes only the selected rows. No artifact bytes enter a list response.
        where, args = [], []
        if route == "/turns":
            fields, table, sort, project = TURN_FIELDS, "turns", "created_at", self.turn_info
        elif route == "/artifacts":
            fields, table, sort, project = TURN_FIELDS, "turns", "completed_at", self.artifact_info
            where.append("artifact IS NOT NULL")
            if "environment_id" in query:
                where.append("?=?")
                args.extend((query["environment_id"][0], self.session()["environment_id"]))
        else:
            fields, table, sort, project = "*", "items", "rowid", self.item_info
            if route != "/items":
                turn_id = route.split("/")[2]
                self.turn(turn_id)
                where.append("turn_id=?")
                args.append(turn_id)
        condition = " AND ".join(where) or "1"
        if after is not None:
            anchor = after
            if route == "/artifacts":
                if not re.fullmatch(ARTIFACT, after):
                    raise Problem(400, "invalid_cursor")
                anchor = "turn_" + after[4:]
            row = self.db.execute(f"SELECT {sort},id FROM {table} WHERE {condition} AND id=?",
                                  (*args, anchor)).fetchone()
            if row is None:
                raise Problem(400, "invalid_cursor")
            op = ">" if order == "asc" else "<"
            condition += f" AND ({sort},id) {op} (?,?)"
            args.extend(row)
        sql = f"SELECT {fields} FROM {table} WHERE {condition} ORDER BY {sort} {order},id {order} LIMIT ?"
        rows = self.db.execute(sql, (*args, int(limit) + 1)).fetchall()
        data = [project(row) for row in rows[:int(limit)]]
        return {"object": "list", "data": data, "first_id": data[0]["id"] if data else None,
                "last_id": data[-1]["id"] if data else None, "has_more": len(rows) > int(limit)}

    def route(self, method, path, data=None):
        url = urlsplit(path)
        route = url.path
        if (method, route) == ("POST", "/session"):
            return self.initialize(data)
        if (method, route) == ("POST", "/events"):
            return self.submit(data)
        with self.lock, self.db:
            if route == "/session" and method in ("GET", "PATCH"):
                if method == "PATCH":
                    self.db.execute("UPDATE session SET metadata=?", (json.dumps(data["metadata"]),))
                    self.touch()
                return 200, self.session_info()
            if method == "GET" and (route in ("/turns", "/items", "/artifacts") or
                                    re.fullmatch(rf"/turns/{TURN}/items", route)):
                return 200, self.page(route, parse_qs(url.query, keep_blank_values=True))
            turn = re.fullmatch(rf"/turns/({TURN})(/artifacts/result\.md)?", route)
            artifact = re.fullmatch(rf"/artifacts/({ARTIFACT})(/content)?", route)
            if turn and method == "GET" and not turn[2]:
                return 200, self.turn_info(self.turn(turn[1]))
            if artifact or (turn and turn[2]):
                turn_id = "turn_" + artifact[1][4:] if artifact else turn[1]
                row = self.db.execute(f"SELECT {TURN_FIELDS} FROM turns WHERE id=?", (turn_id,)).fetchone()
                if row is None or row["size"] is None:
                    raise Problem(404, "artifact_not_found")
                if method == "GET":
                    if turn or artifact[2]:
                        return 200, self.db.execute("SELECT artifact FROM turns WHERE id=?", (turn_id,)).fetchone()[0]
                    return 200, self.artifact_info(row)
                if artifact and not artifact[2] and method == "DELETE":
                    self.db.execute("UPDATE turns SET artifact=NULL WHERE id=?", (turn_id,))
                    self.touch()
                    return 200, {"object": "agent.session.artifact.deleted", "id": artifact[1], "deleted": True}
            raise Problem(404, "not_found")


class Handler(BaseHTTPRequestHandler):
    def send(self, status, value):
        binary = isinstance(value, bytes)
        body = value if binary else json.dumps(value, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/octet-stream" if binary else "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def handle_request(self):
        if self.path == "/health" and self.command == "GET":
            return self.send(200, {"service": "codex-agents/v2"})
        try:
            data = None
            if self.command in ("POST", "PATCH"):
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 64 * 1024:
                    raise Problem(413, "invalid_body_length")
                data = json.loads(self.rfile.read(length))
                if not isinstance(data, dict):
                    raise Problem(422, "invalid_request")
            status, value = self.server.worker.route(self.command, self.path, data)
        except Problem as exc:
            status, value = exc.status, {"error": exc.code}
        except (KeyError, TypeError, ValueError, RecursionError):
            status, value = 422, {"error": "invalid_request"}
        self.send(status, value)

    do_GET = do_POST = do_PATCH = do_DELETE = handle_request

    def log_message(self, *args):
        pass  # Requests may contain prompts and model credentials.


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", 8080), Handler)
    server.worker = Worker(Path.home() / "codex-agents")
    server.serve_forever()
