# Qoder workshop HTTPS verification

[Issue 24](https://github.com/Alibaba-Agent-Sandbox/awesome-examples/issues/24) on base `80e4101`. Scope includes the Qoder README pair, Playground guides, deployment guides and generated downloads, `tests/event_domain.cjs` and `tests/test_event_domain.py`.

## Local checks

- PASS on Linux with Python 3.12, Node 22 and Chrome. Installed the locked Python dependencies and ran `npm ci` at the root and in the Codex sandbox. All 35 tests passed with `python -m unittest discover -s tests -v`, including native Codex and rejection of an HTTP origin on the same hostname without upstream requests.
- PASS. `npm run test:ui` passed the three local browser suites, including HTTPS clipboard readback, the denied permission fallback and the plain HTTP destination notice.
- PASS. `python scripts/check_docs.py`, `python scripts/build_ui_reference.py --check`, `npm run check:ui-vendor`, `node scripts/build_ui_guides.cjs`, its `--check` mode and `git diff --check` exited 0. Kept the original unrelated best practices PDF after comparing its content without build timestamps. Inspected the changed PDF pages and confirmed both PDF link targets and the archived Markdown and HTML point to the HTTPS page.

## Live checks

- PASS. A single-host Let's Encrypt certificate issued through DNS validation was bound to the existing Singapore FC domain. Confirmed deletion of the temporary TXT record. Confirmed the HTTPS origin, unchanged function checksum and absence of a function role. The certificate expires 2027-03-23 at 01:52:04 UTC.
- During propagation some requests saw the default FC certificate or the original HTTP page. After propagation four consecutive checks verified the issued leaf with hostname and trust checks enabled, TLS 1.3, HTTP GET and HEAD redirects (308), and byte equality for all three public assets over HTTPS. Chrome followed the original link to a secure context with status 200. On the HTTPS API an old HTTP origin received 403 and an invalid endpoint with the correct origin received 400.
- PASS. Chrome submitted one POST through the HTTPS form for the existing Hangzhou Qoder deployment and received 200. The returned HTTP UI URL matched the deployed route, the clipboard contained that URL and the opened Playground reached the connected state. The proof service had zero matching helper functions afterwards.
- Retained the event site and existing participant deployment. No new image publication, model inference, renewal or 24-hour expiry wait was part of this check.
