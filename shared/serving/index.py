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
import uuid
from urllib.parse import parse_qsl, urlencode

import httpx
from agent_sandbox_sdk import AgentSandbox, CloudApiError

import model_proxy
import playground
import preview_domain


ROOT = "/v1/agents/sessions"
TTL = 600
MAX_BODY = 2 * 1024 * 1024
SESSION = re.compile(r"([a-zA-Z0-9_-]{1,128})\.([0-9a-f]{32})")
TURN = r"turn_[0-9a-f]{32}"


class ApiError(Exception):
    def __init__(self, status, code, **fields):
        self.status = status
        self.code = code
        self.fields = fields


def reply(status, payload=None, *, file=False, content_type="application/octet-stream"):
    if file:
        return {
            "statusCode": status, "isBase64Encoded": True,
            "headers": {"Content-Type": content_type,
                        "Content-Disposition": 'attachment',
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


def message_text(value):
    if isinstance(value, list) and len(value) == 1 and isinstance(value[0], dict):
        message = value[0]
        parts = message.get("content")
        if (message.keys() <= {"role", "type", "content"} and message.get("role") == "user"
                and message.get("type", "message") == "message" and isinstance(parts, list)
                and len(parts) == 1 and isinstance(parts[0], dict)
                and parts[0].keys() == {"type", "text"} and parts[0]["type"] == "input_text"):
            value = parts[0]["text"]
    if not isinstance(value, str) or not value.strip():
        raise ApiError(400, "expected_one_text_message")
    try:
        size = len(value.encode())
    except UnicodeError:
        raise ApiError(400, "invalid_unicode") from None
    if size > 16000:
        raise ApiError(400, "text_too_long")
    return value


def metadata(value):
    if value is None:
        return {}
    if (not isinstance(value, dict) or len(value) > 16 or
            any(not 1 <= len(k) <= 64 or not isinstance(v, str) or len(v) > 512 for k, v in value.items())):
        raise ApiError(400, "invalid_metadata")
    try:
        json.dumps(value, ensure_ascii=False).encode()
    except UnicodeError:
        raise ApiError(400, "invalid_unicode") from None
    return value


def model_request(text, key=None):
    return {"text": text, "key": key}


def create_options(body):
    if body.keys() - {"agent", "agent_id", "environment", "input", "metadata", "stream"}:
        raise ApiError(400, "unsupported_session_option")
    if body.get("stream", False) is not False:
        raise ApiError(400, "streaming_not_supported")
    if body.get("environment", {"type": "agent_sandbox"}) != {"type": "agent_sandbox"}:
        raise ApiError(400, "unsupported_environment")
    if body.get("agent_id", model_proxy.agent_id()) != model_proxy.agent_id() or body.get("agent", model_proxy.agent_id()) not in (
            model_proxy.agent_id(), {"model": os.environ["MODEL_NAME"]}):
        raise ApiError(400, "unexpected_agent")
    initial = body.get("input")
    return metadata(body.get("metadata")), None if initial is None else model_request(message_text(initial))


def event_input(body, headers):
    if body.keys() != {"events"} or not isinstance(body["events"], list) or len(body["events"]) != 1:
        raise ApiError(400, "expected_one_event")
    key = headers.get("idempotency-key")
    if key is not None and not re.fullmatch(r"[!-~]{1,256}", key):
        raise ApiError(400, "invalid_idempotency_key")
    event = body["events"][0]
    if event == {"type": "agent.session.input.cancel"}:
        return {"key": key, "cancel": True}
    if (not isinstance(event, dict) or event.keys() - {"type", "input", "output_paths"} or
            event.get("type") != "agent.session.input.message" or not isinstance(event.get("input"), list)):
        raise ApiError(400, "unsupported_event")
    result = model_request(message_text(event["input"]), key)
    if "output_paths" in event:
        names = event["output_paths"]
        if (not isinstance(names, list) or not 1 <= len(names) <= 8
                or any(not isinstance(n, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,127}", n) for n in names)
                or len(set(names)) != len(names)):
            raise ApiError(400, "invalid_output_paths")
        result["output_paths"] = names
    return result


def public_id(sandbox_id):
    # Only the serving process has the Team key. Bind handles to this deployment.
    scope = "\0".join(("agents-api/v1", model_proxy.agent_id(), os.environ["SANDBOX_REGION"],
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


def forward(response, *, file=False):
    if file and response.status_code == 200:
        if response.headers.get("content-type", "").split(";")[0] != "application/octet-stream":
            raise ApiError(502, "unexpected_artifact_response")
        return reply(200, response.content, file=True)
    try:
        value = response.json()
    except ValueError:
        value = None
    if isinstance(value, dict):
        if response.status_code in (200, 201, 202) and ("id" in value or value.get("object") == "list"):
            return reply(response.status_code, value)
        if response.status_code in (400, 404, 409, 413, 422) and isinstance(value.get("error"), str):
            raise ApiError(response.status_code, value["error"])
    raise ApiError(502, "sandbox_worker_unavailable")


def create_session(meta, initial):
    model_proxy.credentials("preflight")
    template_id = os.environ.get("SANDBOX_TEMPLATE_ID")
    template_name = os.environ.get("SANDBOX_TEMPLATE_NAME")
    if bool(template_id) == bool(template_name):
        raise ApiError(503, "sandbox_template_not_configured")
    template = {"template_name": template_name} if template_name else {"template_id": template_id}
    sb = cloud().create(
        **template, team_id=os.environ["SANDBOX_TEAM_ID"],
        timeout=TTL, metadata={"application": os.environ["EXAMPLE_NAME"]},
        network={"allow_public_traffic": False},
    )
    sid = public_id(sb.sandbox_id)
    try:
        deadline = time.monotonic() + 25
        while True:
            try:
                result = guest(sb, "GET", "/health")
                if result.status_code == 200 and result.json() == {"service": "agents-api/v3", "agent": model_proxy.agent_id()}:
                    break
                if result.status_code not in (502, 503, 504):
                    raise ApiError(502, "sandbox_worker_not_ready")
            except httpx.TransportError:
                pass
            if time.monotonic() >= deadline:
                raise ApiError(502, "sandbox_worker_not_ready")
            time.sleep(0.5)
        session = forward(guest(sb, "POST", "/session", data={
            "id": sid, "environment_id": sb.sandbox_id, "model": os.environ["MODEL_NAME"], "metadata": meta}))
        if initial:
            initial.update(model_proxy.credentials(sid))
            forward(guest(sb, "POST", "/events", data=initial))
            session = forward(guest(sb, "GET", "/session"))
            session["statusCode"] = 201
        return session
    except Exception:
        try:
            sb.kill()
        except Exception:
            raise ApiError(503, "sandbox_cleanup_pending", id=sid) from None
        raise


ARTIFACT = r"art_[0-9a-f]{32}"
FILE = r"file_[0-9a-f]{32}"
LIST = re.compile(rf"(turns|items|artifacts|files|turns/{TURN}/items|turns/{TURN}/events)")
DETAIL = re.compile(rf"(turns/{TURN}(/artifacts/result\.md)?|artifacts/{ARTIFACT}(/content)?|files/{FILE}(/content)?)")


def query_string(event):
    if event.get("rawQueryString"):
        try:
            return parse_qsl(event["rawQueryString"], keep_blank_values=True, strict_parsing=True,
                             max_num_fields=8)
        except ValueError:
            raise ApiError(400, "invalid_query") from None
    return list((event.get("queryParameters") or {}).items())


def dispatch(event, context=None):
    method = event["requestContext"]["http"]["method"]
    path = event["rawPath"]
    headers = {k.lower(): v for k, v in (event.get("headers") or {}).items()}
    ui_request = path in ("/", "/ui") or path.startswith("/ui/")
    if ui_request:
        if not playground.enabled():
            raise ApiError(404, "not_found")
        if method != "GET":
            raise ApiError(405, "method_not_allowed")
        if path in playground.ASSETS:
            return playground.asset(path)
        if path != "/ui/config":
            raise ApiError(404, "not_found")
    if path.startswith("/model/"):
        if method != "POST":
            raise ApiError(405, "method_not_allowed")
        body = event.get("body") or ""
        if not isinstance(body, str) or len(body) > model_proxy.MAX_REQUEST * 2:
            raise ApiError(413, "model_request_too_large")
        try:
            raw = base64.b64decode(body, validate=True) if event.get("isBase64Encoded") else body.encode()
        except (ValueError, UnicodeError):
            raise ApiError(400, "invalid_model_request") from None
        status, content_type, raw = model_proxy.handle(path, headers, raw, event.get("rawQueryString", ""))
        return reply(status, raw, file=True, content_type=content_type)
    if path == "/ui/config":
        return reply(200, {"agent": model_proxy.agent_id(), "model": os.environ["MODEL_NAME"]})
    if path == "/v1/agents/preview-domain":
        if os.environ.get("AGENTS_API_DOMAIN_ENABLED", "").strip().lower() != "true":
            raise ApiError(404, "not_found")
        if method != "POST":
            raise ApiError(405, "method_not_allowed")
        if request_json(event) or query_string(event):
            raise ApiError(400, "expected_empty_domain_request")
        return reply(200, preview_domain.provision(context))
    query = query_string(event)
    if path == ROOT and method == "POST":
        if query:
            raise ApiError(400, "invalid_query")
        if "idempotency-key" in headers:
            raise ApiError(400, "create_idempotency_not_supported")
        return create_session(*create_options(request_json(event)))
    if not path.startswith(ROOT + "/"):
        raise ApiError(404, "not_found")
    sid, _, route = path[len(ROOT) + 1:].partition("/")
    match = SESSION.fullmatch(sid)
    if not match or not hmac.compare_digest(sid, public_id(match[1])):
        raise ApiError(404, "session_not_found")
    sandbox_id = match[1]
    team = os.environ["SANDBOX_TEAM_ID"]
    if query and not (method == "GET" and LIST.fullmatch(route)):
        raise ApiError(400, "invalid_query")
    resources = cloud()
    if route == "" and method == "DELETE":
        resources.kill(sandbox_id, team_id=team)
        return reply(200, {"id": sid, "deleted": True, "object": "agent.session.deleted"})
    data = None
    if route == "" and method in ("GET", "POST"):
        route = "session"
        if method == "POST":
            body = request_json(event)
            if body.keys() != {"metadata"}:
                raise ApiError(400, "expected_metadata_update")
            method, data = "PATCH", {"metadata": metadata(body["metadata"])}
    elif route == "events" and method == "POST":
        data = event_input(request_json(event), headers)
        if not data.get("cancel"):
            data.update(model_proxy.credentials(sid))
    elif route == "files" and method == "POST":
        data = request_json(event)
        if data.keys() != {"path", "content_base64"}:
            raise ApiError(400, "expected_file_upload")
    elif route == "events" and method == "GET":
        raise ApiError(501, "streaming_not_supported")
    elif method == "GET" and (LIST.fullmatch(route) or DETAIL.fullmatch(route)):
        pass
    elif not (method == "DELETE" and re.fullmatch(rf"(artifacts/{ARTIFACT}|files/{FILE})", route)):
        raise ApiError(404, "not_found")
    sb = resources.connect(sandbox_id, team_id=team, timeout=TTL)
    target = "/" + route + ("?" + urlencode(query) if query else "")
    result = guest(sb, method, target, data=data)
    return forward(result, file=route.endswith(("/result.md", "/content")))


def failure(status, code, **fields):
    category = {401: "authentication_error", 404: "not_found_error", 409: "conflict_error"}
    kind = category.get(status, "server_error" if status >= 500 else "invalid_request_error")
    return reply(status, {"error": {"code": code, "message": code.replace("_", " "),
                                    "type": kind, "param": None}, **fields})


def _handle(event, context):
    try:
        return dispatch(json.loads(event), context)
    except (ApiError, model_proxy.ProxyError, preview_domain.DomainError) as exc:
        return failure(exc.status, exc.code, **getattr(exc, "fields", {}))
    except CloudApiError as exc:
        if exc.status_code == 404:
            return failure(404, "sandbox_or_template_not_found")
        logging.warning("Sandbox control request failed (HTTP %s)", exc.status_code)
        return failure(502, "sandbox_control_failed")
    except Exception as exc:
        logging.error("Serving request failed (%s)", type(exc).__name__)
        return failure(502, "serving_request_failed")


def handler(event, context):
    result = _handle(event, context)
    result["headers"]["X-Request-ID"] = getattr(context, "request_id", None) or "req_" + uuid.uuid4().hex
    return result
