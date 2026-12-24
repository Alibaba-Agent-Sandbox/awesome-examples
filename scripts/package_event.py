"""Build the event FC code package and a standalone copy of the workshop guide."""

import argparse
from base64 import b64encode
from pathlib import Path
import re
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parents[1]
GUIDES = ROOT / "shared/serving/ui/guides/agents-api-guides.zip"
EVENT_FILES = ("index.html", "app.js", "style.css", "event_page.py")
STYLE = b'<link rel="stylesheet" href="guide.css">'
SCRIPT = b'<script defer src="copy-env.js"></script>'


def package(output):
    files = {name: (ROOT / "event-domain" / name).read_bytes() for name in EVENT_FILES}
    with ZipFile(GUIDES) as guides:
        # The offline guide already embeds both downloadable JSON files.
        html = guides.read("QUICKSTART.html")
        if any(html.count(tag) != 1 for tag in (STYLE, SCRIPT, b"</body>")):
            raise ValueError("Unexpected QUICKSTART.html layout")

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
