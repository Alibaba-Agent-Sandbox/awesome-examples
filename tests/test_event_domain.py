import base64
import importlib.util
import json
import os
from pathlib import Path
import unittest
from unittest.mock import Mock, patch


source = Path(__file__).resolve().parents[1] / "event-domain" / "event_page.py"
spec = importlib.util.spec_from_file_location("event_page", source)
page = importlib.util.module_from_spec(spec)
spec.loader.exec_module(page)

HOST = "qoder-demo.cn-hangzhou.fcapp.run"
ENDPOINT = "https://" + HOST
DOMAIN = "qoder-demo.fcv3.1234567890123456.cn-hangzhou.fc.devsapp.net"
CONFIG = {"agent": "qoder", "model": "fixture"}
ORIGIN = "https://workshop.example.org"


def response(status, data, headers=None):
    result = Mock(status=status)
    result.getheader.side_effect = (headers or {}).get
    result.read.return_value = data if isinstance(data, bytes) else json.dumps(data).encode()
    return result


class EventModelTests(unittest.TestCase):
    def invoke(self, upstream=None, *, pat="fixture-pat", **changes):
        event = {"rawPath": "/api/models", "requestContext": {"http": {"method": "POST"}},
                 "headers": {"Content-Type": "application/json; charset=utf-8", "Origin": ORIGIN,
                             "Authorization": "private-header", "Cookie": "private-header"},
                 "body": json.dumps({"pat": pat}), **changes}
        with patch.dict(os.environ, EVENT_ORIGIN=ORIGIN), patch("http.client.HTTPSConnection") as connect:
            conn = connect.return_value
            conn.getresponse.side_effect = [upstream]
            result = page.handler(json.dumps(event), None)
        if upstream is None:
            connect.assert_not_called()
        else:
            connect.assert_called_once()
            self.assertEqual(connect.call_args.args, ("api.qoder.com",))
            self.assertGreater(connect.call_args.kwargs["timeout"], 0)
            conn.request.assert_called_once_with("GET", "/api/v1/cloud/models",
                                                 headers={"Authorization": "Bearer " + pat})
            conn.close.assert_called_once()
        self.assertEqual(result["headers"]["Cache-Control"], "no-store")
        self.assertNotIn(pat, repr(result))
        self.assertNotIn("private-marker", repr(result))
        data = json.loads(result["body"])
        if result["statusCode"] != 200:
            self.assertEqual(set(data), {"error"})
            self.assertRegex(data["error"], r"[\u4e00-\u9fff]")
        return result["statusCode"], data

    def test_projects_enabled_models_for_this_pat_only(self):
        first = {"id": "mode-1", "display_name": "基础（Standard）", "is_enabled": True,
                 "extra": "private-marker"}
        ignored = [None, {"id": "incomplete"}, {**first, "id": None}, {**first, "display_name": " "},
                   {**first, "id": "fixture-pat"}, {**first, "display_name": "reflected fixture-pat"},
                   *({**first, "source": s} for s in ("user", "custom", "unknown", [])),
                   *({**first, "is_enabled": v} for v in ("false", 1, False, None))]
        entries = [first, {**first, "id": "mode-2", "source": None},
                   {**first, "id": "ultimate", "source": "system"}, *ignored]
        upstream = response(200, {"data": entries, "has_more": False, "other": "private-marker"})
        self.assertEqual(self.invoke(upstream), (200, {"models": [
            {"id": entry, "name": first["display_name"]} for entry in ("mode-1", "mode-2", "ultimate")]}))
        upstream.read.assert_called_once_with(page.CATALOG_LIMIT + 1)
        other = {"id": "mode-3", "display_name": "Pro", "is_enabled": True, "source": "organization"}
        body = base64.b64encode(b'{"pat":"second-pat"}').decode()
        self.assertEqual(self.invoke(response(200, {"data": [other]}), pat="second-pat",
                                     isBase64Encoded=True, body=body),
                         (200, {"models": [{"id": "mode-3", "name": "Pro"}]}))
        for entries in ([], ignored):
            self.assertEqual(self.invoke(response(200, {"data": entries}))[0], 422)

    def test_bad_model_requests_never_leave_the_workshop(self):
        for pat in (None, [], 12, "", "a b", "a\r\nb", "a\x00", "令牌", "a" * 1025):
            self.assertEqual(self.invoke(body=json.dumps({"pat": pat}))[0], 400)
        for body in ("", "{", "[]", "{}", json.dumps({"endpoint": ENDPOINT}),
                     json.dumps({"pat": "fixture-pat", "endpoint": ENDPOINT})):
            self.assertEqual(self.invoke(body=body)[0], 400)
        self.assertEqual(self.invoke(body="?", isBase64Encoded=True)[0], 400)
        self.assertEqual(self.invoke(rawQueryString="pat=fixture-pat")[0], 400)
        self.assertEqual(self.invoke(requestContext={"http": {"method": "GET"}})[0], 405)
        self.assertEqual(self.invoke(headers={"Origin": ORIGIN, "Content-Type": "text/plain"})[0], 415)
        for origin in ("", "https://other.example.org", "http://workshop.example.org"):
            self.assertEqual(self.invoke(headers={"Origin": origin, "Content-Type": "application/json"})[0], 403)
        self.assertEqual(self.invoke(rawPath="/api/domain",
                                     body=json.dumps({"pat": "fixture-pat", "endpoint": ENDPOINT}))[0], 400)

    def test_catalog_failures_and_redirects_are_sanitized_without_retries(self):
        for status in (401, 403, 429, 302, 307, 503):
            result = self.invoke(response(status, {"error": "private-marker"}, {"Location": ENDPOINT}))
            self.assertEqual(result[0], status if status in (401, 403, 429) else 502)
        for failure in (OSError("private-marker"), TimeoutError("private-marker"), response(200, b"private-marker"),
                        response(200, {"data": {}}), response(200, b" " * page.CATALOG_LIMIT + b'{"data":[]}')):
            self.assertEqual(self.invoke(failure)[0], 504 if isinstance(failure, TimeoutError) else 502)


class EventPlayTests(unittest.TestCase):
    root = "/v1/agents/sessions"
    session = root + "/sbx-session." + "a" * 32
    file = session + "/files/file_" + "b" * 32
    artifact = session + "/artifacts/art_" + "c" * 32
    turn = session + "/turns/turn_" + "d" * 32

    def invoke(self, payload, upstream=None, *, encoded=False, **changes):
        body = json.dumps({"endpoint": ENDPOINT + "/", "method": "GET", "path": "/ui/config", **payload})
        event = {"rawPath": "/api/play", "requestContext": {"http": {"method": "POST"}},
                 "headers": {"Origin": ORIGIN, "Content-Type": "application/json; charset=utf-8",
                             "Cookie": "private-marker", "Authorization": "private-marker"},
                 "isBase64Encoded": encoded,
                 "body": base64.b64encode(body.encode()).decode() if encoded else body, **changes}
        with patch.dict(os.environ, EVENT_ORIGIN=ORIGIN), patch("http.client.HTTPSConnection") as connect:
            conn = connect.return_value
            conn.getresponse.side_effect = [upstream]
            result = page.handler(json.dumps(event), None)
        if upstream is None:
            connect.assert_not_called()
            self.assertGreaterEqual(result["statusCode"], 400)
            self.assertIsInstance(json.loads(result["body"])["error"]["code"], str)
        else:
            creating = payload.get("method") == "POST" and payload.get("path") == self.root
            connect.assert_called_once_with(HOST, timeout=90 if creating else 40)
            conn.request.assert_called_once()
            conn.close.assert_called_once()
            self.sent = conn.request.call_args
            self.assertNotIn("private-marker", repr(self.sent))
        if upstream is None or isinstance(upstream, Exception):
            self.assertEqual(result["headers"]["X-Workshop-Source"], "relay")
            for name in ("X-Workshop-Upstream-Status", "X-Workshop-Fc-Id", "X-Workshop-Request-Id"):
                self.assertNotIn(name, result["headers"])
        else:
            self.assertEqual(result["headers"]["X-Workshop-Upstream-Status"], str(upstream.status))
        self.assertEqual(result["headers"]["Cache-Control"], "no-store")
        self.assertNotIn("private-marker", repr(result))
        return result

    def test_config_and_all_session_operations(self):
        self.assertEqual(json.loads(self.invoke({}, response(200, CONFIG))["body"]), CONFIG)
        self.assertEqual(self.sent.args, ("GET", "/ui/config"))
        self.assertEqual(self.sent.kwargs, {"headers": {}, "body": None})
        ids = {"session_id": self.session.split("/")[-1], "turn_id": self.turn.split("/")[-1],
               "file_id": self.file.split("/")[-1], "artifact_id": self.artifact.split("/")[-1]}
        paths = json.loads((source.parents[1] / "shared/serving/ui/openapi.json").read_text())["paths"]
        for template, methods in paths.items():
            if not template.startswith(self.root):
                continue
            path = template.format(**ids)
            for method in methods.keys() - {"parameters"}:
                with self.subTest(method=method, path=path):
                    error = {"error": {"code": "session_not_found"}}
                    result = self.invoke({"path": path, "method": method.upper()}, response(404, error))
                    self.assertEqual(self.sent.args, (method.upper(), path))
                    self.assertEqual((result["statusCode"], json.loads(result["body"])), (404, error))
        for path in (self.turn + "/events?limit=100&order=desc",
                     self.session + "/artifacts?after=art_abc&environment_id=sbx-1"):
            self.invoke({"path": path}, response(200, {"object": "list", "data": []}))
            self.assertEqual(self.sent.args, ("GET", path))

    def test_message_preserves_inner_request_ids_and_key(self):
        headers = {"Idempotency-Key": "first-send", "OpenAI-Beta": "agents=v1"}
        body = {"events": [{"type": "agent.session.input.message", "input": [{"text": "测试"}]}]}
        fc_id, request_id = "1-654321ab-012345-6789abcdef01", "req_" + "e" * 32
        result = self.invoke({"path": self.session + "/events", "method": "POST", "body": body, "headers": headers},
                             response(202, {"id": "turn"}, {"X-Fc-Request-Id": fc_id, "X-Request-ID": request_id,
                                                          "Set-Cookie": "private-marker"}))
        self.assertEqual(self.sent.kwargs["headers"], {**headers, "Content-Type": "application/json"})
        self.assertEqual(json.loads(self.sent.kwargs["body"]), body)
        self.assertEqual(result["statusCode"], 202)
        self.assertEqual(result["headers"]["X-Workshop-Source"], "target")
        self.assertEqual(result["headers"]["X-Workshop-Fc-Id"], fc_id)
        self.assertEqual(result["headers"]["X-Workshop-Request-Id"], request_id)
        result = self.invoke({}, response(200, CONFIG, {"X-Request-ID": fc_id}))
        self.assertEqual(result["headers"]["X-Workshop-Request-Id"], fc_id)

    def test_full_size_file_upload_and_binary_download(self):
        content = bytes(range(256)) * 4096
        body = {"content_base64": base64.b64encode(content).decode(), "path": "input.bin"}
        result = self.invoke({"method": "POST", "path": self.session + "/files", "body": body},
                             response(201, {"id": "file"}), encoded=True)
        self.assertEqual(result["statusCode"], 201)
        self.assertEqual(json.loads(self.sent.kwargs["body"]), body)
        for path in (self.artifact + "/content", self.file + "/content", self.turn + "/artifacts/result.md"):
            upstream = response(200, content, {"Content-Type": "application/octet-stream",
                                               "Content-Disposition": "private-marker", "X-Request-ID": "private-marker"})
            result = self.invoke({"path": path}, upstream)
            self.assertTrue(result["isBase64Encoded"])
            self.assertEqual(result["headers"]["X-Workshop-Source"], "target")
            self.assertEqual(base64.b64decode(result["body"], validate=True), content)
            self.assertEqual(result["headers"]["Content-Disposition"], "attachment")

    def test_only_same_origin_session_requests_are_forwarded(self):
        for changes in ({"requestContext": {"http": {"method": "GET"}}}, {"rawQueryString": "target=X"},
                        {"headers": {"Origin": "https://outside.example.org", "Content-Type": "application/json"}},
                        {"headers": {"Origin": ORIGIN, "Content-Type": "text/plain"}},
                        {"body": "?", "isBase64Encoded": True}, {"body": "[]"}):
            self.invoke({}, **changes)
        for endpoint in ("http://" + HOST, ENDPOINT + "/ui", ENDPOINT + ".example.com", "https://other.invalid",
                         "https://user@" + HOST, ENDPOINT + ":8080", None):
            self.invoke({"endpoint": endpoint})
        for path in ("/ui", "/model/example", "/v1/agents/preview-domain", self.session + "/../events",
                     self.session + "/%2e%2e", self.session + "/items?limit=1&limit=2", self.session + "/files?pat=x",
                     self.session + "/files?order=asc#fragment", self.turn + "/events?environment_id=test", []):
            self.invoke({"path": path})
        for fields in ({"method": "DELETE"}, {"method": "POST", "path": "/v1/agents/preview-domain"},
                       {"method": []}, {"body": {}}, {"pat": "x"}, {"headers": {"Authorization": "x"}},
                       {"headers": {"Idempotency-Key": "test"}}, {"headers": {"OpenAI-Beta": "test\n"}}):
            self.invoke(fields)
        self.assertEqual(self.invoke({}, body=" " * (2 * 1024 * 1024 + 1))["statusCode"], 413)

    def test_distinguishes_target_errors_from_relay_errors_without_replay(self):
        payload = {"method": "POST", "path": self.root, "body": {}}
        ids = {"X-Fc-Request-Id": "1-654321ab-012345-6789abcdef01", "X-Request-ID": "req_" + "a" * 32}
        error = {"error": {"code": "serving_request_failed"}}
        upstream = response(502, error, {**ids, "X-Workshop-Source": "relay", "X-Workshop-Upstream-Status": "200"})
        result = self.invoke(payload, upstream)
        self.assertEqual((result["statusCode"], json.loads(result["body"])), (502, error))
        self.assertEqual(result["headers"]["X-Workshop-Source"], "target")
        self.assertEqual(result["headers"]["X-Workshop-Fc-Id"], ids["X-Fc-Request-Id"])
        self.assertEqual(result["headers"]["X-Workshop-Request-Id"], ids["X-Request-ID"])
        for upstream, status, code in ((TimeoutError(), 504, "play_timeout"), (OSError(), 502, "play_unreachable")):
            result = self.invoke(payload, upstream)
            self.assertEqual((result["statusCode"], json.loads(result["body"])["error"]["code"]), (status, code))

    def test_relay_preserves_target_trace_when_response_cannot_be_forwarded(self):
        ids = {"X-Fc-Request-Id": "1-654321ab-012345-6789abcdef01", "X-Request-ID": "req_" + "a" * 32}
        slow = response(200, {}, ids)
        slow.read.side_effect = TimeoutError()
        for upstream in (response(307, {}, {**ids, "Location": "https://private-marker.example.org"}),
                         response(403, b"private-marker", ids), response(502, b"<html>private-marker</html>", ids),
                         response(200, [], ids), slow):
            result = self.invoke({"method": "POST", "path": self.root, "body": {}}, upstream)
            self.assertEqual(result["statusCode"], 504 if upstream is slow else 502)
            self.assertEqual(result["headers"]["X-Workshop-Source"], "relay")
            self.assertEqual(result["headers"]["X-Workshop-Fc-Id"], ids["X-Fc-Request-Id"])
            self.assertEqual(result["headers"]["X-Workshop-Request-Id"], ids["X-Request-ID"])
            self.assertNotIn("Location", result["headers"])
        for raw, mime in ((b"<html/>", "text/html"), (b"x" * (1024 * 1024 + 1), "application/octet-stream")):
            result = self.invoke({"path": self.artifact + "/content"}, response(200, raw, {"Content-Type": mime}))
            self.assertEqual(result["statusCode"], 502)
            self.assertEqual(result["headers"]["X-Workshop-Source"], "relay")


class EventDomainTests(unittest.TestCase):
    def invoke(self, payload, *replies, encoded=False, content_type="application/json", origin=ORIGIN):
        body = json.dumps(payload)
        event = {"rawPath": "/api/domain", "requestContext": {"http": {"method": "POST"}},
                 "headers": {"Content-Type": content_type, "X-Test": "private-marker", "Origin": origin},
                 "isBase64Encoded": encoded,
                 "body": base64.b64encode(body.encode()).decode() if encoded else body}
        with patch.dict(os.environ, EVENT_ORIGIN=ORIGIN), patch("http.client.HTTPSConnection") as connect:
            conn = connect.return_value
            conn.getresponse.side_effect = replies
            result = page.handler(json.dumps(event), None)
        self.requests = conn.request.call_args_list
        for call in connect.call_args_list:
            self.assertEqual(call.args[0], HOST)
            self.assertGreater(call.kwargs["timeout"], 0)
        if not replies:
            connect.assert_not_called()
        self.assertNotIn("private-marker", repr(self.requests))
        return result["statusCode"], json.loads(result["body"])

    def assert_error(self, response):
        status, data = response
        self.assertGreaterEqual(status, 400)
        self.assertEqual(set(data), {"error"})
        self.assertRegex(data["error"], r"[\u4e00-\u9fff]")
        self.assertNotIn("private-marker", data["error"])

    def test_only_fixed_requests_and_verified_ui_url(self):
        for scheme, suffix in (("http", ""), ("https", "/")):
            with self.subTest(scheme=scheme):
                expected = {"domain_name": DOMAIN, "url": f"{scheme}://{DOMAIN}/ui"}
                result = self.invoke({"endpoint": ENDPOINT + suffix}, response(200, CONFIG),
                                     response(200, {**expected, "extra": "private-marker"}),
                                     encoded=bool(suffix))
                self.assertEqual(result, (200, expected))
                self.assertEqual([call.args[:2] for call in self.requests],
                                 [("GET", "/ui/config"), ("POST", "/v1/agents/preview-domain")])
                sent = self.requests[1].kwargs
                self.assertEqual(json.loads(sent["body"]), {})
                self.assertEqual(sent["headers"]["Content-Type"], "application/json")

    def test_bad_inputs_never_connect(self):
        for endpoint in (None, "", "http://" + HOST, ENDPOINT + "/ui", ENDPOINT + "?query",
                         ENDPOINT + "#fragment", ENDPOINT + ":8443", "https://user@" + HOST,
                         "https://extra." + HOST, "https://demo.ap-southeast-1.fcapp.run",
                         ENDPOINT + ".example.org", "https://example.org"):
            with self.subTest(endpoint=endpoint):
                self.assert_error(self.invoke({"endpoint": endpoint}))
        self.assert_error(self.invoke({"endpoint": ENDPOINT, "extra": 1}))
        self.assert_error(self.invoke({"endpoint": ENDPOINT}, content_type="text/plain"))
        self.assert_error(self.invoke({"endpoint": ENDPOINT}, origin="https://other.example.org"))
        self.assertEqual(self.invoke({"endpoint": ENDPOINT}, origin="http://workshop.example.org")[0], 403)

    def test_fc_missing_header_points_to_trigger_authentication(self):
        for prefix in ([], [response(200, CONFIG)]):
            status, data = self.invoke({"endpoint": ENDPOINT}, *prefix,
                                       response(400, {"Code": "MissingRequiredHeader", "Message": "private-marker"}))
            self.assertEqual(status, 400)
            self.assertIn("认证方式", data["error"])
            self.assertNotIn("private-marker", data["error"])
            self.assertEqual(len(self.requests), len(prefix) + 1)

    def test_another_agent_never_receives_an_issuance_request(self):
        self.assert_error(self.invoke({"endpoint": ENDPOINT}, response(200, {"agent": "codex"})))
        self.assertEqual([call.args[0] for call in self.requests], ["GET"])

    def test_serving_failure_identifies_the_failed_request_and_possible_checks(self):
        fc_id = "1-654321ab-012345-6789abcdef01"
        serving_id = "req_" + "a" * 32
        failure = response(502, {"error": {"code": "serving_request_failed", "message": "private-marker"}},
                           {"X-Fc-Request-Id": fc_id, "X-Request-ID": serving_id})
        status, data = self.invoke({"endpoint": ENDPOINT}, response(200, CONFIG), failure)
        self.assert_error((status, data))
        self.assertEqual(status, 502)
        for expected in ("域名管理", "执行角色", "权限", "fc:GetFunction", "同名角色", "EXAMPLE_NAME", "后缀", "HTTP 502",
                         "serving_request_failed", "FC Request ID", fc_id):
            self.assertIn(expected, data["error"])
        self.assertNotIn(serving_id, data["error"])
        self.assertEqual([call.args[0] for call in self.requests], ["GET", "POST"])

    def test_domain_error_hints_preserve_only_known_codes(self):
        for code, hint in (("domain_binding_pending", "签发"), ("domain_binding_conflict", "其他绑定"),
                           ("domain_helper_cleanup_pending", "serverless-devs-check"),
                           ("domain_issuer_unavailable", "签发服务"), ("domain_account_not_configured", "FC_ACCOUNT_ID"),
                           ("invalid_domain_target", "SANDBOX_REGION")):
            with self.subTest(code=code):
                failure = response(502, {"error": {"code": code}, "helper_function": "private-marker"})
                status, data = self.invoke({"endpoint": ENDPOINT}, response(200, CONFIG), failure)
                self.assert_error((status, data))
                self.assertEqual(status, 409 if code == "domain_binding_conflict" else 502)
                self.assertIn(hint, data["error"])
                self.assertIn(code, data["error"])
                self.assertEqual(len(self.requests), 2)

    def test_unknown_codes_and_untrusted_identifiers_are_not_reflected(self):
        for code in ("private-marker", ["serving_request_failed"], {"code": "private-marker"}, None):
            with self.subTest(code=code):
                failure = response(503, {"error": {"code": code, "message": "private-marker"}},
                                   {"X-Fc-Request-Id": "1-654321ab-012345-6789abcdef01,private-marker",
                                    "X-Request-ID": "req_" + "a" * 32 + "\nprivate-marker"})
                result = self.invoke({"endpoint": ENDPOINT}, response(200, CONFIG), failure)
                self.assert_error(result)
                text = result[1]["error"]
                self.assertIn("HTTP 503", text)
                self.assertIn("域名管理", text)
                self.assertNotIn("Request ID", text)
                self.assertNotIn("serving_request_failed", text)
                self.assertEqual(len(self.requests), 2)

    def test_config_failure_uses_valid_serving_request_id_as_fallback(self):
        serving_id = "req_" + "c" * 32
        failure = response(403, {}, {"X-Fc-Request-Id": "private-marker", "X-Request-ID": serving_id})
        result = self.invoke({"endpoint": ENDPOINT}, failure)
        self.assert_error(result)
        self.assertIn("检查配置 · HTTP 403", result[1]["error"])
        self.assertIn("Serving Request ID", result[1]["error"])
        self.assertIn(serving_id, result[1]["error"])
        self.assertEqual([call.args[0] for call in self.requests], ["GET"])

    def test_failed_config_never_issues_and_failed_issuance_never_replays(self):
        for step in ("config", "issue"):
            failures = {status: response(status, {"error": {"code": "private-marker"}})
                        for status in (301, 307, 401, 403, 404, 502)}
            failures.update(timeout=TimeoutError("private-marker"), invalid=response(200, b"private-marker"),
                            empty=response(200, {}))
            for case, failure in failures.items():
                with self.subTest(step=step, case=case):
                    replies = [failure] if step == "config" else [response(200, CONFIG), failure]
                    self.assert_error(self.invoke({"endpoint": ENDPOINT}, *replies))
                    self.assertEqual([call.args[0] for call in self.requests],
                                     ["GET"] if step == "config" else ["GET", "POST"])

    def test_mismatched_or_unexpected_domain_and_url_are_not_returned(self):
        for domain, url in ((DOMAIN, "https://other-" + DOMAIN + "/ui"),
                            (DOMAIN, "http://" + DOMAIN + "/ui?query"),
                            (DOMAIN, "http://" + DOMAIN + "/"),
                            ("other.example.org", "http://other.example.org/ui"),
                            ("demo.fcv3.123.cn-hangzhou.fc.devsapp.net",
                             "http://demo.fcv3.123.cn-hangzhou.fc.devsapp.net/ui")):
            with self.subTest(domain=domain, url=url):
                self.assert_error(self.invoke({"endpoint": ENDPOINT}, response(200, CONFIG),
                                              response(200, {"domain_name": domain, "url": url})))
                self.assertEqual(len(self.requests), 2)
