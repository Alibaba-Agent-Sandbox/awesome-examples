/* Package authored guides for the same-origin UI and offline reading. */
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const {spawnSync} = require('node:child_process');
const {pathToFileURL} = require('node:url');
const {marked} = require('../shared/serving/ui/vendor/marked.js');
const root = path.resolve(__dirname, '..');
const output = path.join(root, 'shared/serving/ui/guides');
const check = process.argv.includes('--check');
const guides = ['TRY-IMAGES', 'BEST-PRACTICES', 'QUICKSTART'];
const newTabAnchor = '<a target="_blank" rel="noopener noreferrer" href=';
const escape = value => value.replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const hash = bytes => crypto.createHash('sha256').update(bytes).digest('hex');
const inputs = {}, files = new Map(), titles = new Map();
function source(name) {
  const bytes = fs.readFileSync(path.join(root, name));
  inputs[name] = hash(bytes);
  return bytes;
}
const envTemplate = source('shared/qoder-env.json');
const workshop = 'https://agents-api-examples-hz-7b54e2.oss-cn-hangzhou.aliyuncs.com/qoder/20261224/';
const downloads = {
  'qoder-env.json': 'https://agents-api-examples-hz-7b54e2.oss-cn-hangzhou.aliyuncs.com/qoder/20261222/qoder-image-env.json',
  'qoder-role-trust.json': workshop + 'qoder-role-trust.json',
  'qoder-role-event.json': workshop + 'qoder-role-event.json',
  'qoder-role-demo.json': workshop + 'qoder-role-demo.json',
  'qoder-role-minimal.json': workshop + 'qoder-role-minimal.json',
  'qoder-role-workshop.json': workshop + 'qoder-role-workshop.json',
};
const envText = envTemplate.toString('utf8').trimEnd();
if (JSON.stringify(JSON.parse(envText), null, 2) !== envText) throw new Error('Expected formatted qoder-env.json');
function render(markdown, prefix = '') {
  const headings = [], renderer = new marked.Renderer();
  const defaultCode = renderer.code;
  renderer.code = function(token) {
    if (token.lang !== 'json' || token.text !== envText) return defaultCode.call(this, token);
    return `<div class="env-actions"><button id="copy-env" type="button" hidden>复制环境变量 JSON</button><span id="env-name"></span><span id="copy-status" role="status"></span></div>
<pre><code id="qoder-env">${escape(envText)}</code></pre>\n`;
  };
  renderer.heading = function(token) {
    const id = token.text.toLowerCase().replace(/[^\p{L}\p{N}_\- ]/gu, '').replaceAll(' ', '-');
    if (token.depth === 2) headings.push({id, text: token.text});
    return `<h${token.depth} id="${id}">${this.parser.parseInline(token.tokens)}</h${token.depth}>\n`;
  };
  let body = marked.parse(markdown, {gfm: true, renderer});
  body = body.replace(/href="(TRY-IMAGES|BEST-PRACTICES|QUICKSTART)\.md/g, `href="${prefix}$1.html`)
    .replace(/src="images\//g, `src="${prefix}images/`);
  for (const [name, url] of Object.entries(downloads)) {
    body = body.replaceAll(`href="${url}"`, `href="${prefix}${name}" download`);
  }
  if (prefix) body = body.replaceAll('<a href=', newTabAnchor);
  body = body.replace(/<table>/g, '<div class="guide-table"><table>').replace(/<\/table>/g, '</table></div>');
  return {body, headings};
}
files.set('guide.css', source('scripts/guide.css'));
files.set('copy-env.js', source('scripts/copy-env.js'));
for (const name of Object.keys(downloads)) files.set(name, name === 'qoder-env.json' ? envTemplate : source(`shared/${name}`));
source('scripts/build_ui_guides.cjs');
const roleBuilder = `<section class="role-builder" id="role-builder" hidden aria-label="生成函数执行策略">
  <strong>杭州 · FC 函数执行权限</strong>
  <p>在 RAM 打开「权限管理 → 权限策略 → 创建权限策略 → 脚本编辑」。请保留 Resource，勿粘贴到角色的「信任策略」。</p>
  <div class="role-fields">
    <label>函数名称<input id="role-function" value="agents-api-demo" autocomplete="off" spellcheck="false"></label>
    <label>完整角色 ARN 或账号 ID<input id="role-account" placeholder="粘贴 RAM 角色详情中的 ARN" autocomplete="off" spellcheck="false"></label>
  </div>
  <p id="role-scope" aria-live="polite"></p>
  <div class="env-actions"><button id="copy-role" type="button">复制默认名策略</button><button id="download-role" type="button">下载权限 JSON</button><span id="role-status" role="status"></span></div>
  <details id="role-preview"><summary>查看权限策略 JSON</summary><pre><code id="role-json"></code></pre></details>
  <template id="role-minimal">${escape(files.get('qoder-role-minimal.json').toString('utf8').trimEnd())}</template>
</section>`;

for (const name of guides) {
  const bytes = source(`shared/${name}.md`), markdown = bytes.toString('utf8');
  files.set(`${name}.md`, bytes);
  const title = markdown.split('\n')[0].replace(/^# /, '');
  titles.set(name, title);
  const {body, headings} = render(markdown);
  const deploy = name === 'TRY-IMAGES' || name === 'QUICKSTART';
  if (deploy && (body.split('id="qoder-env"').length !== 2 || !body.includes('href="qoder-env.json"'))) {
    throw new Error(`${name}.md needs one exact copy of shared/qoder-env.json and a download link`);
  }
  const toc = name === 'QUICKSTART' ? '' : `<nav class="contents" aria-label="目录"><h2>目录</h2>${headings.map(h => `<a href="#${h.id}">${escape(h.text)}</a>`).join('\n')}</nav>`;
  let content = body.replace(/^<h1[^>]*>.*?<\/h1>\s*/s, '');
  // JSON downloads already use local paths. Keep the guide open while participants visit the consoles.
  if (name === 'QUICKSTART') content = content.replaceAll('<a href="https://', newTabAnchor + '"https://');
  const start = content.indexOf('<h2'), intro = content.slice(0, start), chapters = content.slice(start);
  const style = name === 'QUICKSTART' ? 'quickstart' : name === 'TRY-IMAGES' ? 'long-guide full-guide' : 'long-guide';
  if (name === 'TRY-IMAGES' && chapters.split('<!-- qoder-role -->').length !== 2) throw new Error(`${name} needs one policy builder`);
  const script = deploy ? '<script defer src="copy-env.js"></script>' : '';
  const html = `<!doctype html>\n<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>${escape(title)}</title><link rel="stylesheet" href="guide.css">${script}</head><body class="${style}"><header class="cover"><span>AGENT SANDBOX · AGENTS API</span><h1>${escape(title)}</h1>${intro}</header>${toc}<main>${chapters.replace('<!-- qoder-role -->', roleBuilder)}</main></body></html>\n`;
  files.set(`${name}.html`, Buffer.from(html));
  for (const match of markdown.matchAll(/!\[[^\]]*\]\((images\/[^)]+)\)/g)) files.set(match[1], source(`shared/${match[1]}`));
}
const article = render(files.get('BEST-PRACTICES.md').toString('utf8'), '/ui/guides/');
const toc = `<nav class="guide-toc" aria-label="最佳实践目录">${article.headings.map(h => `<a href="#${h.id}">${escape(h.text)}</a>`).join('')}</nav>`;
const block = `<!-- BEGIN GENERATED BEST PRACTICES -->\n${toc}<div class="guide-article">${article.body.replace(/^<h1[^>]*>.*?<\/h1>\s*/s, '')}</div>\n<!-- END GENERATED BEST PRACTICES -->`;
const indexPath = path.join(root, 'shared/serving/ui/index.html');
const originalIndex = fs.readFileSync(indexPath, 'utf8');
const index = originalIndex.replace(/<!-- BEGIN GENERATED BEST PRACTICES -->[\s\S]*?<!-- END GENERATED BEST PRACTICES -->/, block);
if (!index.includes(block)) throw new Error('Missing guide insertion markers');
// Chrome may navigate to a sibling file instead of downloading it under file://.
// Keep HTTP links and PDF destinations intact. Only the offline copy embeds JSON.
const offline = new Map(files);
for (const page of ['QUICKSTART.html', 'TRY-IMAGES.html']) {
  let html = files.get(page).toString('utf8');
  for (const name of Object.keys(downloads)) {
    html = html.replaceAll(`href="${name}" download`,
      `href="data:application/json;base64,${files.get(name).toString('base64')}" download="${name}"`);
  }
  offline.set(page, Buffer.from(html));
}
const zip = spawnSync(process.env.PYTHON || 'python3', ['-c', `
import base64,io,json,sys,zipfile
out=io.BytesIO()
with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as archive:
 for name,data in json.load(sys.stdin):
  item=zipfile.ZipInfo(name,date_time=(2026,12,16,0,0,0))
  item.compress_type=zipfile.ZIP_DEFLATED
  item.external_attr=0o100644<<16
  archive.writestr(item,base64.b64decode(data))
sys.stdout.buffer.write(out.getvalue())
`], {input: JSON.stringify([...offline].map(([name, bytes]) => [name, bytes.toString('base64')])), maxBuffer: 20 * 1024 * 1024});
if (zip.status !== 0) throw new Error(zip.stderr.toString());
files.set('agents-api-guides.zip', zip.stdout);
async function main() {
  if (check) {
    if (index !== originalIndex) throw new Error('Embedded best practices are stale');
    const manifest = JSON.parse(fs.readFileSync(path.join(output, 'manifest.json')));
    if (JSON.stringify(manifest.inputs) !== JSON.stringify(inputs)) throw new Error('Guide inputs changed: run node scripts/build_ui_guides.cjs');
    for (const [name, bytes] of files) if (!fs.readFileSync(path.join(output, name)).equals(bytes)) throw new Error(`Stale guide asset: ${name}`);
    const expected = [...files.keys(), ...guides.map(name => `${name}.pdf`)].sort();
    if (JSON.stringify(Object.keys(manifest.files).sort()) !== JSON.stringify(expected)) throw new Error('Unexpected guide manifest entries');
    for (const [name, digest] of Object.entries(manifest.files)) {
      const bytes = fs.readFileSync(path.join(output, name));
      if (hash(bytes) !== digest) throw new Error(`Guide hash mismatch: ${name}`);
      if (name.endsWith('.pdf') && !bytes.subarray(0, 5).equals(Buffer.from('%PDF-'))) throw new Error(`Invalid PDF: ${name}`);
    }
    console.log('Guide source, embedded article, offline assets, archive and PDF hashes PASS');
    return;
  }
  fs.mkdirSync(output, {recursive: true});
  for (const [name, bytes] of files) {
    fs.mkdirSync(path.dirname(path.join(output, name)), {recursive: true});
    fs.writeFileSync(path.join(output, name), bytes);
  }
  const {chromium} = require('playwright');
  const browser = await chromium.launch({headless: true, args: ['--disable-dev-shm-usage'], ...(process.env.CHROME_PATH ? {executablePath: process.env.CHROME_PATH} : {})});
  try {
    for (const [name, title] of titles) {
      const page = await browser.newPage();
      await page.route('https://**/*', route => route.abort());
      await page.goto(pathToFileURL(path.join(output, `${name}.html`)).href);
      await page.evaluate(async () => { await document.fonts.ready; await Promise.all([...document.images].map(img => img.decode())); });
      // A downloaded PDF cannot resolve another document on the build machine.
      // Use local links in offline HTML and public downloads in PDFs.
      await page.evaluate(({urls, workshop}) => {
        for (const link of document.querySelectorAll('a[href]')) {
          const href = link.getAttribute('href');
          const guide = /^(TRY-IMAGES|BEST-PRACTICES|QUICKSTART)\.html(?:#|$)/.exec(href);
          if (guide) {
            link.href = workshop + guide[1] + '.pdf';
          } else if (Object.hasOwn(urls, href)) {
            link.removeAttribute('download');
            link.href = urls[href];
          } else if (!href.startsWith('#') && link.href.startsWith('file:')) {
            throw new Error(`PDF link has no portable destination: ${href}`);
          }
        }
      }, {urls: downloads, workshop});
      const bytes = await page.pdf({format: 'A4', printBackground: true, preferCSSPageSize: true,
        displayHeaderFooter: true, tagged: true, outline: true, headerTemplate: '<span></span>',
        footerTemplate: `<div style="font-family:sans-serif;font-size:8px;color:#63748a;width:100%;margin:0 17mm;display:flex;justify-content:space-between"><span>${escape(title)}</span><span class="pageNumber"></span></div>`});
      files.set(`${name}.pdf`, bytes);
      fs.writeFileSync(path.join(output, `${name}.pdf`), bytes);
      await page.close();
    }
  } finally { await browser.close(); }
  fs.writeFileSync(indexPath, index);
  fs.writeFileSync(path.join(output, 'manifest.json'), JSON.stringify({inputs, files: Object.fromEntries([...files].map(([name, bytes]) => [name, hash(bytes)]))}, null, 2) + '\n');
  console.log(`Packaged ${guides.length} guides, ${files.size} assets and the embedded article`);
}
main().catch(error => {console.error(error); process.exitCode = 1;});
