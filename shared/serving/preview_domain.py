"""Optional domain issuance for this deployment using fc3-domain's challenge flow.

Protocol source: devsapp/fc3-domain 48f49d18 and its
@serverless-cd/srm-aliyun-fc-domain 0.0.1-beta.4 dependency (MIT).
Only the configured function is a target; cloud credentials stay on the server.
"""

import io
import os
import re
import tempfile
import zipfile

import httpx


SERVICE = "serverless-devs-check"
TRIGGER = "httpTrigger"
ISSUER = "https://domain.devsapp.net"


class DomainError(Exception):
    def __init__(self, code, **fields):
        self.status, self.code, self.fields = 502, code, fields


def credentials(context):
    if context is not None and getattr(context, "credentials", None):
        value = context.credentials
        return context.account_id, value.access_key_id, value.access_key_secret, value.security_token
    from alibabacloud_credentials.client import Client
    value = Client().get_credential()
    account = os.environ.get("FC_ACCOUNT_ID") or os.environ.get("ALIBABA_CLOUD_ACCOUNT_ID")
    if not account:
        raise DomainError("domain_account_not_configured")
    return account, value.access_key_id, value.access_key_secret, value.security_token


def issuer(action, params):
    # fc3-domain uses multipart forms. HTTPS avoids sending its challenge over HTTP.
    response = httpx.post(ISSUER + "/" + action,
        files={key: (None, value) for key, value in params.items()}, timeout=20, follow_redirects=False)
    if response.status_code != 200:
        raise DomainError("domain_issuer_unavailable")
    try:
        envelope = response.json()["Response"]
        if envelope["Status"] != "Success":
            raise DomainError("domain_issuer_rejected")
        return envelope["Body"]
    except (ValueError, KeyError, TypeError):
        raise DomainError("invalid_domain_issuer_response") from None


def error_code(error):
    return getattr(error, "err_code", None) or getattr(error, "errorCode", None) or getattr(error, "code", None)


def provision(context=None):
    # Optional imports do not change the normal session API installation.
    import fc2
    from alibabacloud_fc20230330.client import Client
    from alibabacloud_fc20230330 import models
    from alibabacloud_tea_openapi.models import Config

    account, access_key, secret, security_token = credentials(context)
    region, function = os.environ["SANDBOX_REGION"], os.environ["EXAMPLE_NAME"]
    if (not re.fullmatch(r"[0-9]{8,20}", account) or not re.fullmatch(r"[a-z]+(?:-[a-z0-9]+)+", region)
            or not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_-]{0,62}", function)):
        raise DomainError("invalid_domain_target")
    normalized = function.replace("_", "-").lower()
    domain = f"{normalized}.fcv3.{account}.{region}.fc.devsapp.net"
    endpoint = f"{account}.{region}.fc.aliyuncs.com"
    client = Client(Config(access_key_id=access_key, access_key_secret=secret, security_token=security_token,
        endpoint=endpoint, protocol="https", connect_timeout=10000, read_timeout=20000))
    client.get_function(function, models.GetFunctionRequest())
    expected_route = {"functionName": function, "qualifier": "LATEST", "path": "/*",
                      "methods": ["GET", "HEAD", "POST", "DELETE"]}
    existing = None
    try:
        existing = client.get_custom_domain(domain).body.to_map()
    except Exception as error:
        if error_code(error) != "DomainNameNotFound":
            raise
    if existing:
        routes = existing.get("routeConfig", {}).get("routes", [])
        if (len(routes) != 1 or any(routes[0].get(k) != expected_route[k]
                for k in ("functionName", "qualifier", "path"))
                or set(routes[0].get("methods", [])) != set(expected_route["methods"])):
            raise DomainError("domain_binding_conflict", domain_name=domain)

    params = {"type": "fc", "user": account, "region": region, "service": "fcv3", "function": normalized}
    challenge = issuer("token", params)
    token = challenge.get("Token") if isinstance(challenge, dict) else None
    if (not isinstance(token, str) or not re.fullmatch(r"[a-zA-Z0-9-]{1,96}", token)
            or challenge.get("Domain", domain).lower() != domain):
        raise DomainError("invalid_domain_challenge")
    helper = "domain" + token
    legacy = fc2.Client(endpoint="https://" + endpoint, accessKeyID=access_key,
        accessKeySecret=secret, securityToken=security_token or "", Timeout=20)
    try:
        legacy.get_service(SERVICE)
    except Exception as error:
        if error_code(error) != "ServiceNotFound":
            raise
        try:
            legacy.create_service(SERVICE, description="Serverless Devs domain ownership verification")
        except Exception as error:
            if error_code(error) != "ServiceAlreadyExists":
                raise
    # Never update or delete a helper left by an unrelated request.
    try:
        legacy.get_function(SERVICE, helper)
    except Exception as error:
        if error_code(error) != "FunctionNotFound":
            raise
    else:
        raise DomainError("domain_challenge_conflict")
    source = io.BytesIO()
    with zipfile.ZipFile(source, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("index.js", "exports.handler = (req, res) => res.send(process.env.token || '');\n")
    # The unique challenge makes any uncertain create attributable to this request.
    with tempfile.NamedTemporaryFile(suffix=".zip") as code:
        code.write(source.getvalue())
        code.flush()
        try:
            legacy.create_function(SERVICE, helper, runtime="nodejs14", handler="index.handler",
                codeZipFile=code.name, environmentVariables={"token": token}, memorySize=128, timeout=10)
        except Exception as error:
            # A rejected create does not grant ownership of an existing function.
            if error_code(error):
                raise
            raise DomainError("domain_helper_create_uncertain", domain_name=domain,
                              helper_service=SERVICE, helper_function=helper) from None
    try:
        legacy.create_trigger(SERVICE, helper, TRIGGER, "http",
            {"authType": "anonymous", "methods": ["POST", "GET"]}, None, None)
        issuer("domain", {**params, "token": token})
    finally:
        pending = []
        for name, remove, args in (
            ("trigger", legacy.delete_trigger, (SERVICE, helper, TRIGGER)),
            ("function", legacy.delete_function, (SERVICE, helper)),
        ):
            try:
                remove(*args)
            except Exception as error:
                if error_code(error) not in ("TriggerNotFound", "FunctionNotFound"):
                    pending.append(name)
        if pending:
            raise DomainError("domain_helper_cleanup_pending", domain_name=domain,
                              helper_service=SERVICE, helper_function=helper, pending=pending)
    if not existing:
        try:
            client.create_custom_domain(models.CreateCustomDomainRequest(body=models.CreateCustomDomainInput(
                domain_name=domain, protocol="HTTP", route_config=models.RouteConfig(routes=[
                    models.PathConfig(function_name=function, qualifier="LATEST", path="/*",
                                      methods=expected_route["methods"])]))))
        except Exception:
            raise DomainError("domain_binding_pending", domain_name=domain) from None
    bound = client.get_custom_domain(domain).body
    protocol = bound.protocol
    scheme = "https" if "HTTPS" in protocol else "http"
    return {"domain_name": domain, "url": f"{scheme}://{domain}/ui", "protocol": protocol,
            "expires_at": None, "validity": "Temporary test domain; issuer policy is one day. Reissue after expiry.",
            "https_configured": scheme == "https"}
