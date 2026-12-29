/**
 * FileSense AI — Main Application Controller
 * Handles navigation, theme, custom titlebar controls, toasts, modals, and active background jobs.
 */
const App = (() => {
  const NAV_ITEMS = [
    { id: "dashboard", label: "Dashboard", icon: "dashboard" },
    { id: "organizer", label: "File Organizer", icon: "organizer" },
    { id: "duplicates", label: "Duplicate Detector", icon: "duplicates" },
    { id: "large-files", label: "Large File Finder", icon: "large" },
    { id: "storage", label: "Storage Analyzer", icon: "storage" },
    { id: "search", label: "File Search", icon: "search" },
    { id: "renamer", label: "Bulk Renamer", icon: "renamer" },
    { id: "backup", label: "Backup Manager", icon: "backup" },
    { id: "reports", label: "Reports", icon: "reports" },
    { id: "history", label: "Activity History", icon: "history" },
    { id: "settings", label: "Settings", icon: "settings" },
    { id: "about", label: "About FileSense AI", icon: "about" },
  ];

  let activeFolder = "";
  let activeJobId = null;
  let settings = {};
  const pageHooks = {};

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function formatBytes(bytes) {
    let size = Math.max(0, Number(bytes) || 0);
    const units = ["B", "KB", "MB", "GB", "TB", "PB"];
    let idx = 0;
    while (size >= 1024 && idx < units.length - 1) {
      size /= 1024;
      idx++;
    }
    return idx === 0 ? `${Math.round(size)} B` : `${size.toFixed(2)} ${units[idx]}`;
  }

  function toast(title, message = "", type = "info", duration = 3800) {
    const container = document.getElementById("toast-container");
    const el = document.createElement("div");
    el.className = `toast ${type}`;
    const iconName = type === "success" ? "check" : type === "error" ? "alert" : type === "warning" ? "alert" : "sparkles";
    el.innerHTML = `
      <div style="margin-top:1px;color:${
        type === "success" ? "var(--accent-emerald)" :
        type === "error" ? "var(--accent-rose)" :
        type === "warning" ? "var(--accent-amber)" : "var(--accent-cyan)"
      }">${icon(iconName, 16)}</div>
      <div class="toast-body">
        <div class="toast-title">${escapeHtml(title)}</div>
        ${message ? `<div class="toast-msg">${escapeHtml(message)}</div>` : ""}
      </div>
    `;
    container.appendChild(el);
    setTimeout(() => {
      el.style.opacity = "0";
      el.style.transform = "translateX(20px)";
      el.style.transition = "all 0.22s ease";
      setTimeout(() => el.remove(), 230);
    }, duration);
  }

  function confirmModal(title, message, confirmLabel = "Confirm", isDanger = false) {
    return new Promise((resolve) => {
      const backdrop = document.getElementById("confirm-modal");
      document.getElementById("modal-title").textContent = title;
      document.getElementById("modal-message").textContent = message;
      const btnConfirm = document.getElementById("modal-confirm");
      const btnCancel = document.getElementById("modal-cancel");
      btnConfirm.textContent = confirmLabel;
      btnConfirm.className = isDanger ? "btn btn-danger" : "btn btn-primary";
      backdrop.classList.add("open");

      const cleanup = (val) => {
        backdrop.classList.remove("open");
        btnConfirm.onclick = null;
        btnCancel.onclick = null;
        resolve(val);
      };
      btnConfirm.onclick = () => cleanup(true);
      btnCancel.onclick = () => cleanup(false);
    });
  }

  function setActiveFolder(path) {
    if (!path) return;
    activeFolder = path;
    const label = document.getElementById("sidebar-active-folder");
    if (label) {
      label.textContent = path.split(/[\\/]/).filter(Boolean).pop() || path;
      label.title = path;
    }
    const ids = [
      "dash-folder", "org-folder", "dup-folder", "large-folder",
      "storage-folder", "search-folder", "ren-folder", "bak-source",
    ];
    ids.forEach((id) => {
      const el = document.getElementById(id);
      if (el && !el.value) el.value = path;
    });
  }

  async function pickFolderInto(inputId) {
    try {
      const selected = await API.selectFolder();
      if (selected) {
        const el = document.getElementById(inputId);
        if (el) el.value = selected;
        setActiveFolder(selected);
        return selected;
      }
    } catch (err) {
      toast("Folder Dialog Error", err.message, "error");
    }
    return "";
  }

  function navigate(pageId) {
    document.querySelectorAll(".nav-item").forEach((b) => {
      b.classList.toggle("active", b.dataset.page === pageId);
    });
    document.querySelectorAll(".page-view").forEach((v) => {
      v.classList.toggle("active", v.id === `page-${pageId}`);
    });
    if (typeof pageHooks[pageId] === "function") {
      pageHooks[pageId]();
    }
  }

  function registerPage(pageId, onEnter) {
    pageHooks[pageId] = onEnter;
  }

  function setTheme(theme) {
    const t = theme === "light" ? "light" : "dark";
    const root = document.documentElement;
    root.setAttribute("data-theme-switching", "true");
    root.setAttribute("data-theme", t);
    void document.body.offsetHeight;
    requestAnimationFrame(() => root.removeAttribute("data-theme-switching"));
    const btn = document.getElementById("btn-theme-quick");
    if (btn) btn.innerHTML = icon(t === "dark" ? "sun" : "moon", 15);
    if (typeof Dashboard !== "undefined" && Dashboard.refreshChartsTheme) {
      Dashboard.refreshChartsTheme();
    }
  }

  async function runJobWithProgress(jobStarter, label = "Processing...") {
    const wrap = document.getElementById("global-progress");
    const msgEl = document.getElementById("progress-message");
    const pctEl = document.getElementById("progress-percent");
    const fillEl = document.getElementById("progress-fill");

    wrap.classList.add("visible");
    msgEl.textContent = label;
    pctEl.textContent = "0%";
    fillEl.style.width = "4%";

    try {
      const resp = await jobStarter();
      activeJobId = resp.job_id;
      const result = await API.pollJob(activeJobId, (job) => {
        msgEl.textContent = job.message || label;
        const pct = Math.round(job.progress || 0);
        pctEl.textContent = `${pct}%`;
        fillEl.style.width = `${Math.max(4, pct)}%`;
      });
      return result;
    } finally {
      activeJobId = null;
      setTimeout(() => wrap.classList.remove("visible"), 350);
    }
  }

  async function cancelActiveJob() {
    if (!activeJobId) return;
    try {
      await API.post(`/api/jobs/${activeJobId}/cancel`);
      toast("Cancelling", "Stopping background task safely...", "warning");
    } catch (err) {
      toast("Cancel Failed", err.message, "error");
    }
  }

  function hydrateIcons() {
    document.querySelectorAll(".nav-item").forEach((btn) => {
      const meta = NAV_ITEMS.find((n) => n.id === btn.dataset.page);
      if (meta) {
        btn.innerHTML = `${icon(meta.icon, 17)}<span>${meta.label}</span>`;
        btn.addEventListener("click", () => navigate(meta.id));
      }
    });
    document.querySelectorAll("[data-icon]").forEach((el) => {
      el.innerHTML = icon(el.dataset.icon, el.closest(".empty-state") ? 36 : 17);
    });
    document.querySelectorAll("[data-goto]").forEach((el) => {
      el.addEventListener("click", () => navigate(el.dataset.goto));
    });

    document.getElementById("btn-win-min").innerHTML = icon("minus", 14);
    document.getElementById("btn-win-max").innerHTML = icon("square", 12);
    document.getElementById("btn-win-close").innerHTML = icon("x", 15);
  }

  function bindWindowControls() {
    const api = window.electronAPI;
    document.getElementById("btn-win-min").addEventListener("click", () => api?.minimize?.());
    document.getElementById("btn-win-max").addEventListener("click", () => api?.maximize?.());
    document.getElementById("btn-win-close").addEventListener("click", () => {
      if (api?.close) api.close();
      else toast("Desktop Window", "Close this tab or stop the Flask server to exit.", "info");
    });

    document.getElementById("btn-theme-quick").addEventListener("click", async () => {
      const cur = document.documentElement.getAttribute("data-theme") || "dark";
      const next = cur === "dark" ? "light" : "dark";
      setTheme(next);
      try {
        await API.put("/api/settings", { theme: next });
        settings.theme = next;
      } catch (_) {}
    });

    document.getElementById("btn-cancel-job").addEventListener("click", cancelActiveJob);

    const sideSearch = document.getElementById("sidebar-search");
    if (sideSearch) {
      sideSearch.addEventListener("input", () => {
        const q = sideSearch.value.trim().toLowerCase();
        document.querySelectorAll(".nav-item").forEach((btn) => {
          const text = btn.textContent.trim().toLowerCase();
          btn.style.display = !q || text.includes(q) ? "" : "none";
        });
      });
    }
  }

  async function init() {
    hydrateIcons();
    bindWindowControls();

    try {
      await API.init();
      const sResp = await API.get("/api/settings");
      settings = sResp.settings || {};
      setTheme(settings.theme || "light");
      if (settings.default_folder) setActiveFolder(settings.default_folder);

      const sys = await API.get("/api/system/info");
      document.getElementById("about-version").textContent = sys.version;
      document.getElementById("about-python").textContent = `Python ${sys.python_version}`;
      document.getElementById("about-platform").textContent = sys.platform === "win32" ? "Windows 10 / 11" : sys.platform;
      document.getElementById("set-data-dir").textContent = sys.data_dir;
      document.getElementById("set-db-path").textContent = sys.db_path;

      const pill = document.getElementById("backend-status-pill");
      pill.classList.remove("offline");
      document.getElementById("backend-status-text").textContent = "Engine Online";

      navigate("dashboard");
    } catch (err) {
      const pill = document.getElementById("backend-status-pill");
      pill.classList.add("offline");
      document.getElementById("backend-status-text").textContent = "Backend Offline";
      toast("Connection Error", err.message, "error", 6000);
    }
  }

  return {
    init,
    navigate,
    registerPage,
    toast,
    confirmModal,
    pickFolderInto,
    setActiveFolder,
    getActiveFolder: () => activeFolder,
    getSettings: () => settings,
    setSettings: (s) => { settings = s; },
    setTheme,
    runJobWithProgress,
    formatBytes,
    escapeHtml,
  };
})();

document.addEventListener("DOMContentLoaded", () => App.init());
