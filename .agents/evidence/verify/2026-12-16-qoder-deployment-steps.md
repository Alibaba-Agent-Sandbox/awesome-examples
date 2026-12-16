# Qoder deployment steps verification

Scope: documentation changes based on `main@5f59011`, limited to the Qoder
quickstart, its entry in the full guide, generated guide assets and these
engineering records. Existing image tags, FC environment JSON, application code
and supplied screenshots are unchanged.

## Local results

- PASS: `python scripts/check_docs.py` checked the 26 current documents, local
  links and anchors, recipes and OpenAPI references.
- PASS: `python scripts/build_ui_reference.py --check`,
  `node scripts/build_ui_vendor.cjs --check`,
  `node scripts/build_ui_guides.cjs --check` and `git diff --check`.
- PASS: the five existing `test_playground.py` tests, including exact guide
  download bytes and routes without cloud side effects.
- PASS: both existing Chromium suites in `npm run test:ui`, using the local
  HTTP/worker fixture. Packaged document downloads remain usable.
- PASS: an independent browser inspection decoded all ten quickstart images
  and found no horizontal page overflow at 1440 and 390 pixels. Desktop and
  mobile opening sections were visually reviewed.
- PASS: PDF text extraction found every authored paragraph, heading, table cell
  and code block in the two regenerated PDFs. Links have no build-machine file
  targets. The quickstart has eight pages; its complete contact sheet and the
  opening browser screenshots were visually reviewed for reading order and
  clipping. The unchanged best-practices PDF was retained byte for byte.
- PASS: independent comparison confirmed that both image addresses and the
  parsed FC environment JSON match the previous quickstart. Qoder PAT, Alibaba
  Cloud login/registration and identity-verification links were checked against
  their official pages.

The locked Node install used `npm ci --ignore-scripts --bin-links=false` because
the shared mount does not support symlinks. Rendering ran from an exact local
source copy with Playwright package integrity matching the lockfile. Initial
Chromium printing failed while the default temporary filesystem was nearly
full; rendering with an isolated tmpfs directory succeeded. The copied outputs
were checked byte for byte and by the repository manifest check. A PDF helper's
Pillow wheel did not match the available interpreter; inspection instead used
PyMuPDF for both text checks and contact sheets. No product assertion was relaxed.

## Delivery boundary

Full remote CI is required before merge; its result is recorded on the PR.
This documentation update did not create cloud resources, invoke a real model,
publish a container image or update a running FC deployment. Browser checks are
local fixture checks, and the existing Qoder conversation image retains its
original provenance. Full inspection files and transient logs remain outside
the repository.
