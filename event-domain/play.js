"use strict";

(() => {
  const parent = window.opener;
  const brand = document.querySelector(".brand");
  brand.href = "/#domain";
  brand.lastElementChild.textContent = "返回活动页";
  document.body.classList.add("workshop");
  const host = document.createElement("span");
  host.id = "workshop-target";
  brand.after(host);
  let relay = false, origin;
  const target = new Promise(resolve => {
    const receive = event => {
      if (event.origin !== location.origin || event.source !== parent) return;
      const endpoint = event.data?.endpoint;
      if (typeof endpoint !== "string" || !/^https:\/\/[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.cn-hangzhou\.fcapp\.run$/.test(endpoint)) return;
      window.removeEventListener("message", receive);
      clearTimeout(timer);
      window.opener = null;
      origin = endpoint;
      const hostname = new URL(origin).hostname;
      host.textContent = "目标函数  " + hostname;
      host.title = origin;
      document.title = hostname + " · Qoder 在线体验";
      resolve(origin);
    };
    const timer = setTimeout(() => location.replace("/#domain"), 10000);
    window.addEventListener("message", receive);
    if (parent) parent.postMessage("workshop-ready", location.origin);
    else location.replace("/#domain");
  });

  async function send(record, init) {
    const {path} = record;
    const endpoint = await target;
    const url = new URL(path, endpoint);
    const probe = path === "/ui/config" && init.method === "GET";
    if (url.origin !== endpoint || (!probe && !/^\/v1\/agents\/sessions(?:\/|$)/.test(url.pathname))) {
      throw new Error("不支持该操作。");
    }
    record.target = url.href;
    if (!relay) {
      record.source = "目标函数";
      // Check CORS before the first write. Never replay a mutation on another transport.
      if (!probe) return fetch(url, init);
      try {
        return await fetch(url, {...init, signal: AbortSignal.timeout(8000),
          headers: {"Content-Type": "application/json", "Idempotency-Key": "probe"}});
      } catch (error) {
        if (init.signal.aborted) throw error;
        relay = true;
      }
    }
    record.viaRelay = true;
    record.source = "来源未确认";
    const headers = {...init.headers};
    delete headers["Content-Type"];
    const payload = {endpoint, method: init.method, path, headers, body: init.body && JSON.parse(init.body)};
    const response = await fetch("/api/play", {...init, method: "POST",
      headers: {"Content-Type": "application/json"}, body: JSON.stringify(payload)});
    // The outer FC request belongs to the workshop, not to the participant's function.
    const source = response.headers.get("X-Workshop-Source");
    if (source === "target") record.source = "目标函数";
    if (source === "relay") record.source = "活动页转发";
    record.upstreamStatus = response.headers.get("X-Workshop-Upstream-Status");
    record.relayId = response.headers.get("X-Fc-Request-Id");
    const upstream = new Headers();
    for (const [from, to] of [["Content-Type", "Content-Type"], ["X-Workshop-Fc-Id", "X-Fc-Request-Id"],
      ["X-Workshop-Request-Id", "X-Request-Id"]]) {
      if (response.headers.has(from)) upstream.set(to, response.headers.get(from));
    }
    return new Response(response.body, {status: response.status, headers: upstream});
  }

  function details(record) {
    const fields = [["目标请求", record.target ? record.method + " " + record.target : "等待连接"]];
    if (record.viaRelay) {
      fields.push(["浏览器请求", "POST " + location.origin + "/api/play"],
        ["活动页 FC Request ID", record.relayId], ["目标 HTTP 状态", record.upstreamStatus || "未确认"]);
    }
    if (typeof record.status === "number") fields.push(["响应来源", record.source]);
    return fields;
  }

  function failure(record, reason) {
    const {method, path, source, upstreamStatus} = record;
    let step = "读取会话";
    if (path === "/ui/config") step = "检查连接";
    else if (path === "/v1/agents/sessions") step = "创建沙箱";
    else if (method === "POST") step = path.endsWith("/events") ? "提交任务" : path.endsWith("/files") ? "上传文件" : "更新会话";
    else if (method === "DELETE") step = /\/(files|artifacts)\//.test(path) ? "删除文件" : "释放会话";
    else if (path.endsWith("/content") || path.endsWith("/result.md")) step = "下载文件";
    const targetStatus = source === "活动页转发" && upstreamStatus ? "（目标 HTTP " + upstreamStatus + "）" : "";
    const hint = {
      play_invalid_response: "目标未返回预期的 Agents API 数据，请核对触发器地址和认证方式。",
      play_unreachable: "活动服务未能取得函数响应，请检查公网访问。",
      play_timeout: "等待函数响应超时。",
      sandbox_control_failed: "请核对 Sandbox API Key、Team ID 和模板配置，并查看目标函数日志。",
      sandbox_worker_not_ready: "请检查 Sandbox 模板的启动命令和服务端口。"
    }[reason];
    const uncertain = method !== "GET" && record.status >= 500 ? " 操作可能已生效，请先核对会话和实例。" : "";
    return step + "失败 · " + source + targetStatus + " · HTTP " + record.status + " · " + reason
      + (typeof hint === "string" ? "。" + hint : "") + uncertain;
  }

  window.workshopTransport = {
    send, details, failure,
    get origin() { return origin; },
    get label() { return (relay ? "活动页转发" : "浏览器直连") + " · 已连接"; }
  };
})();
