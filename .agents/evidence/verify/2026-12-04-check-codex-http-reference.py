# /// script
# requires-python = ">=3.10"
# dependencies = ["openapi-spec-validator==0.7.2", "PyYAML==6.0.4", "jsonschema==4.26.0"]
# ///
"""Check the published references against the redacted cloud capture, entirely offline after setup."""
import json
import re
import shlex
import subprocess
from pathlib import Path
from urllib.parse import unquote, urlsplit

import yaml
from jsonschema import Draft202012Validator
from openapi_spec_validator import validate

evidence = Path(__file__).resolve().parent
project = evidence.parents[2] / "codex-agents-apis"
spec = yaml.safe_load((project / "openapi.yaml").read_text())
capture = [
    row for line in (evidence / "2026-12-04-codex-session-http.ndjson").read_text().splitlines()
    if "method" in (row := json.loads(line))
]
methods = {"get", "post", "delete"}
operations = {
    (verb.upper(), path): op
    for path, item in spec["paths"].items() for verb, op in item.items() if verb in methods
}


def route(row):
    """Only replace redacted path segments, never query or response data."""
    path = urlsplit(row["path"]).path
    path = re.sub(r"/SESSION(?=/|$)", "/{session_id}", path)
    path = re.sub(r"/TURN_\d+(?=/|$)", "/{turn_id}", path)
    path = re.sub(r"/ART_\d+(?=/|$)", "/{artifact_id}", path)
    return row["method"], path


def validate_value(value, schema):
    Draft202012Validator({"components": spec["components"], **schema}).validate(value)


def check_exchange(row):
    op = operations[route(row)]
    status, value = row["http"], row["response"]
    response = op["responses"][str(status)]
    if row["request"] is not None:
        schema = op["requestBody"]["content"]["application/json"]["schema"]
        if row["step"] == "unsupported stream":
            assert not Draft202012Validator({"components": spec["components"], **schema}).is_valid(row["request"])
        else:
            validate_value(row["request"], schema)
    if status >= 400:
        assert value["error"]["code"] in response["description"].rstrip(".").split(", ")
        response = spec["components"]["responses"][response["$ref"].split("/")[-1]]
    if "content_type" in value:
        assert value["content_type"] == "application/octet-stream"
        assert value["content_type"] in response["content"]
        assert len(value["utf8"].encode()) == value["bytes"]
    else:
        validate_value(value, response["content"]["application/json"]["schema"])


def shell_url(row):
    path = re.sub(r"after=TURN_\d+", "after=${LAST_ID}", row["path"])
    for pattern, variable in [(r"SESSION", "SESSION_ID"), (r"TURN_\d+", "TURN_ID"),
                              (r"ART_\d+", "ARTIFACT_ID"), (r"ENVIRONMENT", "ENVIRONMENT_ID")]:
        path = re.sub(pattern, "${" + variable + "}", path)
    return "${base}" + path


def check_examples(section, records):
    candidates = []
    pairs = 0
    for lang, body in re.findall(r"^```(\w+)\n(.*?)\n```$", section, re.MULTILINE | re.DOTALL):
        if lang == "bash":
            assert not candidates, "Request without its response"
            subprocess.run(["bash", "-n"], input=body, text=True, check=True)
            command, marker, data = body.partition(" <<'JSON'\n")
            argv = shlex.split(command.replace("\\\n", " "))
            assert argv[0] == "curl" and "Authorization: Bearer $AGENTS_API_KEY" in argv
            payload = None
            if marker:
                assert data.endswith("\nJSON") and "Content-Type: application/json" in argv
                payload = json.loads(data.removesuffix("\nJSON"))
            method = argv[argv.index("-X") + 1]
            candidates = [r for r in records if r["method"] == method and
                          shell_url(r) in argv and r["request"] == payload]
            assert candidates, f"No captured {method} request matches this curl example"
        elif lang in {"json", "text"}:
            if lang == "json":
                assert any(r["response"] == json.loads(body) for r in candidates), "JSON response differs"
            else:
                assert any(r["response"].get("utf8", "").encode() == bytes.fromhex(body)
                           and r["response"].get("content_type") == "application/octet-stream"
                           for r in candidates), "Download bytes differ"
            candidates = []
            pairs += 1
    assert not candidates and pairs > 0
    return pairs


def check_reference(path):
    text = path.read_text()
    sections = re.split(r'^<a id="([^"]+)"></a>$', text, flags=re.MULTILINE)
    by_id = dict(zip(sections[1::2], sections[2::2]))
    inventory = re.findall(r"^\| \[[^\]]+\]\(#([\w-]+)\) \| `(\w+)` \| `([^`]+)` \| (\d+) ·", text, re.MULTILINE)
    assert len(inventory) == len(operations) == len({item[0] for item in inventory})
    count = 0
    for anchor, method, pattern, status in inventory:
        op = operations[method, pattern]
        assert op["operationId"].lower() == anchor
        section = by_id[anchor]
        assert f"`{method} {pattern}`" in section
        matching = [r for r in capture if route(r) == (method, pattern) and r["http"] == int(status)]
        count += check_examples(section, matching)
    for link in re.findall(r"\[[^\]\n]*\]\(([^)\s]+)\)", text):
        target = urlsplit(link)
        if target.scheme:
            continue
        dest = (path.parent / unquote(target.path)) if target.path else path
        assert dest.is_file(), (path, link)
        if target.fragment:
            assert f'<a id="{target.fragment}"></a>' in dest.read_text(), (path, link)
    return count


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O to keep verification assertions enabled.")
    validate(spec)
    assert set(operations) == {route(row) for row in capture if row["http"] < 300}
    for exchange in capture:
        check_exchange(exchange)
    print(f"OpenAPI valid. {len(operations)} operations matched, {len(capture)} recorded HTTP exchanges checked.")
    for name in ("API.md", "API.en.md"):
        print(f"{name}: {check_reference(project / name)} paired examples matched, including raw file bytes.")
