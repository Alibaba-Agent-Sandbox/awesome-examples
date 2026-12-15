# Native Agent API examples

Issue: https://github.com/Alibaba-Agent-Sandbox/awesome-examples/issues/6

The original Codex example demonstrated native continuation and one output file, but passed an upstream model key into the Sandbox, accepted text-only input and discarded tool progress and native usage. Its single optional artifact could disappear silently when invalid or oversized. The request is to improve this example and add Claude Code, Qoder, Qwen Code, OpenCode and Google Antigravity examples.

The six deployments share one small HTTP service and SQLite worker under `shared/`. Each example owns its pinned native dependency, image, FC recipe and bilingual introduction. Explicit native adapters preserve each runtime's continuation semantics. There is no generic arbitrary-command API, external database, plugin installer, dispatcher or cross-agent scheduler.

The common user task uploads CSV revisions, runs two turns, downloads JSON/Markdown/SVG artifacts and independently checks the numerical result. New capabilities are bounded input uploads, multiple immutable output snapshots, explicit requested-output failures, tool metadata and native usage. Existing message, metadata, turn, idempotency, cancellation and deletion behavior remains. Creation explicitly rejects idempotency headers because it has no durable creation ledger.

Trusted FC retains model keys. Other runtimes receive a signed credential bound to the configured agent/model, with session attribution and a 240-second expiry, and call a restricted model proxy. The proxy forwards only the selected native protocol and fixed model. It buffers up to 4 MiB and does not provide realtime streaming. Qoder instead uses its official Service Account host callback: FC exchanges the long-lived SA key, returning a short-lived SAT to the native SDK. A missing or excessive returned lifetime fails closed. No account or management key is created by these recipes.

This is an example trust boundary, not a multi-tenant gateway. The application Bearer authorizes all sessions of its deployment. Worker and native agent share a Linux user; their local records are not tamper-proof. There is no distributed rate/budget ledger or immediate token revocation. Business labels are metadata, not RAM tags or billing enforcement. These limits are public documentation, not implied production guarantees.

New images use worker protocol `agents-api/v3`. The Session signature now includes the native agent. Drain/download old Codex sessions before upgrading; do not migrate their live SQLite state. `MODEL_BASE_URL` now names the root before `/v1` or `/v1beta`. The API contract moved to `shared/openapi.yaml`; the Codex API pages link there. No claim of full OpenAI Agents API compatibility is made.

Pinned integrations: Codex 0.166.0 (Responses), Claude Code 2.1.316 (Messages), Qwen Code 0.19.3 (Chat Completions), OpenCode 1.19.5 (Chat Completions), Qoder CLI 1.1.89 / SDK 1.0.62 (official host callback), Google Antigravity SDK 0.1.24 (actual local harness and GenerateContent). CLI version-specific flags were checked against these executables. Antigravity here is Google's SDK/local harness, not an IDE automation substitute.

Validation distinguishes HTTP contracts, real native programs with protocol fixtures, real model calls and cloud deployments. New raw observations are retained outside the repository and CI logs retain build output; the dated verification summary records only scope and conclusions. Qoder successful inference requires an authorized Service Account. No additional SDK or archived-repository release is part of this change.
