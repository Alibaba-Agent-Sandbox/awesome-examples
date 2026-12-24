// Exercise the workshop in Chromium without contacting FC, OSS or Qoder.
const assert = require("node:assert/strict");
const { readFile } = require("node:fs/promises");
const { chromium } = require("playwright");
const template = require("../shared/qoder-env.json");
const pdf = "https://agents-api-examples-hz-7b54e2.oss-cn-hangzhou.aliyuncs.com/qoder/20261224/QUICKSTART.pdf";
const standard = { id: "mode-8c1e23a59a97435baf5fb5acd977e18e", name: "基础（Standard）" };
const other = { id: "mode-" + "b".repeat(32), name: "Other model" };

async function checkGuideLinks(page, base) {
  for (const href of ["/guide", pdf]) {
    const link = page.locator('header a[href="' + href + '"]');
    const [tab] = await Promise.all([page.waitForEvent("popup"), link.click()]);
    await tab.waitForLoadState();
    assert.equal(tab.url(), new URL(href, base).href);
    assert.equal(await tab.evaluate(() => window.opener), null);
    await tab.close();
    assert.equal(page.url(), base + "/");
  }
}

async function checkEnvironment(page, queries) {
  await page.click('a[href="#config"]');
  await page.locator("#settings").waitFor();
  await page.click("#manual");
  await page.fill("#model-id", "mode-test");
  await page.click("#lookup");
  await page.locator("#lookup-status.failed").waitFor();
  assert.equal(await page.inputValue("#model-id"), "mode-test");
  await page.click("#manual");
  const pat = page.locator("#pat");
  const models = page.locator("#models");
  const fields = {
    SANDBOX_TEAM_ID: "test-team", SANDBOX_API_KEY: "fixture-key",
    SANDBOX_TEMPLATE_NAME: "custom-template", EXAMPLE_NAME: "my-demo-2"
  };
  assert.equal(await pat.getAttribute("type"), "password");
  assert.equal(await page.getAttribute("#key", "type"), "password");
  await page.fill("#team", fields.SANDBOX_TEAM_ID);
  await page.fill("#key", fields.SANDBOX_API_KEY);
  await page.fill("#function-name", fields.EXAMPLE_NAME);
  await page.fill("#template-name", fields.SANDBOX_TEMPLATE_NAME);
  await pat.fill("fixture-a");
  await pat.press("Enter");
  await page.click("#copy-json");
  await page.locator("#config-status.failed").waitFor();
  assert.deepEqual(queries, []);

  await page.click("#lookup");
  await page.locator("#selected").waitFor();
  assert.equal(await models.inputValue(), standard.id);
  await models.selectOption(other.id);
  assert.equal(await page.textContent("#chosen"), other.id);
  await page.click("#copy-id");
  await page.locator("#id-feedback:not(:empty)").waitFor();
  assert.equal(await page.evaluate(() => navigator.clipboard.readText()), other.id);
  assert(await page.evaluate(() => document.body.scrollWidth <= window.innerWidth));

  const expected = { ...template, ...fields, MODEL_NAME: other.id, QODER_PAT: "fixture-a" };
  await page.click("#copy-json");
  await page.locator("#config-status:not(:empty)").waitFor();
  const copied = JSON.parse(await page.evaluate(() => navigator.clipboard.readText()));
  assert.deepEqual(copied, expected);
  assert(Object.values(copied).every(value => typeof value === "string"));
  const [file] = await Promise.all([page.waitForEvent("download"), page.click("#save-json")]);
  assert.equal(file.suggestedFilename(), "qoder-fc-env.json");
  assert.deepEqual(JSON.parse(await readFile(await file.path(), "utf8")), expected);
  assert.deepEqual(queries, [["POST", { pat: "fixture-a" }]]);

  await pat.fill("fixture-b");
  assert(await models.isDisabled());
  assert.equal(await models.inputValue(), "");
  assert.equal(await page.textContent("#chosen"), "");
  assert.equal(await page.textContent("#config-status"), "");
  await page.click("#lookup");
  await page.locator("#models:enabled").waitFor();
  assert.equal(await models.inputValue(), "");
  assert.equal(await models.locator('option[value="' + standard.id + '"]').count(), 0);
  await page.click("#copy-json");
  await page.locator("#config-status.failed").waitFor();
  await models.selectOption(other.id);
  assert.equal(await page.textContent("#chosen"), other.id);

  await pat.fill("rejected");
  await page.click("#lookup");
  await page.locator("#lookup-status.failed").waitFor();
  assert.equal(await page.textContent("#lookup-status"), "令牌无效");
  assert(await models.isDisabled());
  assert(await page.isHidden("#selected"));
  await pat.fill("manual");
  assert.equal(await page.textContent("#lookup-status"), "");
  await page.click("#manual");
  await page.fill("#model-id", "mode-manual");
  await page.uncheck("#domain-on");
  assert(await page.isVisible("#switch-warning"));
  await page.click("#copy-json");
  await page.locator("#config-status:not(:empty)").waitFor();
  assert.deepEqual(JSON.parse(await page.evaluate(() => navigator.clipboard.readText())),
    { ...expected, QODER_PAT: "manual", MODEL_NAME: "mode-manual", AGENTS_API_DOMAIN_ENABLED: "false" });
  assert.deepEqual(queries, ["fixture-a", "fixture-b", "rejected"].map(pat => ["POST", { pat }]));
  assert.deepEqual(await page.evaluate(() => [localStorage.length, sessionStorage.length]), [0, 0]);
  // Leave a populated draft in the other tab while exercising the domain endpoint.
  await page.click('a[href="#domain"]');
  await page.locator("#issuance").waitFor();
}

(async () => {
  const browser = await chromium.launch(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {});
  try {
    const page = await browser.newPage({ viewport: { width: 360, height: 800 } });
    const base = "https://event.example.invalid";
    const endpoint = "https://demo.cn-hangzhou.fcapp.run";
    const domain = "demo.fcv3.1234567890123456.cn-hangzhou.fc.devsapp.net";
    const url = "http://" + domain + "/ui";
    const posts = [];
    const queries = [];
    const unexpected = [];
    let answer;
    await page.context().route("**/*", route => {
      const req = route.request();
      if (req.url() === base + "/guide" || req.url() === pdf) {
        return route.fulfill({ contentType: "text/html", body: "Guide fixture" });
      }
      if (req.url() === base + "/api/models") {
        const body = req.postDataJSON();
        queries.push([req.method(), body]);
        if (body.pat === "rejected") return route.fulfill({ status: 401, json: { error: "令牌无效" } });
        return route.fulfill({ json: { models: body.pat === "fixture-a" ? [other, standard] : [other] } });
      }
      if (req.url() === base + "/api/domain") {
        posts.push([req.method(), req.postDataJSON()]);
        return route.fulfill(answer);
      }
      for (const name of ["index.html", "app.js", "style.css"]) {
        if (req.url() === base + "/" + (name === "index.html" ? "" : name)) {
          return route.fulfill({ path: "event-domain/" + name });
        }
      }
      unexpected.push(req.url());
      return route.abort();
    });
    await page.goto(base);
    assert(await page.isVisible("#domain-form"));
    await page.context().grantPermissions(["clipboard-read", "clipboard-write"], { origin: base });
    await checkGuideLinks(page, base);
    await checkEnvironment(page, queries);
    const input = page.locator("#endpoint");
    const submit = page.locator("#submit");
    await input.fill(endpoint + "/ui");
    await submit.click();
    assert.equal(await input.getAttribute("aria-invalid"), "true");
    assert.equal(posts.length, 0);

    await input.fill(endpoint);
    const message = "请确认函数角色和 EXAMPLE_NAME。\n申请域名 · HTTP 502 · serving_request_failed\nFC Request ID  1-01234567-89abcd-0123456789ab";
    answer = { status: 502, json: { error: message } };
    await submit.click();
    const error = page.locator("#error");
    await page.getByText("serving_request_failed").waitFor();
    assert.equal(await error.textContent(), message);
    assert(await page.evaluate(() => document.body.scrollWidth <= window.innerWidth));
    assert.equal(posts.length, 1);
    assert(await submit.isEnabled());

    answer = { json: { url, domain_name: domain } };
    await page.locator("#domain-form").evaluate(form => { form.requestSubmit(); form.requestSubmit(); });
    await page.locator("#result").waitFor();
    assert.equal(await error.textContent(), "");
    assert.deepEqual(posts, Array(2).fill(["POST", { endpoint }]));
    assert.equal(await page.getAttribute("#open", "href"), url);
    assert(await page.isVisible("#http-notice"));
    assert(await page.evaluate(() => document.body.scrollWidth <= window.innerWidth));
    await page.click("#copy");
    await page.getByText("网址已复制", { exact: true }).waitFor();
    assert.equal(await page.evaluate(() => navigator.clipboard.readText()), url);

    await page.evaluate(() => Object.defineProperty(navigator, "clipboard", {
      value: { writeText: async () => { throw new Error("denied"); } }
    }));
    await page.click("#copy");
    assert.equal(await page.evaluate(() => getSelection().toString()), url);
    await input.fill(endpoint + "/");
    assert(await page.isHidden("#result"));
    assert.equal(await page.getAttribute("#open", "href"), null);
    assert(await submit.isEnabled());
    await page.click('a[href="#config"]');
    await page.click("#copy-json");
    await page.locator("#config-status.failed").waitFor();
    assert(!(await page.textContent("#config-status")).includes("fixture-key"));
    await page.click("#reset");
    for (const id of ["pat", "team", "key", "model-id", "models"]) assert.equal(await page.inputValue("#" + id), "");
    assert.equal(await page.inputValue("#template-name"), template.SANDBOX_TEMPLATE_NAME);
    assert.equal(await page.inputValue("#function-name"), template.EXAMPLE_NAME);
    assert(await page.isChecked("#domain-on"));
    assert(await page.isHidden("#switch-warning"));
    assert(await page.isDisabled("#models"));
    assert.equal(queries.length, 3);
    assert.equal(posts.length, 2);
    assert.deepEqual(unexpected, []);
    console.log("Workshop fixtures PASS: guide links, opt-in models, local JSON, reset, domain isolation, errors, mobile layout and clipboard.");
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
