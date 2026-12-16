# Continuous conversation updates and image-based experience guide

Issue: https://github.com/Alibaba-Agent-Sandbox/awesome-examples/issues/14

The playground stopped polling after a transient read failure or a four-minute browser deadline. Users could miss a completed task even though its result existed. Tool details required expansion, replies were plain text, and deployment information competed with the conversation header.

The UI now retries transient reads with bounded backoff until the terminal state and independent result collections have synchronized. Session changes invalidate earlier responses; switching or drafting never creates a Sandbox. Completed turn output remains visible even if a file or message read fails. Failed/cancelled outcomes stay in their chronological position. No writes are automatically replayed. Browser polling does not extend the worker's existing per-turn execution deadline; reads still renew the Sandbox lifetime.

Markdown is parsed by pinned, locally packaged Marked and sanitized by DOMPurify. Raw HTML remains literal text, images are not loaded, and only HTTP(S) links are navigable. The existing self-only CSP remains in place. Vendor generation verifies exact bytes and includes upstream licenses.

Task title, connection state and Session ID share the conversation header. The footer no longer shows model/deployment IDs. Inputs and artifacts share a files panel; tool events and IDs appear inline. The HTTP drawer closes through an accessible icon control. A best-practices view prepares three sample drafts without cloud writes.

The illustrated Chinese guide assumes two prepared images, gives exact console fields and credential sources, execution-role permissions, domain request/response fields, two-turn tasks, independent result checks and cleanup. Eight screenshots were explicitly supplied for the guide and are referenced by their original URLs. The architecture diagram is generated from its adjacent Mermaid source. The Serving Dockerfile makes the documented HTTP image entrypoint concrete; existing Python FC recipes remain supported. The guide distinguishes local SQLite from the unimplemented OSS/RDS storage options, and explicitly documents Qoder PAT delivery to the session Sandbox.

Acceptance requires local contract/native-Codex and browser checks, vendor/document validation, all repository CI jobs, and a two-turn real Qoder check on the retained preview. A Serving container build/health check is distinct from a full FC custom-container deployment. No SDK, archived repository, database backend or package release is included.
