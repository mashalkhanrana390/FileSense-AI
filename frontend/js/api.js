/**
 * FileSense AI — Secure Local API Client
 * Communicates with the locally hosted Flask backend using a per-session API token.
 */
const API = (() => {
  let baseUrl = window.location.origin;
  let token = "";
  let initPromise = null;

  async function init() {
    if (initPromise) return initPromise;
    initPromise = (async () => {
      // If hosted inside Electron, read config exposed by preload.js
      if (window.electronAPI && typeof window.electronAPI.getConfig === "function") {
        try {
          const cfg = await window.electronAPI.getConfig();
          if (cfg && cfg.apiUrl) baseUrl = cfg.apiUrl;
          if (cfg && cfg.apiToken) token = cfg.apiToken;
        } catch (err) {
          console.warn("Electron config fetch failed:", err);
        }
      }

      if (!token) {
        const res = await fetch(`${baseUrl}/api/session`, { cache: "no-store" });
        if (!res.ok) throw new Error("Unable to establish local API session.");
        const data = await res.json();
        token = data.token;
      }
      return { baseUrl, token };
    })();
    return initPromise;
  }

  async function request(path, options = {}) {
    await init();
    const headers = Object.assign(
      { "Content-Type": "application/json", "X-FileSense-Token": token },
      options.headers || {}
    );
    const res = await fetch(`${baseUrl}${path}`, {
      ...options,
      headers,
      cache: "no-store",
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || data.ok === false) {
      throw new Error(data.error || `Request failed (${res.status})`);
    }
    return data;
  }

  async function selectFolder() {
    if (window.electronAPI && typeof window.electronAPI.selectFolder === "function") {
      return await window.electronAPI.selectFolder();
    }
    const data = await request("/api/system/select-folder", { method: "POST" });
    return data.path || "";
  }

  async function openLocation(filePath) {
    if (!filePath) return;
    if (window.electronAPI && typeof window.electronAPI.openLocation === "function") {
      await window.electronAPI.openLocation(filePath);
      return;
    }
    await request("/api/system/open-location", {
      method: "POST",
      body: JSON.stringify({ path: filePath }),
    });
  }

  async function pollJob(jobId, onProgress) {
    return new Promise((resolve, reject) => {
      const timer = setInterval(async () => {
        try {
          const data = await request(`/api/jobs/${jobId}`);
          const job = data.job;
          if (onProgress) onProgress(job);
          if (job.status === "completed") {
            clearInterval(timer);
            resolve(job.result);
          } else if (job.status === "cancelled") {
            clearInterval(timer);
            reject(new Error("Operation cancelled."));
          } else if (job.status === "failed") {
            clearInterval(timer);
            reject(new Error(job.error || "Background job failed."));
          }
        } catch (err) {
          clearInterval(timer);
          reject(err);
        }
      }, 350);
    });
  }

  function getDownloadUrl(filename) {
    return `${baseUrl}/api/reports/download/${encodeURIComponent(filename)}?token=${encodeURIComponent(token)}`;
  }

  return {
    init,
    get: (p) => request(p, { method: "GET" }),
    post: (p, body) => request(p, { method: "POST", body: JSON.stringify(body || {}) }),
    put: (p, body) => request(p, { method: "PUT", body: JSON.stringify(body || {}) }),
    selectFolder,
    openLocation,
    pollJob,
    getDownloadUrl,
  };
})();
