# Playground live conversation verification

Issue: https://github.com/Alibaba-Agent-Sandbox/awesome-examples/issues/14

Scope: changes based on `23a6e3ebf5acf17f847d976159139278154df8ed`, branch `fix/playground-live-chat`.

## Local checks

- PASS: `python -m unittest discover -s tests -v`, 25 tests including the pinned real Codex executable against a local model protocol. No missing-executable skip.
- PASS: `python scripts/check_docs.py`, local links, six deployment recipes and OpenAPI schemas; `python scripts/build_ui_reference.py --check`; `node scripts/build_ui_vendor.cjs --check`; `git diff --check`.
- PASS: the broad Chromium fixture covers create-on-send, drafts, session reuse/switch/release, hidden-page recovery, unavailable sessions, downloads, cancellation, API reference, HTTP history and desktop/mobile layout.
- PASS: the live-conversation Chromium fixture recovers after a 503 without another write, keeps polling after advancing wall-clock time past four minutes, retries an artifact read after completion, renders Markdown without executing injected HTML or fetching external images, and prepares guide drafts without creating instances. Both browser suites exercise real local HTTP/worker/SQLite with a deterministic Agent fixture, not real Qoder inference.
- Regression: the live-conversation read-failure scenario times out on the pre-change UI because the injected 503 stops polling; the fixture's task still completes.
- Visual review: desktop conversation, drawer, Markdown and mobile conversation/guide screenshots inspected. A cancelled-turn ordering problem identified during this review was corrected and is covered by a chronological-result assertion.

The guide's console screenshots are user-provided source images. Downloading their original URLs from this workspace returned HTTP 401; the user explicitly selected keeping the existing image links. The guide preserves those URLs rather than claiming offline copies. The Mermaid diagram is rendered locally with Mermaid CLI 11.12.0 and Chromium; it is a schematic, not a cloud execution trace. All seven JSON examples parse and all eight Bash blocks pass `bash -n`; the CSV Base64 matches the documented bytes.

## Delivery checks

PASS: updated the existing Hangzhou native Python FC preview code while preserving its environment, role, template and credentials. The deployed HTML, CSS, app script and two Markdown library bundles matched the reviewed source bytes. A real browser selected the sales guide draft with zero writes, sent two Qoder tasks through the existing public devs domain, created exactly one Sandbox, and submitted exactly two turns. Six downloaded artifacts were checked: JSON totals/days were 38/3 then 43/4, reports included the corresponding totals, and charts contained SVG content. Both final replies rendered Markdown tables without manual refresh. Desktop/mobile screenshots, inline events and request IDs were inspected; no JavaScript errors were observed. The deployment and the new experience session were retained as requested; the session retains its normal inactivity lifetime.

The FC payload SHA-256 was `f1e4aa3d9e0faf02a82d5c260eef0d218d1ab3093bfe36b5438f0363b14d1f08`. Detailed local/real browser captures and downloaded files remain outside the repository.

Required remote CI is a merge gate. The new HTTP Serving container is tested separately from the existing native Python FC deployment. No full FC custom-container deployment has been claimed.

The first CI run at `0325a96` built and checked all six native images. The new Serving image failed during dependency installation because its command incorrectly required hashes from the repository's existing version-pinned, non-hashed Serving lock. The Dockerfile now uses that same unchanged lock and installation mode as the established FC build. No dependency versions or acceptance assertions were removed. The corrected container build and HTTP health/assets check remain required before merge.
