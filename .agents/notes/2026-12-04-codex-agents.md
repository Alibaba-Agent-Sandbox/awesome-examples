# Codex sessions on FC and Agent Sandbox

The example implements a small self-hosted text-event API for a trusted application. The FC HTTP handler owns application authentication, template selection and session-scoped control calls. A handle authenticates the instance ID with the server-only Team key, Team, region and function name. Clients cannot turn another instance ID into an address for a control or delete operation.

One MicroVM runs one worker and one workspace. Port 8080 requires the platform-issued traffic token. FC forwards the configured model credentials only to the verified instance origin during a turn. The worker launches a bounded Codex process as an unprivileged user. SQLite records submission keys, turn status, the native thread and bounded per-turn snapshots. A process restart marks outstanding work failed. Instance deletion discards its contents.

Keeping session state in the instance makes the example usable with one FC function, one native template and no external database. It supports the published operations during the instance lifetime. The reference application's external gateway and session-owned workspaces informed the design. This repository owns its implementation. It uses the active Python SDK and the native Serverless Devs fc3 component.

Acceptance covers a two-turn workspace task, a matching downloaded artifact, rejection of anonymous ingress and invalid handles, duplicate submission behavior, release, and independently buildable Serving and Sandbox sources. See the [verification record](../evidence/verify/2026-12-04-codex-agents.md).
