# Package the experience guide and explain when to use Agents API

The user requested the supplied Qoder PAT screenshot in the existing guide,
downloadable documents inside the Serving image's Best Practices view, a deep
analysis of suitability/local usage/harness reuse with real cases, and a separate
steps-only guide. This is scoped to awesome-examples; no SDK or archived project
changes are needed.

Preserve the existing deployment instructions, add the original attachment and
its acquisition link, and publish a new immutable Serving image tag. Keep the
existing Sandbox image and current cloud deployments unchanged. The detailed
article distinguishes product orchestration from the native execution loop,
identifies the observed Qoder example separately from public industry cases and
proposed application scenarios, and states current credential and storage limits.

Markdown remains the source. A build script creates the embedded article,
standalone HTML, printable PDFs and an offline archive. A committed manifest
limits the static routes and checks stale sources/outputs. Everything remains
behind the existing UI enable switch; reading and downloads cause no cloud
operations. The supplied screenshot contains no token value and is preserved
without alteration.

Acceptance: document links, generated asset checks, real HTTP download bytes,
browser navigation/download/mobile checks, visual PDF review, required CI and
image verification. Reuse the existing runtime integration checks; do not create
new cloud/model resources for documentation. Publish the exact CI-tested Serving
image artifact to the existing private repository without changing visibility or
overwriting tags. Keep detailed logs outside this repository.
