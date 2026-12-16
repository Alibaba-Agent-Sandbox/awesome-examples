import asyncio
import base64
import json
import os
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, patch
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from urllib.error import HTTPError

import httpx

import sys
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "shared" / name) for name in ("serving", "sandbox")]
import index
import worker
import files
from contract import validate_http


def message(text):
    return {"events": [{"type": "agent.session.input.message", "input": [
        {"role": "user", "content": [{"type": "input_text", "text": text}]}
    ]}]}


class SessionTests(unittest.TestCase):
    def setUp(self):
        env = {"SANDBOX_API_KEY": "tenant-key",
               "EXAMPLE_NAME": "example", "SANDBOX_TEAM_ID": "team", "SANDBOX_REGION": "cn-hangzhou",
               "SANDBOX_TEMPLATE_ID": "template", "MODEL_BASE_URL": "https://model.example", "MODEL_PROXY_URL": "https://serving.example",
               "MODEL_API_KEY": "model-key", "MODEL_NAME": "example-model"}
        self.enter(patch.dict(os.environ, env, clear=True))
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

    def call(self, method, path, body=None, key=None):
        headers = {}
        if key:
            headers["Idempotency-Key"] = key
        event = {"rawPath": urlsplit(path).path, "rawQueryString": urlsplit(path).query, "headers": headers, "requestContext": {"http": {"method": method}},
                 "isBase64Encoded": True, "body": base64.b64encode(json.dumps(body or {}).encode()).decode()}
        result = index.handler(json.dumps(event).encode(), None)
        data = base64.b64decode(result["body"]) if result["isBase64Encoded"] else json.loads(result["body"] or "null")
        validate_http(method, path, result["statusCode"], data)
        return result["statusCode"], data

    def create(self):
        status, data = self.call("POST", index.ROOT, {"agent": "codex"})
        self.assertEqual(status, 201)
        self.cloud.create.assert_called_once_with(template_id="template", team_id="team", timeout=600,
            metadata={"application": "example"}, network={"allow_public_traffic": False})
        return index.ROOT + "/" + data["id"]

    def test_template_name_selects_the_explicit_sdk_name_parameter(self):
        del os.environ["SANDBOX_TEMPLATE_ID"]
        os.environ["SANDBOX_TEMPLATE_NAME"] = "qoder-agents-demo"
        status, data = self.call("POST", index.ROOT, {"agent": "codex"})
        self.assertEqual(status, 201)
        self.cloud.create.assert_called_once_with(template_name="qoder-agents-demo", team_id="team", timeout=600,
            metadata={"application": "example"}, network={"allow_public_traffic": False})
        self.assertEqual(self.call("DELETE", index.ROOT + "/" + data["id"])[0], 200)

    def test_missing_or_conflicting_template_configuration_does_not_create(self):
        for values in ({"SANDBOX_TEMPLATE_ID": "", "SANDBOX_TEMPLATE_NAME": ""},
                       {"SANDBOX_TEMPLATE_ID": "template", "SANDBOX_TEMPLATE_NAME": "named"}):
            with self.subTest(values=values), patch.dict(os.environ, values):
                status, data = self.call("POST", index.ROOT, {"agent": "codex"})
                self.assertEqual((status, data["error"]["code"]), (503, "sandbox_template_not_configured"))
        self.cloud.create.assert_not_called()

    def wait_turn(self, path):
        end = time.monotonic() + 5
        while time.monotonic() < end:
            status, data = self.call("GET", path)
            self.assertEqual(status, 200)
            if data["status"] != "in_progress":
                return data
            time.sleep(0.02)
        self.fail("turn timed out")

    def test_two_turns_replay_and_immutable_artifacts(self):
        gate = threading.Event()
        threads = []

        async def model(agent, workspace, home, request, previous, remember, progress):
            threads.append(previous)
            gate.wait(3)
            remember("thread-1")
            (workspace / "result.md").write_text(request["text"])
            return request["text"], {"input_tokens": 7}

        self.enter(patch.object(worker, "run_agent", side_effect=model))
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
        self.assertEqual(self.call("POST", events, message("31"), "first")[0], 202)
        _, second = self.call("POST", events, message("38"), "second")
        second_path = session + "/turns/" + second["id"]
        self.assertEqual(self.wait_turn(second_path)["artifacts"], ["result.md"])
        self.assertEqual(threads, [None, "thread-1"])
        self.assertEqual(self.call("GET", first_path + "/artifacts/result.md"), (200, b"31"))
        self.assertEqual(self.call("GET", second_path + "/artifacts/result.md"), (200, b"38"))
        self.assertEqual(self.call("GET", session)[1]["status"], "idle")
        _, page = self.call("GET", session + "/turns?limit=1&order=asc")
        self.assertTrue(page["has_more"])
        _, next_page = self.call("GET", session + "/turns?limit=1&order=asc&after=" + page["last_id"])
        self.assertFalse(next_page["has_more"])
        self.assertEqual({page["first_id"], next_page["first_id"]}, {first["id"], second["id"]})
        self.assertEqual(self.call("GET", session + "/turns?order=bad")[0], 400)
        self.assertEqual(self.call("GET", session + "/turns?limit=2&limit=3")[0], 400)
        _, items = self.call("GET", second_path + "/items?order=asc")
        self.assertEqual([i["role"] for i in items["data"]], ["user", "assistant"])
        self.assertEqual(items["data"][1]["content"], [{"type": "output_text", "text": "38"}])
        self.assertEqual(self.call("GET", first_path + "/items?after=" + items["first_id"])[0], 400)
        self.assertEqual(len(self.call("GET", session + "/items")[1]["data"]), 4)
        artifact = next(a for a in self.call("GET", session + "/artifacts")[1]["data"]
                        if a["turn_id"] == second["id"])
        url = session + "/artifacts/" + artifact["id"]
        self.assertEqual(self.call("GET", url), (200, artifact))
        self.assertEqual(artifact["size_bytes"], 2)
        self.assertEqual(self.call("GET", url + "/content"), (200, b"38"))
        self.assertEqual(self.call("GET", session + "/artifacts?environment_id=other")[1]["data"], [])
        self.assertTrue(self.call("DELETE", url)[1]["deleted"])
        self.assertEqual(self.call("GET", second_path + "/artifacts/result.md")[0], 404)
        self.assertEqual(self.call("GET", first_path + "/artifacts/result.md"), (200, b"31"))
        self.assertEqual(self.call("DELETE", session), (200, {"object": "agent.session.deleted", "id": session.rsplit("/", 1)[1], "deleted": True}))
        self.cloud.kill.assert_called_once_with("test-sandbox", team_id="team")

    def test_session_ownership_and_validation_precede_work(self):
        self.assertEqual(self.call("POST", index.ROOT, {"agent": "other"})[0], 400)
        self.cloud.create.assert_not_called()
        self.assertEqual(self.call("DELETE", index.ROOT + "/foreign." + "0" * 32)[0], 404)
        self.cloud.kill.assert_not_called()
        session = self.create()
        self.assertEqual(self.call("POST", session + "/events", message("hi"), "bad key")[0], 400)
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
        self.assertEqual((status, error["error"]["code"]), (503, "sandbox_cleanup_pending"))
        self.assertEqual(self.call("DELETE", index.ROOT + "/" + error["id"])[0], 200)

    def test_artifact_bounds_and_interrupted_turn(self):
        report = self.runtime.workspace / "result.md"
        report.symlink_to(self.directory / "turns.db")
        with self.assertRaises(worker.AgentFailure):
            worker.capture_outputs(self.runtime.workspace, None)
        report.unlink()
        report.mkdir()
        with self.assertRaises(worker.AgentFailure):
            worker.capture_outputs(self.runtime.workspace, None)
        report.rmdir()
        report.write_bytes(b"a" * (files.FILE_LIMIT + 1))
        with self.assertRaises(worker.AgentFailure):
            worker.capture_outputs(self.runtime.workspace, None)
        with self.runtime.db:
            self.runtime.db.execute("INSERT INTO turns(id,status) VALUES('pending','in_progress')")
        restored = worker.Worker(self.directory)
        self.addCleanup(restored.db.close)
        self.assertEqual(restored.turn("pending")["error"], "worker_restarted")

    def test_initial_input_replacement_metadata_and_cancel(self):
        started = threading.Event()
        stopped = threading.Event()

        async def delayed(*args):
            started.set()
            try:
                await asyncio.sleep(20)
            finally:
                stopped.set()

        self.enter(patch.object(worker, "run_agent", side_effect=delayed))
        for bad in ({"stream": True}, {"input": " "}, {"metadata": {"a": 2}},
                    {"environment": {"type": "openai_hosted"}}, {"unknown": 1}):
            self.assertEqual(self.call("POST", index.ROOT, bad)[0], 400)
        self.cloud.create.assert_not_called()
        status, created = self.call("POST", index.ROOT, {"agent_id": "codex", "input": "compute",
                                                        "metadata": {"old": "x"}})
        self.assertEqual((status, created["object"]), (201, "agent.session"))
        session = index.ROOT + "/" + created["id"]
        self.assertTrue(started.wait(2))
        info = self.call("POST", session, {"metadata": {"new": "y"}})[1]
        self.assertEqual(info["metadata"], {"new": "y"})
        self.assertEqual(self.call("POST", session, {"metadata": None})[1]["metadata"], {})
        cancel = {"events": [{"type": "agent.session.input.cancel"}]}
        status, turn = self.call("POST", session + "/events", cancel, "stop")
        self.assertEqual(status, 202)
        self.assertEqual(self.wait_turn(session + "/turns/" + turn["id"])["status"], "cancelled")
        self.assertTrue(stopped.is_set())
        self.assertEqual(self.call("POST", session + "/events", cancel, "stop")[1]["id"], turn["id"])
        self.assertEqual(self.call("POST", session + "/events", cancel)[0], 409)
        self.assertEqual(self.call("GET", session + "/artifacts")[1]["data"], [])
        self.assertEqual(self.call("GET", session + "/events")[0], 501)
