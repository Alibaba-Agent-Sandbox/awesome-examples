# Contributing

Keep examples focused on an end-to-end user task. Use native agent execution and session continuation; do not substitute another agent behind a familiar name. Changes to the shared protocol must update both API references, the OpenAPI contract and affected examples.

From the repository root on Linux, with Python 3.10+, Node.js 22 and Docker:

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r shared/serving/requirements.txt
pip install --require-hashes -r requirements-dev.txt
npm ci --prefix codex-agents-apis/sandbox --include=optional --ignore-scripts
PATH="$PWD/codex-agents-apis/sandbox/node_modules/.bin:$PATH" python -m unittest discover -s tests -v
python scripts/check_docs.py
python scripts/build_ui_reference.py --check
npm ci --ignore-scripts
node scripts/build_ui_vendor.cjs --check
node scripts/build_ui_guides.cjs --check
npx playwright install chromium
npm run test:ui
```

The HTTP tests validate observed replies against `shared/openapi.yaml`. The Codex test must run with the pinned executable; a missing-executable skip is not acceptance.

Image tests load adapters from `/opt/agent-api`, not the mounted source checkout. The Codex fixture permits nested user namespaces through Docker's seccomp/AppArmor options in its isolated container with no external network. It retains Codex's own `workspace-write` policy and byte assertions; the image's production command is unchanged.

CI builds all six images from the repository root, verifies service registration and worker health, and runs actual native tools against deterministic local model protocols. Claude Code, Qwen Code, OpenCode and Antigravity use `tests/native_roundtrip.py`; Codex uses `tests/test_codex.py`. They assert two-turn continuation and exact file bytes. `tests/qoder_callback.py` checks the actual Qoder SDK/CLI host callback and controlled authentication failure; it does **not** establish successful Qoder inference. CI also validates all six Serverless Devs recipes and builds the shared FC payload with placeholder credentials.

For a real deployment, follow the selected example's README and run `python3 shared/example.py`. This creates a billable instance, invokes the configured model, downloads and independently checks three output files across two turns, then requests deletion. Independently confirm cleanup through the cloud control API or console. Real Qoder testing needs a personal PAT or authorized Service Account; Claude Code and Antigravity need their respective model protocols and credentials. Local protocol fixtures, real models, image builds and full cloud deployments are separate validation scopes.

Pin native dependencies and update lockfiles together. Regenerate Python locks with `uv pip compile --generate-hashes` using the Python version stated in each lock's header. Never place upstream model keys, Team keys, private logs or build output in commits. Serving owns upstream model authentication. The explicit Qoder PAT configuration passes a personal token to the native runtime in its session Sandbox; the SA configuration and other Agents use temporary credentials. Keep this difference visible in documentation and verification.

Use a scoped issue and branch, Conventional Commits and a pull request explaining the problem, resulting behavior, validation and limitations. Require CI before merging. Add an English decision record under `.agents/notes/` and a dated verification summary under `.agents/evidence/verify/`; preserve earlier records. Keep full run logs outside the repository or in CI. Report failures and missing credentials separately from passes. See [engineering records](.agents/README.md).

The Chromium UI checks use a deterministic local HTTP/worker fixture. They check access without an application key, session/file/task controls, sanitized Markdown, read-retry recovery, final result synchronization, guide drafts, downloads, reference requests and mobile layout; they are not real inference. After changing `shared/openapi.yaml`, run `python scripts/build_ui_reference.py` and commit the generated `shared/serving/ui/openapi.json` alongside it. The pinned Marked and DOMPurify browser bundles and licenses are copied by `node scripts/build_ui_vendor.cjs`; commit vendor files and lockfile together. The `--check` mode verifies exact bytes against the locked packages. No CDN is required. Domain tests exercise the fc3-domain challenge flow without cloud writes; separately verify real DNS, FC routing and proof-function cleanup before claiming a working domain.

CI also builds `shared/serving/Dockerfile` and checks its default HTTP entrypoint and packaged UI assets without network access. This image serves port 8080 using `serve.py`; the native Python FC recipes continue to use `index.handler`. Container deployment uses the FC role's injected environment credentials and the platform-provided `FC_ACCOUNT_ID` for optional domain issuance (local runs can explicitly set `ALIBABA_CLOUD_ACCOUNT_ID`). Building or running the image locally does not establish a complete FC container deployment.

The guide sources are `shared/TRY-IMAGES.md`, `shared/BEST-PRACTICES.md` and `shared/QUICKSTART.md`. After editing them or their images, run `node scripts/build_ui_guides.cjs` with Chromium and Noto CJK fonts installed (`CHROME_PATH` may select a local executable). Commit the generated article, HTML, PDFs, offline archive and manifest. The check mode verifies source and output hashes without rerendering PDFs. The Serving image job exports its tested image as a short-lived Actions artifact; exporting does not publish to a registry.

After rebuilding the guides, run `python scripts/package_event.py /tmp/qoder-event` to package the workshop independently of Serving. This writes the FC code archive `event-page.zip` and a standalone `QUICKSTART.html` with embedded screenshots and JSON downloads. The FC entrypoint is `event_page.handler`. Set `EVENT_ORIGIN` to the exact HTTPS origin of the event site without a trailing slash. Each participant supplies their own PAT for a model lookup. Keep credentials out of these build outputs.
