"""Deterministic model protocols for native-executable tests (not real models)."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import shlex
import threading


class Model(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        self.send_error(404)

    def do_POST(self):
        request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.requests.append((self.path, request))
        call = len(self.server.requests)
        # The test decides whether a native tool call is required.
        content = self.server.response(self.path, request, call)
        body = content if isinstance(content, bytes) else json.dumps(content).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream" if isinstance(content, bytes) else "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def sse(events):
    return "".join(("event: " + e["type"] + "\n" if "type" in e else "") +
                   "data: " + json.dumps(e) + "\n\n" for e in events).encode()


def response(path, request, call):
    path = path.split("?", 1)[0]
    text = "Report saved."
    if path.endswith("/messages/count_tokens"):
        return {"input_tokens": 10}
    if path.endswith("/messages"):
        message = {"id": "msg_fixture", "type": "message", "role": "assistant",
                   "model": request["model"], "content": [], "stop_reason": None,
                   "stop_sequence": None, "usage": {"input_tokens": 10, "output_tokens": 0}}
        return sse([
            {"type": "message_start", "message": message},
            {"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}},
            {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": text}},
            {"type": "content_block_stop", "index": 0},
            {"type": "message_delta", "delta": {"stop_reason": "end_turn", "stop_sequence": None},
             "usage": {"output_tokens": 5}}, {"type": "message_stop"},
        ])
    if "GenerateContent" in path:
        result = {"candidates": [{"content": {"role": "model", "parts": [{"text": text}]},
                                  "finishReason": "STOP", "index": 0}],
                  "usageMetadata": {"promptTokenCount": 10, "candidatesTokenCount": 5, "totalTokenCount": 15},
                  "modelVersion": "gemini-3-flash-preview"}
        return sse([result]) if "streamGenerateContent" in path else result
    if path.endswith("/chat/completions"):
        result = {"id": "chatcmpl-fixture", "object": "chat.completion", "created": 0,
                  "model": request["model"], "choices": [{"index": 0,
                  "message": {"role": "assistant", "content": text}, "finish_reason": "stop"}],
                  "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}}
        if not request.get("stream"):
            return result
        chunks = [{**result, "object": "chat.completion.chunk", "choices": [{"index": 0,
                   "delta": {"role": "assistant", "content": text}, "finish_reason": None}]},
                  {**result, "object": "chat.completion.chunk", "choices": [{"index": 0,
                   "delta": {}, "finish_reason": "stop"}]}]
        return sse(chunks) + b"data: [DONE]\n\n"
    raise AssertionError(path)


def serve(callback=response):
    server = ThreadingHTTPServer(("127.0.0.1", 0), Model)
    server.requests = []
    server.response = callback
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


class FileTask:
    def __init__(self, workspace):
        self.workspace, self.turn, self.sent = workspace, 1, False

    def __call__(self, path, request, call):
        tools = []
        for entry in request.get("tools", []):
            tools.extend(entry.get("functionDeclarations", entry.get("function_declarations", [entry.get("function", entry)])))
        shell = next((t for t in tools if t.get("name") in ("Bash", "bash", "run_shell_command", "run_command")), None)
        if self.sent or not shell or "count_tokens" in path:
            return response(path, request, call)
        self.sent = True
        script = "from pathlib import Path; p=Path('result.md'); "
        script += "p.write_text('31\\n')" if self.turn == 1 else "p.write_text(p.read_text()+'38\\n')"
        cmd = "python3 -c " + shlex.quote(script)
        args = {"command": cmd, "description": "Write fixture report"}
        if shell["name"] == "run_command":
            args = {"CommandLine": cmd, "Cwd": str(self.workspace), "WaitMsBeforeAsync": 1000,
                    "toolSummary": "Fixture report", "toolAction": "Writing fixture report"}
        if "/messages" in path:
            return sse([
                {"type": "message_start", "message": {"id": "msg_fixture", "type": "message", "role": "assistant",
                 "model": request["model"], "content": [], "stop_reason": None, "stop_sequence": None,
                 "usage": {"input_tokens": 10, "output_tokens": 0}}},
                {"type": "content_block_start", "index": 0, "content_block": {"type": "tool_use",
                 "id": f"call_fixture_{self.turn}", "name": shell["name"], "input": {}}},
                {"type": "content_block_delta", "index": 0, "delta": {"type": "input_json_delta", "partial_json": json.dumps(args)}},
                {"type": "content_block_stop", "index": 0},
                {"type": "message_delta", "delta": {"stop_reason": "tool_use", "stop_sequence": None},
                 "usage": {"output_tokens": 5}}, {"type": "message_stop"},
            ])
        if "GenerateContent" in path:
            return sse([{"candidates": [{"content": {"role": "model", "parts": [{"functionCall": {
                "name": shell["name"], "args": args}}]}, "finishReason": "STOP", "index": 0}],
                "usageMetadata": {"promptTokenCount": 10, "candidatesTokenCount": 5, "totalTokenCount": 15}}])
        tool = {"id": f"call_fixture_{self.turn}", "type": "function", "function": {"name": shell["name"], "arguments": json.dumps(args)}}
        result = {"id": "chatcmpl-fixture", "object": "chat.completion", "created": 0, "model": request["model"],
                  "choices": [{"index": 0, "message": {"role": "assistant", "content": None, "tool_calls": [tool]},
                               "finish_reason": "tool_calls"}],
                  "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}}
        if not request.get("stream"):
            return result
        return sse([{**result, "object": "chat.completion.chunk", "choices": [{"index": 0,
            "delta": {"role": "assistant", "tool_calls": [{**tool, "index": 0}]}, "finish_reason": None}]},
            {**result, "object": "chat.completion.chunk", "choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]}]) + b"data: [DONE]\n\n"
