# Qoder workshop domain page and Sandbox tag

[Issue 22](https://github.com/Alibaba-Agent-Sandbox/awesome-examples/issues/22) covers the event walkthrough. Point the two guides, diagram and Qoder entry points at the upcoming Sandbox tag v0.0.2. Keep the supplied Serving image unchanged. Publishing the Sandbox tag is the registry owner's separate step. The screenshot of the Sandbox field is for orientation and still shows an earlier tag.

The participant can use Windows curl.exe, Linux or macOS curl, or the event page. Serving keeps its own FC role and existing preview-domain operation. The event page is a separate FC function because the documented participant triggers disable CORS. It needs neither a cloud role nor a model credential. Only the public Hangzhou trigger root is accepted. The handler verifies the Qoder UI configuration, sends one fixed empty POST and returns a validated devsapp UI link. No automatic retry on uncertain writes. Domain validity is one day, without an exact timestamp. This lifetime is independent of the event site and the participant's billable resources.

## Operator instructions

Package only event_page.py, index.html, style.css and app.js from event-domain at the root of a ZIP. Use FC Python 3.10, event_page.handler, internet access, 256 MB memory and a 130-second timeout. Set EVENT_ORIGIN to the exact public origin including the scheme, without a trailing slash. Set a function concurrency limit appropriate for the event. Use an anonymous HTTP trigger for GET, HEAD and POST with the default public trigger URL disabled. Bind the event hostname to this function at LATEST on /* and point its CNAME to the account's regional FC endpoint.

The Origin check restricts browser requests. It does not authenticate participants. The public site is temporary. Use HTTPS with an authorized certificate when available. Over HTTP, the participant's trigger URL travels in cleartext to the page service. The guides also provide direct HTTPS commands. The page does not persist addresses or forward client headers.

At the end of the activity, remove the dedicated event CNAME, custom domain binding, trigger, function concurrency configuration and function. Verify the domain, region and function before removal. Participant resources remain under their respective owners.
