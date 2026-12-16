# Agents API playground verification

Scope: optional Serving UI, preview-domain route and Qoder PAT/SA selection. Full logs and screenshots remain outside the repository or in CI. The early checkpoints below are preserved; the final cloud result follows them.

- Linux/Python 3.12 local checks use the locked Serving dependencies and pinned Codex 0.166.0.
- Chromium verifies application authentication, create/connect controls, file upload, tool progress, text escaping, binary artifact bytes, cancellation, failed turns, API-reference requests, release and mobile overflow. The HTTP/worker fixture is deterministic; this is not cloud inference.
- The actual Qoder SDK 1.0.62 / CLI 1.1.89 host-callback test reaches the controlled rejected exchange and closes the owned runtime.
- Trusted-host personal PAT inference completed two turns on the same native session. Independently read bytes were `FIRST\n` and `FIRST\nSECOND\n`. An earlier `performance` alias selected unavailable `auto`; selecting an ID from the account's actual model catalog succeeded. No PAT or raw native logs are committed.
- A real dedicated FC Python 3.10 Serving deployment returned UI assets and authenticated configuration. The native fcapp.run trigger added Content-Disposition: attachment to HTML. The domain route returned a bound temporary domain; its HTTP `/ui` returned HTML without that attachment header. HTTPS on that temporary domain failed to connect. This verifies HTTP routing, not TLS.
- Full retained Sandbox inference, final regression and remote CI results are pending at this checkpoint. The initial preview intentionally had no usable Sandbox template or model credential.

## Follow-up checks

The final native Qoder bridge (including PAT selection and worker event projection) completed two real trusted-host turns with matching bytes, unchanged native identity, and 4/3 projected tool events. The local suite now has 20 passing checks. An independent FC query found no functions remaining in the domain verification service, and the custom-domain route pointed to the owned Serving function.

The first remote CI attempt exposed an existing Antigravity lockfile issue: Debian's pip resolved `google-auth[requests]` as a separate unlocked requirement despite the base package pin. Regeneration with `--no-strip-extras` preserves the same versions and hashes while pinning both requested extras. No dependency version was upgraded.

The retained cloud template is built from the platform generation-two base with pinned source and native Qoder versions. The first RUN lacked root privileges and failed during apt lock acquisition; the same template was explicitly rebuilt with the RUN user set to root. This is a cloud build using the candidate worker source, distinct from the repository Dockerfile image checks in CI.

The seven jobs of [CI run 49716530837](https://github.com/Alibaba-Agent-Sandbox/awesome-examples/actions/runs/49716530837) passed at `e2a6c9f9ae2c70e500b3ac90a1b224f313f83e0d`, including all six actual image builds/native checks, the browser workflow, recipe verification and shared FC payload build. A subsequent contract regression validates the domain partial-failure resource fields; the local suite is 21/21. Browser checks against the real FC through a local viewing proxy authenticated successfully, displayed Qoder configuration and produced no JavaScript errors. The proxy only strips FC's forced attachment header for UI assets and forwards to the real HTTPS function; it does not mock model or cloud results.

## Real FC, Sandbox and Qoder result

The initial native Steps builds also encountered interrupted dependency downloads and npm installation failures. These failures were not treated as successful builds or as proof of a specific network cause. The same owned template was updated to the actual repository Dockerfile image instead; no second template or database was created.

All seven jobs in [run 49717829491](https://github.com/Alibaba-Agent-Sandbox/awesome-examples/actions/runs/49717829491) passed at `b6e750b62a6087fb044411eb2b39654ff329b1e7`. Its Qoder Docker image was exported solely for this deployment check, downloaded with the artifact SHA-256 verified, then pushed to an owned ACR tag. The image digest is `sha256:1ccdadb88e533884169626a19e29d50dfe316b8d32615eec6351d10c30be8d16`. The temporary CI export step is removed from the final workflow. The template clears the failed Steps, uses that image with platform envd preparation and reaches `ready`.

The deployed FC Python 3.10 function uses the actual Serving payload and locked dependencies. Real deployment used the official FC client; Serverless Devs recipe verification and payload build are separately covered by CI. An independent configuration read confirms that FC selects this ready template and that its `QODER_PAT` matches the privately supplied environment value, without recording the value. Anonymous worker health requests return 403.

The real HTTPS Serving API created one protected generation-two Sandbox. Native Qoder CLI 1.1.89 / SDK 1.0.62 completed two turns on the same public session:

| Round | CSV input | Independently downloaded result | Projected tool events |
| --- | --- | --- | --- |
| 1 | 12, 19 | JSON has exactly `total: 31`, `days: 2`; Markdown contains 31; SVG parses and displays 31 | 8 |
| 2 | 12, 19, 7 | JSON has exactly `total: 38`, `days: 3`; Markdown contains 38; SVG parses and displays 38 | 4 |

All six requested artifact copies were downloaded and checked against their byte sizes. Source files, result JSON, screenshots and resource observations remain in workspace artifacts outside Git. This is actual model/tool execution in a cloud Sandbox, separate from the deterministic browser/native CI fixtures. It does not establish Service Account inference, production persistence, SSE, multi-tenant isolation or HTTPS on the temporary domain.

The final Chromium check connects to that real session through the retained local viewing proxy, downloads the latest JSON through the page and verifies `total: 38`, `days: 3`, then executes the API-reference session GET successfully. It reports no JavaScript errors and no horizontal overflow at 390 pixels. Desktop, API-reference and mobile screenshots were visually reviewed. Native tool-start records without completion events now display “已调用” after a turn stops, instead of suggesting tools are still running; the API event itself is unchanged. The local browser regression checks this behavior alongside the existing complete workflow and passes. Document/reference checks and `git diff --check` also pass.

The user explicitly requested a retained preview. The dedicated FC function, template, domain binding, execution role/policy and owned image tags remain available. The test does not delete its session; its ordinary 600-second idle lifetime still applies. Domain proof functions are removed, while the shared verification service is preserved. No RDS or OSS persistence was provisioned. Current experience storage is Sandbox-local SQLite and files; OSS object storage and production RDS remain separate future backend choices.
