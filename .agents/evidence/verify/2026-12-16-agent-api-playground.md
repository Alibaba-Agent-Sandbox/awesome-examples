# Agents API playground verification

Scope: optional Serving UI, preview-domain route and Qoder PAT/SA selection. This record will be extended before the pull request is finalized. Full logs and screenshots remain outside the repository or in CI.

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
