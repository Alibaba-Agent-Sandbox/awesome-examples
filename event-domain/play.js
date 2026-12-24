"use strict";

(() => {
  const parent = window.opener;
  const brand = document.querySelector(".brand");
  brand.href = "/#domain";
  brand.lastElementChild.textContent = "返回活动页";
  document.body.classList.add("workshop");
  brand.title = "返回活动页";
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
      document.title = new URL(origin).hostname + " · Qoder 在线体验";
      resolve(origin);
    };
    const timer = setTimeout(() => location.replace("/#domain"), 10000);
    window.addEventListener("message", receive);
    if (parent) parent.postMessage("workshop-ready", location.origin);
    else location.replace("/#domain");
  });

  async function send(path, init) {
    const endpoint = await target;
    const url = new URL(path, endpoint);
    const probe = path === "/ui/config" && init.method === "GET";
    if (url.origin !== endpoint || (!probe && !/^\/v1\/agents\/sessions(?:\/|$)/.test(url.pathname))) {
      throw new Error("不支持该操作。");
    }
    if (!relay) {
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
    const headers = {...init.headers};
    delete headers["Content-Type"];
    const payload = {endpoint, method: init.method, path, headers, body: init.body && JSON.parse(init.body)};
    const response = await fetch("/api/play", {...init, method: "POST",
      headers: {"Content-Type": "application/json"}, body: JSON.stringify(payload)});
    // The outer FC request belongs to the workshop, not to the participant's function.
    const upstream = new Headers();
    for (const [from, to] of [["Content-Type", "Content-Type"], ["X-Workshop-Fc-Id", "X-Fc-Request-Id"],
      ["X-Workshop-Request-Id", "X-Request-Id"]]) {
      if (response.headers.has(from)) upstream.set(to, response.headers.get(from));
    }
    return new Response(response.body, {status: response.status, headers: upstream});
  }

  window.workshopTransport = {
    send,
    get origin() { return origin; },
    get label() { return (relay ? "活动页转发" : "浏览器直连") + " · 已连接"; }
  };
})();
