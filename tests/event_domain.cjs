// Exercise the public workshop form without contacting FC or issuing any domain.
const assert = require("node:assert/strict");
const { chromium } = require("playwright");

(async () => {
  const browser = await chromium.launch(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {});
  try {
    const page = await browser.newPage({ viewport: { width: 360, height: 800 } });
    const base = "https://event.example.invalid";
    const endpoint = "https://demo.cn-hangzhou.fcapp.run";
    const domain = "demo.fcv3.1234567890123456.cn-hangzhou.fc.devsapp.net";
    const url = "http://" + domain + "/ui";
    const posts = [];
    let answer;
    await page.route("**/*", route => {
      const req = route.request();
      if (req.url() === base + "/api/domain") {
        posts.push([req.method(), req.postDataJSON()]);
        return route.fulfill(answer);
      }
      for (const name of ["index.html", "app.js", "style.css"]) {
        if (req.url() === base + "/" + (name === "index.html" ? "" : name)) {
          return route.fulfill({ path: "event-domain/" + name });
        }
      }
      return route.abort();
    });
    await page.goto(base);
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
    const error = page.getByRole("alert");
    await page.getByText("serving_request_failed").waitFor();
    assert.equal(await error.textContent(), message);
    assert(await page.evaluate(() => document.body.scrollWidth <= window.innerWidth));
    assert.equal(posts.length, 1);
    assert(await submit.isEnabled());

    answer = { json: { url, domain_name: domain } };
    await page.locator("form").evaluate(form => { form.requestSubmit(); form.requestSubmit(); });
    await page.locator("#result").waitFor();
    assert.equal(await error.textContent(), "");
    assert.deepEqual(posts, Array(2).fill(["POST", { endpoint }]));
    assert.equal(await page.getAttribute("#open", "href"), url);
    assert(await page.isVisible("#http-notice"));
    assert(await page.evaluate(() => document.body.scrollWidth <= window.innerWidth));
    await page.context().grantPermissions(["clipboard-read", "clipboard-write"], { origin: base });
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
    console.log("Event form PASS: local fixture, invalid URL, error recovery, single submission, narrow layout, HTTPS clipboard and manual copy.");
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
