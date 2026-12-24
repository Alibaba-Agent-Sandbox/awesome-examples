# Workshop recording, registry choice and role guidance

Base main 69a5495. Related issues [40](https://github.com/Alibaba-Agent-Sandbox/awesome-examples/issues/40), [42](https://github.com/Alibaba-Agent-Sandbox/awesome-examples/issues/42) and [43](https://github.com/Alibaba-Agent-Sandbox/awesome-examples/issues/43).

- `python -m unittest discover -s tests -v` passed 48 tests including the generic Serving failure hint and request ID. `npm run test:ui` passed all three suites. A further `node tests/event_domain.cjs` pass included the menu marker regression. The browser tests use local fixtures for domain and model requests.
- `node scripts/build_ui_guides.cjs` regenerated the guides. Kept the existing best-practices PDF after comparing all seven pages of text and rendered pixels. Inspected the quickstart on pages 4 and 6 and the full guide on page 16. Both FC screenshots frame the last option. The quickstart has seven pages, the full guide thirty.
- `python scripts/package_event.py OUTPUT_DIR` produced the standalone HTML and FC archive. Chrome loaded the packaged responses with their actual content security policies. The menu marker aligned at widths of 320, 390 and 1280 pixels. The recording was deferred until the video tab opened. An intercepted 403 followed by a local silent MOV response on retry exercised playback, pause, retained position and draft preservation. No workshop API POST was sent by this check.
- `python scripts/check_docs.py`, `python scripts/build_ui_reference.py --check`, `node scripts/build_ui_guides.cjs --check`, `npm run check:ui-vendor` and `git diff --check` passed.

The supplied recording URL returned HTTP 403 during preparation. Playback of the organizer's actual file awaits availability. No participant function or role was created or changed, and no domain was issued or inference requested for these checks.
