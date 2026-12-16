# Console image deployment verification

## Scope and artifacts

This run used one new Qoder Sandbox template and one new FC container function in Hangzhou. The existing Python FC preview, template and execution role were preserved. Full logs, private resource records and downloaded business outputs remain outside the repository under the workspace's `artifacts/agents-api-console-images-20261216/` and the task's private temporary directory.

- Sandbox: `registry.cn-hangzhou.aliyuncs.com/serverless-sandbox-test/qoder:agents-api-preview-20261216-b6e750b`, digest `sha256:1ccdadb88e533884169626a19e29d50dfe316b8d32615eec6351d10c30be8d16`.
- Revised Serving source: `4f8cec56b41c2a0e677a2fa58ea43948792139d9`, with SDK `c7747ce176a840b3d2255dd9b40208cdd6433eee`.
- Revised Serving image: `registry.cn-hangzhou.aliyuncs.com/serverless-sandbox-test/qoder:agents-api-serving-20261216-4f8cec5`, digest `sha256:c8a8cc0be35d2a8c612484eeeb5af491e0e7e20ff978ad4601d51ff66977c20a`. It is linux/amd64. No existing tag was overwritten.

## Local and CI checks

`python -m unittest discover -s tests -v` passed 28 tests, including the installed pinned Codex executable, runtime account identity, template-name selection, rejection of missing/conflicting template configuration and existing two-turn byte assertions. `python scripts/check_docs.py` and `python scripts/build_ui_reference.py --check` passed. The dependency lock fixes the SDK source and includes distribution hashes.

The revised image served `/ui/config`, `/ui`, `/ui/app.js`, and both vendored browser libraries in an isolated container without network access. The initial a569f8e candidate had separately passed the default-command smoke test; it predates the account-ID and name-selection changes.

[CI for implementation commit 4f8cec5](https://github.com/Alibaba-Agent-Sandbox/awesome-examples/actions/runs/49770002698) passed all eight jobs: contract, Serving image, and the six native-agent images. The contract job includes locked installation, real Codex, browser fixtures, documents and FC recipe checks. Those native protocol fixtures are distinct from the real Qoder deployment below. Later document commits must pass their own required CI before merge.

## Actual console deployment

The Sandbox creation form accepted a directly typed image address, public registry access with private-registry credentials, 2 CPU, 4 GB memory and 15 GB disk. Startup command was empty; readiness command was `curl -fsS http://127.0.0.1:8080/health`. The template reached ready. No API key was created, reset or rotated.

The FC Web form accepted the directly typed public-hostname ACR address, 1 CPU, 1024 MB memory, 512 MB disk, minimum instances 0, concurrency 20, Default startup mode, port 8080 and timeout 120. VPC, mounts, logging, tracing, affinity and delayed release were disabled; public internet access was enabled. The deployed function's resolved image digest exactly matched the published digest. Command and entrypoint overrides were absent.

The role field initially rejected a typed role name before resource creation. Entering its complete ARN succeeded. The function used a task-owned role with the domain Actions and `sandbox:ListTemplates`. No account ID or template ID was present in the ten user-configured environment variables; only `SANDBOX_TEMPLATE_NAME` selected the template.

The console automatically created `defaultTrigger` with signature authentication. Through its actual editor, authentication was changed to No authentication. The seven default methods were retained; public URL access stayed enabled and CORS disabled. Both `/ui/config` and `POST /v1/agents/preview-domain` returned 200. Domain issuance therefore ran with the platform's account identity and execution-role credentials, without a manually configured account ID. The returned HTTP domain rendered the actual UI in the signed-in desktop browser.

## Credential and model instructions

The actual Team menu exposes Manage Team, where the ID appears below the name. The API Keys copy handler supplied the complete existing key and matched the configured credential; its value was never printed or recorded. The creation dialog was inspected and cancelled. The guide names the exact copy control and distinguishes it from the displayed mask.

Qoder SDK 1.0.62 `getAvailableModels({fetchStrategy: 'live'})` returned the current account's model IDs, including the Standard model used in both turns. The default cached query returned an empty list. The guide therefore gives the live query and tells users to copy `value`, not `displayName`. Catalog queries did not submit an Agent task.

## Real Qoder UI and independent outputs

The browser selected the sales example, entered the guide's prompt and three output names, then clicked Send. Serving created a Sandbox by template name and uploaded the CSV. A separate control query reported 2 CPU, 4096 MB memory, 15360 MB disk, running state and `allowPublicTraffic=false`.

The first turn completed with downloaded `summary.json` exactly equal to `{"total":38,"days":3}`. Its Markdown contained the correct sum and its parsed SVG text contained 38. The browser then submitted the documented second prompt in the same session. The second turn completed with exactly `{"total":43,"days":4}`; its Markdown and parsed SVG contained 43. All three outputs from each turn were independently downloaded through HTTP. Fetching the first turn's three artifacts again after the second turn returned identical bytes.

The actual UI download button independently downloaded the second summary and its values were again 43 and 4. The first test-harness `download.saveAs` call to the shared filesystem failed with EPERM after receiving the download; saving to the task's ordinary temporary directory and copying the bytes to the artifact directory succeeded. This was recorded separately from the HTTP and model results.

The new screenshots show observed console forms, the actual trigger editor and the actual completed Qoder conversation. Form screenshots use example names and omit real secrets. The live conversation screenshot masks the session handle. No cached model reply or synthesized assistant output was used.

## Cleanup and boundaries

The browser clicked Release and Confirm. The session deletion returned 200/deleted:true; an independent Sandbox detail query returned 404. The task-owned domain, trigger, FC function, Sandbox template, execution role and policy were then deleted and individually confirmed absent. The shared proof service had zero `domain` helper functions and no next page. The original Python preview remained available. Published image artifacts are retained as deliverables.

Both image addresses are currently private. Anonymous pull of the original repository returned 401. No repository visibility was changed. Publishing these two artifacts to a dedicated public repository is still pending explicit user authorization; this run does not establish address-only anonymous pulls or cross-account deployment. The walkthrough makes the current private-image prerequisite explicit. Public publication is separate from the successful UI/FC/Sandbox/Qoder path above.
