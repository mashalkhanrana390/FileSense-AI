/**
 * FileSense AI — Duplicate File Detector Module
 */
const Duplicates = (() => {
  let latestGroups = [];
  const selectedPaths = new Map(); // path -> hash

  function updateStats(meta = null) {
    if (meta) {
      document.getElementById("dup-stat-groups").textContent = `${meta.duplicate_groups || 0} groups`;
      document.getElementById("dup-stat-files").textContent = `${meta.duplicate_files || 0} duplicate files`;
      document.getElementById("dup-stat-savings").textContent = `Savings: ${meta.wasted_formatted || App.formatBytes(meta.wasted_bytes || 0)}`;
    }
    document.getElementById("dup-stat-selected").textContent = `${selectedPaths.size} selected`;
  }

  function renderGroups(groups) {
    latestGroups = groups || [];
    const container = document.getElementById("dup-groups-container");
    if (!latestGroups.length) {
      container.innerHTML = `
        <div class="panel">
          <div class="empty-state">
            ${icon("check", 36)}
            <h3>No duplicate files found</h3>
            <p>Your scanned folder looks clean — no identical SHA-256 content duplicates were detected.</p>
          </div>
        </div>
      `;
      return;
    }

    container.innerHTML = latestGroups.map((grp, gIdx) => `
      <div class="dup-group">
        <div class="dup-group-header">
          <div class="flex-gap">
            <span class="badge badge-purple">Group #${gIdx + 1}</span>
            <span class="mono text-muted">SHA-256: ${App.escapeHtml(grp.hash.slice(0, 16))}...</span>
            <span class="badge badge-cyan">${grp.count} copies &bull; ${App.escapeHtml(grp.file_size_formatted)} each</span>
            <span class="badge badge-emerald">Save ${App.escapeHtml(grp.wasted_formatted)}</span>
          </div>
          <button class="btn btn-sm" data-select-group="${gIdx}">Select Extras</button>
        </div>
        ${grp.files.map((f, fIdx) => `
          <div class="dup-file-row">
            <input type="checkbox" class="dup-check" data-path="${App.escapeHtml(f.path)}" data-hash="${App.escapeHtml(grp.hash)}"
                   ${selectedPaths.has(f.path) ? "checked" : ""} />
            <div class="dup-file-info">
              <div class="dup-file-name">
                ${App.escapeHtml(f.name)}
                ${fIdx === 0 ? '<span class="badge badge-emerald" style="margin-left:6px;">Original (Oldest)</span>' : '<span class="badge badge-rose" style="margin-left:6px;">Duplicate</span>'}
              </div>
              <div class="dup-file-path" title="${App.escapeHtml(f.path)}">${App.escapeHtml(f.path)}</div>
            </div>
            <span class="text-muted tabular" style="font-size:11.5px;">${App.escapeHtml(f.modified)}</span>
            <button class="btn btn-sm btn-icon" title="Open file location" data-open="${App.escapeHtml(f.path)}">${icon("open", 14)}</button>
          </div>
        `).join("")}
      </div>
    `).join("");

    container.querySelectorAll(".dup-check").forEach((chk) => {
      chk.addEventListener("change", () => {
        if (chk.checked) selectedPaths.set(chk.dataset.path, chk.dataset.hash);
        else selectedPaths.delete(chk.dataset.path);
        updateStats();
      });
    });

    container.querySelectorAll("[data-select-group]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const g = latestGroups[Number(btn.dataset.selectGroup)];
        if (!g) return;
        g.files.slice(1).forEach((f) => selectedPaths.set(f.path, g.hash));
        renderGroups(latestGroups);
        updateStats();
      });
    });

    container.querySelectorAll("[data-open]").forEach((btn) => {
      btn.addEventListener("click", () => API.openLocation(btn.dataset.open));
    });
  }

  async function scan() {
    const folder = document.getElementById("dup-folder").value.trim();
    if (!folder) {
      App.toast("Select a Folder", "Choose a folder to scan for duplicates.", "warning");
      return;
    }
    const minKb = Number(document.getElementById("dup-min-kb").value || 0);
    App.setActiveFolder(folder);
    selectedPaths.clear();

    try {
      const result = await App.runJobWithProgress(
        () => API.post("/api/duplicates/scan", { folder_path: folder, min_size_kb: minKb, async: true }),
        "Scanning for SHA-256 duplicates..."
      );
      if (result && !result.cancelled) {
        renderGroups(result.groups);
        updateStats(result);
        App.toast(
          "Duplicate Scan Complete",
          `Found ${result.duplicate_files} duplicate(s) across ${result.duplicate_groups} group(s).`,
          "success"
        );
        Dashboard.refresh();
      }
    } catch (err) {
      App.toast("Duplicate Scan Stopped", err.message, "warning");
    }
  }

  async function runAction(action) {
    if (selectedPaths.size === 0) {
      App.toast("No Files Selected", "Check one or more duplicate files first.", "warning");
      return;
    }
    let reviewFolder = null;
    if (action === "recycle") {
      const ok = await App.confirmModal(
        "Move to Recycle Bin",
        `Safely move ${selectedPaths.size} selected file(s) to the Windows Recycle Bin? You can restore them from the Recycle Bin anytime.`,
        "Move to Recycle Bin",
        true
      );
      if (!ok) return;
    } else if (action === "review") {
      reviewFolder = await API.selectFolder();
      if (!reviewFolder) return;
    }

    const fileHashes = {};
    selectedPaths.forEach((h, p) => { fileHashes[p] = h; });

    try {
      const resp = await API.post("/api/duplicates/action", {
        action,
        file_paths: Array.from(selectedPaths.keys()),
        review_folder: reviewFolder,
        file_hashes: fileHashes,
      });
      const r = resp.result;
      App.toast(
        "Action Complete",
        `Processed ${r.processed_count} file(s)` + (r.reclaimed_bytes ? ` (${r.reclaimed_formatted}).` : "."),
        "success"
      );
      selectedPaths.clear();
      updateStats();
      if (document.getElementById("dup-folder").value.trim()) {
        await scan();
      }
    } catch (err) {
      App.toast("Action Failed", err.message, "error");
    }
  }

  async function loadLatest() {
    try {
      const resp = await API.get("/api/duplicates/latest");
      if (resp.latest && resp.latest.groups?.length) {
        updateStats(resp.latest);
        renderGroups(resp.latest.groups);
      }
    } catch (_) {}
  }

  document.addEventListener("DOMContentLoaded", () => {
    document.getElementById("dup-browse").addEventListener("click", () => App.pickFolderInto("dup-folder"));
    document.getElementById("dup-scan-btn").addEventListener("click", scan);
    document.getElementById("dup-select-extras").addEventListener("click", () => {
      latestGroups.forEach((g) => g.files.slice(1).forEach((f) => selectedPaths.set(f.path, g.hash)));
      renderGroups(latestGroups);
      updateStats();
    });
    document.getElementById("dup-clear-selection").addEventListener("click", () => {
      selectedPaths.clear();
      renderGroups(latestGroups);
      updateStats();
    });
    document.getElementById("dup-recycle").addEventListener("click", () => runAction("recycle"));
    document.getElementById("dup-move-review").addEventListener("click", () => runAction("review"));
    document.getElementById("dup-ignore").addEventListener("click", () => runAction("ignore"));
    document.getElementById("dup-export-btn").addEventListener("click", async () => {
      try {
        const resp = await API.post("/api/reports/generate", { report_type: "duplicates", format: "xlsx" });
        App.toast("Report Exported", resp.report.filename, "success");
      } catch (err) {
        App.toast("Export Failed", err.message, "error");
      }
    });
    App.registerPage("duplicates", loadLatest);
  });

  return { scan };
})();
