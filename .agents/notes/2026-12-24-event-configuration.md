# Qoder workshop configuration and guide

[Issue 38](https://github.com/Alibaba-Agent-Sandbox/awesome-examples/issues/38) covers the existing event site. Participants need a model ID valid for their own account, one complete FC configuration and a guide that opens without GitHub.

The domain form remains the root view. The guide links directly to the configuration view and back to domain issuance. The FC package serves the same illustrated quickstart as the offline download. The guide renderer includes JSON downloads and renders markers relative to each screenshot. The standalone build inlines the script and stylesheet, while the site serves them as same-origin assets.

The participant opts in to each [Qoder catalog lookup](https://docs.qoder.com/zh/cloud-agents/api/models/list). Browser preflight to Qoder from the workshop origin did not allow the request. The Singapore handler therefore takes the PAT in an HTTPS POST body, makes a single request to Qoder and returns only enabled model IDs and names. It has no token store, token logging or shared catalog cache. The browser invalidates the selection on PAT edits, preselects the example model only when returned, and allows a manual ID.

Only the browser assembles the ten FC settings. The exported JSON contains credentials and belongs with the participant. The Sandbox Team ID, Sandbox API key and full settings stay out of both POST bodies. The domain path receives only the Hangzhou trigger URL. No change to the participant's Serving image, credentials policy or domain binding protocol is needed.
