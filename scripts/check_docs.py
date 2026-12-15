"""Check current user-document links, OpenAPI references and example recipes."""

from pathlib import Path
import json
import re
from urllib.parse import unquote, urlsplit

import jsonschema
import yaml

ROOT = Path(__file__).resolve().parents[1]
AGENTS = {"codex", "claude-code", "qwen-code", "opencode", "qoder", "antigravity"}


def main():
    docs = [ROOT / name for name in ("README.md", "README.en.md", "CONTRIBUTING.md")]
    docs += list((ROOT / "shared").glob("*.md"))
    for agent in AGENTS:
        demo = ROOT / (agent + "-agents-apis")
        docs += list(demo.glob("*.md"))
        assert (demo / "README.md").exists() and (demo / "README.en.md").exists()
        recipe = yaml.safe_load((demo / "s.yaml").read_text())
        props = next(iter(recipe["resources"].values()))["props"]
        assert props["code"] == "../shared/serving"
        assert props["environmentVariables"]["AGENT_ID"] == agent
        assert "MODEL_PROXY_URL" in props["environmentVariables"]
        assert (demo / "sandbox/Dockerfile").exists()
        lock = demo / "sandbox/package-lock.json"
        if lock.exists():
            package = json.loads((demo / "sandbox/package.json").read_text())
            assert json.loads(lock.read_text())["packages"][""]["dependencies"] == package["dependencies"]
    for path in docs:
        for destination in re.findall(r"\]\(([^\s)]+)\)", path.read_text()):
            url = urlsplit(destination)
            if url.scheme or destination.startswith("#"):
                continue
            target = (path.parent / unquote(url.path)).resolve()
            assert target.exists(), f"{path.relative_to(ROOT)}: broken link {destination}"
            if url.fragment and target.suffix == ".md":
                headings = re.findall(r"^#+\s+(.+)$", target.read_text(), re.M)
                anchors = [re.sub(r"[^\w\- ]", "", x.lower()).replace(" ", "-") for x in headings]
                assert unquote(url.fragment) in anchors, f"{path.name}: missing anchor {destination}"
    spec = yaml.safe_load((ROOT / "shared/openapi.yaml").read_text())
    assert spec["openapi"] == "3.1.0"
    for schema in spec["components"]["schemas"].values():
        jsonschema.Draft202012Validator.check_schema(schema)

    def references(value):
        if isinstance(value, dict):
            if "$ref" in value:
                assert value["$ref"].startswith("#/"), "contract references must be local"
                target = spec
                for part in value["$ref"][2:].split("/"):
                    target = target[part.replace("~1", "/").replace("~0", "~")]
            for nested in value.values():
                references(nested)
        elif isinstance(value, list):
            for nested in value:
                references(nested)

    references(spec)
    print(f"Current document links, six recipes and OpenAPI schemas/references PASS ({len(docs)} documents)")


if __name__ == "__main__":
    main()
