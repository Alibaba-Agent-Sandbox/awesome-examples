"""Validate observed HTTP replies against the published business contract."""

from pathlib import Path
import re
from urllib.parse import urlsplit

import jsonschema
import yaml

SPEC = yaml.safe_load((Path(__file__).resolve().parents[1] / "shared/openapi.yaml").read_text())


def validate_http(method, path, status, value):
    for template, operations in SPEC["paths"].items():
        pattern = re.sub(r"\\\{[^}]+\\\}", r"[^/]+", re.escape(template))
        if not re.fullmatch(pattern, urlsplit(path).path) or method.lower() not in operations:
            continue
        responses = operations[method.lower()]["responses"]
        response = responses.get(str(status), responses["default"])
        if "$ref" in response:
            response = SPEC["components"]["responses"][response["$ref"].rsplit("/", 1)[1]]
        content = response.get("content", {})
        if "application/json" in content:
            schema = {"components": SPEC["components"], **content["application/json"]["schema"]}
            jsonschema.Draft202012Validator(schema).validate(value)
        else:
            assert isinstance(value, bytes), (method, path, status)
        return
