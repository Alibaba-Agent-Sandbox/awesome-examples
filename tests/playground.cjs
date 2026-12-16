/* Real Chromium + local HTTP/worker fixture; no model or cloud inference claim. */
const {chromium} = require('playwright');
const {spawn} = require('node:child_process');
const {once} = require('node:events');
const {mkdir, readFile} = require('node:fs/promises');
const path = require('node:path');
const assert = require('node:assert/strict');

(async () => {
  const server = spawn(process.env.PYTHON || 'python3', ['tests/playground_server.py'], {stdio: ['ignore', 'pipe', 'inherit']});
  const serverExited = once(server, 'exit');
  const timeout = setTimeout(() => server.kill(), 120000);
  let browser;
  try {
    const [line] = await once(server.stdout, 'data');
    const {port} = JSON.parse(line.toString());
    const base = `http://127.0.0.1:${port}`;
    browser = await chromium.launch({headless: true, ...(process.env.CHROME_PATH ? {executablePath: process.env.CHROME_PATH} : {})});
    const context = await browser.newContext({viewport: {width: 1440, height: 900}});
    const page = await context.newPage(), errors = [], outbound = [], writes = [], authenticated = [];
    page.on('pageerror', e => errors.push(e.message));
    page.on('request', r => {
      if (!r.url().startsWith(base)) outbound.push(r.url());
      if (r.method() === 'POST') writes.push(new URL(r.url()).pathname);
      if (r.headers().authorization) authenticated.push(new URL(r.url()).pathname);
    });
    const creates = () => writes.filter(p => p === '/v1/agents/sessions').length;
    async function fitsViewport(composer = true) {
      assert.deepEqual(await page.evaluate(() => ({x: document.documentElement.scrollWidth > innerWidth,
        y: document.documentElement.scrollHeight > innerHeight})), {x: false, y: false});
      if (composer) {
        const box = await page.locator('.composer').boundingBox();
        assert(box && box.height > 100 && box.y > 0 && box.y + box.height <= (await page.viewportSize()).height);
        assert(await page.locator('#send-task').isVisible());
      }
    }
    const captures = process.env.UI_SCREENSHOTS;
    if (captures) await mkdir(captures, {recursive: true});
    await page.goto(base + '/ui');
    await page.locator('.operation-button').first().waitFor({state: 'attached'});
    await page.waitForFunction(() => document.querySelector('#connection-label').textContent === '已连接');
    assert(await page.locator('#create-session').isEnabled());
    assert.equal(await page.locator('input[type=password], #auth-open, #auth-dialog').count(), 0);
    await fitsViewport();
    if (captures) await page.screenshot({path: path.join(captures, 'desktop.png'), fullPage: true});
    assert.equal(await page.evaluate(() => localStorage.length + sessionStorage.length), 0);
    await page.waitForFunction(() => !document.querySelector('#send-task').disabled);
    await page.locator('#sample-task').click();
    await page.locator('#create-session').click();
    assert((await page.locator('#prompt').inputValue()).includes('inputs/sales.csv'));
    await page.locator('#upload').setInputFiles({name: 'data.csv', mimeType: 'text/csv', buffer: Buffer.from('units\n38\n')});
    await page.waitForFunction(() => document.querySelector('#files').textContent.includes('data.csv'));
    assert.equal(creates(), 0, 'connecting, preparing files and new conversation must not create a Sandbox');
    assert.equal(writes.length, 0);
    assert((await page.locator('#files').innerText()).includes('待发送'));
    await page.locator('#prompt').fill('Write a report');
    await page.locator('#output-paths').fill('../bad.md');
    await page.locator('#send-task').click();
    await page.waitForFunction(() => document.querySelector('#notice').textContent.includes('不包含目录'));
    assert.equal(creates(), 0, 'validate the draft before creating');
    await page.locator('#output-paths').fill('report.md');
    await page.route(base + '/v1/agents/sessions', route => route.fulfill({status: 503,
      contentType: 'application/json', body: JSON.stringify({error: {code: 'fixture_create_refused'}})}), {times: 1});
    await page.locator('#send-task').click();
    await page.waitForFunction(() => document.querySelector('#notice').textContent.includes('fixture_create_refused'));
    assert.equal(await page.locator('#prompt').inputValue(), 'Write a report');
    assert.equal(await page.locator('#session-select').inputValue(), '');
    assert((await page.locator('#files').innerText()).includes('待发送'));
    await page.route('**/v1/agents/sessions/*/files', route => route.fulfill({status: 503,
      contentType: 'application/json', body: JSON.stringify({error: {code: 'fixture_upload_refused'}})}), {times: 1});
    await page.locator('#send-task').click();
    await page.waitForFunction(() => document.querySelector('#notice').textContent.includes('fixture_upload_refused'));
    const sid = await page.locator('#session-id').innerText();
    assert.match(sid, /^test-sandbox-1\./);
    assert.equal(creates(), 2, 'one refused create and one successful create');
    assert.equal(await page.locator('#prompt').inputValue(), 'Write a report');
    // Two immediate submits must still produce only one task and reuse the saved session.
    await page.evaluate(() => { document.querySelector('#prompt-form').requestSubmit(); document.querySelector('#prompt-form').requestSubmit(); });
    await page.waitForFunction(() => document.querySelector('#messages').textContent.includes('local fixture result'));
    assert.equal(creates(), 2);
    assert.equal(writes.filter(p => p.endsWith('/events')).length, 1);
    assert(!(await page.locator('#files').innerText()).includes('待发送'));
    assert.equal(await page.evaluate(() => window.injected), undefined);
    assert.equal(await page.locator('#messages img').count(), 0);
    await page.locator('#refresh-session').click();
    await page.waitForFunction(() => document.querySelector('#artifact-count').textContent === '1');
    assert.match(await page.locator('#progress .progress-item span').first().innerText(), /^\d{2}:\d{2}:\d{2} · tool · 已调用$/);
    assert.match(await page.locator('#progress .progress-item span').last().innerText(), /^\d{2}:\d{2}:\d{2} · tool · completed$/);
    const [download] = await Promise.all([page.waitForEvent('download'), page.locator('#artifacts button').first().click()]);
    assert.deepEqual(await readFile(await download.path()), Buffer.from('browser-result\x00\xff', 'latin1'));
    await fitsViewport();
    assert.equal(await page.locator('.response-panel').count(), 0);
    if (captures) await page.screenshot({path: path.join(captures, 'desktop-result.png'), fullPage: true});
    await page.locator('#prompt').fill('wait for cancellation');
    await page.locator('#send-task').click();
    await page.locator('#cancel-turn').waitFor({state: 'visible'});
    await page.locator('#create-session').click();
    assert.equal(creates(), 2);
    await page.locator('#session-select').selectOption(sid);
    await page.locator('#cancel-turn').waitFor({state: 'visible'});
    assert.equal(await page.locator('#turn-label').innerText(), 'IN_PROGRESS', 'switching must not cancel an active turn');
    await page.locator('#cancel-turn').click();
    await page.waitForFunction(() => document.querySelector('#turn-label').textContent === 'CANCELLED');
    await page.locator('#prompt').fill('fail this turn');
    await page.locator('#send-task').click();
    await page.waitForFunction(() => document.querySelector('#messages').textContent.includes('fixture_failure'));
    assert.equal(creates(), 2, 'follow-up messages reuse the existing Sandbox');
    await page.locator('#prompt').fill('Unsent first conversation draft');
    await page.locator('#upload').setInputFiles({name: 'keep.csv', mimeType: 'text/csv', buffer: Buffer.from('draft\n')});
    await page.waitForFunction(() => document.querySelector('#files').textContent.includes('keep.csv'));
    await page.locator('#create-session').click();
    assert.equal(creates(), 2);
    assert.equal(await page.locator('#artifact-count').innerText(), '0');
    assert.equal(await page.locator('#prompt').inputValue(), '');
    assert.equal(await page.locator('#messages .message').count(), 0);
    await page.locator('#session-select').selectOption(sid);
    await page.waitForFunction(() => document.querySelector('#messages').textContent.includes('fixture_failure'));
    assert.equal(await page.locator('#prompt').inputValue(), 'Unsent first conversation draft');
    assert((await page.locator('#files').innerText()).includes('keep.csv'));
    await page.locator('#create-session').click();
    await page.locator('#prompt').fill('A separate conversation');
    await page.locator('#send-task').click();
    await page.waitForFunction(() => document.querySelector('#messages').textContent.includes('local fixture result'));
    const second = await page.locator('#session-id').innerText();
    assert.match(second, /^test-sandbox-2\./); assert.notEqual(second, sid);
    assert.equal(creates(), 3);
    assert(!(await page.locator('#files').innerText()).includes('data.csv'));
    assert(!(await page.locator('#files').innerText()).includes('keep.csv'));
    assert(!(await page.locator('#messages').innerText()).includes('fixture_failure'));
    assert.equal(await page.locator('#session-select option').count(), 3);
    // The worker finishes while polling is paused; resuming must only perform reads.
    await page.locator('#prompt').fill('complete while hidden');
    await page.locator('#send-task').click();
    await page.waitForFunction(() => document.querySelector('#turn-label').textContent === 'IN_PROGRESS');
    await page.evaluate(() => {
      Object.defineProperty(document, 'hidden', {configurable: true, value: true});
      document.dispatchEvent(new Event('visibilitychange'));
    });
    let finished = false;
    for (let i = 0; i < 30; i++) {
      const response = await page.request.get(base + '/v1/agents/sessions/' + second + '/turns?order=desc');
      if ((await response.json()).data[0].status === 'completed') { finished = true; break; }
      await new Promise(resolve => setTimeout(resolve, 200));
    }
    assert(finished, 'the worker completed without a UI refresh');
    assert.equal(await page.locator('#turn-label').innerText(), 'IN_PROGRESS');
    const writesBeforeVisible = writes.length;
    await page.route('**/v1/agents/sessions/*/files?*', route => route.fulfill({status: 503,
      contentType: 'application/json', body: JSON.stringify({error: {code: 'fixture_refresh_files_failed'}})}), {times: 1});
    await page.evaluate(() => {
      Object.defineProperty(document, 'hidden', {configurable: true, value: false});
      document.dispatchEvent(new Event('visibilitychange'));
    });
    await page.waitForFunction(() => document.querySelector('#turn-label').textContent === 'COMPLETED');
    await page.waitForFunction(() => document.querySelector('#notice').textContent.includes('fixture_refresh_files_failed'));
    assert((await page.locator('.message.assistant').last().innerText()).includes('visible result after hidden task'));
    assert.equal(writes.length, writesBeforeVisible, 'visibility recovery must not repeat a write');
    assert((await page.locator('#progress-summary').innerText()).includes('Request ID: req_'));
    assert((await page.locator('#progress-summary').innerText()).includes('开始'));
    await page.locator('#refresh-session').click();
    await page.waitForFunction(() => document.querySelector('#progress').textContent.includes('Event ID: evt_'));
    assert.match(await page.locator('#progress').innerText(), /\d{2}:\d{2}:\d{2}/);
    await page.locator('#http-open').click();
    await page.locator('.request-row').filter({hasText: /POST \/v1\/agents\/sessions$/}).first().click();
    assert((await page.locator('#request-detail').innerText()).includes('"source": "playground"'));
    assert((await page.locator('#request-detail').innerText()).includes(second));
    assert((await page.locator('#request-detail').innerText()).includes('req_'));
    if (captures) await page.screenshot({path: path.join(captures, 'requests.png'), fullPage: true});
    await page.locator('[data-close=http-drawer]').click();
    await page.locator('#nav-docs').click();
    await page.getByRole('button', {name: 'GET Retrieve a session', exact: true}).click();
    assert((await page.locator('.compatibility').innerText()).includes('仅部分兼容'));
    await page.locator('#api-send').click();
    await page.waitForFunction(() => document.querySelector('#api-status').textContent.startsWith('200'));
    assert((await page.locator('#api-response').innerText()).includes(second));
    await page.evaluate(() => Object.defineProperty(navigator, 'clipboard', {
      configurable: true, value: {writeText: async value => { window.copiedCurl = value; }}
    }));
    await page.locator('#copy-curl').click();
    await page.waitForFunction(() => !!window.copiedCurl);
    const curl = await page.evaluate(() => window.copiedCurl);
    assert(curl.includes(second)); assert(!/Authorization|AGENTS_API_KEY/.test(curl));
    await fitsViewport(false);
    if (captures) await page.screenshot({path: path.join(captures, 'reference.png'), fullPage: true});
    await page.locator('#nav-playground').click();
    await page.locator('#delete-session').click();
    await page.locator('#confirm-dialog button[value=confirm]').click();
    await page.waitForFunction(() => document.querySelector('#session-state').textContent === '发送后自动启动');
    assert.equal(await page.locator('#session-select option').count(), 2);
    await page.locator('#session-select').selectOption(sid);
    await page.waitForFunction(() => document.querySelector('#messages').textContent.includes('fixture_failure'));
    await page.locator('#delete-session').click();
    await page.locator('#confirm-dialog button[value=confirm]').click();
    await page.waitForFunction(() => document.querySelector('#session-select').options.length === 1);
    await page.setViewportSize({width: 390, height: 844});
    await page.reload();
    await page.locator('.operation-button').first().waitFor({state: 'attached'});
    await fitsViewport();
    await page.waitForFunction(() => document.querySelector('#connection-label').textContent === '已连接');
    assert.equal(await page.locator('input[type=password]').count(), 0);
    await page.locator('#sample-task').click();
    await page.locator('#inspector-toggle').click();
    assert(await page.locator('#files').isVisible());
    assert((await page.locator('#files').innerText()).includes('sales.csv'));
    await fitsViewport(false);
    await page.locator('#inspector-toggle').click();
    await page.locator('#send-task').click();
    await page.waitForFunction(() => document.querySelector('#messages').textContent.includes('local fixture result'));
    await fitsViewport();
    for (const viewport of [{width: 320, height: 640}, {width: 768, height: 720}, {width: 1280, height: 720}]) {
      await page.setViewportSize(viewport); await fitsViewport();
    }
    await page.setViewportSize({width: 390, height: 844});
    if (captures) await page.screenshot({path: path.join(captures, 'mobile.png'), fullPage: true});
    await page.locator('#http-open').click();
    await page.locator('.request-row').first().click();
    const drawer = await page.locator('#http-drawer').boundingBox();
    assert.equal(drawer.width, 390); assert.equal(drawer.height, 844);
    if (captures) await page.screenshot({path: path.join(captures, 'mobile-requests.png'), fullPage: true});
    await page.locator('[data-close=http-drawer]').click();
    await page.locator('#nav-docs').click();
    await fitsViewport(false);
    if (captures) await page.screenshot({path: path.join(captures, 'mobile-reference.png'), fullPage: true});
    await page.locator('#nav-playground').click();
    await page.locator('#prompt').fill('wait for cancellation');
    await page.locator('#send-task').click();
    await page.waitForFunction(() => document.querySelector('#turn-label').textContent === 'IN_PROGRESS');
    const active = await page.locator('#session-id').innerText();
    await page.route(base + '/v1/agents/sessions/' + active, route => route.fulfill({status: 404,
      contentType: 'application/json', body: JSON.stringify({error: {code: 'sandbox_or_template_not_found'}})}), {times: 1});
    await page.locator('#inspector-toggle').click();
    await page.locator('#refresh-session').click();
    await page.waitForFunction(() => document.querySelector('#turn-label').textContent === '状态不可用');
    assert.equal(await page.locator('#session-state').innerText(), '会话不可用');
    assert(await page.locator('#send-task').isDisabled());
    await page.locator('#refresh-session').click();
    await page.waitForFunction(() => document.querySelector('#turn-label').textContent === 'IN_PROGRESS');
    await page.locator('#inspector-toggle').click();
    await page.locator('#cancel-turn').click();
    await page.waitForFunction(() => document.querySelector('#turn-label').textContent === 'CANCELLED');
    assert.deepEqual(errors, []); assert.deepEqual(outbound, []); assert.deepEqual(authenticated, []);
    console.log('Browser PASS: no key, HTTP history/request IDs, timed progress, visibility recovery without repeated writes, final results after file-query failure, unavailable-session state/recovery, create-on-send, drafts, reuse/switch/release, escaping, downloads, cancellation, reference/cURL and responsive layouts; local fixture only.');
  } finally {
    clearTimeout(timeout);
    if (browser) await browser.close();
    server.kill(); await serverExited;
  }
})().catch(e => {console.error(e);process.exitCode = 1;});
