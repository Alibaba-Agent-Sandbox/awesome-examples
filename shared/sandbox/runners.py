"""Small, explicit native adapters; no shell command or user-supplied executable API."""

import asyncio
import json
import os
from pathlib import Path
import re
import signal
import sys


class AgentFailure(Exception):
    def __init__(self, code):
        self.code = code


def command(agent, workspace, home, request, previous):
    env = {"PATH": os.environ["PATH"], "HOME": str(home), "LANG": "C.UTF-8",
           "XDG_CONFIG_HOME": str(home / "config"), "XDG_DATA_HOME": str(home / "data"),
           "XDG_CACHE_HOME": str(home / "cache"), "XDG_STATE_HOME": str(home / "state")}
    # Optional CA configuration is explicit and contains no model/cloud credentials.
    for key in ("SSL_CERT_FILE", "NODE_EXTRA_CA_CERTS"):
        if os.environ.get(key):
            env[key] = os.environ[key]
    base, key, model = request["base_url"], request["model_key"], request["model"]
    if agent == "codex":
        env.update(CODEX_HOME=str(home / "codex"), CODEX_MODEL_KEY=key)
        (home / "codex").mkdir(exist_ok=True)
        args = ["codex", "exec", "--json", "--skip-git-repo-check", "--ignore-user-config",
                "--sandbox", "workspace-write", "-c", 'approval_policy="never"',
                "-c", 'shell_environment_policy.inherit="none"',
                "-c", 'shell_environment_policy.set.PATH="/usr/local/bin:/usr/bin:/bin"',
                "-c", 'shell_environment_policy.set.LANG="C.UTF-8"',
                "-c", 'sandbox_workspace_write.network_access=false',
                "-c", 'model_provider="serving"', "-c", 'model_providers.serving.name="Serving"',
                "-c", 'model_providers.serving.env_key="CODEX_MODEL_KEY"',
                "-c", 'model_providers.serving.wire_api="responses"',
                "-c", "model_providers.serving.base_url=" + json.dumps(base + "/v1"),
                "--model", model]
        if previous:
            args += ["resume", previous]
        return args + ["-"], env, request["text"]
    if agent == "claude-code":
        env.update(ANTHROPIC_API_KEY=key, ANTHROPIC_BASE_URL=base,
                   CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1")
        args = ["claude", "--bare", "-p", "--verbose", "--output-format", "stream-json",
                "--model", model, "--tools", "Read,Write,Edit,Bash,Glob,Grep",
                "--allowedTools", "Read,Write,Edit,Bash,Glob,Grep",
                "--permission-mode", "acceptEdits", "--max-turns", "24"]
        if previous:
            args += ["--resume", previous]
        return args, env, request["text"]
    if agent == "qwen-code":
        env.update(OPENAI_API_KEY=key, OPENAI_BASE_URL=base + "/v1", OPENAI_MODEL=model)
        args = ["qwen", "--bare", "--auth-type", "openai", "--approval-mode", "yolo",
                "--output-format", "stream-json", "--model", model,
                "--max-session-turns", "24", "--prompt", request["text"]]
        if previous:
            args += ["--resume", previous]
        return args, env, ""
    if agent == "opencode":
        config = {"$schema": "https://opencode.ai/config.json", "enabled_providers": ["serving"],
                  "provider": {"serving": {"npm": "@ai-sdk/openai-compatible", "name": "Serving",
                      "options": {"baseURL": base + "/v1", "apiKey": "{env:MODEL_TEMPORARY_TOKEN}"},
                      "models": {model: {"name": model, "limit": {"context": 65536, "output": 8192}}}}},
                  "permission": {"*": "deny", "read": "allow", "edit": "allow", "bash": "allow",
                                 "glob": "allow", "grep": "allow", "list": "allow"}}
        env.update(OPENCODE_CONFIG_CONTENT=json.dumps(config), MODEL_TEMPORARY_TOKEN=key,
                   OPENCODE_DISABLE_AUTOUPDATE="true", OPENCODE_DISABLE_SHARE="true",
                   OPENCODE_DISABLE_DEFAULT_PLUGINS="true")
        args = ["opencode", "run", "--pure", "--format", "json", "--model", "serving/" + model]
        if previous:
            args += ["--session", previous]
        return args, env, request["text"]
    if agent in ("qoder", "antigravity"):
        bridge = Path(__file__).with_name("qoder.mjs" if agent == "qoder" else "antigravity.py")
        args = ["node" if agent == "qoder" else sys.executable, str(bridge)]
        payload = {**request, "previous": previous, "workspace": str(workspace), "home": str(home)}
        return args, env, json.dumps(payload)
    raise AgentFailure("unsupported_agent")


class Events:
    def __init__(self, agent, previous, remember, progress):
        self.agent, self.previous, self.remember, self.progress = agent, previous, remember, progress
        self.session = self.final = self.usage = None
        self.completed = False

    def identity(self, value):
        if not isinstance(value, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", value):
            raise AgentFailure("invalid_native_session")
        if (self.previous and value != self.previous) or (self.session and value != self.session):
            raise AgentFailure("native_session_changed")
        if not self.session:
            self.remember(value)
            self.session = value

    def accept(self, e):
        kind = e.get("type")
        if self.agent == "codex":
            if kind == "thread.started":
                self.identity(e["thread_id"])
            elif kind in ("item.started", "item.completed"):
                item = e["item"]
                if item["type"] == "agent_message":
                    self.final = item.get("text")
                elif item["type"] in {"command_execution", "file_change", "mcp_tool_call", "web_search", "todo_list"}:
                    self.progress("tool", item["type"], "completed" if kind.endswith("completed") else "running")
            elif kind == "turn.completed":
                self.completed, self.usage = True, e.get("usage")
            elif kind == "turn.failed":
                raise AgentFailure("native_turn_failed")
        elif self.agent in ("claude-code", "qwen-code", "qoder"):
            if e.get("session_id") and kind in ("system", "result"):
                self.identity(e["session_id"])
            if kind == "assistant":
                for part in e.get("message", {}).get("content", []):
                    if part.get("type") == "text":
                        self.final = part.get("text")
                    elif part.get("type") == "tool_use":
                        self.progress("tool", part.get("name", "tool"), "running")
            elif kind == "result":
                if e.get("is_error") or e.get("subtype") != "success":
                    raise AgentFailure("native_turn_failed")
                self.completed = True
                self.final = e.get("result", self.final)
                self.usage = e.get("usage")
        elif self.agent == "opencode":
            if e.get("sessionID"):
                self.identity(e["sessionID"])
            part = e.get("part", {})
            if kind == "text":
                self.final = part.get("text")
            elif kind == "tool_use":
                self.progress("tool", part.get("tool", "tool"), part.get("state", {}).get("status", "running"))
            elif kind == "step_finish":
                self.usage = part.get("tokens")
                self.completed = part.get("reason") == "stop"
            elif kind == "error":
                raise AgentFailure("native_turn_failed")
        else:  # The Antigravity bridge deliberately excludes thoughts and raw tool data.
            if kind == "session":
                self.identity(e["id"])
            elif kind == "tool":
                self.progress("tool", e["name"], e["status"])
            elif kind == "result":
                self.completed, self.final, self.usage = True, e["text"], e.get("usage")


async def run_agent(agent, workspace, home, request, previous, remember, progress):
    args, env, stdin = command(agent, workspace, home, request, previous)
    events = Events(agent, previous, remember, progress)
    proc = await asyncio.create_subprocess_exec(*args, cwd=workspace, env=env, start_new_session=True,
        limit=2 * 1024 * 1024, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL)
    try:
        proc.stdin.write(stdin.encode())
        await proc.stdin.drain()
        proc.stdin.close()
        total = 0
        async for line in proc.stdout:
            total += len(line)
            if total > 8 * 1024 * 1024:
                raise AgentFailure("native_output_too_large")
            events.accept(json.loads(line))
        if await proc.wait() or not events.completed or not events.session or not isinstance(events.final, str):
            raise AgentFailure("incomplete_native_result")
        if len(events.final.encode()) > 65536:
            raise AgentFailure("reply_too_large")
        # Retain the native usage object; accounting scopes differ between agents.
        usage = events.usage if isinstance(events.usage, dict) else None
        return events.final, usage
    finally:
        # Kill remaining descendants too, including helpers left after a successful parent exit.
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        await proc.communicate()
