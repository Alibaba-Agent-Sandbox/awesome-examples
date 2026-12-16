# Packaged Agents API guides

Scope: the contribution based on `main@b0c81df319cace4ddf0520f83979d22fd165887c`
adds the user-supplied Qoder screenshot, authored guides, static downloads and the
embedded best-practices article. It does not change native execution or cloud
resource configuration.

## Local verification

- `python -m unittest discover -s tests -v`: 29 tests passed, with the pinned
  Codex 0.166.0 executable present. This includes actual native execution against
  the local deterministic protocol, not new external model inference.
- `python scripts/check_docs.py`: document links, six recipes and the API contract
  passed. `python scripts/build_ui_reference.py --check` and
  `node scripts/build_ui_vendor.cjs --check` passed.
- `node scripts/build_ui_guides.cjs --check`: authored inputs, embedded article,
  Markdown/HTML/images, deterministic offline archive and PDF hashes matched.
- `npm run test:ui`: both Chromium suites passed. The new checks downloaded the
  three PDFs and archive, compared actual bytes, opened the full guide and
  decoded the Qoder screenshot, exercised the article contents links, and checked
  the 390-pixel viewport. Reading and downloads caused no business writes.
  The live suite also passed separately after the article navigation update.
- PDF text extraction compared every authored paragraph, heading, table cell and
  code block with the generated documents. Contact sheets and representative
  full-size pages were reviewed for clipping, table continuation and pagination.
  PDF annotation inspection found five cross-document links pointing to the
  build directory. Generation now uses public source links for PDF while
  preserving relative links in offline HTML; the regenerated PDFs contain no
  local-file links.
  The steps-only guide has four pages. Desktop and mobile guide screenshots were
  also visually reviewed; automated assertions and visual review are separate.
- HTTP checks verified download disposition, PDF/ZIP content types, exact source
  and image bytes, disabled-UI behavior and rejection of unlisted paths. No cloud
  calls are made by these routes. `git diff --check` passed.

The workspace uses a filesystem without symlink support, so the locked local
Node install used `npm ci --ignore-scripts --bin-links=false`; CI retains its
normal locked install. A local Docker-tool download failed for insufficient disk
space and was removed. An initial Chromium print attempt failed; PDFs were then
rendered successfully using the existing Chrome and a task-owned temporary
directory. An asset check attempted during regeneration correctly reported stale
inputs; the completed generation passed afterward. No product assertion was
relaxed for these local setup failures.

## Delivery boundary

The existing Qoder two-turn cloud result and screenshot remain attributed to the
earlier deployment. They were not rerun for this documentation change. Public
Stripe and Anthropic examples are separately attributed; proposed business
scenarios are not described as delivered customer deployments.

Required remote CI includes the contract/browser job, Serving image build and
HTTP checks, and all six native-image jobs. The Serving job exports its tested
image and image ID for publication to a new tag in the existing private
repository. Remote results, the exact artifact identity and published digest are
recorded in the PR delivery comment after completion; this local record alone
does not claim successful publication or a new FC deployment. Full logs, PDF
review assets and delivery receipts remain outside the repository or in CI.
