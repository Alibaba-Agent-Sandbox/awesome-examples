# Direct playground access and observable requests

Issue: https://github.com/Alibaba-Agent-Sandbox/awesome-examples/issues/12

The user explicitly requested removal of the additional Agents API application key, then requested an HTTP history drawer, timestamped execution progress and request IDs. They reported a stale `in_progress` display and asked about OpenAI Agents API compatibility.

Remove `AGENTS_API_KEY`, its business-route check, the login dialog and client Bearer requirements. UI configuration loads automatically. All six deployment recipes and bilingual guides use this behavior. Existing protected Sandbox traffic and signed Session handles remain. The model gateway still requires short-lived signed credentials; its HMAC uses the existing server-only Team key with a distinct model namespace and deployment/endpoint scope. No extra user password or browser credential is introduced. Existing proxy credentials expire under the prior signature; finish active proxy turns before upgrading. Qoder's explicitly selected PAT mode is unchanged.

The top-right drawer records all kinds of API calls made by this page, retaining the latest 500. Records include request time, duration, URL/query, safe request/response headers, input/output and actual response request IDs. Text is capped at 32000 characters per payload, with explicit truncation; binary responses retain size/type. Records are memory-only and rendered as text. Serving returns `X-Request-ID` on both success and error, using the FC context request ID or a locally generated ID. No model-provider ID is invented.

Turn state and output render before auxiliary file queries. Progress includes start/end/elapsed time, last query, Turn ID, event timestamps/IDs and links to submission/status requests. Background visibility pauses reads; foreground visibility resumes them without repeating writes. Read failure, polling pause and an unavailable Session are explicitly different from a running task. A 404 disables further submission to that unavailable handle; a successful explicit refresh can recover it without creating an instance.

The reference explicitly describes partial OpenAI compatibility. This service runs the native agent loop in Sandbox, uses its own environment type and file/progress extensions, and does not implement official SSE, webhooks or steering. This patch does not attempt full compatibility, add storage backends, change agent images or release an SDK.

Acceptance: no-key HTTP/browser operation, scoped model credentials, real request IDs, drawer inspection, visibility/auxiliary-query/404 regressions, desktop/mobile layout, unchanged native execution, a real two-turn retained Qoder preview and mandatory repository CI. Historical evidence remains unchanged.
