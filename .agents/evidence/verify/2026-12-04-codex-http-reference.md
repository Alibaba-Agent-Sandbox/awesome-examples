# Codex HTTP reference verification

The reference was checked against the Serving handler and Sandbox worker at `93d8303fd981dfad7621429d025cb9278b32cf80`. Changes cover `codex-agents-apis/API.md`, `API.en.md`, `openapi.yaml`, their quick-start links and repository evidence. The FC, Sandbox, Codex and model configuration for the actual cloud run are in its [deployment record](2026-12-04-codex-session-contract.md). Its [45 public HTTP exchanges](2026-12-04-codex-session-http.ndjson) include the public method/path, input, status and observed response per step. Resource IDs in that capture are redacted.

| Check | Result | Observation |
| --- | --- | --- |
| OpenAPI 3.1 syntax and references | PASS | `openapi-spec-validator` 0.7.2 accepted the document. The supported operation set equals the successful method/path combinations in the public capture. |
| Cloud exchanges against the new contract | PASS | Checked all 45 recorded HTTP exchanges across 14 operations. Checked JSON requests against their schemas, the deliberate invalid streaming request against the expected rejection, JSON responses against their status-specific schemas, error codes, and the binary media type and byte counts. |
| Chinese and English endpoint examples | PASS | Each page has 16 paired examples covering the 14 operations, both event variants and both turn pages. Bash syntax, method, URL, request body, response JSON or exact binary bytes matched the capture. Internal links and explicit section anchors resolved in both pages. |
| Published curl commands executed locally | PASS | Ran all 16 distinct curl commands over loopback HTTP against the real FC handler and worker with fixture cloud control and deterministic model execution. Observed 201 create, 202 submit and cancel, and 200 reads, downloads and deletions. The first-turn download was `33 31 0a`. The second-turn download was `33 31 0a 33 38 0a`. |
| Existing regression suite | PASS | Python 3.10.20, locked Serving dependencies and Codex 0.166.0. All six tests passed, including a native two-turn Codex tool call with a local Responses fixture. |

To repeat the document and capture checks from the repository root, run the following command. Its dependencies are isolated from the example runtime.

```bash
uv run --no-project --script .agents/evidence/verify/2026-12-04-check-codex-http-reference.py
```

Observed output:

```text
OpenAPI valid. 14 operations matched, 45 recorded HTTP exchanges checked.
API.md: 16 paired examples matched, including raw file bytes.
API.en.md: 16 paired examples matched, including raw file bytes.
```

For the regression suite, install `serving/requirements.txt` in Python 3.10, install the locked Codex package and run `python -m unittest discover -s tests -v` from `codex-agents-apis`, with the package's `node_modules/.bin` on `PATH`. The local curl check used the suite’s temporary worker and SDK fixture, with an HTTP adapter passing the requests to `serving.index.handler`. Its application key and model were test fixtures. The two language editions contain the same curl commands.

This documentation change used the existing live deployment evidence. No cloud resource was created in this verification. The transcript contains examples of particular successes and failures. The full set of documented service-error branches also uses the handler and worker source.
