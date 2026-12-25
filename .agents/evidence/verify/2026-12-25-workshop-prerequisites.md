# Step 00 verification

[Issue 51](https://github.com/Alibaba-Agent-Sandbox/awesome-examples/issues/51) and [decision](../../notes/2026-12-25-workshop-prerequisites.md). Tested the event page, package builder and their tests on base d0ad2e6 with Python 3.13, Node 22 and Chrome on Linux.

- PASS. `python -m unittest discover -s tests -v` ran 54 tests including native Codex with a model fixture. The package tests checked all four external destinations, new-tab attributes, the original guide links and both embedded JSON files.
- PASS. `npm run test:ui` ran four local browser suites. The guide opened on the account tasks, jumped to later steps, returned to step 00 and retained the configuration draft.
- PASS. `python scripts/check_docs.py`, `python scripts/build_ui_reference.py --check`, `node scripts/build_ui_guides.cjs --check`, `npm run check:ui-vendor` and `git diff --check` succeeded.
- PASS. `python scripts/package_event.py OUTPUT_DIR` built the archive. Comparison with the deployed base package showed only app.js and guide.html changed. The local page at widths 1360, 390 and 320 px had no horizontal overflow in the reader or parent page. The official sign-up pages opened and the verification and recharge consoles requested sign-in in a signed-out browser.

No account was created, identity submitted or payment initiated. These checks precede publication. No participant function, model call or domain application was needed.
