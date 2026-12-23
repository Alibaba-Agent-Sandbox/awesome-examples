import json
import os
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import test_playground
import index
import preview_domain
from contract import validate_http


class DomainTests(unittest.TestCase):
    def test_container_uses_fc_account_and_role_credentials(self):
        from alibabacloud_credentials.client import Client
        role = SimpleNamespace(access_key_id="role-ak", access_key_secret="role-sk", security_token="role-sts")
        with patch.dict(os.environ, {"FC_ACCOUNT_ID": "1234567890123456"}, clear=True), \
                patch.object(Client, "get_credential", return_value=role):
            self.assertEqual(preview_domain.credentials(None),
                             ("1234567890123456", "role-ak", "role-sk", "role-sts"))
            os.environ["ALIBABA_CLOUD_ACCOUNT_ID"] = "9999999999999999"
            self.assertEqual(preview_domain.credentials(None)[0], "1234567890123456")
            del os.environ["FC_ACCOUNT_ID"]
            self.assertEqual(preview_domain.credentials(None)[0], "9999999999999999")
            del os.environ["ALIBABA_CLOUD_ACCOUNT_ID"]
            with self.assertRaises(preview_domain.DomainError) as caught:
                preview_domain.credentials(None)
            self.assertEqual(caught.exception.code, "domain_account_not_configured")

    def setUp(self):
        self.env = patch.dict(os.environ, {"SANDBOX_REGION": "cn-hangzhou",
            "EXAMPLE_NAME": "test-app", "AGENTS_API_DOMAIN_ENABLED": "true"})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.call = test_playground.PlaygroundTests().call

    def test_anonymous_route_toggle_and_fixed_target(self):
        with patch.object(preview_domain, "provision", return_value={"url": "http://example/ui"}) as provision:
            with patch.dict(os.environ, {"AGENTS_API_DOMAIN_ENABLED": "false"}):
                self.assertEqual(self.call("/v1/agents/preview-domain", "POST")["statusCode"], 404)
            provision.assert_not_called()
            self.assertEqual(self.call("/v1/agents/preview-domain", "GET")["statusCode"], 405)
            event = {"rawPath": "/v1/agents/preview-domain", "headers": {},
                     "requestContext": {"http": {"method": "POST"}}, "body": '{"function":"foreign"}'}
            self.assertEqual(index.handler(json.dumps(event), None)["statusCode"], 400)
            provision.assert_not_called()
            self.assertEqual(self.call("/v1/agents/preview-domain", "POST")["statusCode"], 200)
            provision.assert_called_once_with(None)

    def test_post_without_body_or_content_type(self):
        for payload in ({}, {"body": "", "isBase64Encoded": True}):
            with self.subTest(payload=payload), patch.object(preview_domain, "provision", return_value={}) as provision:
                event = {"rawPath": "/v1/agents/preview-domain", "headers": {},
                         "requestContext": {"http": {"method": "POST"}}, **payload}
                result = index.handler(json.dumps(event), None)
                self.assertEqual(result["statusCode"], 200)
                provision.assert_called_once_with(None)

    def test_no_credentials_go_to_issuer_and_cleanup_is_observable(self):
        import fc2
        from alibabacloud_fc20230330.client import Client

        def missing(code):
            from fc2.fc_exceptions import FcError
            return FcError(code, 404, err_code=code)

        domain = "test-app.fcv3.1234567890123456.cn-hangzhou.fc.devsapp.net"
        bound = SimpleNamespace(protocol="HTTP")
        with patch.object(preview_domain, "credentials", return_value=("1234567890123456", "ak-fixture", "secret-fixture", "sts-fixture")), \
                patch.object(Client, "get_function"), patch.object(Client, "get_custom_domain", side_effect=[
                    missing("DomainNameNotFound"), SimpleNamespace(body=bound)]), \
                patch.object(Client, "create_custom_domain") as bind, patch.object(fc2, "Client") as constructor, \
                patch.object(preview_domain, "issuer", side_effect=[{"Token": "test-proof", "Domain": domain}, {}]) as issuer:
            legacy = constructor.return_value
            legacy.get_function.side_effect = missing("FunctionNotFound")
            result = preview_domain.provision()
            self.assertEqual(result["url"], "http://" + domain + "/ui")
            self.assertIsNone(result["expires_at"])
            self.assertFalse(result["https_configured"])
            self.assertNotIn("secret-fixture", repr(issuer.call_args_list))
            legacy.delete_trigger.assert_called_once()
            legacy.delete_function.assert_called_once()
            bind.assert_called_once()

        with patch.object(preview_domain, "credentials", return_value=("1234567890123456", "ak", "sk", "")), \
                patch.object(Client, "get_function"), patch.object(Client, "get_custom_domain", side_effect=missing("DomainNameNotFound")), \
                patch.object(Client, "create_custom_domain") as bind, patch.object(fc2, "Client") as constructor, \
                patch.object(preview_domain, "issuer", side_effect=[{"Token": "test-proof", "Domain": domain}, {}]):
            legacy = constructor.return_value
            legacy.get_function.side_effect = missing("FunctionNotFound")
            legacy.delete_function.side_effect = missing("AccessDenied")
            with self.assertRaises(preview_domain.DomainError) as caught:
                preview_domain.provision()
            self.assertEqual(caught.exception.code, "domain_helper_cleanup_pending")
            self.assertEqual(caught.exception.fields["pending"], ["function"])
            bind.assert_not_called()

    def test_unrelated_binding_is_not_overwritten(self):
        from alibabacloud_fc20230330.client import Client
        binding = Mock()
        binding.body.to_map.return_value = {"routeConfig": {"routes": [{"functionName": "foreign"}]}}
        with patch.object(preview_domain, "credentials", return_value=("1234567890123456", "ak", "sk", "")), \
                patch.object(Client, "get_function"), patch.object(Client, "get_custom_domain", return_value=binding), \
                patch.object(preview_domain, "issuer") as issuer:
            with self.assertRaises(preview_domain.DomainError) as caught:
                preview_domain.provision()
            self.assertEqual(caught.exception.code, "domain_binding_conflict")
            issuer.assert_not_called()

    def test_partial_failure_response_matches_public_contract(self):
        error = preview_domain.DomainError("domain_helper_cleanup_pending", domain_name="test.example",
            helper_service="serverless-devs-check", helper_function="domain-proof", pending=["function"])
        with patch.object(preview_domain, "provision", side_effect=error):
            response = self.call("/v1/agents/preview-domain", "POST")
        self.assertEqual(response["statusCode"], 502)
        value = json.loads(response["body"])
        self.assertEqual(value["pending"], ["function"])
        validate_http("POST", "/v1/agents/preview-domain", 502, value)
