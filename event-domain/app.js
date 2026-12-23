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

submit.disabled = false;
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

form.addEventListener("submit", async event => {
  event.preventDefault();
  if (submit.disabled) return;
  const address = endpoint.value.trim();
  if (!originPattern.test(address)) {
    endpoint.setAttribute("aria-invalid", "true");
    error.textContent = "请粘贴以 https:// 开头、以 .cn-hangzhou.fcapp.run 结尾的公网地址，去掉路径和参数。";
    endpoint.focus();
    return;
  }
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
