# Qoder function role setup

[Issue 28](https://github.com/Alibaba-Agent-Sandbox/awesome-examples/issues/28) follows [PR 27](https://github.com/Alibaba-Agent-Sandbox/awesome-examples/pull/27). A deployment can have the correct environment and still fail domain issuance if its role authorizes a different business function. Editing every resource path by hand makes that mismatch easy to miss.

- Provide one copy-ready Hangzhou policy for the documented business function name in isolated workshop accounts. Its account fields are wildcards. Keep the existing broader workshop download separate, with a warning about access to other functions' configuration.
- Generate the exact policy locally from the existing template using a role ARN or account ID and the actual function name. Keep the function case, normalize only the domain label as Serving does, and synchronize the current page's environment example. Keep the static download unchanged.
- Show the two example bindings before any creation steps. Separate trust, runtime grants, passing the role and the final FC binding. Distinguish checking domain issuance from testing template lookup.
- Keep this in the published guides and offline bundle. The generator does not make RAM calls, store submitted values or require a running function. The Serving API and existing deployed grants are unchanged.
