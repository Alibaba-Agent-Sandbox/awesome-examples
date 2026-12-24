# Workshop configuration checks

[Issue 38](https://github.com/Alibaba-Agent-Sandbox/awesome-examples/issues/38) was checked in an isolated checkout with the repository locks, the pinned Codex executable on PATH and local Chrome.

- `python -m unittest discover -s tests -v` passed 48 tests. The handler fixtures check the outbound Qoder request, filtering, authentication, rate limits, response bounds and separation from domain requests. Package tests compare two builds, decode embedded images and downloads, and serve the guide through the extracted FC handler.
- `python scripts/check_docs.py`, `python scripts/build_ui_reference.py --check`, `npm run check:ui-vendor`, `node scripts/build_ui_guides.cjs --check` and `git diff --check` passed.
- `npm run test:ui` passed with local fixtures. Chromium exercised guide links, opt-in lookup, changing accounts, a missing default, a rejected token, manual entry, local copy/download, reset, separate domain submission and mobile layout. After making empty-token feedback visible in manual mode, `node tests/event_domain.cjs` and all 16 event-specific Python tests passed again.
- `node scripts/build_ui_guides.cjs` and `python scripts/package_event.py OUTPUT_DIR` produced a seven-page quickstart, a single-file HTML guide and an FC code archive. The PDF has the configuration and domain links. The two other guides had identical rendered pages and text, so their previous PDF bytes were kept.
- A read-only comparison of the handler's Qoder catalog and the pinned Qoder SDK 1.0.62 with CLI 1.1.89 returned the same 19 ID and name pairs for one test account. An individual account can return a different set. This did not exercise inference, deploy a participant function, create a Sandbox or issue a new domain. Check live publishing separately.
