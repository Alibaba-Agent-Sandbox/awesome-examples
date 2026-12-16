# Agents API playground verification

Scope: optional Serving UI, preview-domain route and Qoder PAT/SA selection. This record will be extended before the pull request is finalized. Full logs and screenshots remain outside the repository or in CI.

- Linux/Python 3.12 local checks use the locked Serving dependencies and pinned Codex 0.166.0.
- Chromium verifies application authentication, create/connect controls, file upload, tool progress, text escaping, binary artifact bytes, cancellation, failed turns, API-reference requests, release and mobile overflow. The HTTP/worker fixture is deterministic; this is not cloud inference.
- The actual Qoder SDK 1.0.62 / CLI 1.1.89 host-callback test reaches the controlled rejected exchange and closes the owned runtime.
- Trusted-host personal PAT inference completed two turns on the same native session. Independently read bytes were `FIRST\n` and `FIRST\nSECOND\n`. An earlier `performance` alias selected unavailable `auto`; selecting an ID from the account's actual model catalog succeeded. No PAT or raw native logs are committed.
- A real dedicated FC Python 3.10 Serving deployment returned UI assets and authenticated configuration. The native fcapp.run trigger added Content-Disposition: attachment to HTML. The domain route returned a bound temporary domain; its HTTP `/ui` returned HTML without that attachment header. HTTPS on that temporary domain failed to connect. This verifies HTTP routing, not TLS.
- Full retained Sandbox inference, final regression and remote CI results are pending at this checkpoint. The initial preview intentionally had no usable Sandbox template or model credential.
