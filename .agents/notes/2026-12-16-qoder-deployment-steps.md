# Linear, illustrated Qoder deployment steps

The user requested that the Qoder deployment steps start with the Qoder token
page and its screenshot, followed by Alibaba Cloud login, registration and
identity verification when needed, and the Sandbox template page. The existing
quickstart mixed permissions, both credentials, template selection and registry
access in its first step, and omitted the account onboarding path.

Rewrite `shared/QUICKSTART.md` as nine sequential tasks. Introduce each value
where it is obtained or entered, keep screenshots immediately after their
matching console instructions, and refer to the full guide only for detailed
role policies, optional model discovery and supporting information. Retain the
private-image access requirement, PAT behavior, two-turn result checks and
resource cleanup. Add a quickstart entry to the full guide. Existing supplied
screenshots and image tags remain the sources for this documentation change.

Regenerate the packaged Markdown, HTML, PDFs, archive and manifest using the
repository's locked guide toolchain. Acceptance covers document links, decoded
images, desktop/mobile rendering, PDF content and links, packaged downloads and
the required CI. This change does not change application behavior or publish a
new container image, redeploy FC, or claim a new cloud/model verification.
