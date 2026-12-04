"""FC 3 HTTP-trigger handler. The serving process never executes agent code."""

import base64
import binascii
import hashlib
import hmac
import json
import logging
import os
import re
import time
from urllib.parse import urlsplit

import httpx
from agent_sandbox_sdk import AgentSandbox, CloudApiError


ROOT = "/v1/agents/sessions"
TTL = 600
MAX_BODY = 32 * 1024
SESSION = re.compile(r"([a-zA-Z0-9_-]{1,128})\.([0-9a-f]{32})")
TURN = r"turn_[0-9a-f]{32}"


class ApiError(Exception):
    def __init__(self, status, code, **fields):
        self.status = status
        self.payload = {"error": code, **fields}


def reply(status, payload=None, *, file=False):
    if file:
        return {
            "statusCode": status, "isBase64Encoded": True,
            "headers": {"Content-Type": "application/octet-stream",
                        "Content-Disposition": 'attachment; filename="result.md"',
                        "Cache-Control": "no-store"},
            "body": base64.b64encode(payload).decode("ascii"),
        }
    return {
        "statusCode": status, "isBase64Encoded": False,
        "headers": {"Content-Type": "application/json", "Cache-Control": "no-store"},
        "body": "" if payload is None else json.dumps(payload, ensure_ascii=False),
    }


def request_json(event):
    body = event.get("body") or ""
    if not isinstance(body, str) or len(body) > MAX_BODY * 2:
        raise ApiError(413, "body_too_large")
    try:
        raw = base64.b64decode(body, validate=True) if event.get("isBase64Encoded") else body.encode()
        if len(raw) > MAX_BODY:
            raise ApiError(413, "body_too_large")
        value = json.loads(raw.decode("utf-8") or "{}")
    except (ValueError, UnicodeError, binascii.Error, RecursionError):
        raise ApiError(400, "invalid_json") from None
    if not isinstance(value, dict):
        raise ApiError(400, "expected_object")
    return value


def input_text(body):
    # One text message per turn. Everything else needs an explicit contract.
    try:
        [event] = body["events"]
        [message] = event["input"]
        [part] = message["content"]
        text = part["text"]
        expected = {"events": [{"type": "agent.session.input.message", "input": [
            {"role": "user", "content": [{"type": "input_text", "text": text}]}
        ]}]}
        if body == expected and isinstance(text, str) and text.strip() and len(text.encode()) <= 16000:
            return text
    except (KeyError, TypeError, ValueError):
        pass
    raise ApiError(400, "expected_one_text_message")


def public_id(sandbox_id):
    # Only the serving process has the Team key. Bind handles to this deployment.
    scope = "\0".join(("codex-agents/v1", os.environ["SANDBOX_REGION"],
                       os.environ["SANDBOX_TEAM_ID"], os.environ["EXAMPLE_NAME"], sandbox_id))
    tag = hmac.new(os.environ["SANDBOX_API_KEY"].encode(), scope.encode(), hashlib.sha256)
    return sandbox_id + "." + tag.hexdigest()[:32]


def cloud():
    return AgentSandbox(
        endpoint=f"sandbox.{os.environ['SANDBOX_REGION']}.aliyuncs.com",
        api_key=os.environ["SANDBOX_API_KEY"], api_key_team_id=os.environ["SANDBOX_TEAM_ID"],
        request_timeout=20,
    ).Sandbox


def guest(sb, method, path, *, data=None):
    token = sb.traffic_access_token
    host = sb.get_host(8080)
    expected = f"8080-{sb.sandbox_id}.{os.environ['SANDBOX_REGION']}.e2b.fc.aliyuncs.com"
    if not token or host != expected:
        raise ApiError(502, "protected_sandbox_route_unavailable")
    # A credential-bearing request must stay on the instance route.
    return httpx.request(method, f"https://{host}{path}", json=data,
                         headers={"e2b-traffic-access-token": token},
                         timeout=5, follow_redirects=False)


def create_session():
    team = os.environ["SANDBOX_TEAM_ID"]
    sb = cloud().create(
        template_id=os.environ["SANDBOX_TEMPLATE_ID"], team_id=team, timeout=TTL,
        metadata={"application": os.environ["EXAMPLE_NAME"]},
        network={"allow_public_traffic": False},
    )
    sid = public_id(sb.sandbox_id)
    try:
        deadline = time.monotonic() + 25
        while True:
            try:
                result = guest(sb, "GET", "/health")
                if result.status_code == 200 and result.json() == {"service": "codex-agents/v1"}:
                    return reply(201, {"id": sid, "agent": "codex"})
                if result.status_code not in (502, 503, 504):
                    break
            except httpx.TransportError:
                pass
            if time.monotonic() >= deadline:
                break
            time.sleep(0.5)
    except Exception:
        logging.warning("Sandbox readiness check failed")
    try:
        sb.kill()
    except Exception:
        raise ApiError(503, "sandbox_cleanup_pending", id=sid) from None
    raise ApiError(502, "sandbox_worker_not_ready")


def forward(response, *, file=False):
    if file and response.status_code == 200:
        if response.headers.get("content-type", "").split(";")[0] != "application/octet-stream":
            raise ApiError(502, "unexpected_artifact_response")
        return reply(200, response.content, file=True)
    if response.status_code in (200, 202, 404, 409, 422):
        try:
            value = response.json()
            if isinstance(value, dict) and ("id" in value or "error" in value):
                return reply(response.status_code, value)
        except ValueError:
            pass
    raise ApiError(502, "sandbox_worker_unavailable")


def dispatch(event):
    method = event["requestContext"]["http"]["method"]
    path = event["rawPath"]
    headers = {k.lower(): v for k, v in (event.get("headers") or {}).items()}
    key = os.environ["AGENTS_API_KEY"]
    if len(key) < 32:
        raise ApiError(503, "serving_auth_not_configured")
    supplied = headers.get("authorization", "")
    if not hmac.compare_digest(supplied.encode(), ("Bearer " + key).encode()):
        raise ApiError(401, "unauthorized")
    if path == ROOT and method == "POST":
        if request_json(event) not in ({}, {"agent": "codex"}):
            raise ApiError(400, "expected_codex_agent")
        return create_session()
    if not path.startswith(ROOT + "/"):
        raise ApiError(404, "not_found")
    sid, _, route = path[len(ROOT) + 1:].partition("/")
    match = SESSION.fullmatch(sid)
    if not match or not hmac.compare_digest(sid, public_id(match[1])):
        raise ApiError(404, "session_not_found")
    sandbox_id = match[1]
    team = os.environ["SANDBOX_TEAM_ID"]
    resources = cloud()
    if route == "" and method == "DELETE":
        resources.kill(sandbox_id, team_id=team)
        return reply(204)
    if route == "" and method == "GET":
        info = resources.get_info(sandbox_id, team_id=team)
        return reply(200, {"id": sid, "agent": "codex", "sandbox_state": info.state})
    if method == "POST" and route == "events":
        text = input_text(request_json(event))
        key = headers.get("idempotency-key", "")
        if not re.fullmatch(r"[A-Za-z0-9._-]{1,128}", key):
            raise ApiError(400, "invalid_idempotency_key")
        base = os.environ["MODEL_BASE_URL"]
        target = urlsplit(base)
        if target.scheme != "https" or not target.hostname or target.username or target.password:
            raise ApiError(503, "invalid_model_endpoint")
        data = {"text": text, "key": key, "model": os.environ["MODEL_NAME"],
                "base_url": base, "model_key": os.environ["MODEL_API_KEY"]}
        sb = resources.connect(sandbox_id, team_id=team, timeout=TTL)
        return forward(guest(sb, "POST", "/turns", data=data))
    if method == "GET" and re.fullmatch(rf"turns/{TURN}(/artifacts/result\.md)?", route):
        sb = resources.connect(sandbox_id, team_id=team, timeout=TTL)
        return forward(guest(sb, "GET", "/" + route), file=route.endswith("/result.md"))
    raise ApiError(404, "not_found")


def handler(event, context):
    try:
        return dispatch(json.loads(event))
    except ApiError as exc:
        return reply(exc.status, exc.payload)
    except CloudApiError as exc:
        if exc.status_code == 404:
            return reply(404, {"error": "sandbox_or_template_not_found"})
        logging.warning("Sandbox control request failed (HTTP %s)", exc.status_code)
        return reply(502, {"error": "sandbox_control_failed"})
    except Exception as exc:
        logging.error("Serving request failed (%s)", type(exc).__name__)
        return reply(502, {"error": "serving_request_failed"})
