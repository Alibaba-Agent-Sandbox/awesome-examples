# Qoder role trust and permission downloads

[Issue 30](https://github.com/Alibaba-Agent-Sandbox/awesome-examples/issues/30) documents a workshop network without GitHub access and an execution grant pasted into the role trust editor.

- Show the FC service selection first. A dedicated role can use the separate [FC trust document](../../shared/qoder-role-trust.json) if manual setup is necessary. Preserve existing trust conditions. Keep all resource restrictions and actions of the execution grants unchanged. Only the RAM policy creation editor receives those grants.
- Use versioned HTTPS downloads on the existing workshop OSS host for Markdown and PDF readers. Keep the HTML served by the example on its own origin. Allow local export of the current scoped policy, including the actual function name in the filename. Disable export on invalid input.
- For offline HTML, embed the exact download bytes and retain the individual files in the archive. This lets browsers save them without file-origin fetches or leaving the guide. Keep credentials out of all downloads.
- Scope is limited to guides, their packaging and verification, and public document objects. No changes to the event site, cloud roles, deployment settings or agent execution.

See the [FC role instructions](https://help.aliyun.com/zh/functioncompute/grant-function-compute-permissions-to-access-other-alibaba-cloud-services), [FC trust example](https://help.aliyun.com/zh/agent-sandbox/create-ram-role) and [policy editor](https://help.aliyun.com/zh/ram/create-a-custom-policy).
