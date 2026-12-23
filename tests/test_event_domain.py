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


def response(status, data):
    result = Mock(status=status)
    result.read.return_value = data if isinstance(data, bytes) else json.dumps(data).encode()
    return result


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
