from base64 import b64decode
import json
from pathlib import Path
import runpy
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
GUIDES = ROOT / "shared/serving/ui/guides/agents-api-guides.zip"


class EventPackageTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        output = Path(temp.name) / "dist"
        self.command = [sys.executable, ROOT / "scripts/package_event.py", output]
        subprocess.run(self.command, check=True)
        self.page = output / "event-page.zip"
        self.guide = output / "QUICKSTART.html"

    def test_reproducible_package(self):
        original = self.page.read_bytes(), self.guide.read_bytes()
        subprocess.run(self.command, check=True)
        self.assertEqual(original, (self.page.read_bytes(), self.guide.read_bytes()))
        with ZipFile(self.page) as fc, ZipFile(GUIDES) as src:
            event = ["index.html", "app.js", "play.js", "style.css", "event_page.py"]
            serving = ROOT / "shared/serving"
            assets = runpy.run_path(str(serving / "playground.py"))["ASSETS"]
            ui = {f"ui/{name}" for name, _ in assets.values() if name != "index.html"}
            ui.update(("playground.py", "ui/guides/manifest.json", "ui/vendor/marked.LICENSE",
                       "ui/vendor/dompurify.LICENSE", "ui/vendor/dompurify.LICENSE-MPL"))
            self.assertCountEqual(fc.namelist(), event + ["guide.html", "guide.css", "copy-env.js", "play.html", *ui])
            for name in ui:
                self.assertEqual(fc.read(name), (serving / name).read_bytes())
            self.assertLess(fc.read("play.html").index(b"/play.js"), fc.read("play.html").index(b"/ui/app.js"))
            for name in event:
                self.assertEqual(fc.read(name), (ROOT / "event-domain" / name).read_bytes())
            for name in ("guide.css", "copy-env.js"):
                self.assertEqual(fc.read(name), src.read(name))

    def test_fc_routes_serve_packaged_guide(self):
        unpacked = self.page.parent / "fc"
        with ZipFile(self.page) as fc:
            fc.extractall(unpacked)
        handler = runpy.run_path(str(unpacked / "event_page.py"))["handler"]
        for path, name, mime in (
            ("/", "index.html", "text/html"),
            ("/play", "play.html", "text/html"),
            ("/play.js", "play.js", "text/javascript"),
            ("/guide", "guide.html", "text/html"),
            ("/guide.css", "guide.css", "text/css"),
            ("/copy-env.js", "copy-env.js", "text/javascript"),
        ):
            for method in ("GET", "HEAD"):
                event = {"rawPath": path, "requestContext": {"http": {"method": method}}}
                response = handler(json.dumps(event), None)
                self.assertEqual(response["statusCode"], 200)
                self.assertTrue(response["headers"]["Content-Type"].startswith(mime))
                policy = response["headers"]["Content-Security-Policy"]
                self.assertIn("img-src 'self' data:", policy)
                self.assertEqual("https://*.cn-hangzhou.fcapp.run" in policy, path == "/play")
                ancestors = "'self'" if path == "/guide" else "'none'"
                self.assertIn(f"frame-ancestors {ancestors};", policy)
                content = (unpacked / name).read_text(encoding="utf-8")
                self.assertEqual(response["body"], content if method == "GET" else "")

    def test_online_and_offline_assets(self):
        with ZipFile(self.page) as fc, ZipFile(GUIDES) as src:
            online = fc.read("guide.html")
            offline = self.guide.read_bytes()
            self.assertIn(b'<link rel="stylesheet" href="guide.css">', online)
            self.assertIn(b'<script defer src="copy-env.js"></script>', online)
            self.assertNotIn(b"<script>", online)
            self.assertNotIn(b"<style>", online)
            self.assertIn(b"<style>" + src.read("guide.css") + b"</style>", offline)
            self.assertIn(b"</main><script>" + src.read("copy-env.js") + b"</script></body>", offline)
            self.assertNotIn(b'src="copy-env.js"', offline)
            self.assertNotIn(b'href="guide.css"', offline)

            source = src.read("QUICKSTART.html")
            images = re.findall(rb'<img src="([^"]+)"', source)
            self.assertTrue(images)
            for html in (online, offline):
                tags = re.findall(rb'<img src="data:image/(\w+);base64,([^#]+)#([^"]+)"', html)
                self.assertEqual([path for _, _, path in tags], images)
                for kind, data, path in tags:
                    self.assertTrue(path.endswith(b"." + kind))
                    self.assertEqual(b64decode(data, validate=True), src.read(path.decode()))
                downloads = re.findall(rb'href="data:application/json;base64,([^"]+)" download="([^"]+)"', html)
                self.assertCountEqual([name for _, name in downloads], [b"qoder-env.json", b"qoder-role-event.json"])
                for data, name in downloads:
                    self.assertEqual(b64decode(data, validate=True), src.read(name.decode()))
                links = re.findall(rb'<a [^>]*href="https://[^>]+>', html)
                self.assertEqual([re.search(rb'href="([^"]+)"', link)[1] for link in links[:4]], [
                    b"https://qoder.com/users/sign-up",
                    b"https://account.aliyun.com/register/register.htm",
                    b"https://myaccount.console.aliyun.com/certificate",
                    b"https://billing-cost.console.aliyun.com/fortune/fund-management/recharge",
                ])
                self.assertEqual(links[4:], re.findall(rb'<a [^>]*href="https://[^>]+>', source))
                for link in links:
                    self.assertIn(b'target="_blank"', link)
                    self.assertIn(b'rel="noopener noreferrer"', link)
