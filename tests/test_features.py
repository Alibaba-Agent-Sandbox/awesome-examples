import base64
import json
import os
from unittest.mock import patch
import unittest

import test_sessions
from test_sessions import message
import model_proxy
import index
import worker


class FileFlowTests(unittest.TestCase):
    setUp = test_sessions.SessionTests.setUp
    enter = test_sessions.SessionTests.enter
    call = test_sessions.SessionTests.call
    create = test_sessions.SessionTests.create
    wait_turn = test_sessions.SessionTests.wait_turn

    def test_input_multiple_outputs_progress_and_missing_artifact(self):
        session = self.create()
        status, source = self.call("POST", session + "/files", {
            "path": "sales.csv", "content_base64": base64.b64encode(b"units\n12\n19\n7\n").decode()})
        self.assertEqual(status, 201)
        self.assertEqual(source["path"], "inputs/sales.csv")
        self.assertEqual(self.call("GET", session + "/files")[1]["data"][0]["id"], source["id"])
        self.assertEqual(self.call("GET", session + "/files/" + source["id"])[1]["size_bytes"], 14)
        self.assertEqual(self.call("GET", session + "/files/" + source["id"] + "/content")[1], b"units\n12\n19\n7\n")
        for path in ("../escape", "/absolute", ".config", "nested/file"):
            self.assertEqual(self.call("POST", session + "/files", {"path": path, "content_base64": ""})[0], 400)

        async def model(agent, workspace, home, request, previous, remember, progress):
            self.assertNotEqual(request["model_key"], os.environ["MODEL_API_KEY"])
            self.assertEqual(model_proxy.verify(request["model_key"])["sid"], session.rsplit("/", 1)[1])
            self.assertEqual((workspace / "inputs/sales.csv").read_bytes(), b"units\n12\n19\n7\n")
            remember("native-thread")
            progress("tool", "write_file", "completed")
            (workspace / "outputs/report.md").write_text("Total: 38")
            (workspace / "outputs/summary.json").write_text('{"total":38}')
            return "Saved.", {"input_tokens": 5, "output_tokens": 3}

        self.enter(patch.object(worker, "run_agent", side_effect=model))
        request = message("Analyze inputs/sales.csv")
        request["events"][0]["output_paths"] = ["report.md", "summary.json"]
        status, turn = self.call("POST", session + "/events", request, "files")
        self.assertEqual(status, 202)
        result = self.wait_turn(session + "/turns/" + turn["id"])
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["artifacts"], ["outputs/report.md", "outputs/summary.json"])
        self.assertEqual(result["native_usage"]["input_tokens"], 5)
        events = self.call("GET", session + "/turns/" + turn["id"] + "/events?order=asc")[1]["data"]
        self.assertEqual([(e["name"], e["status"]) for e in events], [("write_file", "completed")])
        artifacts = self.call("GET", session + "/artifacts")[1]["data"]
        self.assertEqual(len(artifacts), 2)
        request["events"][0]["output_paths"] = ["missing.json"]
        self.assertEqual(self.call("POST", session + "/events", request, "files")[0], 409)
        _, turn = self.call("POST", session + "/events", request, "missing")
        result = self.wait_turn(session + "/turns/" + turn["id"])
        self.assertEqual((result["status"], result["error"]["message"]), ("failed", "expected_artifact_missing"))
        self.assertEqual(len(self.call("GET", session + "/artifacts")[1]["data"]), 2)
        self.assertEqual(self.call("DELETE", session + "/files/" + source["id"])[0], 200)
        self.assertFalse((self.runtime.workspace / source["path"]).exists())

    def test_create_idempotency_is_explicitly_rejected(self):
        self.assertEqual(self.call("POST", "/v1/agents/sessions", key="create")[0], 400)
        self.cloud.create.assert_not_called()

    def test_missing_model_credential_does_not_create_sandbox(self):
        with patch.dict(os.environ, {"MODEL_API_KEY": ""}):
            status, error = self.call("POST", "/v1/agents/sessions")
        self.assertEqual((status, error["error"]["code"]), (503, "model_auth_not_configured"))
        self.cloud.create.assert_not_called()

    def test_model_configuration_change_does_not_silently_change_session(self):
        session = self.create()
        with patch.dict(os.environ, {"MODEL_NAME": "different-model"}):
            status, error = self.call("POST", session + "/events", message("Run a task"))
        self.assertEqual((status, error["error"]["code"]), (409, "model_configuration_changed"))
        self.assertEqual(self.call("GET", session + "/turns")[1]["data"], [])

    def test_oversized_output_fails_turn_without_publishing_snapshots(self):
        session = self.create()

        async def model(agent, workspace, home, request, previous, remember, progress):
            remember("native-thread")
            (workspace / "outputs/report.md").write_bytes(b"x" * (1024 * 1024 + 1))
            return "Saved.", None

        self.enter(patch.object(worker, "run_agent", side_effect=model))
        request = message("Write the report")
        request["events"][0]["output_paths"] = ["report.md"]
        _, turn = self.call("POST", session + "/events", request)
        result = self.wait_turn(session + "/turns/" + turn["id"])
        self.assertEqual((result["status"], result["error"]["message"]), ("failed", "artifact_too_large"))
        self.assertEqual(self.call("GET", session + "/artifacts")[1]["data"], [])


class ProxyTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {"SANDBOX_API_KEY": "tenant-key", "AGENT_ID": "codex",
            "SANDBOX_REGION": "cn-hangzhou", "SANDBOX_TEAM_ID": "team", "EXAMPLE_NAME": "test-app",
            "MODEL_PROXY_URL": "https://serving.example", "MODEL_BASE_URL": "https://models.example",
            "MODEL_NAME": "fixture", "MODEL_API_KEY": "long-lived-fixture"}, clear=True)
        self.env.start()
        self.addCleanup(self.env.stop)

    def test_short_credential_scope_expiry_and_tampering(self):
        with patch.object(model_proxy.time, "time", return_value=1000):
            issued = model_proxy.credentials("session-a")
            self.assertEqual(issued["credential_expires_at"], 1240)
            self.assertNotIn("long-lived-fixture", json.dumps(issued))
            self.assertEqual(model_proxy.verify(issued["model_key"])["sid"], "session-a")
            with self.assertRaises(model_proxy.ProxyError):
                model_proxy.verify(issued["model_key"] + "x")
            with patch.dict(os.environ, {"MODEL_NAME": "different"}):
                with self.assertRaises(model_proxy.ProxyError):
                    model_proxy.verify(issued["model_key"])
        with patch.object(model_proxy.time, "time", return_value=1240):
            with self.assertRaises(model_proxy.ProxyError):
                model_proxy.verify(issued["model_key"])

    def test_temporary_credential_stays_bound_to_its_deployment(self):
        issued = model_proxy.credentials("session-a")
        self.assertNotIn("tenant-key", json.dumps(issued))
        for name, value in {"EXAMPLE_NAME": "other-app", "SANDBOX_TEAM_ID": "other-team",
                "SANDBOX_REGION": "ap-southeast-1", "MODEL_PROXY_URL": "https://other.example",
                "SANDBOX_API_KEY": "other-team-key"}.items():
            with self.subTest(field=name), patch.dict(os.environ, {name: value}):
                with self.assertRaises(model_proxy.ProxyError) as caught:
                    model_proxy.verify(issued["model_key"])
                self.assertEqual(caught.exception.status, 401)
        self.assertEqual(model_proxy.verify(issued["model_key"])["sid"], "session-a")

    def test_public_business_routes_do_not_unlock_model_proxy(self):
        for headers in ({}, {"authorization": "Bearer arbitrary-client-value"},
                {"authorization": "Bearer " + index.public_id("test-sandbox")}):
            with self.subTest(headers_present=bool(headers)), patch.object(model_proxy.httpx, "stream") as upstream:
                event = {"rawPath": "/model/v1/responses", "headers": headers,
                         "requestContext": {"http": {"method": "POST"}}, "body": '{"model":"fixture"}'}
                result = index.handler(json.dumps(event), None)
                self.assertEqual(result["statusCode"], 401)
                self.assertEqual(json.loads(result["body"])["error"]["code"], "invalid_or_expired_model_credential")
                upstream.assert_not_called()

    def test_qoder_personal_token_is_explicit_and_does_not_use_sa_exchange(self):
        with patch.dict(os.environ, {"AGENT_ID": "qoder", "QODER_PAT": "personal-fixture",
                "QODER_SERVICE_ACCOUNT_KEY": "", "MODEL_PROXY_URL": ""}):
            with patch.object(model_proxy.httpx, "post") as exchange:
                issued = model_proxy.credentials("s")
                self.assertEqual(issued["qoder_auth"], "pat")
                self.assertEqual(issued["model_key"], "personal-fixture")
                self.assertIsNone(issued["credential_expires_at"])
                exchange.assert_not_called()
            with patch.dict(os.environ, {"QODER_SERVICE_ACCOUNT_KEY": "sa-fixture"}):
                with self.assertRaises(model_proxy.ProxyError) as caught:
                    model_proxy.credentials("s")
                self.assertEqual(caught.exception.code, "ambiguous_qoder_auth_configuration")

    def test_disallowed_model_and_route_never_reach_upstream(self):
        token = model_proxy.credentials("s")["model_key"]
        for path, model in (("/model/v1/models", "fixture"), ("/model/v1/responses", "other")):
            with patch.object(model_proxy.httpx, "stream") as upstream:
                with self.assertRaises(model_proxy.ProxyError):
                    model_proxy.handle(path, {"authorization": "Bearer " + token}, json.dumps({"model": model}).encode())
                upstream.assert_not_called()

    def test_qoder_exchange_retains_long_lived_key_and_requires_short_ttl(self):
        import httpx
        with patch.dict(os.environ, {"AGENT_ID": "qoder", "QODER_SERVICE_ACCOUNT_KEY": "long-lived-sa"}):
            os.environ.pop("MODEL_BASE_URL", None)  # Qoder uses its fixed official exchange endpoint.
            headers = {"authorization": "Bearer " + model_proxy.credentials("s")["model_key"]}
            with patch.object(model_proxy.httpx, "post", return_value=httpx.Response(200,
                    json={"access_token": "short-sat", "expires_in": 240})) as upstream:
                _, _, body = model_proxy.handle("/model/qoder-token", headers, b"{}")
                self.assertEqual(json.loads(body)["token"], "short-sat")
                self.assertNotIn(b"long-lived-sa", body)
                self.assertEqual(upstream.call_args.kwargs["json"]["scope"], "models.read chat.completions")
                self.assertEqual(upstream.call_args.kwargs["headers"]["Authorization"], "Bearer long-lived-sa")
            with patch.object(model_proxy.httpx, "post", return_value=httpx.Response(200,
                    json={"access_token": "long-token", "expires_in": 86400})):
                with self.assertRaises(model_proxy.ProxyError):
                    model_proxy.handle("/model/qoder-token", headers, b"{}")
