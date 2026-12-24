import base64
from html.parser import HTMLParser
import json
import io
import os
from pathlib import Path
from types import SimpleNamespace
import sys
import unittest
import zipfile
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "shared/serving"))
import index
import playground


EXECUTION_ACTIONS = {
    "sandbox:ListTemplates", "fc:GetFunction", "fc:CreateFunction", "fc:DeleteFunction",
    "fc:GetService", "fc:CreateService", "fc:CreateTrigger", "fc:DeleteTrigger",
    "fc:GetCustomDomain", "fc:CreateCustomDomain",
}


class PlaygroundTests(unittest.TestCase):
    def call(self, path, method="GET", auth=None):
        headers = {} if auth is None else {"Authorization": "Bearer " + auth}
        return index.handler(json.dumps({"rawPath": path, "headers": headers,
            "requestContext": {"http": {"method": method}}, "body": "{}"}), None)

    def test_paste_ready_policy_limits_the_business_function_and_domain(self):
        directory = Path(__file__).resolve().parents[1] / "shared"
        demo = (directory / "qoder-role-demo.json").read_text()
        minimal = (directory / "qoder-role-minimal.json").read_text()
        self.assertEqual(demo, minimal.replace("REPLACE_ACCOUNT_ID", "*").replace(
            "REPLACE_FUNCTION_NAME", "agents-api-demo"))
        self.assertNotIn("REPLACE_", demo)
        actions = {}
        for statement in json.loads(demo)["Statement"]:
            for action in statement["Action"]:
                self.assertNotIn(action, actions)
                actions[action] = statement["Resource"]
        self.assertEqual(set(actions), EXECUTION_ACTIONS)
        prefix = "acs:fc:cn-hangzhou:*:"
        self.assertEqual(actions["fc:GetFunction"], [
            prefix + "functions/agents-api-demo",
            prefix + "services/serverless-devs-check/functions/domain*",
        ])
        for action in ("fc:GetCustomDomain", "fc:CreateCustomDomain"):
            self.assertEqual(actions[action], [
                prefix + "custom-domains/agents-api-demo.fcv3.*.cn-hangzhou.fc.devsapp.net",
            ])

    def test_disabled_has_no_public_routes_or_cloud_side_effects(self):
        with patch.dict(os.environ, {}, clear=True), patch.object(index, "cloud") as cloud:
            for value in ("", "false", "0", "yes"):
                os.environ["AGENTS_API_UI_ENABLED"] = value
                for path in (*playground.ASSETS, "/ui/config"):
                    self.assertEqual(self.call(path)["statusCode"], 404)
            cloud.assert_not_called()

    def test_configuration_is_available_without_application_key(self):
        with patch.dict(os.environ, {"AGENTS_API_UI_ENABLED": "true", "AGENT_ID": "qoder",
                "MODEL_NAME": "fixture"}, clear=True), patch.object(index, "cloud") as cloud:
            result = self.call("/ui/config")
            self.assertEqual(result["statusCode"], 200)
            self.assertEqual(json.loads(result["body"]), {"agent": "qoder", "model": "fixture"})
            cloud.assert_not_called()

    def test_offline_guide_links_and_json_downloads(self):
        class GuideLinks(HTMLParser):
            def handle_starttag(self, tag, attrs):
                if tag == "a":
                    links.append(dict(attrs))

        with zipfile.ZipFile(playground.DIRECTORY / "guides" / "agents-api-guides.zip") as archive:
            for page in ("QUICKSTART.html", "TRY-IMAGES.html"):
                links = []
                GuideLinks().feed(archive.read(page).decode())
                downloads = [link for link in links if "download" in link]
                for link in downloads:
                    self.assertNotIn("target", link)
                    scheme, data = link["href"].split(",", 1)
                    self.assertEqual(scheme, "data:application/json;base64")
                    self.assertEqual(base64.b64decode(data, validate=True), archive.read(link["download"]))
                if page == "QUICKSTART.html":
                    expected = {"qoder-env.json", "qoder-role-event.json"}
                    external = [link for link in links if link["href"].startswith("https://")]
                    self.assertTrue(external)
                    for link in external:
                        self.assertEqual(link["target"], "_blank")
                        self.assertTrue({"noopener", "noreferrer"} <= set(link["rel"].split()))
                else:
                    expected = {"qoder-env.json", "qoder-role-trust.json", "qoder-role-demo.json",
                                "qoder-role-minimal.json", "qoder-role-workshop.json"}
                self.assertEqual({link["download"] for link in downloads}, expected)

    def test_packaged_guide_downloads_match_sources_without_cloud_access(self):
        root = Path(__file__).resolve().parents[1]
        with patch.dict(os.environ, {"AGENTS_API_UI_ENABLED": "true"}, clear=True), patch.object(index, "cloud") as cloud:
            for name in ("TRY-IMAGES", "BEST-PRACTICES", "QUICKSTART"):
                result = self.call("/ui/guides/" + name + ".pdf")
                self.assertEqual(result["headers"]["Content-Type"], "application/pdf")
                self.assertIn("attachment", result["headers"]["Content-Disposition"])
                self.assertEqual(base64.b64decode(result["body"]), (playground.DIRECTORY / "guides" / (name + ".pdf")).read_bytes())
            result = self.call("/ui/guides/agents-api-guides.zip")
            self.assertEqual(result["headers"]["Content-Type"], "application/zip")
            with zipfile.ZipFile(io.BytesIO(base64.b64decode(result["body"]))) as archive:
                for name in ("TRY-IMAGES", "BEST-PRACTICES", "QUICKSTART"):
                    self.assertEqual(archive.read(name + ".md"), (root / "shared" / (name + ".md")).read_bytes())
                self.assertEqual(archive.read("images/experience/qoder-pat.webp"), (root / "shared/images/experience/qoder-pat.webp").read_bytes())
                self.assertEqual(archive.read("qoder-env.json"), (root / "shared/qoder-env.json").read_bytes())
                for name in ("qoder-role-trust.json", "qoder-role-minimal.json",
                             "qoder-role-demo.json", "qoder-role-workshop.json", "qoder-role-event.json"):
                    policy = (root / "shared" / name).read_bytes()
                    result = self.call("/ui/guides/" + name)
                    self.assertEqual(result["statusCode"], 200)
                    self.assertEqual(result["headers"]["Content-Type"], "application/json")
                    self.assertEqual(base64.b64decode(result["body"]), policy)
                    self.assertEqual(archive.read(name), policy)
                    if name == "qoder-role-event.json":
                        self.assertIn(name.encode(), archive.read("QUICKSTART.md"))
                        document = json.loads(policy)
                        self.assertEqual(document["Version"], "1")
                        statement, = document["Statement"]
                        self.assertCountEqual(statement.pop("Action"), EXECUTION_ACTIONS)
                        self.assertEqual(statement, {"Effect": "Allow", "Resource": "*"})
                        continue
                    self.assertIn(name.encode(), archive.read("TRY-IMAGES.md"))
                    if name == "qoder-role-trust.json":
                        self.assertEqual(json.loads(policy), {"Version": "1", "Statement": [{
                            "Effect": "Allow", "Principal": {"Service": ["fc.aliyuncs.com"]},
                            "Action": "sts:AssumeRole",
                        }]})
                        continue
                    for statement in json.loads(policy)["Statement"]:
                        self.assertNotIn("Principal", statement)
                        self.assertTrue(statement["Resource"])
                        if "fc:DeleteFunction" in statement["Action"]:
                            self.assertEqual(len(statement["Resource"]), 1)
                            self.assertTrue(statement["Resource"][0].endswith(":services/serverless-devs-check/functions/domain*"))
                self.assertEqual(archive.read("copy-env.js"), (root / "scripts/copy-env.js").read_bytes())
                env = json.loads(archive.read("qoder-env.json"))
                self.assertEqual(set(env), {
                    "AGENT_ID", "EXAMPLE_NAME", "SANDBOX_REGION", "SANDBOX_TEAM_ID",
                    "SANDBOX_TEMPLATE_NAME", "SANDBOX_API_KEY", "MODEL_NAME", "QODER_PAT",
                    "AGENTS_API_UI_ENABLED", "AGENTS_API_DOMAIN_ENABLED",
                })
                self.assertTrue(all(isinstance(value, str) for value in env.values()))
                self.assertEqual(env["QODER_PAT"], "REPLACE_YOUR_QODER_PAT")
                self.assertEqual(env["SANDBOX_API_KEY"], "REPLACE_TEAM_API_KEY")
                self.assertEqual(env["SANDBOX_TEAM_ID"], "REPLACE_TEAM_ID")
            for path in ("/ui/guides/manifest.json", "/ui/guides/../../index.py", "/ui/guides/.env"):
                self.assertEqual(self.call(path)["statusCode"], 404)
            cloud.assert_not_called()

    def test_request_ids_cover_success_and_errors_without_trusting_client_headers(self):
        with patch.dict(os.environ, {"AGENTS_API_UI_ENABLED": "true", "AGENT_ID": "qoder",
                "MODEL_NAME": "fixture"}, clear=True):
            response = self.call("/ui/config")
            error = self.call("/ui/missing")
            self.assertRegex(response["headers"]["X-Request-ID"], r"^req_[0-9a-f]{32}$")
            self.assertNotEqual(response["headers"]["X-Request-ID"], error["headers"]["X-Request-ID"])
            event = json.dumps({"rawPath": "/ui/config", "headers": {"X-Request-ID": "client-value"},
                                "requestContext": {"http": {"method": "GET"}}})
            result = index.handler(event, SimpleNamespace(request_id="fc-context-request"))
            self.assertEqual(result["headers"]["X-Request-ID"], "fc-context-request")

    def test_public_assets_and_configuration_never_expose_credentials(self):
        env = {"AGENTS_API_UI_ENABLED": "true",
               "AGENT_ID": "qoder", "MODEL_NAME": "performance", "QODER_SERVICE_ACCOUNT_KEY": "private-sa",
               "SANDBOX_API_KEY": "private-team", "QODER_PAT": "private-pat"}
        with patch.dict(os.environ, env, clear=True), patch.object(index, "cloud") as cloud:
            for path in playground.ASSETS:
                result = self.call(path)
                self.assertEqual(result["statusCode"], 200)
                body = base64.b64decode(result["body"])
                self.assertIn("frame-ancestors 'none'", result["headers"]["Content-Security-Policy"])
                for secret in ("private-sa", "private-team", "private-pat"):
                    self.assertNotIn(secret.encode(), body)
            for auth in (None, "unused-client-placeholder"):
                result = self.call("/ui/config", auth=auth)
                self.assertEqual(result["statusCode"], 200)
                self.assertEqual(json.loads(result["body"]), {"agent": "qoder", "model": "performance"})
            for path in ("/ui/../index.py", "/ui/%2e%2e/index.py", "/ui/missing", "/ui/.env"):
                self.assertEqual(self.call(path)["statusCode"], 404)
            self.assertEqual(self.call("/ui", "POST")["statusCode"], 405)
            cloud.assert_not_called()
