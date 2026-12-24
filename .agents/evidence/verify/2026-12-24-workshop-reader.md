# Event guide reader verification

[Issue 40](https://github.com/Alibaba-Agent-Sandbox/awesome-examples/issues/40) covers the event site. This check covers the guide portion, starting at main c327e4c.

- `python -m unittest discover -s tests -v` passed 48 tests. The packaged handler permits only same-origin embedding of the guide and disallows framing the parent page.
- `python scripts/package_event.py OUTPUT_DIR` built the workshop archive. Local Chromium loaded its actual HTML, images and FC response headers. `node tests/event_domain.cjs` passed step selection, opening the standalone guide, return to an existing draft, model fixtures and the domain form.
- Desktop and mobile checks at 1440, 1024, 390 and 320 pixels showed no horizontal page overflow. The fourth step remained selected at the same scroll position after switching to configuration and back. The reader includes the template plus ten numbered steps.
- `python scripts/check_docs.py`, `python scripts/build_ui_reference.py --check`, `node scripts/build_ui_guides.cjs --check`, `npm run check:ui-vendor` and `git diff --check` passed.

The local tests make no cloud changes and use no participant credentials. They do not verify video playback, inference or new domain issuance.
