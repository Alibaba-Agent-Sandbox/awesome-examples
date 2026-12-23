# Qoder activity checks

[Issue 22](https://github.com/Alibaba-Agent-Sandbox/awesome-examples/issues/22) · base `d4f7cca`. Tested event-domain, tests/test_event_domain.py, tests/event_domain.cjs, the Qoder and Playground guides and the generated assets. Linux x86-64, Python 3.12, Node 22, Chrome with Noto CJK fonts. The Serving API and pinned worker sources were unchanged.

## Local checks

- PASS. Installed locked Python dependencies and ran npm ci for the project and Codex. `python -m unittest discover -s tests -v` ran 35 tests including Codex 0.166.0. A preliminary run before rebuilding the guide archive failed its source comparison. The regenerated package passed.
- PASS. `python scripts/check_docs.py`, `python scripts/build_ui_reference.py --check`, `npm run check:ui-vendor`, `node scripts/build_ui_guides.cjs`, `node scripts/build_ui_guides.cjs --check` and `git diff --check` exited 0. The guide archive entries matched their files. Both deployment PDFs contained the new tag, activity link and single-line commands. Visually inspected the activity and terminal instructions.
- PASS. The two existing Playwright suites passed with local fixtures. `node tests/event_domain.cjs` tested the event form without a cloud request. HTTP fixtures verified method, path and empty JSON for the Linux commands. Windows uses the same arguments with curl.exe. Native Windows and macOS shells were not run.
- Backend tests simulate FC responses including redirects, missing headers, non-Qoder responses, invalid result links and timeouts. They verify the absence of repeated writes. No participant credentials are required.

## Live activity website

- PASS. Deployed the four event files as a separate Singapore FC function without a role. Checked the dedicated CNAME and route, function concurrency limit of 10, and byte equality of the three public assets. The site uses HTTP. There is no TLS certificate or scheduled deletion of the event site.
- PASS. Chrome used an existing public Hangzhou Qoder preview trigger. One click resulted in one POST, an HTTP 200 response, the expected UI link, a clipboard paste matching that link, and a connected playground. Independently checked the existing domain route and zero remaining domain proof functions. Desktop and mobile screens were inspected.
- The separate signed trigger returned 400 MissingRequiredHeader. Confirmed the final page explains the authentication setting without changing that trigger. An unrelated URL was refused. The new function and DNS record remain for the workshop. This test did not create a Sandbox or run inference.

## Sandbox archive

Built linux/amd64 using BuildKit 0.25.2 with the tracked Qoder Dockerfile, lockfile and shared worker from a Git archive. The first rootless attempt lacked a GID mapping. A subsequent draft made with restrictive temporary file modes failed the non-root service check. Rebuilt from Git modes, then verified all exported blobs and the tag. The Docker archive SHA-256 is `34fe4ae4e82ed363e3f1232ff3034262bd13a3854d404f17edd4b7deca63dc2b`.

Loaded the exported OCI layout by its manifest digest into a network-isolated BuildKit test stage. As agent-api, `systemctl is-enabled agent-api.service` returned enabled, `qodercli --version` returned 1.1.89, and starting the worker produced agents-api/v3 and qoder on the local health endpoint. The pinned callback test passed its controlled unavailable exchange. The artifact was kept outside Git. No registry push, cloud template build or live inference on v0.0.2 was attempted.
