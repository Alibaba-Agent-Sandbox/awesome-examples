# Identify the target of an online Playground request

[Issue 49](https://github.com/Alibaba-Agent-Sandbox/awesome-examples/issues/49) follows [PR 48](https://github.com/Alibaba-Agent-Sandbox/awesome-examples/pull/48). A browser request to the workshop relay can carry a successful read, an upstream function error, or an error from the relay itself. Its URL and status alone cannot identify the target or the cause.

Show the selected function in the workshop header. In the request drawer, distinguish the browser request from the target request and label their respective FC IDs. The relay records the target status and validated IDs as soon as it receives headers. It marks a response as originating at the target only when it can forward the response. Without a marker the UI leaves the response source unknown. The UI does not show raw credentials or replay failed writes.

A separate problem appeared when releasing a session as its last turn completed. The UI could start deleting the instance while collection reads were in flight. Stop polling before release and wait for outstanding refreshes to finish, including when releasing the active session in the API reference. A native Qoder failure now suggests checking model access without treating every incomplete result as a credential failure.
