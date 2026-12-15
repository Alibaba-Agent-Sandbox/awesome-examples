"""Drive the real Codex executable against a deterministic local Responses endpoint."""

import asyncio
import json
import os
from pathlib import Path
import shlex
import shutil
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import sys
sys.path.insert(0, os.environ.get("AGENT_API_RUNTIME_DIR", str(Path(__file__).resolve().parents[1] / "shared/sandbox")))
from runners import run_agent


class Responses(BaseHTTPRequestHandler):
    def do_POST(self):
        request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path != "/v1/responses":
            self.send_error(404)
            return
        self.server.inputs.append(request["input"])
        call = len(self.server.inputs)
        if call in (1, 3):
            tools = {tool.get("name") for tool in request.get("tools", [])}
            script = ("import os; from pathlib import Path; "
                      "assert 'CODEX_MODEL_KEY' not in os.environ; "
                      "p = Path('result.md'); ")
            script += ("p.write_text('31\\n')" if call == 1
                       else "p.write_text(p.read_text() + '38\\n')")
            command = "python3 -c " + shlex.quote(script)
            if "exec_command" in tools:
                name, arguments = "exec_command", {"cmd": command}
            elif "shell_command" in tools:
                name, arguments = "shell_command", {"command": command}
            else:
                name, arguments = "shell", {"command": ["sh", "-c", command]}
            item = {"type": "function_call", "name": name, "arguments": json.dumps(arguments),
                    "id": f"fc_{call}", "call_id": f"call_{call}"}
        else:
            item = {"type": "message", "role": "assistant", "id": f"msg_{call}",
                    "content": [{"type": "output_text", "text": "Report saved."}]}
        response = {"id": f"resp_{call}", "object": "response", "status": "completed", "output": [item],
                    "usage": {"input_tokens": 10, "output_tokens": 5, "total_tokens": 15}}
        events = [{"type": "response.created", "response": {**response, "status": "in_progress", "output": []}},
                  {"type": "response.output_item.done", "output_index": 0, "item": item},
                  {"type": "response.completed", "response": response}]
        body = "".join("data: " + json.dumps(event) + "\n\n" for event in events).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


@unittest.skipUnless(shutil.which("codex"), "install the pinned Sandbox Codex package to run this test")
class CodexTest(unittest.TestCase):
    def test_native_thread_resume_tools_and_file_bytes(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), Responses)
        server.inputs = []
        self.addCleanup(server.server_close)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        with tempfile.TemporaryDirectory() as directory:
            home, workspace = Path(directory) / "home", Path(directory) / "workspace"
            home.mkdir()
            workspace.mkdir()
            request = {"model": "fixture", "model_key": "fixture", "text": "Write the first report.",
                       "base_url": f"http://127.0.0.1:{server.server_port}"}
            threads = []
            for text, expected in (("Write the first report.", b"31\n"),
                                   ("Append to the same report.", b"31\n38\n")):
                request["text"] = text
                result = asyncio.run(asyncio.wait_for(
                    run_agent("codex", workspace, home, request, threads[-1] if threads else None, threads.append, lambda *args: None), 40))
                self.assertEqual(result[0], "Report saved.")
                self.assertIsInstance(result[1], dict)
                self.assertTrue((workspace / "result.md").is_file(), json.dumps([
                    item for item in server.inputs[-1] if item.get("type") == "function_call_output"]))
                self.assertEqual((workspace / "result.md").read_bytes(), expected)
            self.assertEqual(len(threads), 2)
            self.assertEqual(threads[0], threads[1])
            self.assertEqual(len(server.inputs), 4)
            self.assertIn("Append to the same report.", json.dumps(server.inputs[2]))
            for index in (1, 3):
                self.assertTrue(any(i.get("type") == "function_call_output" for i in server.inputs[index]))
