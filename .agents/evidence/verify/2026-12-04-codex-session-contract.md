# Codex session API on a deployed FC trigger

[Issue 3](https://github.com/Alibaba-Agent-Sandbox/awesome-examples/issues/3) · [Public API reference](../../../codex-agents-apis/API.md)

The service ran in Hangzhou. The caller used the public HTTPS function URL and an application Bearer key. The function used the pinned Agent Sandbox Python SDK and an existing Team key. Codex 0.166.0 executed in a second-generation Linux MicroVM and called the configured Responses-compatible model, `deepseek-v4-pro`. There was no local function adapter, substitute cloud API, staged worker or model fixture in the deployed tests.

## Build and provision

| Step | Executed operation | Observed result |
| --- | --- | --- |
| 1 | Built the Linux AMD64 `sandbox/Dockerfile` with Docker, created a dedicated private ACR repository and pushed the final image | Build and push exited 0. Final registry digest `sha256:742e22592386e57911ff20f2255c4c527097cf867ea51b13d62990278ad850ed`. |
| 2 | Registered that image as a generation 2 template, using the provider's native CreateTemplate operation for test automation | HTTP 200 with a template ID. Independent GetTemplate returned `building`, then `ready`. Its runtime configuration selected the exact pushed image and generation 2. The public guide uses the console. |
| 3 | `s verify`, `s build` and `s deploy` using Serverless Devs 3.1.10, fc3 0.1.26 and the FC Python 3.10 builder | Exit 0. Build-time credential variables were placeholders. The real function configuration referenced the returned template ID. GetFunction and GetTrigger returned 200. |
| 4 | Compared the packaged `index.py` and image build input `worker.py` to the repository files | Both byte comparisons succeeded. SHA-256 `670b622ab2f990dc7d5187b266933fea87d0af57499620a7b258f13fd3cd82f3` for Serving and `3fabdc2528e7f8d3e347baafdf30f632549b09bf3362201e20f1b5a683b3720f` for the final worker. |

The first local builder invocation could not download dependencies on the private test Docker network. The same Serverless Devs build completed with a network-enabled builder container. The first cloud candidate completed its raw HTTP and SDK exercises, but a separate SQLite 3.27.2 recovery check rejected `unixepoch()`. The final image uses `strftime`. On 3.27.2, reopening a database with an active turn produced `failed`, `worker_restarted` and an integer completion time. The live checks below ran after the image change.

## Public HTTP exchanges

The [sanitized transcript](2026-12-04-codex-session-http.ndjson) records the request method, path, JSON input, actual HTTP status and returned JSON or downloaded bytes. It includes each poll. IDs are consistently replaced, authentication headers and private hostnames are omitted, and binary downloads are shown as UTF-8 text and byte counts. The model's replies are retained. Local assertions also checked ownership, order, sizes, replay identity and exact file contents.

| Step through the public URL | Observed result |
| --- | --- |
| Omit Bearer auth, then request unsupported streaming creation | 401 `unauthorized` and 400 `streaming_not_supported`. |
| Create a session with initial user input and metadata | 201 `agent.session`, with the new Sandbox environment and an active turn. |
| Get the session, then replace its metadata | 200 twice. The initial `{"run":"e2e"}` became exactly `{"purpose":"sales"}`. |
| List and poll the first turn | 200. The turn reached `completed`. The first artifact identified that turn and had size 3. |
| Submit a second message, replay it, then change the message under the same key | 202, 202 with the same turn ID, and 409 `idempotency_key_conflict`. |
| Poll the second turn and request two ascending one-element pages | 200. The second turn completed. The first page ended at turn one with `has_more=true`. An exclusive `after` returned turn two with `has_more=false`. |
| List session items and second-turn items | 200 on both routes. Four session messages, two in the second turn. The user's text and assistant's final output matched their corresponding request and turn. |
| List artifacts filtered by the actual environment, retrieve the second artifact, and download its content | 200 on all three routes. Two artifacts. The second reported 6 bytes and downloaded exactly `31\n38\n`. |
| Download the first snapshot using the original filename route, delete that artifact, and fetch its content again | 200 and exactly `31\n`, then 200 `agent.session.artifact.deleted`, then 404 `artifact_not_found`. |
| Start a third turn, submit another message while active, cancel and poll | 202, 409 `turn_in_progress`, 202, then 200 `cancelled`. Reading the session returned 200 `idle`. |
| Delete the session, read it again and query the Sandbox independently | 200 `agent.session.deleted`, 404 through the FC trigger, and 404 from the Sandbox detail API. |

## OpenAI client behavior

On the deployed service, `openai==3.52.0` with strict response validation decoded the second turn as `Turn`, both turn messages as `AgentSessionMessage` and artifact metadata as `SessionArtifact`. Its content API returned the same six bytes as direct HTTP. In a separate SDK exercise on the first cloud candidate, typed event submission returned `None`, SDK artifact and session delete returned `SessionArtifactDeleted` and `AgentSessionDeleted` with `deleted=True`, and subsequent session retrieval raised `NotFoundError` (404). Strictly parsing the custom Session as the hosted `AgentSession` raised `APIResponseValidationError`. The published SDK example reads that resource and the event receipt as raw JSON.

These checks cover the documented polling and single-agent text workflow. They do not establish hosted Agents service equivalence, streaming, active steering, multi-tenant isolation, load behavior, production availability or every possible model output.

## Client examples and independent observations

- The final capture contains 45 public HTTP exchanges, one group of official SDK reads against the same artifact, and one independent Sandbox detail check. All 14 documented method/path combinations returned successful responses. Negative calls in the capture intentionally returned the status shown.
- Ran the published `example.py` against the public URL. It exited 0 after two real model turns and downloaded the report below. The release build's function configuration referenced the physical template ID, and that template's detail referenced the pushed image. An independent instance detail returned `running` and envd 0.6.1. The instance detail's convenience template field did not equal the physical template ID. In the first deployment it matched the registered name. The second-generation worker health check returned 403 anonymously and 200 with the instance traffic token, with JSON `{"service":"codex-agents/v2"}`. A public `GET S/events` returned 501 `streaming_not_supported`. After the example's delete, independent instance detail returned 404.

```text
第1天销量：12 本
第2天销量：19 本
第3天销量：7 本
合计：38 本
```

- Ran the published `example_openai.py` against the final FC trigger with OpenAI Python 3.52.0. It exited 0 after a real turn. Its actual output included `SessionArtifact: 4 bytes, b'SDK\n'`. An independent Sandbox detail query after its session deletion returned 404.
- In a clean Python 3.10 environment, installed `serving/requirements.txt`, and installed the pinned Sandbox npm package with `npm ci --include=optional --ignore-scripts`. With that executable on PATH, `python -m unittest discover -s tests -v` ran six tests and exited 0. The local HTTP integration uses substitute control/model boundaries, and the native Codex tool test uses a deterministic model endpoint.
- Checked the Markdown links, parsed 17 Bash snippets and 10 JSON examples, matched the 14 public routes in both languages, compiled the Python entry points, and ran `git diff --check`.

## Resource cleanup

All three final test instances returned independent detail HTTP 404 before deployment removal. Serverless Devs `s remove` exited 0 and FC GetFunction returned 404. Native DeleteTemplate returned 200 and a separate GetTemplate returned 404 `TemplateNotFound`. The dedicated ACR repository was deleted and independently returned 404. The earlier candidate's instances, function, template and repository were also checked. A first repository deletion was briefly still readable before its detail returned 404. A separate attempted repository name was independently absent. Shared Team, Team key, RAM identity and model access were reused.
