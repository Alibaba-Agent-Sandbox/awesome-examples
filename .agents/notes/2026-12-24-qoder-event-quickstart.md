# One Qoder walkthrough for workshop participants

[Issue 32](https://github.com/Alibaba-Agent-Sandbox/awesome-examples/issues/32) asks for a short deployment guide participants can follow in order. The previous quickstart made participants choose between two test functions and separate grants.

Use the [quickstart](../../shared/QUICKSTART.md) for one new deployment in Hangzhou. Place the policy editor before the FC role wizard. Let RAM generate trust when participants select Function Compute. Use the activity site to request the temporary domain and the existing sample button to run one task. Keep the advanced policy builder in the full guide.

The [event permission file](../../shared/qoder-role-event.json) grants the same ten actions as the earlier workshop example with `Resource` set to `*`. This allows renamed functions to use the same file. It also permits deletion of functions and triggers across the account, so the guide specifies an isolated workshop account and removal of the grant afterwards. Keep the earlier constrained files intact. The deployed function name still determines `EXAMPLE_NAME`.

Check the four printed pages, two direct JSON downloads, offline copies, mobile layout and the full guide's existing generator. Changes cover documentation, its packaging, verification and OSS copies only.

[RAM policy elements](https://help.aliyun.com/zh/ram/policy-elements) · [FC role setup](https://help.aliyun.com/zh/functioncompute/grant-function-compute-permissions-to-access-other-alibaba-cloud-services)
