# Workshop recording and FC setup

The recording for [issue 40](https://github.com/Alibaba-Agent-Sandbox/awesome-examples/issues/40) has a stable OSS URL. Load it only when a participant opens the video tab. A native player retains its position between tabs, pauses when hidden and offers retry and an external link if the object is unavailable or unsupported. The parent page permits media from the recording bucket. The embedded guide and tools share a tab so draft settings survive navigation. The recording stays outside the FC package.

[Issue 42](https://github.com/Alibaba-Agent-Sandbox/awesome-examples/issues/42) corrects the FC custom registry step. Both guides now point at the bottom menu choice using the same captured menu and a relative CSS marker. The previous additional capture showed a different registry workflow.

[Issue 43](https://github.com/Alibaba-Agent-Sandbox/awesome-examples/issues/43) covers repeat deployments. A new role can have the same name and a different identity. Recommend a fresh name after deletion and carry it through the grant and FC deployment. Generic Serving errors cannot establish which identity made the request. Keep the role check conditional alongside the other checks and FC request ID. The policy and application protocol stay unchanged.
