/**
 * FileSense AI — Activity History Module
 */
const HistoryPage = (() => {
  async function load() {
    try {
      const resp = await API.get("/api/history");
      const acts = resp.activities || [];
      const scans = resp.scans || [];

      document.getElementById("hist-activity-body").innerHTML = acts.length
        ? acts.map((a) => `
            <tr>
              <td class="tabular text-muted">${App.escapeHtml(a.created_at)}</td>
              <td><span class="badge badge-cyan">${App.escapeHtml(a.action_type)}</span></td>
              <td><strong>${App.escapeHtml(a.title)}</strong></td>
              <td>${App.escapeHtml(a.details)}</td>
              <td class="path-cell" title="${App.escapeHtml(a.folder_path)}">${App.escapeHtml(a.folder_path || "—")}</td>
            </tr>
          `).join("")
        : `<tr><td colspan="5" class="text-muted" style="text-align:center;padding:24px;">No activity recorded yet.</td></tr>`;

      document.getElementById("hist-scans-body").innerHTML = scans.length
        ? scans.map((s) => `
            <tr>
              <td class="tabular">${App.escapeHtml(s.created_at)}</td>
              <td class="path-cell" title="${App.escapeHtml(s.folder_path)}">${App.escapeHtml(s.folder_path)}</td>
              <td class="tabular">${s.total_files.toLocaleString()}</td>
              <td class="tabular">${s.total_folders.toLocaleString()}</td>
              <td class="tabular">${App.formatBytes(s.total_size)}</td>
              <td class="tabular">${s.large_files_count}</td>
            </tr>
          `).join("")
        : `<tr><td colspan="6" class="text-muted" style="text-align:center;padding:20px;">No scans recorded yet.</td></tr>`;
    } catch (err) {
      App.toast("History Error", err.message, "error");
    }
  }

  async function clearAll() {
    const ok = await App.confirmModal(
      "Clear All History",
      "Remove all scan history, organization undo logs, duplicate history, and recent activities from SQLite?",
      "Clear History",
      true
    );
    if (!ok) return;
    try {
      await API.post("/api/history/clear");
      App.toast("History Cleared", "All history tables have been reset.", "success");
      load();
      Dashboard.refresh();
    } catch (err) {
      App.toast("Error", err.message, "error");
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    document.getElementById("hist-refresh-btn").addEventListener("click", load);
    document.getElementById("hist-clear-btn").addEventListener("click", clearAll);
    App.registerPage("history", load);
  });

  return { load, clearAll };
})();
