"""Run the same FC handler locally: python serve.py --host 127.0.0.1 --port 8080."""

import argparse
import base64
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from urllib.parse import urlsplit

import index


class Handler(BaseHTTPRequestHandler):
    def respond(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self.send_error(400)
            return
        if not 0 <= length <= index.MAX_BODY * 2:
            self.send_error(413)
            return
        self.connection.settimeout(50)
        target = urlsplit(self.path)
        result = index.handler(json.dumps({
            "requestContext": {"http": {"method": "GET" if self.command == "HEAD" else self.command}},
            "rawPath": target.path, "rawQueryString": target.query,
            "headers": dict(self.headers), "isBase64Encoded": True,
            "body": base64.b64encode(self.rfile.read(length)).decode(),
        }).encode(), None)
        body = base64.b64decode(result["body"]) if result["isBase64Encoded"] else result["body"].encode()
        self.send_response(result["statusCode"])
        for key, value in result["headers"].items():
            self.send_header(key, value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    do_GET = do_HEAD = do_POST = do_DELETE = do_PUT = do_PATCH = respond

    def log_message(self, *_args):
        pass  # Request paths may include user-provided values. Do not log credentials or bodies.


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args()
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"Agents API listening on {args.host}:{args.port}", flush=True)
    try:
        server.serve_forever()
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
