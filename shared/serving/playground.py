"""Optional, same-origin UI. Public assets contain no deployment credentials."""

import base64
import os
from pathlib import Path


DIRECTORY = Path(__file__).with_name("ui")
ASSETS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/ui": ("index.html", "text/html; charset=utf-8"),
    "/ui/": ("index.html", "text/html; charset=utf-8"),
    "/ui/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/ui/vendor/marked.js": ("vendor/marked.js", "text/javascript; charset=utf-8"),
    "/ui/vendor/purify.js": ("vendor/purify.js", "text/javascript; charset=utf-8"),
    "/ui/style.css": ("style.css", "text/css; charset=utf-8"),
    "/ui/openapi.json": ("openapi.json", "application/json"),
}


def enabled():
    return os.environ.get("AGENTS_API_UI_ENABLED", "").strip().lower() == "true"


def asset(path):
    name, content_type = ASSETS[path]
    return {
        "statusCode": 200,
        "isBase64Encoded": True,
        "headers": {
            "Content-Type": content_type,
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
            "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; "
                "connect-src 'self'; img-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
        },
        "body": base64.b64encode((DIRECTORY / name).read_bytes()).decode("ascii"),
    }
