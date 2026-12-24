// Observe browser behavior against real local HTTP/worker/storage; no cloud or model access.
const assert = require('node:assert/strict');
const {spawn} = require('node:child_process');
const {once} = require('node:events');
const {mkdirSync, readFileSync} = require('node:fs');
const {chromium} = require('playwright');

(async () => {
  const server = spawn(process.env.PYTHON || 'python3', ['tests/playground_server.py'], {stdio: ['ignore', 'pipe', 'inherit']});
  const exited = once(server, 'exit');
  const timeout = setTimeout(() => server.kill(), 120000);
  let browser;
  try {
    const [line] = await once(server.stdout, 'data');
    const base = `http://127.0.0.1:${JSON.parse(line.toString()).port}`;
    browser = await chromium.launch({headless: true, ...(process.env.CHROME_PATH ? {executablePath: process.env.CHROME_PATH} : {})});
    const page = await browser.newPage({viewport: {width: 1440, height: 900}});
    const errors = [], writes = [], outbound = [];
    let turnReads = 0;
    page.on('pageerror', e => errors.push(e.message));
    page.on('request', r => {
      if (r.method() === 'POST') writes.push(r.url());
      if (r.method() === 'GET' && r.url().includes('/turns?')) turnReads++;
      if (!r.url().startsWith(base)) outbound.push(r.url());
    });
    await page.goto(base + '/ui');
    await page.waitForFunction(() => document.querySelector('#connection-label').textContent === '已连接');
    await page.locator('#prompt').fill('complete while hidden');
    await page.locator('#send-task').click();
    await page.waitForFunction(() => document.querySelector('#turn-label').textContent === 'IN_PROGRESS');
    await page.route('**/turns?*', route => route.fulfill({status: 503,
      contentType: 'application/json', body: JSON.stringify({error: {code: 'temporary_turn_read_failure'}})}), {times: 1});
    await page.waitForFunction(() => document.querySelector('#messages').textContent.includes('visible result after hidden task'), null, {timeout: 15000});
    assert.equal(writes.length, 2, 'read recovery must not resubmit a task or create a Sandbox');
    assert.equal(await page.locator('#progress details').count(), 0);
    assert(await page.locator('#progress code').first().isVisible(), 'event ID is inline');

    await page.locator('#prompt').fill('wait for cancellation');
    await page.locator('#send-task').click();
    await page.waitForFunction(() => document.querySelector('#turn-label').textContent === 'IN_PROGRESS');
    await page.clock.setSystemTime(new Date(Date.now() + 5 * 60 * 1000));
    const before = turnReads;
    await new Promise(resolve => setTimeout(resolve, 6500));
    assert(turnReads >= before + 2, 'polling must continue after four minutes');
    await page.locator('#cancel-turn').click();
    await page.waitForFunction(() => document.querySelector('#turn-label').textContent === 'CANCELLED');

    let failedArtifactRead = false;
    await page.route('**/artifacts?*', async route => {
      if (!failedArtifactRead && (await page.locator('#turn-label').innerText()) === 'COMPLETED') {
        failedArtifactRead = true;
        await route.fulfill({status: 503, contentType: 'application/json', body: '{"error":{"code":"temporary_artifact_failure"}}'});
      } else await route.continue();
    });
    await page.locator('#prompt').fill('Markdown reply');
    await page.locator('#send-task').click();
    await page.waitForFunction(() => document.querySelector('#messages h2')?.textContent === '分析结果');
    assert.equal(await page.locator('#messages table tbody tr').count(), 2);
    assert((await page.locator('#messages pre code').innerText()).includes('print(38)'));
    assert.equal(await page.locator('#messages a[href^="javascript:"], #messages img, #messages svg, #messages iframe').count(), 0);
    assert.equal(await page.evaluate(() => window.injected), undefined);
    assert.equal(await page.locator('#model-name, #origin-label').count(), 0);
    assert.equal(await page.locator('.conversation > .panel-title').count(), 0, 'no duplicate conversation title');
    assert((await page.locator('#messages .message').last().innerText()).includes('分析结果'), 'a previous cancelled turn must stay before the later reply');
    await page.waitForFunction(() => document.querySelector('#progress-summary').textContent.includes('已取得完整结果'));
    assert(failedArtifactRead, 'terminal result synchronization must recover from an auxiliary read failure');
    const shots = process.env.UI_SCREENSHOTS;
    if (shots) { mkdirSync(shots, {recursive: true}); await page.screenshot({path: shots + '/markdown.png'}); }
    const beforeDraft = writes.length;
    await page.locator('#nav-guide').click();
    assert(await page.locator('#guide-title').isVisible());
    for (const name of ['TRY-IMAGES', 'BEST-PRACTICES', 'QUICKSTART']) {
      const [download] = await Promise.all([page.waitForEvent('download'), page.locator(`a[download][href="/ui/guides/${name}.pdf"]`).click()]);
      const bytes = readFileSync(await download.path());
      assert(bytes.subarray(0, 5).equals(Buffer.from('%PDF-')));
      assert.deepEqual(bytes, readFileSync(`shared/serving/ui/guides/${name}.pdf`));
    }
    const [bundle] = await Promise.all([page.waitForEvent('download'), page.locator('a[download][href$="agents-api-guides.zip"]').click()]);
    assert.deepEqual(readFileSync(await bundle.path()), readFileSync('shared/serving/ui/guides/agents-api-guides.zip'));
    const [reading] = await Promise.all([page.waitForEvent('popup'), page.locator('a[href="/ui/guides/TRY-IMAGES.html"]').first().click()]);
    reading.on('pageerror', e => errors.push(e.message));
    await reading.waitForLoadState();
    await reading.locator('img[src$="qoder-pat.webp"]').scrollIntoViewIfNeeded();
    assert(await reading.locator('img[src$="qoder-pat.webp"]').evaluate(img => img.complete && img.naturalWidth > 0));
    assert.equal((await reading.request.get(base + '/ui/guides/guide.css')).status(), 200);
    const env = readFileSync('shared/qoder-env.json', 'utf8');
    const [envDownload] = await Promise.all([reading.waitForEvent('download'), reading.locator('a[href="qoder-env.json"]').first().click()]);
    assert.equal(readFileSync(await envDownload.path(), 'utf8'), env);
    for (const name of ['qoder-role-trust.json', 'qoder-role-minimal.json', 'qoder-role-demo.json', 'qoder-role-workshop.json']) {
      const [policy] = await Promise.all([reading.waitForEvent('download'), reading.locator(`a[download][href="${name}"]`).click()]);
      assert.deepEqual(readFileSync(await policy.path()), readFileSync(`shared/${name}`));
    }
    await reading.evaluate(() => Object.defineProperty(navigator, 'clipboard', {
      value: {writeText: async value => { window.copied = value; }}
    }));
    await reading.locator('#copy-env').click();
    assert.equal(await reading.evaluate(() => window.copied), env.trimEnd());

    const demo = readFileSync('shared/qoder-role-demo.json', 'utf8').trimEnd();
    const minimal = readFileSync('shared/qoder-role-minimal.json', 'utf8').trimEnd();
    const account = '1234567890123456';
    const role = 'acs:ram::' + account + ':role/agentsapidemo1role';
    async function checkPermissionDownload(name, expected) {
      const [file] = await Promise.all([reading.waitForEvent('download'), reading.locator('#download-role').click()]);
      assert.equal(file.suggestedFilename(), 'qoder-permissions-' + name + '.json');
      assert.equal(readFileSync(await file.path(), 'utf8'), expected + '\n');
    }
    await reading.locator('#copy-role').click();
    assert.equal(await reading.evaluate(() => window.copied), demo);
    await checkPermissionDownload('agents-api-demo', demo);
    await reading.locator('#role-function').fill('agents-api-demo-1');
    assert(await reading.locator('#copy-role').isDisabled());
    assert(await reading.locator('#download-role').isDisabled());
    await reading.locator('#role-account').fill(role);
    await reading.locator('#copy-role').click();
    assert.equal(await reading.evaluate(() => window.copied), minimal.replaceAll('REPLACE_ACCOUNT_ID', account)
      .replaceAll('REPLACE_FUNCTION_NAME', 'agents-api-demo-1'));
    await checkPermissionDownload('agents-api-demo-1', await reading.evaluate(() => window.copied));
    await reading.locator('#copy-env').click();
    assert.equal(JSON.parse(await reading.evaluate(() => window.copied)).EXAMPLE_NAME, 'agents-api-demo-1');
    // An invalid input must clear the old preview, even after a successful copy.
    for (const value of ['*', '1234', 'acs:ram::' + account + ':user/test', 'REPLACE_TEAM_ID']) {
      await reading.locator('#role-account').fill(value);
      assert(await reading.locator('#copy-role').isDisabled());
      assert(await reading.locator('#download-role').isDisabled());
      assert.equal(await reading.locator('#role-json').textContent(), '');
      assert.equal(await reading.locator('#role-status').textContent(), '');
    }
    await reading.locator('#role-account').fill(account);
    for (const value of ['*', 'agents-api-demo*', 'https://example.org', 'A'.repeat(64)]) {
      await reading.locator('#role-function').fill(value);
      assert(await reading.locator('#copy-role').isDisabled());
      assert(await reading.locator('#download-role').isDisabled());
      assert(await reading.locator('#copy-env').isDisabled());
    }

    // A denied clipboard permission must still allow the exact template to be copied manually.
    await reading.setViewportSize({width: 390, height: 844});
    await reading.addInitScript(() => Object.defineProperty(navigator, 'clipboard', {
      value: {writeText: async () => { throw new Error('Permission denied'); }}
    }));
    await reading.reload();
    await reading.locator('#copy-env').click();
    assert.equal(await reading.evaluate(() => window.getSelection().toString()), env.trimEnd());
    await reading.locator('#role-account').fill(account);
    await reading.locator('#role-function').fill('Demo_A');
    await reading.locator('#copy-role').click();
    assert(await reading.locator('#role-json').isVisible());
    assert.equal(await reading.evaluate(() => window.getSelection().toString()), minimal
      .replaceAll('REPLACE_ACCOUNT_ID', account).replace('functions/REPLACE_FUNCTION_NAME', 'functions/Demo_A')
      .replace('custom-domains/REPLACE_FUNCTION_NAME.', 'custom-domains/demo-a.'));
    await checkPermissionDownload('Demo_A', await reading.locator('#role-json').textContent());
    assert(await reading.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth));

    // The event guide must work without an account ID, role ARN or policy generator.
    await reading.goto(base + '/ui/guides/QUICKSTART.html');
    assert.equal(await reading.locator('#role-builder, #role-account, #role-function').count(), 0);
    for (const name of ['qoder-role-event.json', 'qoder-env.json']) {
      const [file] = await Promise.all([reading.waitForEvent('download'), reading.locator(`a[download][href="${name}"]`).click()]);
      assert.equal(file.suggestedFilename(), name);
      assert.deepEqual(readFileSync(await file.path()), readFileSync(`shared/${name}`));
    }
    await reading.locator('#copy-env').click();
    assert.equal(await reading.evaluate(() => window.getSelection().toString()), env.trimEnd());
    await reading.evaluate(() => { navigator.clipboard.writeText = async value => { window.copied = value; }; });
    await reading.locator('#copy-env').click();
    assert.equal(await reading.evaluate(() => window.copied), env.trimEnd());
    assert(await reading.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth));

    // Intercept the first navigation of each new tab before it can reach a real console.
    const guideUrl = reading.url();
    const external = await reading.locator('a[href^="https://"]').all();
    assert(external.length > 0);
    await reading.context().route('https://**/*', route => route.fulfill({contentType: 'text/html', body: 'Fixture'}));
    for (const link of external) {
      const destination = await link.evaluate(a => a.href);
      const [tab] = await Promise.all([reading.waitForEvent('popup'), link.click()]);
      await tab.waitForLoadState();
      assert.equal(tab.url(), destination);
      assert(await tab.evaluate(() => window.opener === null && document.referrer === ''));
      await tab.close();
      assert.equal(reading.url(), guideUrl);
      assert.equal(await reading.evaluate(() => window.copied), env.trimEnd());
    }
    await reading.context().unroute('https://**/*');
    await reading.close();
    assert.equal(writes.length, beforeDraft, 'reading/downloading guides must not create cloud resources');
    await page.locator('.guide-toc a').nth(1).click();
    const headingBox = await page.locator('.guide-article h2').nth(1).boundingBox();
    const guideBox = await page.locator('.guide-scroll').boundingBox();
    assert(headingBox.y >= guideBox.y && headingBox.y < guideBox.y + guideBox.height, 'guide contents navigate within the reading pane');
    await page.locator('.guide-scroll').evaluate(el => el.scrollTop = 0);
    if (shots) await page.screenshot({path: shots + '/guide.png'});
    await page.locator('[data-example="brief"]').click();
    assert.equal(await page.locator('#session-select').inputValue(), '');
    assert((await page.locator('#prompt').inputValue()).includes('inputs/notes.txt'));
    assert((await page.locator('#files').innerText()).includes('待发送'));
    assert.equal(writes.length, beforeDraft, 'guide samples only prepare a draft');
    await page.setViewportSize({width: 390, height: 844});
    await page.locator('#nav-guide').click();
    assert(await page.locator('[data-example="sales"]').isVisible());
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth));
    await page.locator('.guide-scroll').evaluate(el => el.scrollTop = 0);
    if (shots) await page.screenshot({path: shots + '/mobile-guide.png'});
    await page.locator('#guide-reference').click();
    assert(await page.locator('#docs-title').isVisible());
    assert.deepEqual(errors, []); assert.deepEqual(outbound, []);
    console.log('Live conversation PASS: transient and terminal auxiliary-read recovery, polling past four minutes, inline events, Markdown and unsafe markup, guide drafts/responsive navigation, no repeated writes. Local fixture only.');
  } finally {
    clearTimeout(timeout);
    if (browser) await browser.close();
    server.kill(); await exited;
  }
})().catch(e => {console.error(e); process.exitCode = 1;});
