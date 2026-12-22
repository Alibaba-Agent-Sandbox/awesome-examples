// The guide works over HTTPS, plain HTTP preview domains and offline file URLs.
const template = document.getElementById('qoder-env');
const copyButton = document.getElementById('copy-env');
const feedback = document.getElementById('copy-status');

copyButton.hidden = false;
copyButton.addEventListener('click', async () => {
  let copied = false;
  if (navigator.clipboard?.writeText) {
    try {
      await navigator.clipboard.writeText(template.textContent);
      copied = true;
    } catch { /* A denied clipboard permission leaves manual selection available. */ }
  }
  if (!copied) {
    const selection = window.getSelection();
    selection.selectAllChildren(template);
    if (!navigator.clipboard) {
      // Some HTTP browsers only support copying a user-initiated selection.
      try { copied = document.execCommand('copy'); } catch { /* Keep the text selected. */ }
    }
  }
  feedback.textContent = copied ? '已复制，请在 FC 中替换占位值。' : '已选中整段 JSON，请手动复制或下载文件。';
});
