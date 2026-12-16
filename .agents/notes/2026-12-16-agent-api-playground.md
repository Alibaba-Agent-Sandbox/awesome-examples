# Optional Agents API playground and Qoder personal authentication

Scope: [issue #8](https://github.com/Alibaba-Agent-Sandbox/awesome-examples/issues/8).

Deploy one Sandbox template and one Serving function. Serving exposes the existing business API, optional same-origin static UI and an optional deployment-domain route. Both additions default off. SQLite remains local to each session Sandbox; this change does not add RDS or OSS persistence. The clarified future choices are OSS object storage for experience-mode session data/files and RDS for production structured sessions, rather than calling OSS a database.

The browser holds only the application Bearer in memory. Agent messages, schemas and responses are rendered as text. Writes are explicit and never automatically retried. Polling is bounded and stops on completion, hidden pages and errors. Closing the browser does not release a Sandbox.

The domain route reproduces the fc3-domain ownership challenge with official FC Python clients. It accepts no arbitrary cloud target, uses FC execution-role credentials, refuses unrelated bindings, cleans up its proof function and reports incomplete cleanup. It leaves the shared verification service intact. Automatic issuance provides HTTP only; it is not certificate issuance. The issuer publishes a one-day policy without an exact expiration receipt.

The user explicitly selected personal Qoder PAT authentication after the initial Service Account-only design. Each deployer configures their own `QODER_PAT` in Serving. That mode sends the long-lived personal token to the session Sandbox over the protected worker connection and invokes the SDK's `accessToken()` through stdin. This is an explicit exception to the other Agents' temporary model credentials. It is not described as a SAT, short-lived or inaccessible to code in that Sandbox. The alternative Service Account mode keeps the SA key in Serving and exchanges SATs. Configuring both modes is rejected.

The native Qoder bridge closes its query and owned SDK daemon after each invocation. The personal-token real-model check resumes the same native identity and independently checks file bytes; account-accessible model IDs must be used rather than assuming an alias.

The user requested that the preview remain available after validation. Retain the identified preview resources; remove only owned ephemeral domain proof functions and expendable test instances. Do not clean unrelated existing resources.
