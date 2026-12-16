# Playground access, HTTP history and progress verification

Issue: https://github.com/Alibaba-Agent-Sandbox/awesome-examples/issues/12

Scope: shared Serving/UI, six recipes and their client guides, contract, and focused HTTP/browser regressions. Sandbox image contents and native adapters are unchanged.

## Reproductions

- Without the application key, the new public configuration regression failed on the previous handler with HTTP 502 instead of 200. The previous browser flow also required a separate login before enabling Send.
- In real Chromium against the local HTTP/worker fixture, the worker completed while document visibility was hidden. The old visibility handler failed to show completion within five seconds after becoming visible. After the fix, the same probe displayed the completed task without another write.
- The user's reported retained-preview Session was independently checked through Serving and the Sandbox control API: both returned 404. The terminated list contained that exact instance, started at 07:54:15 UTC and ended at 08:04:49 UTC. Its old task output could not be retrieved. This establishes current unavailability, not the original model outcome or a proven reason for termination.

## Local validation

- PASS: `PATH=<pinned-codex-bin> python -m unittest discover -s tests -v`: 25 tests, no skips. Includes actual pinned Codex with a deterministic model protocol; no real-model claim for these tests.
- PASS: `python scripts/check_docs.py`: 23 documents, six recipes, schemas and references.
- PASS: `python scripts/build_ui_reference.py --check`, `node --check shared/serving/ui/app.js` and `git diff --check`.
- PASS: locked `npm ci --ignore-scripts --bin-links=false` installation on the mounted worktree.
- PASS: the final Chromium test, run from a byte-identical test-script copy with the already installed locked Playwright dependencies on local disk. This avoids slow module loading on the mounted worktree. The test covers no Authorization headers; request inputs, responses and real local request IDs; timed progress; hidden/visible recovery without repeated writes; completed output surviving an auxiliary 503; unavailable Session 404 and explicit recovery; create-on-send, drafts, cancellation, files, downloads and 1440/1280/768/390/320-pixel layouts.
- Early browser checks failed on assertions expecting untimestamped progress labels and the removed bottom response panel. These were updated to the requested UI; the final complete run passed. A separate attempt to install the same lock in a temporary prefix was rejected by npm's remote-package policy; the successfully installed workspace dependency tree was copied instead, without changing the lock.
- Manual visual review: desktop and mobile request drawer, then the real desktop conversation, mobile progress and compatibility reference. Automated viewport checks are distinct from this visual inspection. Full logs and screenshots remain outside Git.

## Deployment and CI

The existing preview is the authorized target; template, model/PAT configuration and temporary domain are retained. No new database, image, role or domain is required. Real preview verification and mandatory remote CI are separate from the local tests above.

## Retained real preview

- PASS: updated the existing FC code and removed only the application-key environment entry. Independently verified the other environment values, template and role were preserved. The generated local key file and its private shell export were removed. FC package SHA-256: `51f60c211f9a3992daa63f0ea7190f3020c35532e31cb571eead5be4df0a8ef0`.
- PASS: through the retained public temporary domain, no-header UI configuration returned 200; anonymous model gateway returned 401; a foreign domain-target body returned 400; the user's unavailable Session returned 404. All four replies contained actual request IDs.
- PASS: Chromium submitted two real Qoder turns in one newly created Sandbox without application authentication. The first immutable file is exactly `UI_NO_KEY\n` (10 bytes); the second is exactly `UI_NO_KEY\nUI_TRACE_OK\n` (22 bytes). Independent API reads confirmed each artifact's owning completed turn and exact bytes. Second-file SHA-256: `ee74b353614d63b7a6286fa25f4bd454c7bb9e3cff0e5d2e4302498842fc8f7b`.
- The first browser check selected the prior immutable artifact as soon as the second terminal turn appeared, before its artifact-list refresh finished, and its second-download assertion failed (10 versus 22 bytes). It did not establish model failure. A separate no-write browser reconnect waited for both versions and downloaded/compared each successfully; the original probe now waits for the expected artifact count. No additional model turns or Sandbox creations were needed for this verification.
- PASS: the reconnected browser inspected HTTP parameters/responses and actual request IDs, displayed final time/progress, read the compatibility explanation and exercised a real invalid-target domain request without creating domain resources. Desktop/mobile screenshots were inspected; no JavaScript errors or Authorization headers were observed.
- Retained at user request: existing FC function, ready template, domain and the new test Session. Instances still follow the configured 600-second idle lifetime. No new database, image, role or domain was created. The old user's unavailable Session was not recreated or claimed recovered.

Remote CI and merge are verified against the final PR head; see the linked PR checks. Native images and the FC build remain mandatory, separate gates.
