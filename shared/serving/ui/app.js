'use strict';

const $ = id => document.getElementById(id);
const ROOT = '/v1/agents/sessions';
const workshop = window.workshopTransport;
const state = {session: '', running: false, busy: false, poll: 0, generation: 0,
  agent: '', turns: [], items: [], events: [], latest: null, unavailable: false, needsSync: false, lastChecked: 0, pollMessage: '', observation: null,
  history: [], historyTotal: 0, selectedRequest: null, submissions: new Map(),
  spec: null, operation: null, sessions: new Map(), drafts: new Map(), pending: new Map(), inputs: []};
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
  const disabled = state.busy || !!(workshop && !state.agent);
  $('create-session').disabled = disabled;
  $('resume-open').disabled = disabled;
  $('session-select').disabled = disabled;
  $('session-select').value = state.session;
  $('send-task').disabled = state.running || disabled || state.unavailable;
  $('delete-session').hidden = !state.session;
  $('delete-session').disabled = state.busy;
  $('refresh-session').disabled = !state.session || state.busy;
  $('upload').disabled = state.running || disabled;
  $('cancel-turn').hidden = !state.running;
  $('cancel-turn').disabled = state.busy;
  $('api-send').disabled = disabled;
  $('composer-hint').textContent = state.session ? 'Ctrl / ⌘ + Enter 发送' : '首条消息将创建计费 Sandbox';
  document.querySelectorAll('.file-remove').forEach(b => { b.disabled = state.busy || state.running; });
  if ($('sample-task')) $('sample-task').disabled = disabled || state.running;
  if (workshop) {
    $('copy-curl').disabled = disabled;
    document.querySelectorAll('[data-example]').forEach(button => { button.disabled = disabled; });
  }
}
async function action(fn) {
  if (state.busy || (workshop && !state.agent)) return;
  state.busy = true; controls(); notice('');
  try { await fn(); }
  catch (error) { notice(error.message, true); }
  finally { state.busy = false; controls(); }
}
const localTime = value => new Date(value).toLocaleTimeString('zh-CN', {hour12: false});
function captured(value) {
  const text = typeof value === 'string' ? value : pretty(value);
  return text === undefined ? '无' : text.slice(0, 32000) + (text.length > 32000 ? '\n…内容超过 32000 字符，已截断。' : '');
}
function requestRows() {
  $('request-count').textContent = String(state.historyTotal);
  if (!$('http-drawer').open) return;
  const list = $('request-list'); list.replaceChildren();
  if (!state.history.length) list.append(node('p', '还没有 API 请求', 'empty'));
  for (const record of [...state.history].reverse()) {
    const row = node('button', undefined, 'request-row' + (state.selectedRequest === record ? ' selected' : ''));
    row.append(node('small', `${localTime(record.at)} · ${record.status ?? '请求中'} · ${record.duration == null ? '等待响应' : record.duration + ' ms'}`));
    row.append(node('strong', record.method + ' ' + record.path)); row.title = record.path;
    row.onclick = () => { state.selectedRequest = record; requestRows(); requestDetail(); };
    list.append(row);
  }
}
function requestDetail() {
  const record = state.selectedRequest; if (!record) return;
  const detail = $('request-detail'); detail.replaceChildren();
  detail.append(node('h3', record.method + ' ' + record.path));
  detail.append(node('p', `${new Date(record.at).toLocaleString('zh-CN', {hour12: false})} · ${record.status ?? '请求中'} · ${record.duration == null ? '等待响应' : record.duration + ' ms'}`));
  const fields = workshop ? workshop.details(record) : [];
  fields.push(['Request ID', record.requestId], [workshop ? '目标 FC Request ID' : 'FC Request ID', record.fcRequestId]);
  for (const [label, value] of fields) {
    detail.append(node('strong', label), node('code', value || '未返回'));
  }
  for (const [label, value] of [['查询参数', record.query], ['请求头', record.requestHeaders],
    ['请求参数', record.body], ['响应头', record.responseHeaders], ['响应参数', record.response]]) {
    const section = node('details'); section.open = true;
    section.append(node('summary', label), node('pre', typeof value === 'string' ? value : captured(value)));
    detail.append(section);
  }
}
function openRequest(record) {
  state.selectedRequest = record || state.selectedRequest || state.history.at(-1);
  if (!$('http-drawer').open) $('http-drawer').showModal();
  requestRows(); requestDetail();
}
function finishRequest(record, response, value) {
  record.duration = Math.round(performance.now() - record.started);
  record.status = response ? response.status : '网络错误';
  record.responseHeaders = {};
  for (const name of ['content-type', 'x-request-id', 'x-fc-request-id']) {
    const value = response?.headers.get(name); if (value) record.responseHeaders[name] = value;
  }
  record.requestId = response?.headers.get('x-request-id');
  record.fcRequestId = response?.headers.get('x-fc-request-id');
  record.response = captured(value instanceof Blob ? {content_type: value.type, size_bytes: value.size} : value);
  if (record.method === 'POST' && record.path.endsWith('/events') && value?.object === 'agent.session.turn') {
    state.submissions.set(value.id, record);
  }
  requestRows(); if ($('http-drawer').open && state.selectedRequest === record) requestDetail();
}
async function request(method, path, body, options = {}) {
  if (!(path === '/ui/config' || path === '/v1/agents/preview-domain' || path === ROOT || path.startsWith(ROOT + '/'))) {
    throw new Error('只能调用当前部署的 Agents API。');
  }
  if (method === 'DELETE' && state.session && path === ROOT + '/' + encodeURIComponent(state.session)) {
    // A late collection read can race deletion and report a misleading Sandbox error.
    stopPolling();
    await Promise.allSettled(activeReads);
  }
  const headers = {...options.headers};
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  if (options.idempotency) headers['Idempotency-Key'] = options.idempotency;
  const record = {method, path, at: Date.now(), started: performance.now(), requestHeaders: {...headers},
    query: [...new URL(path, location.origin).searchParams], body: captured(body)};
  state.history.push(record); state.historyTotal++;
  if (state.history.length > 500) state.history.shift();
  requestRows();
  let response, value;
  try {
    const creating = workshop && path === ROOT && method === 'POST';
    const init = {method, headers, body: body === undefined ? undefined : JSON.stringify(body),
      credentials: 'omit', cache: 'no-store', redirect: 'error', signal: AbortSignal.timeout(creating ? 100000 : 45000)};
    response = workshop ? await workshop.send(record, init) : await fetch(path, init);
    if (options.binary && response.ok) value = await response.blob();
    else {
      const raw = await response.text();
      try { value = JSON.parse(raw); } catch { value = raw; }
    }
  } catch {
    const error = method === 'GET' ? '状态查询未取得响应，请重新查询。' : '请求未取得响应。写入可能已生效，请先核对会话状态；不要直接重复创建。';
    finishRequest(record, response, {error}); throw new Error(error);
  }
  finishRequest(record, response, value);
  const status = `${response.status} · ${record.duration} ms`;
  if (options.reference) {
    $('api-status').textContent = status;
    $('api-response').textContent = value instanceof Blob ? `已下载 ${value.size} bytes` : pretty(value);
  }
  if (!response.ok) {
    if (value?.error?.code === 'sandbox_cleanup_pending' && value.id && !state.session) setSession(value.id, '清理待完成');
    const reason = value?.error?.code || '请求失败';
    const error = new Error(workshop ? workshop.failure(record, reason) : `HTTP ${response.status} · ${reason}`);
    error.status = response.status; throw error;
  }
  return value;
}
function stopPolling(message = '') { clearTimeout(state.poll); state.poll = 0; state.generation++; state.pollMessage = message; }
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
  stopPolling(); state.session = id; state.turns = []; state.items = []; state.events = []; state.latest = null; state.needsSync = false;
  state.lastChecked = 0; state.observation = null; state.unavailable = false; state.running = false; state.inputs = [];
  if (id && !state.sessions.has(id)) state.sessions.set(id, `会话 ${state.sessions.size + 1}`);
  const draft = state.drafts.get(id);
  state.pending = draft?.files || new Map();
  $('prompt').value = draft?.text || ''; $('output-paths').value = draft?.outputs || '';
  $('session-id').textContent = id || '发送首条消息时自动启动 Sandbox';
  $('session-id').title = id;
  $('session-id').hidden = !id;
  $('session-state').textContent = id ? status : '发送后自动启动';
  $('session-dot').classList.toggle('online', !!id);
  $('messages').replaceChildren($('empty-conversation').content.cloneNode(true));
  delete $('messages').dataset.content;
  $('turn-label').textContent = '等待发送';
  $('progress').replaceChildren(node('p', '任务开始后显示工具执行进度', 'empty'));
  $('progress-summary').replaceChildren();
  fileRows($('artifacts'), [], true); $('artifact-count').textContent = '0';
  renderInputs(); sessionOptions();
  controls();
}
async function connectSession(id) {
  if (id) await request('GET', `${ROOT}/${encodeURIComponent(id)}`);
  setSession(id);
  if (id) await syncSession();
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
function markdown(text) {
  const content = node('div', undefined, 'markdown');
  // Treat raw HTML as literal text. Only sanitized Markdown structures reach the DOM.
  const renderer = new marked.Renderer();
  renderer.html = ({text}) => text.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;');
  renderer.image = ({text}) => text.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;');
  const fragment = DOMPurify.sanitize(marked.parse(text || '', {renderer, gfm: true}), {
    RETURN_DOM_FRAGMENT: true,
    ALLOWED_TAGS: ['p', 'br', 'strong', 'em', 'del', 'blockquote', 'ul', 'ol', 'li', 'pre', 'code',
      'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'hr', 'table', 'thead', 'tbody', 'tr', 'th', 'td', 'a'],
    ALLOWED_ATTR: ['href', 'title', 'start'], ALLOW_DATA_ATTR: false, ALLOW_ARIA_ATTR: false,
  });
  for (const link of fragment.querySelectorAll('a')) {
    const href = link.getAttribute('href') || '';
    if (!/^https?:\/\//i.test(href)) link.removeAttribute('href');
    else { link.target = '_blank'; link.rel = 'noopener noreferrer'; }
  }
  for (const table of fragment.querySelectorAll('table')) {
    const scroll = node('div', undefined, 'table-scroll'); table.replaceWith(scroll); scroll.append(table);
  }
  content.append(fragment); return content;
}
function renderTurns(items, turns) {
  if (!items.length && !turns.length) return;
  const messages = $('messages');
  const scrollTop = messages.scrollTop;
  const follow = messages.scrollHeight - messages.scrollTop - messages.clientHeight < 80;
  const signature = pretty([items, turns, state.unavailable, state.events]);
  if (messages.dataset.content === signature) return;
  messages.dataset.content = signature; messages.replaceChildren();
  function appendMessage(item) {
    const message = node('div', undefined, 'message ' + (item.role === 'user' ? 'user' : 'assistant'));
    message.append(node('div', item.role === 'user' ? 'YOU' : (names[state.agent] || state.agent), 'message-label'));
    message.append(markdown((item.content || []).map(p => p.text || '').join('\n')));
    messages.append(message);
  }
  for (const item of items.filter(item => !turns.some(turn => turn.id === item.turn_id))) appendMessage(item);
  for (const turn of turns) {
    const matching = items.filter(item => item.turn_id === turn.id);
    matching.forEach(appendMessage);
    // Turn outcomes remain visible even if fetching the saved item list fails.
    if (turn.status === 'completed') {
      if (turn.output_text && !matching.some(item => item.role === 'assistant')) {
        const el = node('div', undefined, 'message assistant');
        el.append(node('div', names[state.agent] || state.agent, 'message-label'), markdown(turn.output_text));
        messages.append(el);
      }
      continue;
    }
    const el = node('div', undefined, 'message assistant');
    const unavailable = state.unavailable && turn.status === 'in_progress';
    el.append(node('div', unavailable ? '状态不可用' : {in_progress: '执行中', failed: '执行失败', cancelled: '已取消'}[turn.status] || turn.status, 'message-label'));
    const recent = turn.id === state.latest?.id ? state.events[0] : null;
    const activity = recent ? `${recent.name} · ${recent.status} · ${localTime(recent.created_at * 1000)}` : '等待 Agent 响应…';
    el.append(node('p', unavailable ? '会话已不可用，无法取得最终结果。可新建对话。' : turn.error?.message || (turn.status === 'in_progress' ? activity : '任务已停止'), turn.status === 'failed' || unavailable ? 'failed' : 'task-activity'));
    if (workshop && turn.error?.message === 'incomplete_native_result') {
      el.append(node('p', 'Qoder 未返回完整结果。请在活动页「环境变量」中重新查询模型，核对函数的 QODER_PAT 和 MODEL_NAME。'));
    }
    if (turn.status === 'in_progress' && !unavailable) el.append(node('small', '持续获取执行进度，完成后自动显示完整回复。', 'task-hint'));
    messages.append(el);
  }
  messages.scrollTop = follow ? messages.scrollHeight : scrollTop;
}
async function page(path) {
  // Recent records keep the playground bounded; the reference supports explicit pagination.
  return (await request('GET', path + '?limit=100&order=desc')).data;
}
function progressSummary() {
  const container = $('progress-summary'), turn = state.latest;
  container.replaceChildren(); if (!turn) return;
  const start = (turn.started_at || turn.created_at) * 1000;
  const end = turn.completed_at ? turn.completed_at * 1000 : state.unavailable ? state.lastChecked : Date.now();
  container.append(node('p', `开始 ${localTime(start)} · ${turn.completed_at ? '耗时' : '已等待'} ${Math.max(0, Math.floor((end - start) / 1000))} 秒`, 'turn-duration'));
  if (turn.completed_at) container.append(node('p', `结束 ${localTime(end)} · ${turn.status}`));
  container.append(node('code', 'Turn ID: ' + turn.id));
  container.append(node('p', `最近查询 ${state.lastChecked ? localTime(state.lastChecked) : '尚未完成'} · ${state.pollMessage || (state.running ? '查询中' : '已取得结果')}`));
  for (const [label, record] of [['提交', state.submissions.get(turn.id)], ['状态查询', state.observation]]) {
    if (!record) continue;
    const link = node('button', `${label} Request ID: ${record.requestId || record.fcRequestId || '未返回'}`, 'text-button');
    link.onclick = () => openRequest(record); container.append(link);
  }
}
const activeReads = new Set();
async function refresh() {
  const read = refreshSession();
  activeReads.add(read);
  try { await read; } finally { activeReads.delete(read); }
}
async function refreshSession() {
  const id = state.session, generation = state.generation;
  if (!id) return;
  const current = () => id === state.session && generation === state.generation;
  state.needsSync = true;
  const path = `${ROOT}/${encodeURIComponent(id)}`;
  let info;
  try { info = await request('GET', path); }
  catch (error) {
    if (error.status === 404 && id === state.session && generation === state.generation) {
      state.unavailable = true; state.running = false; state.needsSync = false; state.pollMessage = '会话查询返回 404';
      state.observation = [...state.history].reverse().find(r => r.path === path);
      $('session-state').textContent = '会话不可用'; $('turn-label').textContent = '状态不可用';
      renderTurns(state.items, [...state.turns].reverse()); progressSummary(); controls();
    }
    throw error;
  }
  if (!current()) return;
  const turns = await page(path + '/turns');
  if (!current()) return;
  const latest = turns[0];
  if (latest?.id !== state.latest?.id) { $('progress').replaceChildren(); state.events = []; }
  state.latest = latest; state.lastChecked = Date.now(); state.unavailable = false;
  state.observation = [...state.history].reverse().find(r => r.path === path + '/turns?limit=100&order=desc');
  state.turns = turns; state.running = info.status === 'in_progress' || turns.some(t => t.status === 'in_progress');
  $('session-state').textContent = info.status === 'in_progress' || state.running ? '任务执行中' : '会话已连接';
  $('turn-label').textContent = latest ? latest.status.toUpperCase() : '等待发送';
  renderTurns(state.items, [...turns].reverse()); progressSummary(); controls();
  // Render independent collections as they arrive. A failed file read must not block replies/events.
  const results = await Promise.allSettled([
    page(path + '/items').then(items => { if (current()) { state.items = items.reverse(); renderTurns(state.items, [...turns].reverse()); } }),
    page(path + '/files').then(inputs => { if (current()) { state.inputs = inputs; renderInputs(); } }),
    page(path + '/artifacts').then(artifacts => { if (current()) {
      fileRows($('artifacts'), artifacts, true); $('artifact-count').textContent = String(artifacts.length);
    } }),
    (latest ? page(path + '/turns/' + encodeURIComponent(latest.id) + '/events') : Promise.resolve([]))
      .then(events => { if (current()) { state.events = events; renderProgress(); renderTurns(state.items, [...turns].reverse()); } }),
  ]);
  if (!current()) return;
  controls();
  const failure = results.find(result => result.status === 'rejected');
  if (failure) throw failure.reason;
  state.needsSync = false;
}
function renderProgress() {
  $('progress').replaceChildren();
  if (!state.events.length) $('progress').append(node('p', state.running ? '等待工具执行事件…' : '任务开始后显示工具执行进度', 'empty'));
  for (const event of [...state.events].reverse()) {
    // Some native agents emit tool starts without a matching completion event.
    const label = event.status === 'running' && !state.running ? '已调用' : event.status;
    const item = node('div', event.name, 'progress-item');
    item.append(node('span', `${localTime(event.created_at * 1000)} · ${event.type} · ${label}`));
    item.append(node('code', 'Event ID: ' + event.id)); $('progress').append(item);
  }
}
function retryable(error) { return !error.status || error.status >= 500 || [408, 429].includes(error.status); }
async function syncSession() {
  stopPolling();
  const generation = state.generation;
  try { await refresh(); }
  catch (error) {
    if (generation !== state.generation) return;
    if (!retryable(error) || state.unavailable) { state.needsSync = false; throw error; }
    state.pollMessage = '查询暂时失败，正在自动重试'; progressSummary();
  }
  finally { if (generation === state.generation && (state.running || state.needsSync) && !state.unavailable) poll(); }
}
function poll(delay = 1200) {
  stopPolling();
  state.pollMessage = '自动查询中'; progressSummary();
  const generation = state.generation;
  let failures = 0;
  async function tick() {
    if (generation !== state.generation || !state.session) return;
    state.poll = 0;
    if (state.busy) { state.poll = setTimeout(tick, 1500); return; }
    try {
      await refresh();
      if (generation !== state.generation) return;
      failures = 0;
      if (state.running || state.needsSync) {
        state.pollMessage = '自动查询中'; state.poll = setTimeout(tick, document.hidden ? 5000 : 2000);
      }
      else {
        state.pollMessage = '已取得完整结果';
      }
      progressSummary();
    } catch (e) {
      if (generation !== state.generation) return;
      if (retryable(e) && !state.unavailable) {
        const wait = Math.min(10000, 2000 * 2 ** Math.min(failures++, 3));
        state.pollMessage = `${e.message} · ${wait / 1000} 秒后自动重试`;
        state.poll = setTimeout(tick, wait);
      } else {
        state.needsSync = false;
        state.pollMessage = '查询被拒绝，请检查会话后刷新';
        notice(e.message + ' 已保留最后一次取得的结果。', true);
      }
      progressSummary();
    }
  }
  state.poll = setTimeout(tick, delay);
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

$('http-open').onclick = () => openRequest();
document.querySelectorAll('[data-close]').forEach(b => b.onclick = () => $(b.dataset.close).close());
async function loadConfig() {
  try {
    const config = await request('GET', '/ui/config');
    if (workshop && config?.agent !== 'qoder') throw new Error('该地址没有返回 Qoder 配置。');
    state.agent = config.agent;
    $('agent-name').textContent = names[config.agent] || config.agent;
    $('connection-label').textContent = workshop ? workshop.label : '已连接';
    $('connection-dot').classList.add('online');
  } catch (error) {
    $('connection-label').textContent = '连接失败';
    $('agent-name').textContent = '未连接';
    notice(error.message + (workshop ? ' 请返回活动页核对触发器地址、无需认证和 AGENTS_API_UI_ENABLED=true。' : ''), true);
  } finally { controls(); }
}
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
  const id = state.session;
  await request('DELETE', `${ROOT}/${encodeURIComponent(id)}`);
  forgetSession(id);
  notice('会话已释放。');
});
$('refresh-session').onclick = () => action(syncSession);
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
  if (state.running || state.unavailable) return;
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
  stopPolling();
  const turn = await request('POST', `${ROOT}/${encodeURIComponent(state.session)}/events`, {events: [event]}, {idempotency: Array.from(crypto.getRandomValues(new Uint8Array(16)), b => b.toString(16).padStart(2, '0')).join('')});
  state.latest = turn; state.turns = [turn, ...state.turns]; state.events = [];
  $('prompt').value = ''; state.running = true;
  renderTurns(state.items, [...state.turns].reverse()); progressSummary();
  await syncSession();
}); };
function showInspector(open) {
  $('playground-view').classList.toggle('inspect-open', open);
  $('inspector-toggle').setAttribute('aria-expanded', String(open));
  $('inspector-toggle').textContent = open ? '返回对话' : '文件与进度';
}
$('inspector-toggle').onclick = () => showInspector($('inspector-toggle').getAttribute('aria-expanded') !== 'true');
$('inspector-back').onclick = () => showInspector(false);
$('prompt').onkeydown = e => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey) && !$('send-task').disabled) { e.preventDefault(); $('prompt-form').requestSubmit(); } };
$('cancel-turn').onclick = () => action(async () => {
  await request('POST', `${ROOT}/${encodeURIComponent(state.session)}/events`, {events: [{type: 'agent.session.input.cancel'}]}, {idempotency: Array.from(crypto.getRandomValues(new Uint8Array(16)), b => b.toString(16).padStart(2, '0')).join('')});
  await syncSession();
});
function showView(name) {
  for (const other of ['playground', 'docs', 'guide']) {
    $(other + '-view').hidden = other !== name; $('nav-' + other).classList.toggle('selected', other === name);
    if (other === name) $('nav-' + other).setAttribute('aria-current', 'page'); else $('nav-' + other).removeAttribute('aria-current');
  }
}
for (const name of ['playground', 'docs', 'guide']) $('nav-' + name).onclick = () => showView(name);
$('guide-reference').onclick = () => showView('docs');
const examples = {
  sales: {file: 'sales.csv', data: 'day,units\n1,12\n2,19\n3,7\n', outputs: 'summary.json, report.md, chart.svg',
    text: '读取 inputs/sales.csv，用 Python 计算 units 的合计。写入 outputs/summary.json（total 和 days 两个整数字段）、outputs/report.md（说明合计），以及 outputs/chart.svg（含合计文字的柱状图）。实际执行计算并保存文件，最终回复用 Markdown 表格展示结果。'},
  brief: {file: 'notes.txt', data: '周会记录\n林：周五前完成数据导入接口。\n周：下周一提交体验报告。\n待确认：文件大小限制，由林在周三前给出建议。\n', outputs: 'actions.json, brief.md',
    text: '读取 inputs/notes.txt，整理事项、负责人、截止时间和待确认问题。不要补写未给出的事实。输出 outputs/actions.json 和 outputs/brief.md；最终回复用 Markdown 表格列出事项，并引用原文作为依据。'},
  code: {file: 'prices.csv', data: 'item,price,quantity\nnotebook,12,2\npen,3,4\n', outputs: 'calculate.py, test-report.md, total.json',
    text: '编写 outputs/calculate.py，用 Python 标准库读取 inputs/prices.csv，以 Decimal 计算各项金额与总计。实际运行脚本，并检查总计等于 36；写出 outputs/total.json 和包含实际测试结果的 outputs/test-report.md。最终用 Markdown 说明用法、计算结果和测试结果。'},
};
document.querySelectorAll('[data-example]').forEach(button => { button.onclick = () => action(async () => {
  const example = examples[button.dataset.example];
  setSession(''); state.pending = new Map();
  $('prompt').value = example.text; $('output-paths').value = example.outputs;
  stageFile(new File([example.data], example.file)); showView('playground'); showInspector(false); $('prompt').focus();
}); });
document.addEventListener('visibilitychange', () => {
  if (!document.hidden && state.session && (state.running || state.needsSync)) poll(0);
});
window.addEventListener('pagehide', () => stopPolling('页面已离开'));
window.addEventListener('pageshow', () => { if (state.session && (state.running || state.needsSync)) poll(0); });
window.addEventListener('beforeunload', e => { if (state.sessions.size) { e.preventDefault(); e.returnValue = ''; } });

// Render contract schemas as plain text; conversation Markdown uses the sanitizer above.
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
  let curl = `curl -X ${r.method} ${quote((workshop?.origin || location.origin) + r.path)}`;
  if (r.idempotency) curl += ` \\\n  -H ${quote('Idempotency-Key: ' + r.idempotency)}`;
  for (const [name, value] of Object.entries(r.headers)) curl += ' -H ' + quote(name + ': ' + value);
  if (r.body !== undefined) curl += ` \\\n  -H 'Content-Type: application/json' \\\n  --data ${quote(JSON.stringify(r.body))}`;
  try { await navigator.clipboard.writeText(curl); notice('已复制 cURL。'); }
  catch { $('api-response').textContent = curl; notice('浏览器未允许复制，请从响应区复制 cURL。'); }
});
async function loadReference() {
  const response = await fetch('/ui/openapi.json', {cache: 'no-store', credentials: 'omit', redirect: 'error'});
  if (!response.ok) throw new Error('API 文档加载失败。');
  state.spec = await response.json(); let first;
  for (const [path, item] of Object.entries(state.spec.paths)) for (const method of ['get', 'post', 'delete', 'put', 'patch']) {
    if (!item[method] || (workshop && path === '/v1/agents/preview-domain')) continue;
    const op = {path, method, data: item[method]}, button = node('button', undefined, 'operation-button');
    button.append(node('span', method.toUpperCase(), 'method ' + method), node('span', op.data.summary));
    button.onclick = () => selectOperation(op, button); $('operations').append(button); if (!first) first = button;
  }
  first?.click();
}
setSession(''); loadConfig(); loadReference().catch(e => notice(e.message, true));
setInterval(() => {
  const time = document.querySelector('.turn-duration');
  if (time && state.running && state.latest && !document.hidden) {
    const start = (state.latest.started_at || state.latest.created_at) * 1000;
    time.textContent = `开始 ${localTime(start)} · 已等待 ${Math.max(0, Math.floor((Date.now() - start) / 1000))} 秒`;
  }
}, 1000);
