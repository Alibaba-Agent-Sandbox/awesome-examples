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


from runners import AgentFailure, run_agent
from files import capture_outputs, upload_file, file_info

AGENT = os.environ.get("AGENT_ID", "codex")
TURN_TIMEOUT = 180
MAX_TURNS = 32


TURN = r"turn_[0-9a-f]{32}"
ARTIFACT = r"art_[0-9a-f]{32}"
TURN_FIELDS = "id, created_at, completed_at, status, output, error, native_usage"
FILE = r"file_[0-9a-f]{32}"


class Problem(Exception):
    def __init__(self, status, code):
        self.status = status
        self.code = code


class Worker:
    def __init__(self, directory):
        self.workspace = directory / "workspace"
        self.home = directory / "agent-home"
        self.workspace.mkdir(parents=True, exist_ok=True)
        self.home.mkdir(mode=0o700, exist_ok=True)
        (self.workspace / "inputs").mkdir(exist_ok=True)
        (self.workspace / "outputs").mkdir(exist_ok=True)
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
                    status TEXT, output TEXT, error TEXT, native_usage TEXT
                );
                CREATE TABLE IF NOT EXISTS items (
                    id TEXT PRIMARY KEY, turn_id TEXT NOT NULL, role TEXT, text TEXT
                );
                CREATE TABLE IF NOT EXISTS requests (
                    key TEXT PRIMARY KEY, digest TEXT, turn_id TEXT
                );
                CREATE TABLE IF NOT EXISTS artifacts (
                    id TEXT PRIMARY KEY, turn_id TEXT, created_at INTEGER, path TEXT, content BLOB
                );
                CREATE TABLE IF NOT EXISTS files (
                    id TEXT PRIMARY KEY, path TEXT UNIQUE, created_at INTEGER, content BLOB
                );
                CREATE TABLE IF NOT EXISTS progress (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT, turn_id TEXT,
                    created_at INTEGER, type TEXT, name TEXT, status TEXT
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
                "agent": {"id": AGENT, "model": row["model"]},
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
        result = {"object": "agent.session.turn", "id": row["id"], "agent_id": AGENT,
                  "session_id": self.session()["id"], "subagent_id": None, "usage": None,
                  "created_at": row["created_at"], "started_at": row["created_at"],
                  "completed_at": row["completed_at"], "status": row["status"], "error": None}
        if row["error"]:
            result["error"] = {"code": "server_error", "message": row["error"]}
        if row["status"] == "completed":
            result.update(output_text=row["output"], artifacts=[r[0] for r in self.db.execute(
                "SELECT path FROM artifacts WHERE turn_id=? ORDER BY path", (row["id"],))])
        result["native_usage"] = json.loads(row["native_usage"]) if row["native_usage"] else None
        result["usage_scope"] = "native_reported" if result["native_usage"] is not None else None
        return result

    def submit(self, data):
        key = data.get("key")
        cancel = data.get("cancel") is True
        digest = "cancel" if cancel else hashlib.sha256(json.dumps([data["text"], data.get("output_paths")], ensure_ascii=False).encode()).hexdigest()
        with self.lock, self.db:
            session = self.session()
            saved = self.db.execute("SELECT * FROM requests WHERE key=?", (key,)).fetchone()
            if saved:
                if saved["digest"] != digest:
                    raise Problem(409, "idempotency_key_conflict")
                return 202, self.turn_info(self.turn(saved["turn_id"]))
            if not cancel and data.get("model") != session["model"]:
                raise Problem(409, "model_configuration_changed")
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
                if self.db.execute("SELECT count(*) FROM turns").fetchone()[0] >= MAX_TURNS:
                    raise Problem(409, "session_turn_limit")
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

    def progress(self, turn_id, kind, name, status):
        # Store metadata, never native reasoning, tool arguments, credentials or raw logs.
        with self.lock, self.db:
            count = self.db.execute("SELECT count(*) FROM progress WHERE turn_id=?", (turn_id,)).fetchone()[0]
            if count >= 256:
                return
            self.db.execute("INSERT INTO progress(id,turn_id,created_at,type,name,status) VALUES(?,?,?,?,?,?)",
                ("evt_" + uuid.uuid4().hex, turn_id, int(time.time()), kind,
                 re.sub(r"[^a-zA-Z0-9_.-]", "_", str(name))[:80],
                 status if status in {"running", "completed", "failed", "pending"} else "running"))

    def execute(self, turn_id, data, previous):
        async def run():
            with self.lock:
                if self.cancel_requested == turn_id:
                    raise asyncio.CancelledError
                self.active_task = (asyncio.get_running_loop(), asyncio.current_task())
            try:
                return await asyncio.wait_for(
                    run_agent(AGENT, self.workspace, self.home, data, previous, self.remember,
                              lambda *args: self.progress(turn_id, *args)), TURN_TIMEOUT)
            finally:
                with self.lock:
                    self.active_task = None

        output = usage = error = None
        artifacts = []
        try:
            output, usage = asyncio.run(run())
            artifacts = capture_outputs(self.workspace, data.get("output_paths"))
        except asyncio.CancelledError:
            pass
        except asyncio.TimeoutError:
            error = "agent_timeout"
        except AgentFailure as exc:
            error = exc.code
        except Exception:
            error = "agent_failed"
        with self.lock, self.db:
            if self.cancel_requested == turn_id:
                status = "cancelled"
                self.cancel_requested = output = error = None
                artifacts = []
            elif error:
                status = "failed"
            else:
                status = "completed"
                total = self.db.execute("SELECT coalesce(sum(length(content)),0) FROM artifacts").fetchone()[0]
                if total + sum(len(content) for _, content in artifacts) > 32 * 1024 * 1024:
                    status, error, artifacts = "failed", "artifact_storage_limit", []
                else:
                    self.add_item(turn_id, "assistant", output)
                    for path, content in artifacts:
                        self.db.execute("INSERT INTO artifacts VALUES(?,?,?,?,?)",
                            ("art_" + uuid.uuid4().hex, turn_id, int(time.time()), path, content))
            self.db.execute("""UPDATE turns SET status=?,completed_at=?,output=?,error=?,native_usage=?
                               WHERE id=?""", (status, int(time.time()), output, error,
                                              json.dumps(usage) if usage else None, turn_id))
            self.touch()

    def artifact_info(self, row):
        session = self.session()
        return {"object": "agent.session.artifact", "id": row["id"],
                "session_id": session["id"], "environment_id": session["environment_id"],
                "turn_id": row["turn_id"], "created_at": row["created_at"],
                "path": row["path"], "size_bytes": row["size"]}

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
            fields, table, sort, project = "id,turn_id,created_at,path,length(content) AS size", "artifacts", "created_at", self.artifact_info
            if "environment_id" in query:
                where.append("?=?")
                args.extend((query["environment_id"][0], self.session()["environment_id"]))
        elif route == "/files":
            fields, table, sort, project = "id,path,created_at,length(content) AS size", "files", "created_at", file_info
        elif route.endswith("/events"):
            fields, table, sort = "id,turn_id,created_at,type,name,status", "progress", "seq"
            project = lambda row: dict(row)
            turn_id = route.split("/")[2]
            self.turn(turn_id)
            where.append("turn_id=?")
            args.append(turn_id)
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
            if route == "/files" and method == "POST":
                self.session()
                if self.db.execute("SELECT 1 FROM turns WHERE status='in_progress'").fetchone():
                    raise Problem(409, "turn_in_progress")
                try:
                    return 201, upload_file(self.db, self.workspace, data)
                except AgentFailure as exc:
                    raise Problem(400, exc.code) from None
            if method == "GET" and (route in ("/turns", "/items", "/artifacts", "/files") or
                                    re.fullmatch(rf"/turns/{TURN}/(items|events)", route)):
                return 200, self.page(route, parse_qs(url.query, keep_blank_values=True))
            turn = re.fullmatch(rf"/turns/({TURN})(/artifacts/result\.md)?", route)
            artifact = re.fullmatch(rf"/artifacts/({ARTIFACT})(/content)?", route)
            if turn and method == "GET" and not turn[2]:
                return 200, self.turn_info(self.turn(turn[1]))
            file = re.fullmatch(rf"/files/({FILE})(/content)?", route)
            if artifact or file or (turn and turn[2]):
                table = "files" if file else "artifacts"
                match = artifact or file
                if match:
                    row = self.db.execute(f"SELECT *,length(content) AS size FROM {table} WHERE id=?", (match[1],)).fetchone()
                else:
                    row = self.db.execute("SELECT *,length(content) AS size FROM artifacts WHERE turn_id=? AND path='result.md'", (turn[1],)).fetchone()
                if row is None:
                    raise Problem(404, "file_not_found" if file else "artifact_not_found")
                if method == "GET":
                    if not match or match[2]:
                        return 200, row["content"]
                    return 200, file_info(row) if file else self.artifact_info(row)
                if match and not match[2] and method == "DELETE":
                    if file:
                        if self.db.execute("SELECT 1 FROM turns WHERE status='in_progress'").fetchone():
                            raise Problem(409, "turn_in_progress")
                        from files import remove_input
                        remove_input(self.workspace, row["path"])
                    self.db.execute(f"DELETE FROM {table} WHERE id=?", (match[1],))
                    return 200, {"object": "agent.session.file.deleted" if file else "agent.session.artifact.deleted",
                                 "id": match[1], "deleted": True}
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
            return self.send(200, {"service": "agents-api/v3", "agent": AGENT})
        try:
            data = None
            if self.command in ("POST", "PATCH"):
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 2 * 1024 * 1024:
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
    server.worker = Worker(Path.home() / "agent-api")
    server.serve_forever()
