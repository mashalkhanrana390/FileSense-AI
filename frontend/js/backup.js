/**
 * FileSense AI — Backup Manager Module
 */
const Backup = (() => {
  async function startBackup() {
    const sourceDir = document.getElementById("bak-source").value.trim();
    const backupDir = document.getElementById("bak-dest").value.trim();
    if (!sourceDir || !backupDir) {
      App.toast("Folders Required", "Select both a source directory and a backup destination.", "warning");
      return;
    }
    try {
      const result = await App.runJobWithProgress(
        () => API.post("/api/backup/create", { source_dir: sourceDir, backup_dir: backupDir, async: true }),
        "Creating timestamped backup..."
      );
      if (result && !result.cancelled) {
        App.toast(
          "Backup Complete",
          `Copied ${result.files_copied} file(s) (${result.total_size_formatted}).`,
          "success"
        );
        loadHistory();
      }
    } catch (err) {
      App.toast("Backup Error", err.message, "error");
    }
  }

  async function restoreBackup(backupFolder) {
    const target = await API.selectFolder();
    if (!target) return;
    const ok = await App.confirmModal(
      "Restore Backup",
      `Copy files from this backup into "${target}"? Existing files will be safely renamed with (1) and never overwritten silently.`,
      "Restore Files"
    );
    if (!ok) return;

    try {
      const result = await App.runJobWithProgress(
        () => API.post("/api/backup/restore", {
          backup_folder: backupFolder,
          restore_target: target,
          conflict_mode: "rename",
          async: true,
        }),
        "Restoring backup..."
      );
      App.toast(
        "Restore Complete",
        `Restored ${result.restored_count} file(s) (${result.total_size_formatted}).`,
        "success"
      );
    } catch (err) {
      App.toast("Restore Failed", err.message, "error");
    }
  }

  async function loadHistory() {
    try {
      const resp = await API.get("/api/backup/history");
      const rows = resp.history || [];
      const body = document.getElementById("bak-history-body");
      if (!rows.length) {
        body.innerHTML = `<tr><td colspan="7" class="text-muted" style="text-align:center;padding:24px;">No backups created yet.</td></tr>`;
        return;
      }
      body.innerHTML = rows.map((b) => `
        <tr>
          <td class="tabular">${App.escapeHtml(b.created_at)}</td>
          <td class="path-cell" title="${App.escapeHtml(b.source_dir)}">${App.escapeHtml(b.source_dir)}</td>
          <td class="path-cell" title="${App.escapeHtml(b.destination_path)}">${App.escapeHtml(b.destination_path)}</td>
          <td class="tabular">${b.files_copied}</td>
          <td class="tabular">${App.formatBytes(b.total_size)}</td>
          <td><span class="badge ${b.status === "completed" ? "badge-emerald" : "badge-amber"}">${App.escapeHtml(b.status)}</span></td>
          <td>
            <div class="flex-gap">
              <button class="btn btn-sm btn-cyan" data-restore="${App.escapeHtml(b.destination_path)}">Restore</button>
              <button class="btn btn-sm btn-icon" data-open="${App.escapeHtml(b.destination_path)}" title="Open backup folder">${icon("open", 13)}</button>
            </div>
          </td>
        </tr>
      `).join("");
      body.querySelectorAll("[data-restore]").forEach((btn) => {
        btn.addEventListener("click", () => restoreBackup(btn.dataset.restore));
      });
      body.querySelectorAll("[data-open]").forEach((btn) => {
        btn.addEventListener("click", () => API.openLocation(btn.dataset.open));
      });
    } catch (_) {}
  }

  document.addEventListener("DOMContentLoaded", () => {
    document.getElementById("bak-source-browse").addEventListener("click", () => App.pickFolderInto("bak-source"));
    document.getElementById("bak-dest-browse").addEventListener("click", () => App.pickFolderInto("bak-dest"));
    document.getElementById("bak-start-btn").addEventListener("click", startBackup);
    document.getElementById("bak-refresh-btn").addEventListener("click", loadHistory);
    App.registerPage("backup", loadHistory);
  });

  return { loadHistory };
})();
