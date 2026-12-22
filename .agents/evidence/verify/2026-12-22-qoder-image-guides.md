# Qoder console guide verification

[Issue 20](https://github.com/Alibaba-Agent-Sandbox/awesome-examples/issues/20) · base `84c5911`. Scope includes the two deployment guides, their diagrams and screenshots, the generated UI and offline assets, bilingual entry points, the copy script, and tests.

## Local checks

Linux x86-64, Python 3.10.20 with locked dependencies, Node 22, Chromium-compatible Google Chrome and Noto CJK fonts. The following commands exited 0 on the final image guide.

- `python -m unittest discover -s tests -v` ran 29 tests including the pinned Codex 0.166.0 executable. An earlier run during asset regeneration returned 502 for an old asset. Rechecking after regeneration and running on the final tree both passed.
- `python scripts/check_docs.py`, `python scripts/build_ui_reference.py --check`, `npm run check:ui-vendor`, `node scripts/build_ui_guides.cjs`, `node scripts/build_ui_guides.cjs --check` and `git diff --check`.
- `npm run test:ui` ran both real browser suites against local fixtures. The copy and permission-denied tests also compare exact text on a narrow viewport.
- Independent Chrome runs copied each offline guide into an empty text field and compared the pasted text to the source. PyMuPDF extracted valid ten-field JSON from a single page of each deployment PDF and found the HTTPS download links. Offline ZIP members matched the packaged files. An unsigned GET of the public JSON returned 200 and the exact source bytes, SHA-256 `b5583c0b57568aae833224d059df276be72d12830c340ea909269d32b245c109`. Unsigned bucket listing returned 403. Only the placeholder JSON remains in the dedicated bucket.

## Hangzhou

- **PASS**. Captured the Web function settings and Sandbox form with the new image addresses. Formatting the one-line placeholder JSON in the FC editor produced the same ten values. The Qoder account screenshot shows only the token creation panel.
- **PASS**. The public Sandbox image manifest resolved to `sha256:906cc601c96b08ab32646254cc71f723f1d85ba28409827ec2190c500adb542b`. One dedicated second-generation template reached ready at 2 CPU, 4096 MB, 15360 MB disk with the documented start and readiness commands. An earlier invalid OS value returned 400 before creation. The original template list helper could not project an unrelated long name, so the cloud template list was checked directly.
- **PASS with local Serving**. The repository HTTP server used the template by name and connected to a real protected Sandbox. Real Qoder produced 38 (3 days) and 43 (4 days) in the same workspace. All six downloads were checked for their JSON values, Markdown totals and SVG text. The first runner had used an unavailable detail attribute before inference. Both the interrupted and successful verification sessions were released and independently returned 404. The template remains available for the preview.
- **BLOCKED for FC image deployment**. Anonymous registry manifest read returned 401 for the supplied Serving reference. FC CreateFunction returned 400 InvalidArgument with `request to registry is unauthorized` both with the image address alone and with the ACR instance ID. A separate lookup found no such function. No role, real credentials or trigger were supplied for those checks. The existing preview, its account permissions and the registry tag were left unchanged. The form, local Serving test and repository CI cannot establish a working deployment of that tag.
