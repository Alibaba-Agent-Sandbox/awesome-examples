# Native Agent API verification

Issue: https://github.com/Alibaba-Agent-Sandbox/awesome-examples/issues/6

Baseline: `fdb5bf41c881d6174fc8e1665e0c3af7e28e493c`.

## Local observations

- Shared HTTP tests exercise authentication/ownership, initial input, metadata replacement, two turns, event replay/conflict, cancellation, interrupted worker state, pagination, input files, multiple immutable artifacts, missing/oversized outputs and temporary model credentials. Observed JSON replies are checked against the published OpenAPI contract.
- Codex 0.166.0, Claude Code 2.1.316, Qwen Code 0.19.3, OpenCode 1.19.5 and Google Antigravity SDK 0.1.24 each ran their actual native programs against deterministic local model-protocol fixtures. Each executed a tool, wrote `31\n`, resumed the same native conversation and produced `31\n38\n`. Native usage was present. Codex additionally checked that the tool environment did not contain its model credential. These are executable/protocol tests, not real-provider inference.
- The actual Qoder SDK 1.0.62 and CLI 1.1.89 invoked the configured host callback. A deliberately unavailable token exchange yielded `DAEMON_AUTH_CALLBACK_FAILED`. The trusted exchange unit test checks that the SA key stays on the upstream request and excessive SAT lifetimes are rejected. No authorized Qoder Service Account was available for successful inference or continuation.
- The complete published `shared/example.py` ran through real local HTTP, the actual shared FC handler/worker and native Codex, Qwen Code and OpenCode. All three used an existing Responses/Chat Completions compatible endpoint with `deepseek-v4-pro`, via temporary credentials and the trusted proxy. Each completed two turns and independently validated the downloaded JSON total/days, report total and SVG root/total: 31 over two days, then 38 over three days. Sandbox control was a local substitute; these runs are not deployed FC-to-Sandbox acceptance. No long-lived model key was passed to native processes.
- No suitable Anthropic or Gemini model credentials were available for real-provider Claude Code or Antigravity inference. Their native fixtures are listed separately above.

## Commands and reproducibility

Install locked Serving and development dependencies, then use the commands in `CONTRIBUTING.md`. `tests/native_roundtrip.py AGENT` requires the selected pinned runtime; Antigravity uses its own locked Python environment. `tests/qoder_callback.py BRIDGE_PATH` requires the Qoder bridge adjacent to its installed npm dependencies and the pinned CLI at `/usr/local/bin/qodercli`.

Raw local model observations are outside the checkout under `artifacts/agent-apis-implementation-20261215/`; they contain no credentials. The workspace could not run Docker, so image and FC build results must be established by the branch's GitHub Actions run. Do not infer successful builds from source inspection or standalone executable tests.

## Remaining acceptance boundary

No new cloud template, image registration, FC function or Sandbox was created during local checks. Six full deployed user journeys, provider-specific inference for Claude Code/Antigravity/Qoder, distributed limits, performance guarantees and recovery after instance expiry are not established by this change. Runtime and model scope must remain explicit when publishing results.

## First isolated image run

[Run 49519176249](https://github.com/Alibaba-Agent-Sandbox/awesome-examples/actions/runs/49519176249), commit `b14a176`, passed the Qwen Code and Antigravity image, health and native continuation checks. Claude Code and OpenCode images built and served health, but their npm executable placeholders required the vendors' post-install placement steps. Earlier local PATH-based runs did not establish that those fresh npm wrappers worked independently of installed executables. The Dockerfiles now explicitly run the pinned installers and check their actual versions. Qoder's checksum matched, but tar required the archive member `./qodercli`; that exact path is now selected. The contract job combined a previously unhashed pinned Serving lock with hashed test dependencies; installation commands now preserve their separate modes. Codex's isolated image executed a turn but produced no required file; the unchanged byte assertion rejected it. Diagnostic output for this fixture now includes its tool response when the file is missing. This first run is retained as failed, not relabeled successful.

[Run 49519921624](https://github.com/Alibaba-Agent-Sandbox/awesome-examples/actions/runs/49519921624), commit `53c62c7`, passed the HTTP/document/FC build job and all five non-Codex image jobs (Qoder checks callback rejection, not inference). Codex's tool result identified `bwrap: No permissions to create a new namespace`. Its fixture container now permits nested user namespaces through seccomp/AppArmor options, while retaining no external network, the native workspace-write policy and the same file-byte assertions. Native image tests now import the adapters installed inside the image. The fresh Claude/OpenCode npm installers also passed local two-turn tests with `/usr/local/bin` excluded from executable lookup.

The configured compatible-model endpoint returned 404 for both `/v1/messages` and `/v1beta/models/deepseek-v4-pro:generateContent`. This is evidence about that endpoint, not a claim that either native agent lacks support. Qoder's unused `MODEL_BASE_URL` setting was removed; its host callback uses the fixed official exchange endpoint.

## Final executable and build checks

[Run 49520707845](https://github.com/Alibaba-Agent-Sandbox/awesome-examples/actions/runs/49520707845), commit `8bb1743`, completed all seven jobs successfully: all six images built, registered their worker service and answered health; five ran native two-turn tool/file/usage checks from the installed image adapters; Qoder ran its actual host-callback rejection check. The contract job passed 14 tests, document checks, all six Serverless Devs recipe verifications and the shared FC payload build. This supersedes the earlier packaging failures for the tested code, while preserving those failed runs. It does not change the real-provider or full-cloud boundaries above.
