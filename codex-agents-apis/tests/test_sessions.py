import base64
import json
import os
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, patch
from urllib.request import Request, urlopen
from urllib.error import HTTPError

import httpx

from serving import index
from sandbox import worker


def message(text):
    return {"events": [{"type": "agent.session.input.message", "input": [
        {"role": "user", "content": [{"type": "input_text", "text": text}]}
    ]}]}


class SessionTests(unittest.TestCase):
    def setUp(self):
        env = {"AGENTS_API_KEY": "a" * 40, "SANDBOX_API_KEY": "tenant-key",
               "EXAMPLE_NAME": "example", "SANDBOX_TEAM_ID": "team", "SANDBOX_REGION": "cn-hangzhou",
               "SANDBOX_TEMPLATE_ID": "template", "MODEL_BASE_URL": "https://model.invalid/v1",
               "MODEL_API_KEY": "model-key", "MODEL_NAME": "example-model"}
        self.enter(patch.dict(os.environ, env))
        self.directory = Path(self.enter(tempfile.TemporaryDirectory()))
        self.runtime = worker.Worker(self.directory)
        self.addCleanup(self.runtime.db.close)
        server = worker.ThreadingHTTPServer(("127.0.0.1", 0), worker.Handler)
        server.worker = self.runtime
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.sb = Mock(sandbox_id="test-sandbox", traffic_access_token="traffic")
        self.host = "8080-test-sandbox.cn-hangzhou.e2b.fc.aliyuncs.com"
        self.sb.get_host.return_value = self.host
        self.cloud = self.enter(patch.object(index, "cloud")).return_value
        self.cloud.create.return_value = self.cloud.connect.return_value = self.sb
        self.cloud.get_info.return_value.state = "running"

        def relay(method, url, **options):
            headers = options["headers"]
            self.assertEqual(headers, {"e2b-traffic-access-token": "traffic"})
            self.assertFalse(options["follow_redirects"])
            self.assertTrue(url.startswith("https://" + self.host + "/"))
            local = url.replace("https://" + self.host, f"http://127.0.0.1:{server.server_port}")
            body = options["json"]
            req = Request(local, None if body is None else json.dumps(body).encode(), method=method)
            try:
                response = urlopen(req, timeout=options["timeout"])
            except HTTPError as exc:
                response = exc
            with response:
                return httpx.Response(response.status, content=response.read(), headers=dict(response.headers))

        self.enter(patch.object(index.httpx, "request", side_effect=relay))

    def enter(self, manager):
        value = manager.__enter__()
        self.addCleanup(manager.__exit__, None, None, None)
        return value

    def call(self, method, path, body=None, key=None, auth=True):
        headers = {"Authorization": "Bearer " + os.environ["AGENTS_API_KEY"]} if auth else {}
        if key:
            headers["Idempotency-Key"] = key
        event = {"rawPath": path, "headers": headers, "requestContext": {"http": {"method": method}},
                 "isBase64Encoded": True, "body": base64.b64encode(json.dumps(body or {}).encode()).decode()}
        result = index.handler(json.dumps(event).encode(), None)
        data = base64.b64decode(result["body"]) if result["isBase64Encoded"] else json.loads(result["body"] or "null")
        return result["statusCode"], data

    def create(self):
        status, data = self.call("POST", index.ROOT, {"agent": "codex"})
        self.assertEqual(status, 201)
        self.cloud.create.assert_called_once_with(template_id="template", team_id="team", timeout=600,
            metadata={"application": "example"}, network={"allow_public_traffic": False})
        return index.ROOT + "/" + data["id"]

    def wait_turn(self, path):
        end = time.monotonic() + 5
        while time.monotonic() < end:
            status, data = self.call("GET", path)
            self.assertEqual(status, 200)
            if data["status"] != "running":
                return data
            time.sleep(0.02)
        self.fail("turn timed out")

    def test_two_turns_replay_and_immutable_artifacts(self):
        gate = threading.Event()
        threads = []

        async def model(workspace, home, request, previous, remember):
            threads.append(previous)
            gate.wait(3)
            remember("thread-1")
            (workspace / "result.md").write_text(request["text"])
            return request["text"]

        self.enter(patch.object(worker, "run_codex", side_effect=model))
        session = self.create()
        events = session + "/events"
        status, first = self.call("POST", events, message("31"), "first")
        self.assertEqual(status, 202)
        self.assertEqual(self.call("POST", events, message("31"), "first"), (202, first))
        self.assertEqual(self.call("POST", events, message("38"), "first")[0], 409)
        self.assertEqual(self.call("POST", events, message("38"), "second")[0], 409)
        gate.set()
        first_path = session + "/turns/" + first["id"]
        self.assertEqual(self.wait_turn(first_path)["output_text"], "31")
        self.assertEqual(self.call("POST", events, message("31"), "first")[0], 200)
        _, second = self.call("POST", events, message("38"), "second")
        second_path = session + "/turns/" + second["id"]
        self.assertEqual(self.wait_turn(second_path)["artifacts"], ["result.md"])
        self.assertEqual(threads, [None, "thread-1"])
        self.assertEqual(self.call("GET", first_path + "/artifacts/result.md"), (200, b"31"))
        self.assertEqual(self.call("GET", second_path + "/artifacts/result.md"), (200, b"38"))
        self.assertEqual(self.call("GET", session)[1]["sandbox_state"], "running")
        self.assertEqual(self.call("DELETE", session), (204, None))
        self.cloud.kill.assert_called_once_with("test-sandbox", team_id="team")

    def test_auth_ownership_and_validation_precede_work(self):
        self.assertEqual(self.call("POST", index.ROOT, auth=False)[0], 401)
        self.assertEqual(self.call("POST", index.ROOT, {"agent": "other"})[0], 400)
        self.cloud.create.assert_not_called()
        self.assertEqual(self.call("DELETE", index.ROOT + "/foreign." + "0" * 32)[0], 404)
        self.cloud.kill.assert_not_called()
        session = self.create()
        self.assertEqual(self.call("POST", session + "/events", message("hi"))[0], 400)
        self.assertEqual(self.call("POST", session + "/events", {"events": []}, "k")[0], 400)
        self.cloud.connect.assert_not_called()

    def test_bad_ingress_cleans_up_and_keeps_failed_cleanup_addressable(self):
        self.sb.traffic_access_token = None
        self.assertEqual(self.call("POST", index.ROOT)[0], 502)
        self.sb.kill.assert_called_once()
        self.sb.get_host.return_value = "other.invalid"
        self.sb.traffic_access_token = "traffic"
        self.sb.kill.side_effect = RuntimeError()
        status, error = self.call("POST", index.ROOT)
        self.assertEqual((status, error["error"]), (503, "sandbox_cleanup_pending"))
        self.assertEqual(self.call("DELETE", index.ROOT + "/" + error["id"])[0], 204)

    def test_artifact_bounds_and_interrupted_turn(self):
        report = self.runtime.workspace / "result.md"
        report.symlink_to(self.directory / "turns.db")
        self.assertIsNone(worker.snapshot(self.runtime.workspace))
        report.unlink()
        report.mkdir()
        self.assertIsNone(worker.snapshot(self.runtime.workspace))
        report.rmdir()
        report.write_bytes(b"a" * (worker.ARTIFACT_LIMIT + 1))
        self.assertIsNone(worker.snapshot(self.runtime.workspace))
        with self.runtime.db:
            self.runtime.db.execute("INSERT INTO turns(id,status) VALUES('pending','running')")
        restored = worker.Worker(self.directory)
        self.addCleanup(restored.db.close)
        self.assertEqual(restored.read("pending", False)[1]["error"], "worker_restarted")
