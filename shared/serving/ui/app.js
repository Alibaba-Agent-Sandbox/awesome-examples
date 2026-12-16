'use strict';

const $ = id => document.getElementById(id);
const ROOT = '/v1/agents/sessions';
const state = {key: '', session: '', running: false, busy: false, poll: 0, generation: 0,
  agent: '', turns: [], spec: null, operation: null, sessions: new Map(), drafts: new Map(), pending: new Map(), inputs: []};
const pretty = value => JSON.stringify(value, null, 2);
const names = {codex: 'Codex', 'claude-code': 'Claude Code', 'qwen-code': 'Qwen Code',
  opencode: 'OpenCode', qoder: 'Qoder', antigravity: 'Antigravity'};

function node(tag, text, className) {
  const el = document.createElement(tag);
  if (text !== undefined) el.textContent = text;
  if (className) el.className = className;
  return el;
}
function notice(text, error = false) {
  $('notice').textContent = text;
  $('notice').className = 'notice' + (error ? ' error' : '');
  $('notice').hidden = !text;
}
function controls() {
  $('create-session').disabled = !state.key || state.busy;
  $('resume-open').disabled = !state.key || state.busy;
  $('session-select').disabled = !state.key || state.busy;
  $('session-select').value = state.session;
  $('send-task').disabled = !state.key || state.running || state.busy;
  $('delete-session').hidden = !state.session;
  $('delete-session').disabled = state.busy;
  $('refresh-session').disabled = !state.session || state.busy;
  $('upload').disabled = !state.key || state.running || state.busy;
  $('cancel-turn').hidden = !state.running;
  $('cancel-turn').disabled = state.busy;
  $('api-send').disabled = !state.key || state.busy;
  $('auth-open').disabled = !!state.sessions.size || state.busy;
  $('composer-hint').textContent = state.session ? 'Ctrl / ⌘ + Enter 发送' : '首条消息将创建计费 Sandbox';
  document.querySelectorAll('.file-remove').forEach(b => { b.disabled = state.busy || state.running; });
  if ($('sample-task')) $('sample-task').disabled = state.busy || state.running;
}
async function action(fn) {
  if (state.busy) return;
  state.busy = true; controls(); notice('');
  try { await fn(); }
  catch (error) { notice(error.message, true); }
  finally { state.busy = false; controls(); }
}
async function request(method, path, body, options = {}) {
  if (!(path === '/ui/config' || path === '/v1/agents/preview-domain' || path === ROOT || path.startsWith(ROOT + '/'))) {
    throw new Error('只能调用当前部署的 Agents API。');
  }
  const headers = {...options.headers, Authorization: 'Bearer ' + state.key};
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  if (options.idempotency) headers['Idempotency-Key'] = options.idempotency;
  const started = performance.now();
  let response, value;
  try {
    response = await fetch(path, {method, headers, body: body === undefined ? undefined : JSON.stringify(body),
      credentials: 'omit', cache: 'no-store', redirect: 'error', signal: AbortSignal.timeout(45000)});
    if (options.binary && response.ok) value = await response.blob();
    else {
      const raw = await response.text();
      try { value = JSON.parse(raw); } catch { value = raw; }
    }
  } catch {
    throw new Error('请求未取得响应。写入可能已生效，请先核对会话状态；不要直接重复创建。');
  }
  const status = `${response.status} · ${Math.round(performance.now() - started)} ms`;
  $('http-status').textContent = status;
  $('http-response').textContent = `${method} ${path}\n\n` + (value instanceof Blob ? `文件 · ${value.size} bytes` : pretty(value));
  if (options.reference) {
    $('api-status').textContent = status;
    $('api-response').textContent = value instanceof Blob ? `已下载 ${value.size} bytes` : pretty(value);
  }
  if (!response.ok) {
    if (value?.error?.code === 'sandbox_cleanup_pending' && value.id && !state.session) setSession(value.id, '清理待完成');
    throw new Error(`HTTP ${response.status} · ${value?.error?.code || '请求失败'}`);
  }
  return value;
}
function stopPolling() { clearTimeout(state.poll); state.poll = 0; state.generation++; }
function sessionOptions() {
  const fresh = node('option', '新对话'); fresh.value = '';
  $('session-select').replaceChildren(fresh);
  for (const [id, label] of state.sessions) {
    const option = node('option', label); option.value = id; option.title = id;
    $('session-select').append(option);
  }
  $('session-select').value = state.session;
}
function setSession(id, status = '会话已连接', inheritDraft = false) {
  state.drafts.set(state.session, {text: $('prompt').value, outputs: $('output-paths').value, files: state.pending});
  if (inheritDraft) { state.drafts.set(id, state.drafts.get(state.session)); state.drafts.delete(state.session); }
  stopPolling(); state.session = id; state.turns = []; state.running = false; state.inputs = [];
  if (id && !state.sessions.has(id)) state.sessions.set(id, `会话 ${state.sessions.size + 1}`);
  const draft = state.drafts.get(id);
  state.pending = draft?.files || new Map();
  $('prompt').value = draft?.text || ''; $('output-paths').value = draft?.outputs || '';
  $('session-id').textContent = id || '发送首条消息时自动启动 Sandbox';
  $('session-id').title = id;
  $('session-state').textContent = id ? status : '发送后自动启动';
  $('session-dot').classList.toggle('online', !!id);
  $('messages').replaceChildren($('empty-conversation').content.cloneNode(true));
  $('turn-label').textContent = '等待发送';
  $('progress').replaceChildren(node('p', '任务开始后显示工具执行进度', 'empty'));
  fileRows($('artifacts'), [], true); $('artifact-count').textContent = '0';
  renderInputs(); sessionOptions();
  controls();
}
async function connectSession(id) {
  if (id) await request('GET', `${ROOT}/${encodeURIComponent(id)}`);
  setSession(id);
  if (id) { await refresh(); if (state.running) poll(); }
}
function forgetSession(id) {
  if (id === state.session) setSession('');
  state.sessions.delete(id); state.drafts.delete(id); sessionOptions(); controls();
}
function download(blob, name) {
  const url = URL.createObjectURL(blob);
  const link = node('a'); link.href = url;
  link.download = name.split('/').pop() || 'download';
  document.body.append(link); link.click(); link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
function fileRows(container, values, downloadable) {
  container.replaceChildren();
  if (!values.length) { container.append(node('p', downloadable ? '还没有输出产物' : '还没有输入文件', 'empty')); return; }
  for (const value of values) {
    const row = node(downloadable ? 'button' : 'div', undefined, 'file-row' + (downloadable ? ' download' : ''));
    row.append(node('span', downloadable ? '↓' : '▤'));
    const text = node('span'); text.append(node('strong', value.path), node('small', `${value.size_bytes} bytes`)); row.append(text);
    if (downloadable) row.onclick = () => action(async () => {
      download(await request('GET', `${ROOT}/${encodeURIComponent(state.session)}/artifacts/${encodeURIComponent(value.id)}/content`, undefined, {binary: true}), value.path);
    });
    container.append(row);
  }
}
function renderInputs() {
  fileRows($('files'), state.inputs.filter(f => !state.pending.has(f.path.replace(/^inputs\//, ''))), false);
  if (state.pending.size) $('files').querySelector('.empty')?.remove();
  for (const file of state.pending.values()) {
    const row = node('div', undefined, 'file-row'); row.append(node('span', '▤'));
    const text = node('span'); text.append(node('strong', 'inputs/' + file.name), node('small', `${file.size} bytes · 待发送`));
    const remove = node('button', '×', 'text-button file-remove'); remove.type = 'button';
    remove.setAttribute('aria-label', '移除待发送文件 ' + file.name);
    remove.onclick = () => { state.pending.delete(file.name); renderInputs(); controls(); };
    row.append(text, remove); $('files').append(row);
  }
}
function stageFile(file) {
  if (file.size > 1024 * 1024) throw new Error('文件不能超过 1 MiB。');
  if (!/^[a-zA-Z0-9][a-zA-Z0-9._-]{0,127}$/.test(file.name)) throw new Error('文件名需由英文、数字、点、下划线或短横线组成，且以英文或数字开头。');
  const paths = new Set([...state.inputs.map(f => f.path.replace(/^inputs\//, '')), ...state.pending.keys(), file.name]);
  if (paths.size > 16) throw new Error('每个会话最多 16 个输入文件。');
  state.pending.set(file.name, file); renderInputs(); controls();
}
function renderTurns(items, turns) {
  if (!items.length && !turns.length) return;
  const messages = $('messages'); messages.replaceChildren();
  for (const item of items) {
    const message = node('div', undefined, 'message ' + (item.role === 'user' ? 'user' : 'assistant'));
    message.append(node('div', item.role === 'user' ? 'YOU' : (names[state.agent] || state.agent), 'message-label'));
    message.append(node('pre', (item.content || []).map(p => p.text || '').join('\n')));
    messages.append(message);
  }
  for (const turn of turns.filter(t => t.status !== 'completed')) {
    const el = node('div', undefined, 'message assistant');
    el.append(node('div', 'TURN · ' + turn.status, 'message-label'));
    el.append(node('pre', turn.error?.message || (turn.status === 'in_progress' ? '正在执行任务…' : '任务已停止'), turn.status === 'failed' ? 'failed' : ''));
    messages.append(el);
  }
  messages.scrollTop = messages.scrollHeight;
}
async function page(path) {
  // Recent records keep the playground bounded; the reference supports explicit pagination.
  return (await request('GET', path + '?limit=100&order=desc')).data;
}
async function refresh() {
  const id = state.session, generation = state.generation;
  if (!id) return;
  const path = `${ROOT}/${encodeURIComponent(id)}`;
  const info = await request('GET', path);
  const turns = await page(path + '/turns');
  const items = await page(path + '/items');
  const inputs = await page(path + '/files');
  const artifacts = await page(path + '/artifacts');
  const latest = turns[0];
  const events = latest ? await page(path + '/turns/' + encodeURIComponent(latest.id) + '/events') : [];
  if (id !== state.session || generation !== state.generation) return;
  state.turns = turns; state.running = turns.some(t => t.status === 'in_progress');
  $('session-state').textContent = info.status === 'running' || state.running ? '任务执行中' : '会话已连接';
  $('turn-label').textContent = latest ? latest.status.toUpperCase() : '等待发送';
  renderTurns(items.reverse(), [...turns].reverse());
  state.inputs = inputs; renderInputs(); fileRows($('artifacts'), artifacts, true);
  $('artifact-count').textContent = String(artifacts.length);
  $('progress').replaceChildren();
  if (!events.length) $('progress').append(node('p', state.running ? '等待工具执行事件…' : '任务开始后显示工具执行进度', 'empty'));
  for (const event of events.reverse()) {
    // Some native agents emit tool starts without a matching completion event.
    const label = event.status === 'running' && !state.running ? '已调用' : event.status;
    const item = node('div', event.name, 'progress-item'); item.append(node('span', label)); $('progress').append(item);
  }
  controls();
}
function poll() {
  stopPolling();
  const generation = state.generation, end = Date.now() + 240000;
  async function tick() {
    if (generation !== state.generation || !state.session || document.hidden) return;
    if (state.busy) { state.poll = setTimeout(tick, 1500); return; }
    try {
      await refresh();
      if (generation !== state.generation) return;
      if (state.running && Date.now() < end) state.poll = setTimeout(tick, 2000);
      else if (state.running) notice('自动刷新已暂停。任务状态请点击「刷新」核对；停止等待不代表任务已经停止。');
    } catch (e) { notice(e.message + ' 自动刷新已暂停，可手动刷新或释放会话。', true); }
  }
  state.poll = setTimeout(tick, 1200);
}
async function confirmed(title, message) {
  const dialog = $('confirm-dialog');
  $('confirm-title').textContent = title; $('confirm-message').textContent = message;
  dialog.returnValue = ''; dialog.showModal();
  return await new Promise(resolve => dialog.addEventListener('close', () => resolve(dialog.returnValue === 'confirm'), {once: true}));
}
async function upload(file) {
  const bytes = new Uint8Array(await file.arrayBuffer());
  let binary = ''; for (const byte of bytes) binary += String.fromCharCode(byte);
  const result = await request('POST', `${ROOT}/${encodeURIComponent(state.session)}/files`, {path: file.name, content_base64: btoa(binary)});
  state.inputs = [...state.inputs.filter(f => f.path !== 'inputs/' + file.name), result];
  state.pending.delete(file.name); renderInputs();
}

$('origin-label').textContent = location.host;
$('auth-open').onclick = () => $('auth-dialog').showModal();
document.querySelectorAll('[data-close]').forEach(b => b.onclick = () => $(b.dataset.close).close());
$('auth-dialog').addEventListener('close', () => { $('api-key').value = ''; });
$('auth-form').onsubmit = async e => {
  e.preventDefault(); $('auth-error').textContent = '';
  const previous = state.key; state.key = $('api-key').value.trim(); $('api-key').value = '';
  try {
    const config = await request('GET', '/ui/config'); state.agent = config.agent;
    $('agent-name').textContent = names[config.agent] || config.agent; $('model-name').textContent = config.model;
    $('connection-label').textContent = '已连接'; $('connection-dot').classList.add('online');
    $('auth-open').textContent = '更换密钥'; $('auth-dialog').close(); controls(); notice(''); $('prompt').focus();
  } catch (error) { state.key = previous; $('auth-error').textContent = error.message; controls(); }
};
$('create-session').onclick = () => action(async () => {
  if (state.session) setSession('');
  showInspector(false); $('prompt').focus();
});
$('session-select').onchange = e => { const id = e.target.value; action(() => connectSession(id)); };
$('resume-open').onclick = () => $('resume-dialog').showModal();
$('resume-form').onsubmit = e => { e.preventDefault(); action(async () => {
  const id = $('resume-id').value.trim();
  await connectSession(id); $('resume-dialog').close();
}); };
$('delete-session').onclick = () => action(async () => {
  if (!await confirmed('释放这个会话？', '实例、会话历史、输入文件和产物将一起删除。请先下载需要保留的文件。')) return;
  stopPolling();
  const id = state.session;
  await request('DELETE', `${ROOT}/${encodeURIComponent(id)}`);
  forgetSession(id);
  notice('会话已释放。');
});
$('refresh-session').onclick = () => action(async () => { await refresh(); if (state.running) poll(); });
$('upload').onchange = e => action(async () => {
  const file = e.target.files[0]; e.target.value = ''; if (!file) return;
  stageFile(file);
});
$('messages').onclick = e => { if (e.target.closest('#sample-task')) action(async () => {
  $('prompt').value = '读取 inputs/sales.csv，用 Python 计算 units 的合计。写入 outputs/summary.json（total 和 days 两个整数字段）、outputs/report.md（说明合计），以及 outputs/chart.svg（含合计文字的柱状图）。实际执行计算并保存文件。';
  $('output-paths').value = 'summary.json, report.md, chart.svg';
  stageFile(new File(['day,units\n1,12\n2,19\n3,7\n'], 'sales.csv'));
  $('prompt').focus();
}); };
$('prompt-form').onsubmit = e => { e.preventDefault(); action(async () => {
  if (!state.key || state.running) return;
  const text = $('prompt').value.trim(); if (!text) throw new Error('请输入任务。');
  if (new TextEncoder().encode(text).length > 16000) throw new Error('任务内容不能超过 16000 个 UTF-8 字节。');
  const outputs = $('output-paths').value.split(',').map(s => s.trim()).filter(Boolean);
  if (outputs.length > 8 || new Set(outputs).size !== outputs.length || outputs.some(n => !/^[a-zA-Z0-9][a-zA-Z0-9._-]{0,127}$/.test(n))) throw new Error('产物需填写最多 8 个不重复文件名，以逗号分隔，不包含目录。');
  const event = {type: 'agent.session.input.message', input: [{role: 'user', content: [{type: 'input_text', text}]}]};
  if (outputs.length) event.output_paths = outputs;
  if (!state.session) {
    $('session-state').textContent = '正在启动 Sandbox…';
    try {
      const result = await request('POST', ROOT, {metadata: {source: 'playground'}});
      setSession(result.id, '会话已连接', true);
      state.sessions.set(result.id, text.slice(0, 28)); sessionOptions();
    } finally {
      if (!state.session) $('session-state').textContent = '发送后自动启动';
    }
  }
  for (const file of [...state.pending.values()]) await upload(file);
  await request('POST', `${ROOT}/${encodeURIComponent(state.session)}/events`, {events: [event]}, {idempotency: Array.from(crypto.getRandomValues(new Uint8Array(16)), b => b.toString(16).padStart(2, '0')).join('')});
  $('prompt').value = ''; state.running = true; await refresh(); poll();
}); };
function showInspector(open) {
  $('playground-view').classList.toggle('inspect-open', open);
  $('inspector-toggle').setAttribute('aria-expanded', String(open));
  $('inspector-toggle').textContent = open ? '返回对话' : '文件与进度';
}
$('inspector-toggle').onclick = () => showInspector($('inspector-toggle').getAttribute('aria-expanded') !== 'true');
$('prompt').onkeydown = e => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey) && !$('send-task').disabled) { e.preventDefault(); $('prompt-form').requestSubmit(); } };
$('cancel-turn').onclick = () => action(async () => {
  await request('POST', `${ROOT}/${encodeURIComponent(state.session)}/events`, {events: [{type: 'agent.session.input.cancel'}]}, {idempotency: Array.from(crypto.getRandomValues(new Uint8Array(16)), b => b.toString(16).padStart(2, '0')).join('')});
  await refresh(); if (state.running) poll();
});
for (const name of ['playground', 'docs']) $('nav-' + name).onclick = () => {
  for (const other of ['playground', 'docs']) {
    $(other + '-view').hidden = other !== name; $('nav-' + other).classList.toggle('selected', other === name);
    if (other === name) $('nav-' + other).setAttribute('aria-current', 'page'); else $('nav-' + other).removeAttribute('aria-current');
  }
};
document.addEventListener('visibilitychange', () => { if (document.hidden) stopPolling(); });
window.addEventListener('pagehide', stopPolling);
window.addEventListener('beforeunload', e => { if (state.sessions.size) { e.preventDefault(); e.returnValue = ''; } });

// Render the bundled contract with text nodes only: agent output and schemas never become HTML.
function resolve(value) {
  if (!value?.$ref) return value;
  return value.$ref.slice(2).split('/').reduce((p, k) => p[k.replaceAll('~1', '/').replaceAll('~0', '~')], state.spec);
}
function expand(value, seen = new Set()) {
  if (Array.isArray(value)) return value.map(v => expand(v, seen));
  if (!value || typeof value !== 'object') return value;
  if (value.$ref) {
    if (seen.has(value.$ref)) return value;
    return expand(resolve(value), new Set([...seen, value.$ref]));
  }
  return Object.fromEntries(Object.entries(value).map(([k, v]) => [k, expand(v, seen)]));
}
function schemaDetails(title, value) {
  const details = node('details'); details.append(node('summary', title), node('pre', pretty(expand(value)))); return details;
}
function selectOperation(op, button) {
  state.operation = op;
  document.querySelectorAll('.operation-button').forEach(b => b.classList.toggle('selected', b === button));
  const info = $('operation-description'); info.replaceChildren();
  info.append(node('span', op.method.toUpperCase(), 'method ' + op.method), node('code', op.path, 'route-path'), node('h2', op.data.summary), node('p', op.data.description));
  const body = resolve(op.data.requestBody)?.content?.['application/json'];
  if (body) info.append(schemaDetails('请求字段与嵌套类型', body.schema));
  info.append(schemaDetails('成功与错误响应结构', op.data.responses));
  const params = [...(state.spec.paths[op.path].parameters || []), ...(op.data.parameters || [])].map(resolve);
  $('api-parameters').replaceChildren();
  for (const param of params) {
    const label = node('label', `${param.name} · ${param.in} · ${param.required ? '必填' : '非必填'}`);
    const input = node('input'); input.dataset.name = param.name; input.dataset.in = param.in;
    input.id = 'param-' + param.in + '-' + param.name; label.htmlFor = input.id;
    input.required = param.required || false; input.value = param.name === 'session_id' ? state.session : '';
    const schema = resolve(param.schema); input.placeholder = schema?.default !== undefined ? String(schema.default) : (schema?.type || '');
    $('api-parameters').append(label, input, node('div', param.description || '', 'parameter-hint'));
  }
  $('api-body').hidden = $('api-body-label').hidden = !body;
  $('api-body').value = body ? pretty(body.example || Object.values(body.examples || {})[0]?.value || {}) : '';
  $('api-response').textContent = '尚未发送请求'; $('api-status').textContent = '';
}
function referenceRequest() {
  const op = state.operation; let path = op.path; const query = new URLSearchParams(); let idempotency; const headers = {};
  for (const input of $('api-parameters').querySelectorAll('input')) {
    const value = input.value.trim(), name = input.dataset.name;
    if (input.dataset.in === 'path') {
      if (!value || value === '.' || value === '..') throw new Error('请填写有效的路径参数。');
      path = path.replace('{' + name + '}', encodeURIComponent(value));
    } else if (input.dataset.in === 'query' && value) query.set(name, value);
    else if (input.dataset.in === 'header' && name.toLowerCase() === 'idempotency-key' && value) idempotency = value;
    else if (input.dataset.in === 'header' && value) headers[name] = value;
  }
  if (query.size) path += '?' + query;
  let body;
  if (!$('api-body').hidden && $('api-body').value.trim()) {
    try { body = JSON.parse($('api-body').value); } catch { throw new Error('请求 JSON 格式不正确。'); }
  }
  return {method: op.method.toUpperCase(), path, body, idempotency, headers};
}
$('api-form').onsubmit = e => { e.preventDefault(); action(async () => {
  const r = referenceRequest();
  if (r.method !== 'GET' && !await confirmed('发送 ' + r.method + ' 请求？', '这会对当前部署执行实际写操作。删除会话会释放实例；新建会话会创建计费实例。')) return;
  const binary = r.path.split('?')[0].endsWith('/content') || r.path.split('?')[0].endsWith('/result.md');
  const result = await request(r.method, r.path, r.body, {headers: r.headers, idempotency: r.idempotency, reference: true, binary});
  if (binary) download(result, 'artifact');
  if (r.method === 'POST' && r.path === ROOT) {
    setSession(result.id);
    notice('已创建会话：' + result.id + '。请保留 ID，下载结果后释放。');
  }
  if (r.method === 'DELETE' && result?.deleted && state.sessions.has(result.id)) forgetSession(result.id);
}); };
$('copy-curl').onclick = () => action(async () => {
  const r = referenceRequest(), quote = text => "'" + text.replaceAll("'", "'\\''") + "'";
  let curl = `curl -X ${r.method} ${quote(location.origin + r.path)} \\\n  -H "Authorization: Bearer \${AGENTS_API_KEY}"`;
  if (r.idempotency) curl += ` \\\n  -H ${quote('Idempotency-Key: ' + r.idempotency)}`;
  for (const [name, value] of Object.entries(r.headers)) curl += ' -H ' + quote(name + ': ' + value);
  if (r.body !== undefined) curl += ` \\\n  -H 'Content-Type: application/json' \\\n  --data ${quote(JSON.stringify(r.body))}`;
  try { await navigator.clipboard.writeText(curl); notice('已复制 cURL。密钥使用环境变量占位。'); }
  catch { $('api-response').textContent = curl; notice('浏览器未允许复制，请从响应区复制 cURL。'); }
});
async function loadReference() {
  const response = await fetch('/ui/openapi.json', {cache: 'no-store', credentials: 'omit', redirect: 'error'});
  if (!response.ok) throw new Error('API 文档加载失败。');
  state.spec = await response.json(); let first;
  for (const [path, item] of Object.entries(state.spec.paths)) for (const method of ['get', 'post', 'delete', 'put', 'patch']) {
    if (!item[method]) continue;
    const op = {path, method, data: item[method]}, button = node('button', undefined, 'operation-button');
    button.append(node('span', method.toUpperCase(), 'method ' + method), node('span', op.data.summary));
    button.onclick = () => selectOperation(op, button); $('operations').append(button); if (!first) first = button;
  }
  first?.click();
}
setSession(''); loadReference().catch(e => notice(e.message, true));
