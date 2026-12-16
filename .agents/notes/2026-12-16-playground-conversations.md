# Playground viewport and conversation start

Issue: https://github.com/Alibaba-Agent-Sandbox/awesome-examples/issues/10

The previous UI required a session before enabling Send, then disabled both create
and connect while that session existed. Large headings, stacked panels and minimum
heights also pushed the composer below the viewport.

The playground now fills the viewport. Conversation, inspector and reference content
scroll within their available space. Mobile users switch between conversation and
inspector. Marketing headings, the footer and repeated explanatory elements are removed.

Send validates the draft first. If it has no session, it creates one, records its ID,
uploads staged input files and submits one turn. The existing busy guard serializes
submits; writes are never automatically replayed. Once a create response is received,
later upload/submission failures retain the session and unsent draft. A lost create
response remains uncertain and is reported as such; this change does not introduce
server-side create idempotency or automatic recovery.

New conversation selects a blank draft without a cloud write. A page-memory selector
retains created/connected session IDs and their unsent drafts, including staged files.
Switching stops polling the old session but does not cancel work or release it. Explicit
release remains available for each session. Reloading loses this local list and drafts;
the existing connect-by-ID operation remains the recovery path. This is not persistent
session storage or an OSS/RDS implementation.

The browser fixture now gives every created session a separate real worker HTTP server,
SQLite database and workspace. Cloud control and inference remain deterministic local
substitutes. Controlled create/upload failures test user-visible recovery, while actual
worker file reads verify that staged inputs arrive before the turn starts. Native
adapters, authentication boundaries, deployment recipes and public HTTP contracts are
unchanged. The existing retained FC preview is updated in place for a real browser check.
