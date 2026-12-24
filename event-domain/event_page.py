"""Standalone FC HTTP handler for the Hangzhou Qoder workshop. No cloud role required."""

import base64
import http.client
import json
import os
from pathlib import Path
import re


LABEL = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
TRIGGER = re.compile(rf"https://({LABEL}\.cn-hangzhou\.fcapp\.run)/?", re.I | re.ASCII)
PREVIEW = re.compile(rf"{LABEL}\.fcv3\.[0-9]{{8,20}}\.cn-hangzhou\.fc\.devsapp\.net")
FC_REQUEST_ID = re.compile(r"1-[0-9a-f]{8}-[0-9a-f]{6}-[0-9a-f]{12}", re.I | re.ASCII)
SERVING_REQUEST_ID = re.compile(r"req_[0-9a-f]{32}|" + FC_REQUEST_ID.pattern, re.I | re.ASCII)
CATALOG_LIMIT = 256 * 1024
ASSETS = {
    "/": ("index.html", "text/html"),
    "/play": ("play.html", "text/html"),
    "/play.js": ("play.js", "text/javascript"),
    "/guide": ("guide.html", "text/html"),
    "/guide.css": ("guide.css", "text/css"),
    "/copy-env.js": ("copy-env.js", "text/javascript"),
    "/app.js": ("app.js", "text/javascript"),
    "/style.css": ("style.css", "text/css"),
}
UNCERTAIN = "未能确认申请结果。请先到杭州 FC「域名管理」核对绑定，再决定是否重新申请。"
CONFIG_ERROR = "未找到 Qoder 体验页面。请检查函数地址、镜像和 AGENTS_API_UI_ENABLED=true。"
DOMAIN_HINTS = {
    "serving_request_failed": (
        "函数处理申请时出错。请先在杭州 FC「域名管理」核对绑定。\n"
        "若未绑定，请核对执行角色的权限（包括 fc:GetFunction）及 EXAMPLE_NAME 与实际函数名（含后缀）。\n"
        "如果刚删除并重建了同名角色，建议换新角色名，授权后在 FC 重新选择并部署。"
    ),
    "domain_account_not_configured": "函数未获取账号 ID。请检查 FC 运行环境中的 FC_ACCOUNT_ID。",
    "invalid_domain_target": "请核对 FC 账号 ID、SANDBOX_REGION 和 EXAMPLE_NAME 与实际部署是否一致。",
    "domain_binding_conflict": "域名已有其他绑定，请在 FC「域名管理」核对函数和路径。",
    "domain_binding_pending": "域名已签发，尚未确认绑定。请在杭州 FC「域名管理」核对绑定和函数角色的创建域名权限。",
    "domain_helper_create_uncertain": "无法确认验证函数是否已创建。请核对 serverless-devs-check 服务和域名绑定。",
    "domain_helper_cleanup_pending": "验证资源可能尚未清理。请核对 serverless-devs-check 服务和域名绑定。",
    "domain_challenge_conflict": "验证函数已存在。请核对 serverless-devs-check 服务中是否有其他申请正在进行。",
    "invalid_domain_challenge": "域名验证信息无效。请检查函数名和地域配置。",
    "domain_issuer_unavailable": "域名签发服务暂不可用。请先在杭州 FC「域名管理」核对绑定。",
    "domain_issuer_rejected": "签发服务拒绝了申请。请核对函数名、地域和域名绑定。",
    "invalid_domain_issuer_response": "签发服务返回异常。请先在杭州 FC「域名管理」核对绑定。",
}


def reply(status, data, mime="application/json", *, guide=False, playground=False):
    ancestors = "'self'" if guide else "'none'"
    media = "; media-src https://agents-api-examples-hz-7b54e2.oss-cn-hangzhou.aliyuncs.com" if mime == "text/html" and not guide else ""
    if playground:
        media = "; connect-src 'self' https://*.cn-hangzhou.fcapp.run"
    return {
        "statusCode": status,
        "isBase64Encoded": False,
        "headers": {
            "Content-Type": mime + "; charset=utf-8",
            "Cache-Control": "no-store",
            "Referrer-Policy": "no-referrer",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": f"default-src 'self'; base-uri 'none'; frame-ancestors {ancestors}; "
                                       f"object-src 'none'; form-action 'none'; img-src 'self' data:{media}",
        },
        "body": json.dumps(data, ensure_ascii=False) if mime == "application/json" else data,
    }


def error(status, message):
    return reply(status, {"error": message})


def request_id(response):
    # The participant controls the response. Only expose recognized identifier formats.
    fc_id = response.getheader("X-Fc-Request-Id")
    if isinstance(fc_id, str) and FC_REQUEST_ID.fullmatch(fc_id):
        return f"FC Request ID  {fc_id}"
    serving_id = response.getheader("X-Request-ID")
    if isinstance(serving_id, str) and SERVING_REQUEST_ID.fullmatch(serving_id):
        return f"Serving Request ID  {serving_id}"
    return ""


def request(host, *, issue):
    # A fresh connection per step. Do not relay browser headers, follow redirects or retry writes.
    conn = http.client.HTTPSConnection(host, timeout=110 if issue else 10)
    try:
        if issue:
            conn.request("POST", "/v1/agents/preview-domain", body=b"{}",
                         headers={"Content-Type": "application/json"})
        else:
            conn.request("GET", "/ui/config")
        response = conn.getresponse()
        raw = response.read(8193)
        try:
            data = json.loads(raw) if len(raw) <= 8192 else {}
        except (ValueError, RecursionError):
            data = {}
        return response.status, data if isinstance(data, dict) else {}, request_id(response)
    finally:
        conn.close()


def apply(host):
    for issue in (False, True):
        try:
            status, data, trace = request(host, issue=issue)
        except (OSError, http.client.HTTPException):
            return error(502, UNCERTAIN if issue else "无法连接函数。请检查公网地址和函数运行状态。")

        def failed(result_status, message, code=None):
            stage = "申请域名" if issue else "检查配置"
            details = f"{stage} · HTTP {status}" + (f" · {code}" if code else "")
            return error(result_status, f"{message}\n{details}" + (f"\n{trace}" if trace else ""))

        if status == 400 and data.get("Code") == "MissingRequiredHeader":
            return failed(400, "请核对 HTTP 触发器的认证方式。活动页仅支持无需认证的公网触发器。", "MissingRequiredHeader")
        if status in (401, 403):
            return failed(403, "函数拒绝访问。活动仅支持已开启公网访问、无需认证的 HTTP 触发器。")
        if not issue:
            if status != 200 or data.get("agent") != "qoder":
                return failed(400, CONFIG_ERROR)
            continue
        if status in (404, 405):
            return failed(400, "请确认已允许 POST，并在函数中设置 AGENTS_API_DOMAIN_ENABLED=true。")
        if status != 200:
            reason = data.get("error")
            code = reason.get("code") if isinstance(reason, dict) else None
            if isinstance(code, str) and code in DOMAIN_HINTS:
                return failed(409 if code == "domain_binding_conflict" else 502, DOMAIN_HINTS[code], code)
            return failed(502, UNCERTAIN)
        domain, url = data.get("domain_name"), data.get("url")
        if not isinstance(domain, str) or not PREVIEW.fullmatch(domain) or url not in (
                f"http://{domain}/ui", f"https://{domain}/ui"):
            return failed(502, UNCERTAIN)
        return reply(200, {"url": url, "domain_name": domain})


def list_models(pat):
    # This connection is never shared with the domain workflow or another participant.
    conn = http.client.HTTPSConnection("api.qoder.com", timeout=10)
    try:
        conn.request("GET", "/api/v1/cloud/models", headers={"Authorization": "Bearer " + pat})
        response = conn.getresponse()
        if response.status == 401:
            return error(401, "Qoder 未接受此 PAT。请核对令牌是否完整、有效。")
        if response.status == 403:
            return error(403, "Qoder 拒绝了查询。请检查账号和 PAT 的访问权限。")
        if response.status == 429:
            return error(429, "查询过于频繁，请稍后再试。")
        if response.status != 200:
            return error(502, "Qoder 模型列表暂时不可用，请稍后再试。")
        raw = response.read(CATALOG_LIMIT + 1)
        data = json.loads(raw) if len(raw) <= CATALOG_LIMIT else None
    except TimeoutError:
        return error(504, "连接 Qoder 超时，请稍后再试。")
    except (OSError, http.client.HTTPException):
        return error(502, "无法连接 Qoder，请稍后再试。")
    except (ValueError, RecursionError):
        data = None
    finally:
        conn.close()

    if not isinstance(data, dict) or not isinstance(data.get("data"), list):
        return error(502, "Qoder 返回的模型列表格式异常，请稍后再试。")
    models = []
    for item in data["data"]:
        if not isinstance(item, dict) or item.get("is_enabled") is not True:
            continue
        if item.get("source") not in (None, "system", "organization"):
            continue
        model_id, name = item.get("id"), item.get("display_name")
        if not all(isinstance(s, str) and s.strip() and s.isprintable() and pat not in s
                   for s in (model_id, name)):
            continue
        models.append({"id": model_id, "name": name})
    if not models:
        return error(422, "当前账号没有可用于本次体验的已启用模型，请检查 Qoder 模型权限。")
    return reply(200, {"models": models})


PLAY_LIMIT = 2 * 1024 * 1024
SESSIONS = "/v1/agents/sessions"
SESSION = SESSIONS + r"/[a-zA-Z0-9_-]{1,128}\.[0-9a-f]{32}"
TURN = r"turns/turn_[0-9a-f]{32}"
FILE = r"(?:files/file_|artifacts/art_)[0-9a-f]{32}"
COLLECTION = rf"(?:items|files|artifacts|turns|{TURN}/(?:items|events))"
PLAY_ROUTES = {
    "GET": re.compile(rf"/ui/config|{SESSION}(?:/(?:{COLLECTION}|{TURN}(?:/artifacts/result\.md)?|{FILE}(?:/content)?))?"),
    "POST": re.compile(rf"{SESSIONS}|{SESSION}(?:/(?:events|files))?"),
    "DELETE": re.compile(rf"{SESSION}(?:/{FILE})?"),
}


def play_error(status, code="invalid_play_request"):
    result = reply(status, {"error": {"code": code}})
    result["headers"]["X-Workshop-Source"] = "relay"
    return result


def play_route(method, path):
    if not isinstance(method, str) or method not in PLAY_ROUTES or not isinstance(path, str):
        return False
    route, separator, query = path.partition("?")
    if not PLAY_ROUTES[method].fullmatch(route):
        return False
    if not separator:
        return True
    if method != "GET" or not re.fullmatch(rf"{SESSION}/{COLLECTION}", route):
        return False
    keys = {"limit", "order", "after"}
    if route.endswith("/artifacts"):
        keys.add("environment_id")
    for pair in query.split("&"):
        key, _, value = pair.partition("=")
        if key not in keys or not re.fullmatch("[a-zA-Z0-9_-]{1,128}", value):
            return False
        keys.remove(key)
    return True


def play_response(response, path):
    status = response.status
    if not (200 <= status < 300 or 400 <= status < 600):
        return play_error(502, "play_invalid_response")
    download = status == 200 and path.endswith(("/content", "/result.md"))
    limit = 1024 * 1024 if download else 6 * 1024 * 1024
    raw = response.read(limit + 1)
    if len(raw) > limit:
        return play_error(502, "play_response_too_large")
    if download:
        mime = (response.getheader("Content-Type") or "").split(";")[0].strip().lower()
        if mime != "application/octet-stream":
            return play_error(502, "play_invalid_response")
        result = reply(status, base64.b64encode(raw).decode("ascii"), mime)
        result["isBase64Encoded"] = True
        result["headers"]["Content-Type"] = mime
        result["headers"]["Content-Disposition"] = "attachment"
    else:
        data = json.loads(raw)
        if not isinstance(data, dict):
            return play_error(502, "play_invalid_response")
        result = reply(status, data)
    result["headers"]["X-Workshop-Source"] = "target"
    return result


def target_trace(response):
    # Preserve the participant's status and request IDs even if reading the body fails.
    headers = {"X-Workshop-Upstream-Status": str(response.status)}
    for header, pattern, target in (
        ("X-Fc-Request-Id", FC_REQUEST_ID, "X-Workshop-Fc-Id"),
        ("X-Request-ID", SERVING_REQUEST_ID, "X-Workshop-Request-Id"),
    ):
        value = response.getheader(header)
        if isinstance(value, str) and pattern.fullmatch(value):
            headers[target] = value
    return headers


def play(evt, method):
    if method != "POST":
        return play_error(405)
    incoming = {k.lower(): v for k, v in (evt.get("headers") or {}).items()}
    origin = os.getenv("EVENT_ORIGIN", "")
    if not origin.startswith("https://") or incoming.get("origin") != origin:
        return play_error(403, "play_origin_denied")
    if incoming.get("content-type", "").split(";")[0].strip().lower() != "application/json":
        return play_error(415)
    raw = evt.get("body")
    if evt.get("rawQueryString") or not isinstance(raw, str):
        return play_error(400)
    try:
        if len(raw) > PLAY_LIMIT * 4 // 3 + 4:
            return play_error(413, "play_request_too_large")
        raw = base64.b64decode(raw, validate=True) if evt.get("isBase64Encoded") else raw.encode()
        if len(raw) > PLAY_LIMIT:
            return play_error(413, "play_request_too_large")
        payload = json.loads(raw)
        if not isinstance(payload, dict) or payload.keys() - {"endpoint", "method", "path", "headers", "body"}:
            return play_error(400)
        endpoint = payload.get("endpoint")
        match = isinstance(endpoint, str) and TRIGGER.fullmatch(endpoint)
        method, path = payload.get("method"), payload.get("path")
        if not match or not play_route(method, path):
            return play_error(400)
        headers = payload.get("headers", {})
        if not isinstance(headers, dict) or headers.keys() - {"Idempotency-Key", "OpenAI-Beta"}:
            return play_error(400)
        for name, value in headers.items():
            if not isinstance(value, str) or not re.fullmatch(r"[!-~]{1,256}", value):
                return play_error(400)
            if name == "Idempotency-Key" and (method != "POST" or not path.endswith("/events")):
                return play_error(400)
        body = None
        if "body" in payload:
            if method != "POST" or not isinstance(payload["body"], dict):
                return play_error(400)
            body = json.dumps(payload["body"], ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()
            headers["Content-Type"] = "application/json"
    except (ValueError, RecursionError):
        return play_error(400)

    # One request per call. Do not forward browser credentials, follow redirects or retry writes.
    timeout = 90 if method == "POST" and path == SESSIONS else 40
    conn = http.client.HTTPSConnection(match[1].lower(), timeout=timeout)
    trace = {}
    try:
        conn.request(method, path, body=body, headers=headers)
        response = conn.getresponse()
        trace = target_trace(response)
        result = play_response(response, path)
    except TimeoutError:
        result = play_error(504, "play_timeout")
    except (OSError, http.client.HTTPException):
        result = play_error(502, "play_unreachable")
    except (ValueError, RecursionError):
        result = play_error(502, "play_invalid_response")
    finally:
        conn.close()
    result["headers"].update(trace)
    return result


def handler(event, context):
    evt = json.loads(event)
    path = evt.get("rawPath")
    method = evt.get("requestContext", {}).get("http", {}).get("method")
    if path in ASSETS and method in ("GET", "HEAD"):
        filename, mime = ASSETS[path]
        body = Path(__file__).with_name(filename).read_text(encoding="utf-8") if method == "GET" else ""
        return reply(200, body, mime, guide=path == "/guide", playground=path == "/play")
    if method in ("GET", "HEAD") and path and path.startswith("/ui/") and path != "/ui/":
        import playground
        if path in playground.ASSETS:
            result = playground.asset(path)
            if method == "HEAD":
                result["body"] = ""
            return result
    if path == "/api/play":
        return play(evt, method)
    if path not in ("/api/domain", "/api/models"):
        return error(404, "页面不存在。")
    models = path == "/api/models"
    page_hint = "请通过活动页查询模型。" if models else "请通过活动页申请域名。"
    if method != "POST":
        return error(405, page_hint)
    headers = {k.lower(): v for k, v in (evt.get("headers") or {}).items()}
    origin = os.getenv("EVENT_ORIGIN")
    if not origin or headers.get("origin") != origin or (models and not origin.startswith("https://")):
        return error(403, page_hint)
    if headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
        return error(415, "请提交 JSON。")
    body = evt.get("body")
    input_hint = "请只填写 Qoder 个人访问令牌（PAT）。" if models else "请只填写公网地址。"
    if evt.get("rawQueryString") or not isinstance(body, str) or len(body) > 1024:
        return error(400, input_hint)
    try:
        payload = json.loads(base64.b64decode(body, validate=True) if evt.get("isBase64Encoded") else body)
    except (ValueError, RecursionError):
        return error(400, "请求格式有误。")
    if models:
        if not isinstance(payload, dict) or set(payload) != {"pat"}:
            return error(400, input_hint)
        pat = payload["pat"]
        if not isinstance(pat, str) or not pat or not pat.isascii() or not pat.isprintable() or " " in pat:
            return error(400, input_hint)
        return list_models(pat)
    if not isinstance(payload, dict) or set(payload) != {"endpoint"} or not isinstance(payload["endpoint"], str):
        return error(400, "请只填写公网地址。")
    match = TRIGGER.fullmatch(payload["endpoint"])
    if not match:
        return error(400, "请填写杭州 FC 的 HTTPS 公网触发器地址，不带路径或参数。")
    return apply(match[1].lower())
