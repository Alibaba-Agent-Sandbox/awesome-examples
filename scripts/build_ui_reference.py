"""Bundle the existing OpenAPI contract into the deployable Serving directory."""

import argparse
import json
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    source = yaml.safe_load((ROOT / "shared/openapi.yaml").read_text())
    # The UI can only call the same deployment, including from the reference console.
    source["servers"] = [{"url": "/"}]
    content = json.dumps(source, ensure_ascii=False, indent=2) + "\n"
    destination = ROOT / "shared/serving/ui/openapi.json"
    if args.check:
        if destination.read_text() != content:
            raise SystemExit("UI contract is stale. Run python scripts/build_ui_reference.py")
        print("Bundled UI contract matches shared/openapi.yaml")
    else:
        destination.write_text(content)


if __name__ == "__main__":
    main()
