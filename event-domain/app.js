"use strict";

const form = document.getElementById("domain-form");
const endpoint = document.getElementById("endpoint");
const submit = document.getElementById("submit");
const label = submit.querySelector("span");
const initialLabel = label.textContent;
const statusText = document.getElementById("status");
const error = document.getElementById("error");
const result = document.getElementById("result");
const url = document.getElementById("url");
const openLink = document.getElementById("open");
const feedback = document.getElementById("feedback");
const originPattern = /^https:\/\/[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.cn-hangzhou\.fcapp\.run\/?$/i;
const previewPattern = /^https?:\/\/([a-z0-9-]{1,63}\.fcv3\.\d{8,20}\.cn-hangzhou\.fc\.devsapp\.net)\/ui$/;
const unknown = "暂时无法确认申请结果。请先到 FC 的「域名管理」核对绑定，再决定是否重新申请。";

document.getElementById("play").disabled = submit.disabled = false;
endpoint.addEventListener("input", () => {
  if (endpoint.readOnly) return;
  endpoint.removeAttribute("aria-invalid");
  error.textContent = feedback.textContent = "";
  result.hidden = true;
  openLink.removeAttribute("href");
  url.textContent = "";
  label.textContent = initialLabel;
  submit.disabled = false;
});

function openPlayground(address) {
  const tab = window.open("/play", "_blank");
  if (!tab) {
    error.textContent = "浏览器拦截了新标签页。请允许此网站打开弹窗后再点击「在线体验」。";
    return;
  }
  // Hand off only the trigger origin to this tab, never the configuration form or secrets.
  const ready = event => {
    if (event.origin !== location.origin || event.source !== tab || event.data !== "workshop-ready") return;
    window.removeEventListener("message", ready);
    clearTimeout(timer);
    tab.postMessage({endpoint: new URL(address).origin}, location.origin);
  };
  window.addEventListener("message", ready);
  const timer = setTimeout(() => window.removeEventListener("message", ready), 30000);
}

form.addEventListener("submit", async event => {
  event.preventDefault();
  const address = endpoint.value.trim();
  if (!originPattern.test(address)) {
    endpoint.setAttribute("aria-invalid", "true");
    error.textContent = "请粘贴以 https:// 开头、以 .cn-hangzhou.fcapp.run 结尾的公网地址，去掉路径和参数。";
    endpoint.focus();
    return;
  }
  if (event.submitter !== submit) {
    error.textContent = "";
    openPlayground(address);
    return;
  }
  if (submit.disabled) return;
  submit.disabled = endpoint.readOnly = true;
  submit.setAttribute("aria-busy", "true");
  label.textContent = "正在申请…";
  error.textContent = "";
  statusText.textContent = "正在向你的函数申请并绑定域名，请保持页面打开。";
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 135000);
  try {
    const response = await fetch("/api/domain", {
      method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({endpoint: address}), redirect: "error",
      credentials: "omit", signal: controller.signal
    });
    const data = await response.json();
    if (!response.ok) {
      error.textContent = typeof data.error === "string" && data.error ? data.error : unknown;
      return;
    }
    const matched = typeof data.url === "string" && previewPattern.exec(data.url);
    if (!matched || matched[1] !== data.domain_name) {
      error.textContent = unknown;
      return;
    }
    url.textContent = openLink.href = data.url;
    document.getElementById("http-notice").hidden = openLink.protocol !== "http:";
    result.hidden = false;
    document.getElementById("ready").focus();
  } catch {
    error.textContent = unknown;
  } finally {
    clearTimeout(timer);
    statusText.textContent = "";
    submit.removeAttribute("aria-busy");
    label.textContent = result.hidden ? initialLabel : "已生成";
    submit.disabled = !result.hidden;
    endpoint.readOnly = false;
  }
});

document.getElementById("copy").addEventListener("click", async () => {
  let copied = false;
  if (navigator.clipboard?.writeText) {
    try {
      await navigator.clipboard.writeText(url.textContent);
      copied = true;
    } catch { /* A denied permission leaves manual selection available. */ }
  }
  if (!copied) {
    window.getSelection().selectAllChildren(url);
    if (!navigator.clipboard) {
      // Plain HTTP does not expose the async clipboard API.
      try { copied = document.execCommand("copy"); } catch { /* Keep the selection. */ }
    }
  }
  feedback.textContent = copied ? "网址已复制" : "已选中网址，请手动复制。";
});

// Keep the credential-bearing form separate from the public trigger form.
// Only a deliberate lookup sends the PAT. No draft goes into browser storage.
const byId = id => document.getElementById(id);
const settings = byId("settings");
const pat = byId("pat");
const lookup = byId("lookup");
const models = byId("models");
const manual = byId("manual");
const modelId = byId("model-id");
const chosen = byId("chosen");
const configStatus = byId("config-status");
const lookupStatus = byId("lookup-status");
const standard = "mode-8c1e23a59a97435baf5fb5acd977e18e";
let pending;

// Build the step list from the packaged guide so the two views stay in sync.
const reader = byId("reader");
const jump = byId("jump");
reader.addEventListener("load", () => {
  const doc = reader.contentDocument;
  if (!doc?.querySelector(".cover")) return;
  // Keep the participant's draft in this tab. Console links still open separately.
  for (const link of doc.querySelectorAll('a[href^="https://event.serverless-sandbox.com/#"]')) {
    if (!["#video", "#config", "#domain"].includes(link.hash)) continue;
    link.href = "/" + link.hash;
    link.target = "_parent";
  }
  doc.getElementById("copy-env").textContent = "复制空白模板";
  const headings = [...doc.querySelectorAll(".cover, main > h2")];
  const contents = byId("contents");
  const steps = headings.map((heading, i) => {
    const title = i ? heading.textContent.split("　").at(-1) : heading.querySelector("h2").textContent;
    const item = document.createElement("li");
    const button = document.createElement("button");
    button.textContent = title;
    button.type = "button";
    button.addEventListener("click", () => heading.scrollIntoView({behavior: "instant"}));
    item.append(button);
    return item;
  });
  contents.replaceChildren(...steps);
  jump.replaceChildren(...steps.map((item, i) => new Option(
    i ? headings[i].textContent : item.textContent, String(i)
  )));
  jump.disabled = false;
  jump.onchange = () => headings[jump.selectedIndex].scrollIntoView({behavior: "instant"});
  function markStep() {
    if (byId("reading").hidden) return;
    let current = 0;
    for (const [i, heading] of headings.entries()) {
      if (heading.getBoundingClientRect().top <= 48) current = i;
    }
    if (doc.documentElement.scrollTop + doc.documentElement.clientHeight >= doc.documentElement.scrollHeight - 1) {
      current = steps.length - 1;
    }
    if (steps[current].firstChild.hasAttribute("aria-current") && jump.selectedIndex === current) return;
    jump.selectedIndex = current;
    for (const [i, item] of steps.entries()) {
      if (i === current) item.firstChild.setAttribute("aria-current", "step");
      else item.firstChild.removeAttribute("aria-current");
    }
  }
  doc.addEventListener("scroll", markStep);
  new ResizeObserver(markStep).observe(reader);
});

const recording = byId("recording");
const chapters = [
  [0, "获取 Qoder 令牌并选模型"],
  [32, "登录阿里云，选择 Team"],
  [48, "创建 Sandbox 模板"],
  [88, "获取 Team ID 和 API Key"],
  [115, "创建 RAM 策略和角色"],
  [162, "给角色授权"],
  [188, "创建 FC Web 函数"],
  [244, "粘贴环境变量"],
  [273, "复制触发器公网地址"],
  [290, "申请体验域名"],
  [305, "体验 Agents API"],
  [384, "清理资源"]
];
function reloadVideo() {
  byId("video-error").hidden = true;
  recording.load();
}
const topics = chapters.map(([start, title], index) => {
  const button = document.createElement("button");
  button.type = "button";
  const time = document.createElement("span");
  time.textContent = Math.floor(start / 60) + ":" + String(start % 60).padStart(2, "0");
  button.append(index < 10 ? String(index + 1).padStart(2, "0") + "　" + title : title, time);
  button.addEventListener("click", () => {
    if (recording.error) reloadVideo();
    recording.currentTime = start;
    markChapter();
    recording.scrollIntoView({ block: "nearest" });
    recording.play().catch(() => { /* Native controls remain available if play is interrupted. */ });
  });
  return button;
});
byId("topics").append(...topics);
function markChapter() {
  let index = chapters.length - 1;
  while (index > 0 && chapters[index][0] > recording.currentTime) index--;
  if (topics[index].hasAttribute("aria-current")) return;
  byId("topics").querySelector("[aria-current]")?.removeAttribute("aria-current");
  topics[index].setAttribute("aria-current", "step");
  byId("topic").textContent = chapters[index][1];
}
markChapter();
recording.addEventListener("timeupdate", markChapter);
recording.addEventListener("seeking", markChapter);
recording.addEventListener("error", () => { byId("video-error").hidden = false; });
window.addEventListener("pagehide", () => recording.pause());
byId("retry-video").addEventListener("click", reloadVideo);
document.addEventListener("visibilitychange", () => {
  if (document.hidden) recording.pause();
});

function showPage() {
  const config = location.hash === "#config" || location.hash === "#models";
  const reading = location.hash === "#guide";
  const watching = location.hash === "#video";
  const active = config ? "#config" : reading || watching ? location.hash : "#domain";
  byId("watch").hidden = !watching;
  if (watching && !recording.hasAttribute("src")) recording.src = recording.dataset.src;
  if (!watching) recording.pause();
  settings.hidden = !config;
  byId("issuance").hidden = active !== "#domain";
  byId("reading").hidden = !reading;
  document.body.classList.toggle("reading", reading);
  document.body.classList.toggle("watching", watching);
  if (reading && !reader.hasAttribute("src")) reader.src = "/guide";
  for (const tab of document.querySelectorAll(".steps a")) {
    if (tab.hash === active) tab.setAttribute("aria-current", "page");
    else tab.removeAttribute("aria-current");
  }
}
window.addEventListener("hashchange", showPage);
showPage();

function notice(node, message = "", failed = false) {
  node.textContent = message;
  node.classList.toggle("failed", failed);
}

function selection() {
  const id = models.hidden ? modelId.value.trim() : models.value;
  chosen.textContent = id;
  byId("selected").hidden = !id || models.hidden;
  notice(byId("id-feedback"));
  notice(configStatus);
  return id;
}

function resetModels() {
  pending?.abort();
  pending = undefined;
  manual.disabled = lookup.disabled = false;
  models.replaceChildren(new Option("请先查询模型", ""));
  models.disabled = true;
  modelId.value = "";
  notice(lookupStatus);
  selection();
}
function manualMode(on) {
  lookupStatus.hidden = on;
  models.hidden = on;
  modelId.hidden = !on;
  manual.textContent = on ? "从列表选择" : "手动填 ID";
  document.querySelector(".model-row label").htmlFor = on ? "model-id" : "models";
  selection();
}
models.addEventListener("change", selection);
manual.addEventListener("click", () => {
  manualMode(!models.hidden);
  if (models.hidden) modelId.focus();
});
pat.addEventListener("input", resetModels);
settings.addEventListener("input", () => {
  notice(configStatus);
  byId("switch-warning").hidden = byId("ui-on").checked && byId("domain-on").checked;
  byId("switch-warning").textContent = byId("ui-on").checked
    ? "仍可在线体验。如需独立链接，请开启「允许申请域名」。"
    : "在线体验和申请域名都需要开启「体验页」。";
});

lookup.addEventListener("click", async () => {
  if (pending) return;
  if (!pat.value.trim()) {
    lookupStatus.hidden = false;
    notice(lookupStatus, "请先粘贴 Qoder PAT。", true);
    pat.focus();
    return;
  }
  resetModels();
  manualMode(false);
  manual.disabled = lookup.disabled = true;
  notice(lookupStatus, "正在查询当前账号的模型…");
  const controller = new AbortController();
  pending = controller;
  const timer = setTimeout(() => controller.abort(), 20000);
  try {
    const response = await fetch("/api/models", {
      method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({pat: pat.value.trim()}), redirect: "error", credentials: "omit",
      signal: controller.signal, cache: "no-store"
    });
    const data = await response.json();
    if (pending !== controller) return;
    if (!response.ok) {
      notice(lookupStatus, data.error || "查询失败，请重试。", true);
      return;
    }
    if (!data.models?.length) {
      notice(lookupStatus, "未查到可用模型，请检查账号权限。", true);
      return;
    }
    models.replaceChildren(new Option("请选择本次体验的模型", ""));
    for (const {id, name} of data.models) models.add(new Option(name, id));
    models.disabled = false;
    if (data.models.some(m => m.id === standard)) models.value = standard;
    notice(lookupStatus, "查到 " + data.models.length + " 个模型，请在下方确认选择。");
    selection();
  } catch {
    if (pending === controller) notice(lookupStatus, "暂时无法查询模型，请稍后重试。", true);
  } finally {
    clearTimeout(timer);
    if (pending === controller) {
      pending = undefined;
      manual.disabled = lookup.disabled = false;
    }
  }
});

byId("copy-id").addEventListener("click", async () => {
  const id = chosen.textContent;
  try {
    await navigator.clipboard.writeText(id);
    if (chosen.textContent === id) notice(byId("id-feedback"), "已复制模型 ID。");
  } catch {
    if (chosen.textContent !== id) return;
    window.getSelection().selectAllChildren(chosen);
    notice(byId("id-feedback"), "已选中模型 ID，请手动复制。");
  }
});

function environment() {
  const fields = {
    QODER_PAT: pat, MODEL_NAME: models.hidden ? modelId : models,
    SANDBOX_TEMPLATE_NAME: byId("template-name"), SANDBOX_TEAM_ID: byId("team"),
    SANDBOX_API_KEY: byId("key"), EXAMPLE_NAME: byId("function-name")
  };
  const values = {AGENT_ID: "qoder", SANDBOX_REGION: "cn-hangzhou"};
  for (const [key, field] of Object.entries(fields)) {
    if (!field.value.trim()) {
      notice(configStatus, key === "MODEL_NAME" ? "请查询并选择模型，或手动填入模型 ID。" : "请填写 " + key + "。", true);
      (field.disabled ? pat : field).focus();
      return;
    }
    values[key] = field.value.trim();
  }
  values.AGENTS_API_UI_ENABLED = String(byId("ui-on").checked);
  values.AGENTS_API_DOMAIN_ENABLED = String(byId("domain-on").checked);
  return JSON.stringify(values, null, 2);
}
byId("copy-json").addEventListener("click", async () => {
  const text = environment();
  if (!text) return;
  try {
    await navigator.clipboard.writeText(text);
    notice(configStatus, "已复制完整 JSON。请在 FC「环境变量」里选择 JSON 格式并粘贴。");
  } catch {
    notice(configStatus, "浏览器未允许复制，请下载 JSON 后用文本编辑器打开。", true);
  }
});
byId("save-json").addEventListener("click", () => {
  const text = environment();
  if (!text) return;
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([text + "\n"], {type: "application/json"}));
  link.download = "qoder-fc-env.json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  notice(configStatus, "已生成 qoder-fc-env.json，请妥善保存。");
});

function clearSettings() {
  for (const input of settings.querySelectorAll("input")) {
    if (input.type === "checkbox") input.checked = input.defaultChecked;
    else input.value = input.defaultValue;
  }
  byId("switch-warning").hidden = true;
  manualMode(false);
  resetModels();
}
byId("reset").addEventListener("click", clearSettings);
window.addEventListener("pagehide", clearSettings);
