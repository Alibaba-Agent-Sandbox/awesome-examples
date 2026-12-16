// Package the pinned browser libraries and their licenses; no CDN at runtime.
const {readFileSync, writeFileSync, mkdirSync} = require('node:fs');
const {resolve} = require('node:path');
const root = resolve(__dirname, '..');
const target = resolve(root, 'shared/serving/ui/vendor');
const files = {
  'marked.js': 'marked/lib/marked.umd.js',
  'marked.LICENSE': 'marked/LICENSE',
  'purify.js': 'dompurify/dist/purify.min.js',
  'dompurify.LICENSE': 'dompurify/LICENSE',
  'dompurify.LICENSE-MPL': 'dompurify/LICENSE-MPL',
};
mkdirSync(target, {recursive: true});
for (const [name, source] of Object.entries(files)) {
  const content = readFileSync(resolve(root, 'node_modules', source));
  if (process.argv.includes('--check')) {
    if (!content.equals(readFileSync(resolve(target, name)))) throw new Error('Regenerate UI vendor asset: ' + name);
  } else writeFileSync(resolve(target, name), content);
}
console.log('Pinned Markdown libraries and licenses match.');
