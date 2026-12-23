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
ASSETS = {
    "/": ("index.html", "text/html"),
    "/app.js": ("app.js", "text/javascript"),
    "/style.css": ("style.css", "text/css"),
}
UNCERTAIN = "未能确认申请结果。请先到杭州 FC「域名管理」核对绑定，再决定是否重新申请。"
CONFIG_ERROR = "未找到 Qoder 体验页面。请检查函数地址、镜像和 AGENTS_API_UI_ENABLED=true。"


def reply(status, data, mime="application/json"):
    return {
        "statusCode": status,
        "isBase64Encoded": False,
        "headers": {
            "Content-Type": mime + "; charset=utf-8",
            "Cache-Control": "no-store",
            "Referrer-Policy": "no-referrer",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'self'; base-uri 'none'; frame-ancestors 'none'; "
                                       "object-src 'none'; form-action 'none'",
        },
        "body": json.dumps(data, ensure_ascii=False) if mime == "application/json" else data,
    }


def error(status, message):
    return reply(status, {"error": message})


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
        return response.status, data if isinstance(data, dict) else {}
    finally:
        conn.close()


def apply(host):
    for issue in (False, True):
        try:
            status, data = request(host, issue=issue)
        except (OSError, http.client.HTTPException):
            return error(502, UNCERTAIN if issue else "无法连接函数。请检查公网地址和函数运行状态。")
        if status == 400 and data.get("Code") == "MissingRequiredHeader":
            return error(400, "函数提示缺少必需的请求头。请核对 HTTP 触发器的认证方式。活动页仅支持无需认证的公网触发器。")
        if status in (401, 403):
            return error(403, "函数拒绝访问。活动仅支持已开启公网访问、无需认证的 HTTP 触发器。")
        if not issue:
            if status != 200 or data.get("agent") != "qoder":
                return error(400, CONFIG_ERROR)
            continue
        if status in (404, 405):
            return error(400, "请确认已允许 POST，并在函数中设置 AGENTS_API_DOMAIN_ENABLED=true。")
        if status != 200:
            reason = data.get("error")
            code = reason.get("code") if isinstance(reason, dict) else None
            if code == "domain_binding_conflict":
                return error(409, "域名已有其他绑定，请在 FC「域名管理」核对函数和路径。")
            if code in ("domain_helper_create_uncertain", "domain_helper_cleanup_pending"):
                return error(502, "未确认验证资源状态。请检查 serverless-devs-check 服务及域名绑定。")
            return error(502, UNCERTAIN + "请同时检查函数角色权限和 EXAMPLE_NAME。")
        domain, url = data.get("domain_name"), data.get("url")
        if not isinstance(domain, str) or not PREVIEW.fullmatch(domain) or url not in (
                f"http://{domain}/ui", f"https://{domain}/ui"):
            return error(502, UNCERTAIN)
        return reply(200, {"url": url, "domain_name": domain})


def handler(event, context):
    evt = json.loads(event)
    path = evt.get("rawPath")
    method = evt.get("requestContext", {}).get("http", {}).get("method")
    if path in ASSETS and method in ("GET", "HEAD"):
        filename, mime = ASSETS[path]
        body = Path(__file__).with_name(filename).read_text(encoding="utf-8") if method == "GET" else ""
        return reply(200, body, mime)
    if path != "/api/domain":
        return error(404, "页面不存在。")
    if method != "POST":
        return error(405, "请通过活动页申请域名。")
    headers = {k.lower(): v for k, v in (evt.get("headers") or {}).items()}
    origin = os.getenv("EVENT_ORIGIN")
    if not origin or headers.get("origin") != origin:
        return error(403, "请通过活动页申请域名。")
    if headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
        return error(415, "请提交 JSON。")
    body = evt.get("body")
    if evt.get("rawQueryString") or not isinstance(body, str) or len(body) > 1024:
        return error(400, "请只填写公网地址。")
    try:
        payload = json.loads(base64.b64decode(body, validate=True) if evt.get("isBase64Encoded") else body)
    except ValueError:
        return error(400, "请求格式有误。")
    if not isinstance(payload, dict) or set(payload) != {"endpoint"} or not isinstance(payload["endpoint"], str):
        return error(400, "请只填写公网地址。")
    match = TRIGGER.fullmatch(payload["endpoint"])
    if not match:
        return error(400, "请填写杭州 FC 的 HTTPS 公网触发器地址，不带路径或参数。")
    return apply(match[1].lower())
