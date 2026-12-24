# Qoder environment-first workshop guide verification

[Issue 34](https://github.com/Alibaba-Agent-Sandbox/awesome-examples/issues/34) · [Decision](../../notes/2026-12-24-qoder-env-first.md). Base 80818d6, quickstart Markdown, guide CSS, copy feedback and generated guide assets. Linux, Python 3.12, Node 22, Chrome and Noto CJK with the existing locked dependencies.

- PASS. `node scripts/build_ui_guides.cjs`, `node scripts/build_ui_guides.cjs --check`, `python scripts/check_docs.py`, `python scripts/build_ui_reference.py --check`, `npm run check:ui-vendor` and `git diff --check` exited 0. Retained unrelated PDFs after matching the text, links and page pixels.
- PASS. `python -m unittest discover -s tests -v` passed 42 tests, including the pinned Codex fixture. `npm run test:ui` passed all three local browser suites.
- PASS. Inspected all four pages. Parsed the JSON extracted before step one on page one and compared it with shared/qoder-env.json. Verified the first link points to the environment download and all four command and image lines extract intact. Verified offline copying, local-editor feedback, image loading and both downloads at 360 and 1440 pixels.
- PASS. Checked the prior PDF and ZIP against the base commit before updating them on OSS. Both returned 200 on anonymous GET and matched the new bytes and filenames. Chrome downloaded the PDF and both unchanged JSON files directly. The PDF SHA-256 begins 7480e9bcc946e17b.

No live event page deployment, policy or function changes, cloud session or model call.
