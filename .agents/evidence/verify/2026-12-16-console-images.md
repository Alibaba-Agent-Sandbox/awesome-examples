# Console image deployment verification

## Fixed scope

This run uses one new Qoder Sandbox template and one new FC container function in Hangzhou. The existing Python FC preview, template, role and sessions are borrowed resources and must remain unchanged. The Sandbox image is the existing `agents-api-preview-20261216-b6e750b` image. New Serving image tags are distinct and must not overwrite previous tags. Complete logs and private resource records are outside the repository in the workspace artifact directory and the task's private temporary directory.

## Local checks completed

- The initial a569f8e Serving image built as linux/amd64 and served `/ui/config`, `/ui`, `/ui/app.js`, and both vendored browser libraries using its default command without network access.
- Regression checks for the revised implementation: `python -m unittest discover -s tests -v` passed 28 tests, including the installed pinned Codex executable, runtime account identity, template-name selection, conflict rejection and existing two-turn byte assertions.
- `python scripts/check_docs.py` passed. `python scripts/build_ui_reference.py --check` passed.
- The dependency lock now fixes SDK c7747ce and includes distribution hashes. This SDK supports ordinary template-name resolution through RAM ListTemplates; no SDK repository is modified.

## Current console observations

- The actual Sandbox form accepted a directly typed image address, public registry access with private-registry credentials, 2 CPU, 4 GB memory and 15 GB disk. Startup command was empty, readiness command was `curl -fsS http://127.0.0.1:8080/health`. The created template reached ready.
- The FC form provides Default mode and a JSON environment editor. Environment inputs now use the template name, and omit both template ID and account ID. This form has not yet been submitted for the revised Serving image.
- The API Keys page's copy handler supplied the complete existing key; it matched the configured credential without printing or recording its value. Team management displays the Team ID below its name. The API Key creation dialog was inspected and cancelled; no key was created, reset or rotated.
- Qoder SDK 1.0.62 `getAvailableModels({fetchStrategy: "live"})` returned the current account's model IDs. The default cached query returned an empty list. No model task was submitted by this catalog check.

## Remaining gates

The revised image, actual FC container, domain issuance without a manually provided account ID, name-based Sandbox creation, real Qoder UI turns, independent artifact downloads, cleanup and final remote CI still require completion. Private images are not anonymous pull artifacts. Publishing a separate public repository remains pending explicit user authorization.
