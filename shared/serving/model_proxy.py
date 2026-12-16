"""Bounded model gateway, with an explicit native Qoder PAT configuration."""

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import time
from urllib.parse import urlsplit

import httpx


TOKEN_TTL = 240
MAX_REQUEST = 2 * 1024 * 1024
MAX_RESPONSE = 4 * 1024 * 1024
AGENTS = {"codex", "claude-code", "qwen-code", "opencode", "qoder", "antigravity"}


class ProxyError(Exception):
    def __init__(self, status, code):
        self.status, self.code = status, code


def agent_id():
    value = os.environ.get("AGENT_ID", "codex")
    if value not in AGENTS:
        raise ProxyError(503, "unsupported_agent_configuration")
    return value


def https_url(value):
    url = urlsplit(value)
    if (url.scheme != "https" or not url.hostname or url.username or url.password
            or url.query or url.fragment or url.hostname.endswith(".invalid")):
        raise ProxyError(503, "invalid_model_endpoint")
    return value.rstrip("/")


def encode(value):
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode()


def signature(payload):
    # Reuse server-only configuration, with a separate domain from Session handles.
    scope = "\0".join(("model/v2", agent_id(), os.environ["SANDBOX_REGION"],
                       os.environ["SANDBOX_TEAM_ID"], os.environ["EXAMPLE_NAME"],
                       os.environ["MODEL_PROXY_URL"], payload))
    return encode(hmac.new(os.environ["SANDBOX_API_KEY"].encode(),
                          scope.encode(), hashlib.sha256).digest())


def credentials(session_id):
    if agent_id() == "qoder" and os.environ.get("QODER_PAT"):
        if os.environ.get("QODER_SERVICE_ACCOUNT_KEY"):
            raise ProxyError(503, "ambiguous_qoder_auth_configuration")
        # Personal-token mode is explicitly selected by the deployer. This is not a SAT.
        return {"base_url": "", "model_key": os.environ["QODER_PAT"], "qoder_auth": "pat",
                "credential_expires_at": None, "model": os.environ["MODEL_NAME"]}
    base = https_url(os.environ["MODEL_PROXY_URL"])
    if agent_id() != "qoder":
        https_url(os.environ["MODEL_BASE_URL"])
    key_name = "QODER_SERVICE_ACCOUNT_KEY" if agent_id() == "qoder" else "MODEL_API_KEY"
    if not os.environ.get(key_name):
        raise ProxyError(503, "model_auth_not_configured")
    expires = int(time.time()) + TOKEN_TTL
    payload = encode(json.dumps({"sid": session_id, "agent": agent_id(),
                                 "model": os.environ["MODEL_NAME"], "exp": expires,
                                 "nonce": secrets.token_hex(16)}, separators=(",", ":")).encode())
    return {"base_url": base + "/model", "model_key": payload + "." + signature(payload),
            "credential_expires_at": expires, "model": os.environ["MODEL_NAME"]}


def verify(token):
    try:
        payload, tag = token.split(".")
        if len(token) > 2048 or not hmac.compare_digest(tag, signature(payload)):
            raise ValueError
        data = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        if (data["agent"] != agent_id() or data["model"] != os.environ["MODEL_NAME"]
                or not isinstance(data["exp"], int) or not time.time() < data["exp"] <= time.time() + TOKEN_TTL):
            raise ValueError
        return data
    except (ValueError, KeyError, TypeError):
        raise ProxyError(401, "invalid_or_expired_model_credential") from None


def handle(path, headers, body, query=""):
    """Return status, content type and bytes; FC's HTTP-trigger response is buffered."""
    token = headers.get("authorization", "").removeprefix("Bearer ")
    token = token or headers.get("x-api-key") or headers.get("x-goog-api-key") or ""
    claims = verify(token)
    if len(body) > MAX_REQUEST:
        raise ProxyError(413, "model_request_too_large")
    try:
        data = json.loads(body)
        if not isinstance(data, dict):
            raise ValueError
    except (ValueError, UnicodeError):
        raise ProxyError(400, "invalid_model_request") from None
    agent, model = claims["agent"], claims["model"]
    if agent == "qoder":
        if path != "/model/qoder-token" or data or query:
            raise ProxyError(404, "model_route_not_found")
        # The official host-callback exchange keeps the Service Account key here.
        response = httpx.post("https://openapi.qoder.sh/api/v1/serviceToken/exchange",
            headers={"Authorization": "Bearer " + os.environ["QODER_SERVICE_ACCOUNT_KEY"]},
            json={"grant_type": "client_credentials", "audience": "qoder",
                  "scope": "models.read chat.completions", "ttl_seconds": TOKEN_TTL},
            timeout=20, follow_redirects=False)
        if response.status_code != 200:
            raise ProxyError(502, "qoder_token_exchange_failed")
        result = response.json()
        lifetime = result.get("expires_in")
        if (not isinstance(result.get("access_token"), str) or not result["access_token"]
                or type(lifetime) is not int or not 0 < lifetime <= TOKEN_TTL):
            raise ProxyError(502, "invalid_qoder_token_lifetime")
        return 200, "application/json", json.dumps({"token": result["access_token"],
            "expiresAt": (int(time.time()) + lifetime) * 1000}).encode()
    routes = {"codex": {"/v1/responses"}, "qwen-code": {"/v1/chat/completions"},
              "opencode": {"/v1/chat/completions"},
              "claude-code": {"/v1/messages", "/v1/messages/count_tokens"}}
    suffix = path.removeprefix("/model")
    if agent == "antigravity":
        match = re.fullmatch(r"/v1beta/models/([^/:]+):(streamGenerateContent|generateContent|countTokens)", suffix)
        if not match or match[1] != model or query not in ("", "alt=sse"):
            raise ProxyError(400, "unsupported_model_request")
    elif (suffix not in routes[agent] or data.get("model") != model
          or query not in (("", "beta=true") if agent == "claude-code" else ("",))):
        raise ProxyError(400, "unsupported_model_request")
    key = os.environ["MODEL_API_KEY"]
    upstream_headers = {"Content-Type": "application/json"}
    if agent == "claude-code":
        upstream_headers.update({"x-api-key": key, "anthropic-version": "2023-06-01"})
        if "anthropic-beta" in headers:
            upstream_headers["anthropic-beta"] = headers["anthropic-beta"][:2048]
    elif agent == "antigravity":
        upstream_headers["x-goog-api-key"] = key
    else:
        upstream_headers["Authorization"] = "Bearer " + key
    base = https_url(os.environ["MODEL_BASE_URL"])
    # MODEL_BASE_URL is an origin/API root without /v1 (see deployment guide).
    url = base + suffix + ("?" + query if query else "")
    with httpx.stream("POST", url, headers=upstream_headers, content=body,
                      timeout=httpx.Timeout(60, connect=10), follow_redirects=False) as response:
        if not 200 <= response.status_code < 300:
            status = response.status_code if response.status_code in (400, 401, 403, 404, 429) else 502
            raise ProxyError(status, "upstream_model_request_failed")
        result = bytearray()
        for chunk in response.iter_bytes():
            result.extend(chunk)
            if len(result) > MAX_RESPONSE:
                raise ProxyError(502, "model_response_too_large")
        content_type = response.headers.get("content-type", "application/json").split(";")[0]
        if content_type not in ("application/json", "text/event-stream"):
            raise ProxyError(502, "unexpected_model_response")
        return response.status_code, content_type, bytes(result)
