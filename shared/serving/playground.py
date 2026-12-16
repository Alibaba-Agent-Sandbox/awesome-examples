"""Optional, same-origin UI. Public assets contain no deployment credentials."""

import base64
import json
import mimetypes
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

# This committed build manifest is the allowlist, never a client-supplied path.
for _name in json.loads((DIRECTORY / "guides/manifest.json").read_text())["files"]:
    _type = mimetypes.guess_type(_name)[0] or "application/octet-stream"
    ASSETS["/ui/guides/" + _name] = ("guides/" + _name, _type)


def enabled():
    return os.environ.get("AGENTS_API_UI_ENABLED", "").strip().lower() == "true"


def asset(path):
    name, content_type = ASSETS[path]
    response = {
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
    if name.endswith((".pdf", ".zip", ".md")):
        response["headers"]["Content-Disposition"] = 'attachment; filename="' + Path(name).name + '"'
    return response
