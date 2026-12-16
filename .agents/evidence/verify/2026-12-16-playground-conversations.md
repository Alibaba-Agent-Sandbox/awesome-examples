# Playground conversation and viewport verification

Issue: https://github.com/Alibaba-Agent-Sandbox/awesome-examples/issues/10

Scope: the shared UI, bilingual playground guide and Chromium fixture changes on
`fix/playground-conversations`, based on `dfdeef2da2a1ffeb1a1f3dc97987ff30f62b0d95`.
Serving routes, native adapters, images and cloud configuration are unchanged.

## Local checks

- **PASS** `python -m unittest discover -s tests -v`: 21 tests, including the actual
  pinned Codex executable against the deterministic local protocol. No skipped tests.
- **PASS** `python scripts/check_docs.py`: 23 documents, six recipes and contract references.
- **PASS** `python scripts/build_ui_reference.py --check`: bundled OpenAPI matches.
- **PASS** locked `npm ci --ignore-scripts --bin-links=false` and Chromium
  `npm run test:ui`. The local mounted filesystem uses the no-bin-links option;
  browser launch uses the installed Chrome executable.
- **PASS** scoped diff whitespace and configured-secret-value checks.

Browser observations include zero create/upload writes while authenticating or preparing
a draft; invalid outputs rejected before creation; a refused create retains the draft;
an upload failure after creation retains the session; two immediate submits execute one
turn; pending files are present in the worker before execution; later turns reuse the
same instance. Separate conversations have distinct worker databases and file trees.
The selector preserves drafts and staged files, switching away does not cancel a running
turn, and releasing one session preserves access to the others. Cancellation, failed
turns, escaped output, binary artifact bytes and reference requests also pass.

Viewport checks cover 1440×900, 1280×720, 768×720, 390×844 and 320×640. The document
has no vertical/horizontal overflow and the composer stays within the viewport. Mobile
inspector switching and the reference are exercised. Desktop result, desktop reference
and mobile result screenshots were visually inspected. This is Chromium coverage,
not verification of every browser or mobile keyboard implementation.

## Retained real preview

**PASS** code-only update of the existing Hangzhou FC preview; its environment variables
were independently compared before and after and remained equal. The deployed HTML,
JavaScript and CSS fetched over HTTP match the candidate bytes.

Chromium used the retained preview proxy, which forwards business requests to the actual
FC HTTPS endpoint. No deterministic agent or cloud substitute was used in this run.
With the existing Qoder PAT and template, one first Send created a real Sandbox, uploaded
`check.txt` and submitted a native Qoder task. The downloaded `ui-check.txt` was exactly
`UI_AUTO_START\n` (14 bytes). A second Send reused the same session and the downloaded
new artifact was exactly `UI_AUTO_START\nUI_REUSE\n` (23 bytes), SHA-256
`bf89ed9e1898af5c3825d98e3825fa91ee0e9d7f3b9be9bdc48c5f727b533e7b`.

The browser observed one create and two turn submissions. New conversation caused no
additional create; switching back restored both immutable artifacts. A reference GET
returned 200. Mobile checks retained a visible composer, accessible artifacts and no
document overflow. No JavaScript errors were observed. Real desktop and mobile inspector
screenshots were visually inspected separately from the local fixture screenshots.

The existing FC, template and domain, plus this session, are retained at the user's
request. Sessions remain subject to their configured idle lifetime. No new template,
image, role, domain or database was created for this follow-up. Sanitized outputs and
screenshots are outside Git under workspace `artifacts/agents-api-ui-20261216/conversations/`.

## Boundaries

Mandatory remote CI still needs to run on the PR head before merge, including all six
native image jobs and the FC recipe/build job. Local protocol checks and this one Qoder
preview do not substitute for that matrix. This change does not add persistent browser
history, OSS/RDS storage, create idempotency, TLS domain issuance or other native-agent
cloud acceptance.
