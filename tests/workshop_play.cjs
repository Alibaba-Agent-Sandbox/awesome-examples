// Exercise the actual event ZIP and CSP. All participant requests stay in Chromium fixtures.
const assert = require("node:assert/strict");
const { execFileSync } = require("node:child_process");
const { readFile } = require("node:fs/promises");
const { chromium } = require("playwright");

const site = "https://workshop.example.invalid";
const trigger = "https://demo.cn-hangzhou.fcapp.run";
const root = "/v1/agents/sessions";
const sid = "sbx-test." + "a".repeat(32);
const session = root + "/" + sid;
const turn = { id: "turn_" + "b".repeat(32), created_at: 123, status: "completed", output_text: "Total **38**" };
const artifact = { id: "art_" + "c".repeat(32), path: "summary.json", size_bytes: 12 };
const fcId = "1-01234567-89abcd-0123456789ab";
const relayId = "1-12345678-abcdef-123456789abc";
const requestId = "req_" + "d".repeat(32);

const assets = JSON.parse(execFileSync(process.env.PYTHON || "python3", ["-c", `
import json, runpy, sys, tempfile, zipfile
from pathlib import Path
from scripts.package_event import package
with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    package(folder)
    with zipfile.ZipFile(folder / "event-page.zip") as archive:
        archive.extractall(folder)
    sys.path.insert(0, tmp)
    handler = runpy.run_path(str(folder / "event_page.py"))["handler"]
    paths = ["/", "/play", "/play.js", "/app.js", "/style.css", "/ui/style.css", "/ui/app.js", "/ui/openapi.json",
             "/ui/vendor/marked.js", "/ui/vendor/purify.js",
             "/ui/guides/images/experience/architecture.png", "/ui/guides/images/experience/qoder-two-turns.png"]
    print(json.dumps({path: handler(json.dumps({"rawPath": path, "requestContext": {"http": {"method": "GET"}}}), None)
                      for path in paths}))
`], { maxBuffer: 4 * 1024 * 1024 }));

async function exercise(browser, relay) {
  const ctx = await browser.newContext();
  ctx.setDefaultTimeout(8000);
  const writes = [], problems = [];
  let directChecks = 0, createFailure, failConfig = false;
  let delayItems = false, delayedReadFinished = false;
  await ctx.addInitScript(() => {
    window.handoffs = [];
    window.addEventListener("message", event => {
      if (event.source === window.opener) window.handoffs.push(event.data);
    });
  });
  ctx.on("weberror", error => problems.push(error.error().message));
  await ctx.route("**/*", async route => {
    const req = route.request(), url = new URL(req.url());
    if (/private-test-/.test(req.url() + JSON.stringify(req.headers()) + req.postData())) problems.push("credential leak");
    const asset = url.origin === site && req.method() === "GET" && assets[url.pathname];
    if (asset) return route.fulfill({ status: asset.statusCode, headers: asset.headers,
      body: asset.isBase64Encoded ? Buffer.from(asset.body, "base64") : asset.body });
    if (url.origin === trigger && req.method() === "OPTIONS") {
      return route.fulfill({ status: 204, headers: { "Access-Control-Allow-Origin": site,
        "Access-Control-Allow-Methods": "GET, POST, DELETE", "Access-Control-Allow-Headers": "*" } });
    }
    const viaRelay = req.url() === site + "/api/play" && req.method() === "POST";
    if (!viaRelay && url.origin !== trigger) {
      problems.push(req.url());
      return route.abort();
    }
    const call = viaRelay ? req.postDataJSON() : { endpoint: url.origin, method: req.method(),
      path: url.pathname + url.search, headers: req.headers(), body: req.postData() && req.postDataJSON() };
    if (viaRelay && Object.keys(call.headers || {}).some(h => !["Idempotency-Key", "OpenAI-Beta"].includes(h))) {
      problems.push("unsupported relay headers");
    }
    const path = call.path.split("?")[0];
    if (!viaRelay && path === "/ui/config") {
      directChecks++;
      if (!call.headers["idempotency-key"]) problems.push("missing CORS probe header");
      if (relay) return route.abort("failed"); // Simulate an unreadable cross-origin probe.
    }
    if (call.endpoint !== trigger || viaRelay !== relay) problems.push("unexpected transport or endpoint");
    const headers = relay ? { "X-Workshop-Fc-Id": fcId, "X-Workshop-Request-Id": requestId,
      "X-Fc-Request-Id": relayId, "X-Workshop-Source": "target", "X-Workshop-Upstream-Status": "200" } :
      { "Access-Control-Allow-Origin": site, "Access-Control-Expose-Headers": "X-Fc-Request-Id, X-Request-Id",
        "X-Fc-Request-Id": fcId, "X-Request-Id": requestId };
    const reply = (json, status = 200, upstreamStatus = status) => {
      if (relay) headers["X-Workshop-Upstream-Status"] = String(upstreamStatus);
      return route.fulfill({ status, headers, json });
    };
    if (call.method !== "GET") writes.push(call);
    if (path === "/ui/config") {
      if (failConfig) return relay ? reply({ agent: "codex" }) : reply({ error: { code: "forbidden" } }, 403);
      return reply({ agent: "qoder", model: "test" });
    }
    if (path === root && createFailure === "lost") return route.abort("failed");
    if (path === root && createFailure === "target") return reply({ error: { code: "sandbox_control_failed" } }, 502);
    if (path === root && createFailure === "relay") {
      headers["X-Workshop-Source"] = "relay";
      return reply({ error: { code: "play_invalid_response" } }, 502, 403);
    }
    if (path === root) return reply({ id: sid }, 201);
    if (path === session && call.method === "DELETE") {
      if (relay && !delayedReadFinished) problems.push("released while the poll was still reading items");
      return reply({ id: sid, deleted: true });
    }
    if (path === session) return reply({ id: sid, status: relay && !delayItems ? "in_progress" : "idle" });
    if (path === session + "/items" && delayItems) {
      await new Promise(resolve => setTimeout(resolve, 900));
      delayedReadFinished = true;
    }
    if (path === session + "/events") return reply(turn, 202);
    if (path === session + "/artifacts/" + artifact.id + "/content") {
      return route.fulfill({ headers, contentType: "application/octet-stream", body: Buffer.from('{"total":38}') });
    }
    const lists = { "/turns": [turn], "/items": [], "/files": [], "/artifacts": [artifact], ["/turns/" + turn.id + "/events"]: [] };
    if (path.startsWith(session + "/") && lists[path.slice(session.length)]) return reply({ data: lists[path.slice(session.length)] });
    problems.push(path);
    return route.abort();
  });

  const page = await ctx.newPage();
  await page.goto(site + "/#config");
  await page.fill("#pat", "private-test-pat");
  await page.fill("#key", "private-test-key");
  await page.click('a[href="#domain"]');
  await page.fill("#endpoint", trigger + "/ui");
  await page.click("#play");
  assert.equal(await page.getAttribute("#endpoint", "aria-invalid"), "true");
  assert.equal(ctx.pages().length, 1);
  assert.equal(directChecks, 0);
  await page.fill("#endpoint", trigger + "/");
  const open = async () => (await Promise.all([ctx.waitForEvent("page"),
    relay ? page.press("#endpoint", "Enter") : page.click("#play")]))[0];
  const play = await open();
  await play.locator("#connection-label").filter({ hasText: "已连接" }).waitFor();
  assert((await play.innerText("#workshop-target")).includes(new URL(trigger).hostname));
  assert.equal(play.url(), site + "/play");
  assert.deepEqual(await play.evaluate(() => window.handoffs), [{ endpoint: trigger }]);
  assert(await play.evaluate(() => window.opener === null));
  assert.equal(directChecks, 1);
  assert.equal(writes.length, 0);
  await play.setViewportSize({width: 320, height: 740});
  assert(await play.isVisible("#connection-label"));
  assert(await play.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  await play.setViewportSize({width: 1280, height: 800});
  await play.fill("#prompt", "Compute total");
  await play.click("#send-task");
  await play.locator("#messages strong").filter({ hasText: "38" }).waitFor();
  const [file] = await Promise.all([play.waitForEvent("download"), play.click("#artifacts button")]);
  assert.equal(await readFile(await file.path(), "utf8"), '{"total":38}');
  await play.click("#http-open");
  await play.locator("#request-list").getByText("POST " + root, { exact: true }).click();
  const field = label => play.locator("#request-detail").getByText(label, { exact: true })
    .evaluate(el => el.nextElementSibling.textContent);
  assert.equal(await field("目标请求"), "POST " + trigger + root);
  assert.equal(await field("Request ID"), requestId);
  assert.equal(await field("目标 FC Request ID"), fcId);
  if (relay) {
    assert.equal(await field("浏览器请求"), "POST " + site + "/api/play");
    assert.equal(await field("活动页 FC Request ID"), relayId);
    assert.equal(await field("目标 HTTP 状态"), "201");
  }
  await play.click('#http-drawer [data-close]');
  if (relay) {
    // Release during the automatic poll, not during the initial blocking submit.
    delayItems = true;
    await play.waitForRequest(req => req.url() === site + "/api/play" && req.postDataJSON().path.startsWith(session + "/items?"));
  }
  await play.click("#delete-session");
  await play.click('#confirm-dialog button[value="confirm"]');
  await play.locator("#delete-session").waitFor({ state: "hidden" });
  assert.deepEqual(writes.map(c => [c.method, c.path]), [["POST", root], ["POST", session + "/events"], ["DELETE", session]]);
  assert.equal(writes[1].body.events[0].input[0].content[0].text, "Compute total");
  assert.match(new Headers(writes[1].headers).get("Idempotency-Key"), /^[0-9a-f]{32}$/);
  if (!relay) {
    // A lost write response can still mean a billable sandbox exists. Never replay it through the relay.
    createFailure = "lost";
    await play.fill("#prompt", "Send once");
    await play.click("#send-task");
    await play.locator("#notice").filter({ hasText: "请求未取得响应" }).waitFor();
    assert.equal(writes.length, 4);
  } else {
    for (const [source, message] of [["target", /目标函数.*HTTP 502.*sandbox_control_failed/],
                                    ["relay", /活动页.*403.*HTTP 502.*play_invalid_response/]]) {
      createFailure = source;
      await play.fill("#prompt", "Check " + source);
      await play.click("#send-task");
      await play.locator("#notice").filter({ hasText: message }).waitFor();
    }
  }
  await play.close();
  // A readable HTTP denial must not trigger another transport. A non-Qoder function cannot start tasks.
  failConfig = true;
  const failed = await open();
  await failed.locator("#connection-label").filter({ hasText: "连接失败" }).waitFor();
  assert.match(await failed.innerText("#notice"), relay ? /Qoder/ : /403/);
  for (const id of ["#send-task", "#resume-open", "#api-send", "#upload", "#copy-curl", "#sample-task"]) assert(await failed.isDisabled(id));
  assert.equal(directChecks, 2);
  assert.equal(writes.length, relay ? 5 : 4);
  assert.deepEqual(problems, []);
  await ctx.close();
}

(async () => {
  const browser = await chromium.launch(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {});
  try {
    await exercise(browser, false);
    await exercise(browser, true);
    console.log("Workshop Playground PASS: direct, relay, isolated credentials, task, download, request IDs and release.");
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
