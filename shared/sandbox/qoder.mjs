// Qoder's documented host callback receives short-lived SATs, never the SA key.
import { query, serviceAccount } from '@qoder-ai/qoder-agent-sdk';

let input = '';
for await (const chunk of process.stdin) input += chunk;
const request = JSON.parse(input);
const session = query({
  prompt: request.text,
  options: {
    cwd: request.workspace,
    pathToQoderCLIExecutable: '/usr/local/bin/qodercli',
    model: request.model,
    ...(request.previous ? { resume: request.previous } : {}),
    auth: serviceAccount({
      fetchServiceAccountToken: async () => {
        const response = await fetch(request.base_url + '/qoder-token', {
          method: 'POST',
          headers: { Authorization: 'Bearer ' + request.model_key, 'Content-Type': 'application/json' },
          body: '{}', signal: AbortSignal.timeout(25000), redirect: 'error',
        });
        if (!response.ok) throw new Error('Temporary Qoder credential unavailable');
        return await response.json();
      },
    }),
    permissionMode: 'acceptEdits',
    allowedTools: ['Read', 'Write', 'Edit', 'Bash', 'Glob', 'Grep'],
    tools: ['Read', 'Write', 'Edit', 'Bash', 'Glob', 'Grep'],
    settingSources: [],
    maxTurns: 24,
  },
});
try {
  for await (const message of session) {
    // Worker projects this stream into public progress and the final result.
    process.stdout.write(JSON.stringify(message) + '\n');
  }
} finally {
  await session.close();
}
