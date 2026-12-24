# Workshop console navigation verification

[Issue 36](https://github.com/Alibaba-Agent-Sandbox/awesome-examples/issues/36) · [Decision](../../notes/2026-12-24-qoder-console-links.md). Base 50919c0. Linux, Python 3.12, Node 22, Chrome, Noto CJK and the existing locked dependencies.

- PASS. Checked the Sandbox, RAM and FC forms in a signed-in browser. Viewed the existing authorization and trigger, and used unsubmitted drafts for the create screens. Checked the Qoder page, account registration, login, verification help and event landing page via HTTP GET.
- PASS. Ran `node scripts/build_ui_guides.cjs`, `node scripts/build_ui_guides.cjs --check`, `python scripts/check_docs.py`, `python scripts/build_ui_reference.py --check`, `npm run check:ui-vendor` and `git diff --check`. Preserved the other PDFs after comparing text, links and page pixels.
- PASS. Ran `python -m unittest discover -s tests -v` (42 tests) and `npm run test:ui` (three local browser suites). Verified that opening external destinations leaves the guide intact using intercepted HTTPS navigation. Tested both JSON downloads and clipboard behavior.
- PASS. Inspected all seven pages and checked step order, 16 images, extracted first-page JSON, all PDF destinations and four unbroken command or image lines. Checked offline ZIP contents. The portable HTML inlines guide.css, copy-env.js after the article, and each packaged image as a data URI with its path fragment. Compared all assets byte for byte, checked 360 and 1440 pixel layouts, exercised all 20 external links in separate tabs, and verified the clipboard fallback.
- PASS. Verified previous OSS objects against the base tree. Anonymous GET matched the new PDF, ZIP and portable HTML. Chrome downloaded both guides and the two unchanged JSON files with expected names and bytes. PDF SHA-256 prefix f67b701343ac, portable HTML ec1aaddff385.

No changes to the live event site, RAM configuration, functions or credentials. These checks did not deploy a new image or run inference.
