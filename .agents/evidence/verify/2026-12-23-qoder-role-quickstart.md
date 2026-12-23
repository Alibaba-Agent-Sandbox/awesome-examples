# Qoder role guide verification

[Issue 28](https://github.com/Alibaba-Agent-Sandbox/awesome-examples/issues/28) · [Decision](../../notes/2026-12-23-qoder-role-quickstart.md)

Based on `b46c350`. The initial npm install started before checkout finished and found no lockfile. Both locked npm installs succeeded after checkout. Serving and development requirements installed from the existing locks.

- PASS for `node scripts/build_ui_guides.cjs`, `node scripts/build_ui_guides.cjs --check`, `python scripts/check_docs.py`, `python scripts/build_ui_reference.py --check`, `node scripts/build_ui_vendor.cjs --check` and `git diff --check`. Kept the existing best-practices PDF after verifying the regenerated file differed only by timestamps.
- PASS for `python -m unittest discover -s tests -v` (41 tests, including pinned Codex). Checked that the paste-ready JSON is the documented substitution in the minimal template, restricts the FC business function and domain, and preserves the ten actions. All three policy downloads match the ZIP and source files.
- PASS for `npm run test:ui` with local browser fixtures. Covered default and suffixed names, ARN and numeric input, function case and domain normalization, invalid inputs, clearing stale output, environment synchronization and denied clipboard permission on a narrow viewport.
- PASS for offline Chromium checks on both generated guides, with no HTTP requests during loading or generation. Compared parsed JSON with a previously verified exact policy after substituting a synthetic account. Checked fallback selection at 375 px. Reviewed the rendered role sections, example mappings and marked ARN and FC screenshots. Inspected the quick (11 pages) and full (30 pages) PDFs for portable policy and ZIP links with no local file URLs.

No new cloud role was created or attached, and no live domain request, model inference, Sandbox creation or image publication was performed for this change. The wildcard account variant has local coverage only.
