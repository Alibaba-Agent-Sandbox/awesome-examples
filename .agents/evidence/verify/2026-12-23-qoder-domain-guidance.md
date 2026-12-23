# Workshop domain guidance verification

[Issue 26](https://github.com/Alibaba-Agent-Sandbox/awesome-examples/issues/26) · [Decision](../../notes/2026-12-23-qoder-domain-guidance.md)

Scope on base `f544ceb` covers the event-domain handler and page, API and Playground references, Qoder guides and role samples, guide builder, generated files and corresponding tests. Linux, Python 3.12, Node 22 and Chrome 150. The API contract, Serving implementation and Sandbox runtime were unchanged.

## Local checks

- PASS (exit 0) for `node scripts/build_ui_guides.cjs`, `python scripts/check_docs.py`, `python scripts/build_ui_reference.py --check`, `node scripts/build_ui_guides.cjs --check`, `npm run check:ui-vendor` and `git diff --check`. The unrelated best-practices PDF retained its original bytes after comparison excluding PDF timestamps.
- PASS (exit 0) for `python -m unittest discover -s tests -v` with 40 tests. Coverage includes empty POST bodies without a content type, recognized and unrecognized error responses, request ID selection, config failures before issuance and no automatic write replay.
- PASS (exit 0) for `npm run test:ui` with local browser fixtures. Verified the two policy downloads, environment sample copy and selection fallback, multiline errors and recovery. Inspected narrow and desktop event errors and selected PDF pages.
- PASS for JSON, ZIP and PDF inspection using Python json, zipfile and PyMuPDF. Both policy samples parse and match the guide. The scoped sample resolves to the dedicated policy used in the live checks. The workshop variant has the same action set. Archive entries match the packaged assets. Both PDF commands fit on a single line. The policy links use public URLs and there are no local file links.

## Scoped live checks

- PASS for a bodyless HTTPS POST with Linux zsh and cURL against an existing authorized Hangzhou container deployment. The initial deployment had no assigned function role and its configured domain target differed from the actual function name. Corrected the target and assigned a dedicated scoped execution role. Issuance returned 200, FC routing matched the correct function, and the returned HTTP UI and Qoder config returned 200. No verification function remained. The shared verification service already existed.
- PASS for one empty session. The original Team setting held the cloud account ID and the template listing returned 400 InvalidParameter. Matched the existing Key and template to their Team and updated only that Team setting in this step. Session creation returned 201. Session and turns reads returned 200 with zero turns. Deletion returned 200 and an independent Sandbox detail request returned 404. No model invocation. The participant's deployment, dedicated role and temporary binding were retained.
- PARTIAL for event deployment. Public HTTPS GETs for the existing form, script and stylesheet returned 200. The new error rendering was checked locally. The deployed event service and published images were left unchanged. No new role was assigned to that service. No workshop-wide permissions, first-time verification service creation, Windows or macOS shell runs or real Qoder inference were tested in this change.

## Field-location review on PR 27

PASS for read-only inspection of the authenticated console. Captured eight annotated views with identifying values hidden before capture. The existing-function advanced editor exposes separate Environment Variables and Permissions sections. No form was saved and no key was revealed or copied during capture. Matched the five row references against the formatted JSON, checked both placeholder counts against the scoped policy and verified the captured image bytes in the source, packaged HTML assets and archive. Inspected the updated PDF pages with the Team, role, function and environment instructions. See [PR 27](https://github.com/Alibaba-Agent-Sandbox/awesome-examples/pull/27).
