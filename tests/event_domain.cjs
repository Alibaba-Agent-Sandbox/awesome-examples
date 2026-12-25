// Exercise the workshop in Chromium without contacting FC, OSS or Qoder.
const assert = require("node:assert/strict");
const { readFile } = require("node:fs/promises");
const { execFileSync } = require("node:child_process");
const { chromium } = require("playwright");
const template = require("../shared/qoder-env.json");
const pdf = "https://agents-api-examples-hz-7b54e2.oss-cn-hangzhou.aliyuncs.com/qoder/20261224/QUICKSTART.pdf";
const mp4 = "https://agents-api-examples-hz-7b54e2.oss-cn-hangzhou.aliyuncs.com/qoder/20261224/qoder-agents-api-cbd07d51.mp4";
const movie = "https://others-file-system.oss-cn-beijing.aliyuncs.com/qoder-agents-api.mov";
const standard = { id: "mode-8c1e23a59a97435baf5fb5acd977e18e", name: "基础（Standard）" };
const other = { id: "mode-" + "b".repeat(32), name: "Other model" };

// Serve the actual packaged HTML and response policies, including the frame policy.
function workshopPages() {
  return JSON.parse(execFileSync(process.env.PYTHON || "python3", ["-c", `
import json, runpy, tempfile, zipfile
from pathlib import Path
from scripts.package_event import package

with tempfile.TemporaryDirectory() as temp:
    folder = Path(temp)
    package(folder)
    with zipfile.ZipFile(folder / "event-page.zip") as archive:
        archive.extractall(folder)
    page = runpy.run_path(str(folder / "event_page.py"))
    event = {"requestContext": {"http": {"method": "GET"}}}
    print(json.dumps({path: page["handler"](json.dumps(dict(event, rawPath=path)), None)
                      for path in page["ASSETS"]}, ensure_ascii=False))
`], { maxBuffer: 2 * 1024 * 1024 }));
}

async function checkGuideLinks(page, base) {
  await page.click('.steps a[href="#guide"]');
  const guide = page.frameLocator("#reader");
  await guide.locator("#copy-env").waitFor();
  const steps = guide.locator("main > h2");
  assert.equal(await steps.count(), 10);
  await guide.locator("body").evaluate(async () => Promise.all([...document.images].map(img => img.decode())));
  const jump = page.locator("#jump");
  await page.locator("#contents button[aria-current]").waitFor({state: "attached"});
  assert.equal(await jump.inputValue(), "0");
  const setup = guide.getByRole("heading", { name: "前置准备" });
  assert.equal(await jump.locator("option:checked").innerText(), await setup.innerText());
  assert.equal(await guide.locator(".cover li").count(), 2);
  assert(await guide.locator(".cover li").last().getByRole("link", { name: "充值 1 元" }).isVisible());
  await jump.selectOption("4");
  await page.waitForFunction(() => document.querySelector("#contents button[aria-current]").textContent.includes("API Key"));
  assert(await steps.nth(3).evaluate(h => Math.abs(h.getBoundingClientRect().top) < 2));
  assert(await page.evaluate(() => document.body.scrollWidth <= innerWidth));
  for (const href of ["/guide", pdf]) {
    const link = page.locator('a[href="' + href + '"]');
    const [tab] = await Promise.all([page.waitForEvent("popup"), link.click()]);
    await tab.waitForLoadState();
    assert.equal(tab.url(), new URL(href, base).href);
    assert.equal(await tab.evaluate(() => window.opener), null);
    await tab.close();
    assert.equal(page.url(), base + "/#guide");
  }
  await page.setViewportSize({ width: 1280, height: 820 });
  await page.waitForFunction(() => {
    const doc = document.querySelector("#reader").contentDocument;
    const headings = [...doc.querySelectorAll("main > h2")];
    const visible = headings.filter(h => h.getBoundingClientRect().top <= 48);
    return document.querySelector("#jump").selectedIndex === visible.length;
  });
  const menu = page.locator("#contents button");
  assert.equal(await menu.count(), 11);
  assert.equal(await menu.first().innerText(), await setup.innerText());
  await menu.nth(7).click();
  await page.waitForFunction(() => document.querySelector("#jump").value === "7");
  assert(await steps.nth(6).evaluate(h => Math.abs(h.getBoundingClientRect().top) < 2));
  // The bottom item is the custom registry. The middle one opens the ACR picker.
  assert((await guide.locator("main").innerText()).includes("使用自定义仓库中的镜像"));
  const picker = guide.locator('img[src$="fc-runtime.png"]');
  assert(await picker.evaluate(img => {
    const box = getComputedStyle(img.parentElement, "::after");
    const middle = (parseFloat(box.top) + img.height - parseFloat(box.bottom)) / 2;
    return parseFloat(box.left) > img.width * 0.4 && middle > img.height * 0.59 && middle < img.height * 0.7;
  }));
  await page.click('a[href="#config"]');
  await page.fill("#team", "keep-my-team");
  await page.click('.steps a[href="#guide"]');
  assert(await steps.nth(6).evaluate(h => Math.abs(h.getBoundingClientRect().top) < 2));
  await menu.first().click();
  assert(await setup.evaluate(h => h.getBoundingClientRect().top < innerHeight && h.getBoundingClientRect().top >= 0));
  await guide.locator('a[href$="#config"]').click();
  await page.locator("#settings").waitFor();
  assert.equal(await page.inputValue("#team"), "keep-my-team");
  await page.setViewportSize({ width: 360, height: 800 });
}

async function checkVideo(page, base, requests) {
  await page.setViewportSize({ width: 320, height: 740 });
  const nav = page.locator(".steps a");
  assert.deepEqual(await nav.allInnerTexts(), ["图文指南", "演示视频", "环境变量", "在线体验"]);
  const widths = await nav.evaluateAll(tabs => tabs.map(t => t.getBoundingClientRect().width));
  assert(Math.max(...widths) - Math.min(...widths) < 1);
  await page.click('.steps a[href="#guide"]');
  const link = page.frameLocator("#reader").locator('a[href$="#video"]');
  await link.click();
  await page.waitForURL(base + "/#video");
  const retry = page.locator("#retry-video");
  await retry.waitFor();
  assert.equal(await page.locator(".steps [aria-current]").getAttribute("href"), "#video");
  assert.equal(await page.getAttribute("#original", "href"), movie);
  assert.equal(await page.getAttribute("#original", "target"), "_blank");
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  assert.deepEqual(requests, ["GET"]);
  await retry.click();
  await retry.waitFor();
  assert.deepEqual(requests, ["GET", "GET"]);

  // Observe pause calls even though a failed media request cannot start playback.
  const video = page.locator("#recording");
  await video.evaluate(v => {
    v.pause = () => { v.dataset.paused = "yes"; };
    Object.defineProperty(document, "hidden", { configurable: true, value: true });
    document.dispatchEvent(new Event("visibilitychange"));
    delete document.hidden;
  });
  assert.equal(await video.getAttribute("data-paused"), "yes");
  await video.evaluate(v => delete v.dataset.paused);
  await page.click('#watch a[href="#guide"]');
  await page.locator("#reading").waitFor();
  assert.equal(await video.getAttribute("data-paused"), "yes");
  await page.click('.steps a[href="#video"]');
  await retry.waitFor();
  await page.click('.steps a[href="#config"]');
  await page.locator("#settings").waitFor();
  assert.equal(await page.inputValue("#team"), "keep-my-team");
  assert.equal(requests.length, 2);

  // Drive the player callbacks without relying on a particular browser codec in CI.
  await video.evaluate(v => {
    Object.defineProperty(v, "error", { value: null });
    Object.defineProperty(v, "currentTime", { writable: true, value: 0 });
    v.play = async () => { v.dataset.playedAt = String(v.currentTime); };
    document.querySelector("#video-error").hidden = true;
  });
  await page.click('.steps a[href="#video"]');
  const topics = page.locator("#topics button");
  const starts = [0, 32, 48, 88, 115, 162, 188, 244, 273, 290, 305, 384];
  assert.equal(await topics.count(), starts.length);
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  await topics.last().click();
  assert.equal(await video.getAttribute("data-played-at"), "384");
  assert.equal(await page.innerText("#topic"), "清理资源");
  await page.setViewportSize({ width: 650, height: 360 });
  await topics.last().click();
  assert(await video.evaluate(v => v.getBoundingClientRect().top >= -1 && v.getBoundingClientRect().bottom <= innerHeight + 1));
  await page.setViewportSize({ width: 1280, height: 820 });
  for (const [i, start] of starts.entries()) {
    const button = topics.nth(i);
    await button.press("Enter");
    assert.equal(await video.getAttribute("data-played-at"), String(start));
    assert.equal(await button.getAttribute("aria-current"), "step");
    assert.equal(await page.locator("#topics [aria-current]").count(), 1);
  }
  for (const [seconds, i] of [[31.99, 0], [32, 1], [305, 10], [88, 3]]) {
    await video.evaluate((v, seconds) => {
      v.currentTime = seconds;
      v.dispatchEvent(new Event("timeupdate"));
    }, seconds);
    assert.equal(await topics.nth(i).getAttribute("aria-current"), "step");
  }
  assert.equal(page.url(), base + "/#video");
  await page.setViewportSize({ width: 360, height: 800 });
}

async function checkEnvironment(page, queries) {
  await page.click('a[href="#config"]');
  await page.locator("#settings").waitFor();
  const cleanup = page.locator("#cleanup");
  assert(await cleanup.isVisible());
  assert.deepEqual(await cleanup.locator("a").evaluateAll(links => links.map(a => [a.href, a.target])), [
    ["https://console.aliyun.com/sandbox/cn-hangzhou/flash/sandbox-api-keys", "_blank"],
    ["https://qoder.com/account/integrations", "_blank"]
  ]);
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
  assert(await cleanup.isVisible());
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
    const assets = workshopPages();
    const csp = assets["/"].headers["Content-Security-Policy"];
    assert.equal(csp.split("; ").find(rule => rule.startsWith("media-src")), "media-src " + new URL(mp4).origin);
    assert(!assets["/guide"].headers["Content-Security-Policy"].includes(new URL(mp4).origin));
    const videoRequests = [];
    let answer;
    await page.context().route("**/*", route => {
      const req = route.request();
      if (req.url() === mp4) {
        videoRequests.push(req.method());
        return route.fulfill({ status: 403, body: "Unavailable" });
      }
      if (req.url() === pdf) {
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
      const url = new URL(req.url());
      if (url.origin === base && Object.hasOwn(assets, url.pathname)) {
        const { statusCode, body, headers } = assets[url.pathname];
        return route.fulfill({ status: statusCode, body, headers });
      }
      unexpected.push(req.url());
      return route.abort();
    });
    await page.goto(base);
    assert(await page.isVisible("#domain-form"));
    await page.context().grantPermissions(["clipboard-read", "clipboard-write"], { origin: base });
    await checkGuideLinks(page, base);
    assert.deepEqual(videoRequests, []);
    await checkVideo(page, base, videoRequests);
    assert.deepEqual(queries, []);
    assert.deepEqual(posts, []);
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
    await page.locator("#domain-form").evaluate(form => { form.requestSubmit(form.querySelector("#submit")); form.requestSubmit(form.querySelector("#submit")); });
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
    console.log("Workshop fixtures PASS: guide links, lazy video and retry, opt-in models, local JSON, reset, domain isolation, errors, mobile layout and clipboard.");
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
