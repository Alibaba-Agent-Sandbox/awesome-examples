// The guide works over HTTPS, plain HTTP preview domains and offline file URLs.
function enableCopy(button, source, feedback, success) {
  button.hidden = false;
  button.addEventListener('click', async () => {
    const text = source.textContent;
    let copied = false;
    if (navigator.clipboard?.writeText) {
      try {
        await navigator.clipboard.writeText(text);
        copied = true;
      } catch { /* A denied clipboard permission leaves manual selection available. */ }
    }
    if (source.textContent !== text) return;
    if (!copied) {
      const preview = source.closest('details');
      if (preview) preview.open = true;
      window.getSelection().selectAllChildren(source);
      if (!navigator.clipboard) {
        // Some HTTP browsers only support copying a user-initiated selection.
        try { copied = document.execCommand('copy'); } catch { /* Keep the text selected. */ }
      }
    }
    feedback.textContent = copied ? success : '已选中整段 JSON，请手动复制。';
  });
}

const byId = id => document.getElementById(id);
const env = byId('qoder-env');
const envTemplate = env.textContent;
enableCopy(byId('copy-env'), env, byId('copy-status'), document.body.classList.contains('quickstart')
  ? '已复制空白模板，请粘贴到本地文本编辑器，按步骤填写。'
  : '已复制，请在 FC 中替换占位值。');

const builder = byId('role-builder');
if (builder) {
  const policy = byId('role-json');
  const roleTemplate = byId('role-minimal').content.textContent;
  const button = byId('copy-role');
  const download = byId('download-role');
  enableCopy(button, policy, byId('role-status'), '已复制，请粘贴到「创建权限策略 → 脚本编辑」。');
  download.addEventListener('click', () => {
    const link = document.createElement('a');
    link.download = 'qoder-permissions-' + byId('role-function').value.trim() + '.json';
    link.href = 'data:application/json;charset=utf-8,' + encodeURIComponent(policy.textContent + '\n');
    link.click();
  });

  function updatePolicy() {
    const name = byId('role-function').value.trim();
    const raw = byId('role-account').value.trim();
    const account = /^acs:ram::([0-9]{8,20}):role\/[a-zA-Z0-9_-]+$/.exec(raw)?.[1] || raw;
    const validName = /^[a-zA-Z][a-zA-Z0-9_-]{0,62}$/.test(name);
    const demo = !raw && name === 'agents-api-demo';
    const valid = validName && (demo || /^[0-9]{8,20}$/.test(account));
    byId('role-status').textContent = '';
    byId('copy-status').textContent = '';
    button.disabled = download.disabled = !valid;
    button.textContent = demo ? '复制默认名策略' : '复制专用策略';
    byId('role-preview').hidden = !valid;
    byId('copy-env').disabled = !validName;
    byId('env-name').textContent = validName ? 'EXAMPLE_NAME = ' + name : '';
    env.textContent = validName ? envTemplate.replace('"EXAMPLE_NAME": "agents-api-demo"', '"EXAMPLE_NAME": ' + JSON.stringify(name)) : '请先核对第四步的函数名称。';
    if (!valid) {
      policy.textContent = '';
      byId('role-scope').textContent = !validName
        ? '请填 1 至 63 位函数名，以英文字母开头，只含字母、数字、连字符和下划线。'
        : '请填完整角色 ARN 或 8 至 20 位阿里云账号 ID。不要填 Team ID 或密钥。';
      return;
    }
    // Only the domain label is normalized by Serving. Preserve case in the GetFunction ARN.
    const label = name.toLowerCase().replaceAll('_', '-');
    policy.textContent = roleTemplate.replaceAll('REPLACE_ACCOUNT_ID', demo ? '*' : account)
      .replace('custom-domains/REPLACE_FUNCTION_NAME.', 'custom-domains/' + label + '.')
      .replaceAll('REPLACE_FUNCTION_NAME', name);
    byId('role-scope').textContent = (demo ? '账号位为 *，仅限隔离活动账号。填入 ARN 可限定账号。' : '已限定 FC 账号 ' + account + '。')
      + '仅本页同步 EXAMPLE_NAME = ' + name + '。';
  }
  builder.addEventListener('input', updatePolicy);
  updatePolicy();
  builder.hidden = false;
}
