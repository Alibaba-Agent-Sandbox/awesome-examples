# Reproducible console deployment with an existing Sandbox image

The user requested concrete image addresses in the experience guide, a 15 GB
Sandbox disk, an actual Serving image and end-to-end testing through the current
Alibaba Cloud console. Every configuration field must state the selected value,
its source and whether to leave it empty or keep the observed default.

Reuse the existing Qoder Sandbox image and build the shared Serving Dockerfile
from the current example source. Publish a distinct image tag without replacing
existing tags. Use the user-authorized browser session to verify the deployment
forms and perform one controlled container-based deployment. Preserve the
existing Python FC preview and its resources.

Acceptance requires the image build and HTTP smoke test, registry identity,
observed console settings, two real Qoder turns in one Sandbox, independent
downloaded-file checks, and explicit resource ownership and cleanup results.
Update `shared/TRY-IMAGES.md` and its downloadable Markdown/archive copies.
Local checks, image checks, real cloud outcomes and required PR CI remain
separate evidence. Full run logs and captures stay outside the repository.

The follow-up request identifies two unnecessary setup constraints. Use FC_ACCOUNT_ID in the container, retaining an explicit off-FC override. Accept exactly one of SANDBOX_TEMPLATE_NAME and SANDBOX_TEMPLATE_ID, using SDK c7747ce for native name resolution and documenting its ListTemplates role permission. The existing Serverless Devs ID recipes remain valid. No SDK repository changes or release are needed. Issue: https://github.com/Alibaba-Agent-Sandbox/awesome-examples/issues/16.
