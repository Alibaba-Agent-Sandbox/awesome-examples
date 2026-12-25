"""Build the event FC code package and a standalone copy of the workshop guide."""

import argparse
from base64 import b64encode
from pathlib import Path
import re
import runpy
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parents[1]
GUIDES = ROOT / "shared/serving/ui/guides/agents-api-guides.zip"
EVENT_FILES = ("index.html", "app.js", "play.js", "style.css", "event_page.py")
STYLE = b'<link rel="stylesheet" href="guide.css">'
SCRIPT = b'<script defer src="copy-env.js"></script>'


def package(output):
    files = {name: (ROOT / "event-domain" / name).read_bytes() for name in EVENT_FILES}
    # Ship the same Playground as Serving. Only the workshop loads the trigger transport.
    serving = ROOT / "shared/serving"
    files["playground.py"] = (serving / "playground.py").read_bytes()
    assets = runpy.run_path(str(serving / "playground.py"))["ASSETS"]
    names = {name for name, _ in assets.values()} - {"index.html"}
    names.update(("guides/manifest.json", "vendor/marked.LICENSE", "vendor/dompurify.LICENSE",
                  "vendor/dompurify.LICENSE-MPL"))
    for name in sorted(names):
        files["ui/" + name] = (serving / "ui" / name).read_bytes()
    play = (serving / "ui/index.html").read_bytes()
    app = b'<script src="/ui/app.js" defer></script>'
    if play.count(app) != 1:
        raise ValueError("Unexpected Playground script layout")
    files["play.html"] = play.replace(app, b'<script src="/play.js" defer></script>\n  ' + app)

    with ZipFile(GUIDES) as guides:
        # The offline guide already embeds both downloadable JSON files.
        html = guides.read("QUICKSTART.html")
        if any(html.count(tag) != 1 for tag in (STYLE, SCRIPT, b"</h1>", b"</body>")):
            raise ValueError("Unexpected QUICKSTART.html layout")
        # Keep the workshop account setup in the cover, outside the ten deployment steps.
        setup = (ROOT / "event-domain/prerequisites.html").read_bytes()
        html = html.replace(b"</h1>", b"</h1>" + setup)

        def image(match):
            name = match[1]
            kind = name.rsplit(b".", 1)[-1]
            if kind not in (b"png", b"webp"):
                raise ValueError(f"Unsupported workshop image: {name!r}")
            data = b64encode(guides.read(name.decode("utf-8")))
            # guide.css positions the click markers by matching the filename suffix.
            return b'<img src="data:image/' + kind + b';base64,' + data + b'#' + name + b'"'

        files["guide.html"] = re.sub(rb'<img src="([^"]+)"', image, html)
        files["guide.css"] = guides.read("guide.css")
        files["copy-env.js"] = guides.read("copy-env.js")

    # Keep styles and scripts external on FC. The single-file download runs after the DOM exists.
    standalone = files["guide.html"].replace(STYLE, b"<style>" + files["guide.css"] + b"</style>")
    standalone = standalone.replace(SCRIPT, b"").replace(
        b"</body>", b"<script>" + files["copy-env.js"] + b"</script></body>")
    output.mkdir(parents=True, exist_ok=True)
    (output / "QUICKSTART.html").write_bytes(standalone)
    with ZipFile(output / "event-page.zip", "w") as archive:
        for name, data in files.items():
            entry = ZipInfo(name)  # Fixed timestamp, independent of the source checkout.
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, data, compress_type=ZIP_DEFLATED, compresslevel=9)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, metavar="OUTPUT_DIR")
    package(parser.parse_args().output)
