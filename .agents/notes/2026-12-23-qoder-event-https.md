# HTTPS for the Qoder workshop application page

[Issue 24](https://github.com/Alibaba-Agent-Sandbox/awesome-examples/issues/24) follows the initial HTTP deployment of the [workshop page](https://event.serverless-sandbox.com/). Participants submit their public trigger URLs to the Singapore event service. Use HTTPS for this step and keep old bookmarks usable.

Bind the certificate chain and key to the dedicated FC custom domain, set its protocol to `HTTPS` and keep the existing route. Set the event function's `EVENT_ORIGIN` to `https://event.serverless-sandbox.com` without a trailing slash. FC redirects the original page requests. The existing handler checks the full browser origin. It needs no new role, credential, redirect code or trust in forwarded headers. Only the domain binding needs the private key.

The workshop is temporary. Before the certificate expires, remove the event resources as described in the [original operator instructions](2026-12-23-qoder-event-domain.md) if the workshop has ended. If the page is still needed, renew the certificate, update the FC binding and verify it again. No automatic renewal is configured.

Link directly to HTTPS in the bilingual guides and downloads. Verify a trusted browser navigation, real request, clipboard readback and the resulting UI. The participant's separate 24-hour domain can still use HTTP. Preserve its exact URL and warning.
