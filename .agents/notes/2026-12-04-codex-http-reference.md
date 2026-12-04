# Codex HTTP reference

The first reference grouped operations and showed example responses for only a few resources. A caller looking up a message list, an event cancellation or a deletion had to infer parts of the request or result.

Both language editions now index every successful method and full FC path. Each endpoint has its own parameter definitions, request, response and error statuses. Shared field tables describe nested objects, nullability and state-dependent fields. The examples use public FC observations from the session contract delivery, including raw download bytes. The machine-readable OpenAPI 3.1 document describes the same deployed application and uses the example's own environment and response types.

The reference covers the existing 14 public operations. Unsupported SSE and the unavailable session index are described for clients and excluded from the operation count. The acceptance check pairs the documented examples with the recorded requests and responses and validates the capture against the OpenAPI document. [Verification record](../evidence/verify/2026-12-04-codex-http-reference.md)
