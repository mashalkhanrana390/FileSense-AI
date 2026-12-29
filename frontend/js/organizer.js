/**
 * FileSense AI — Smart File Organizer Module (Fast Preview, Direct Apply & Undo)
 */
const Organizer = (() => {
  let currentPlan = null;

  function renderPlan(plan) {
    currentPlan = plan;
    document.getElementById("org-preview-count").textContent =
      `${plan.total_files.toLocaleString()} files planned (${plan.total_size_formatted})`;

    const chips = document.getElementById("org-summary-chips");
    chips.innerHTML = Object.entries(plan.category_counts || {})
      .map(([cat, count]) => `<span class="badge badge-cyan">${App.escapeHtml(cat)}: ${count.toLocaleString()}</span>`)
      .join("");

    const body = document.getElementById("org-preview-body");
    if (!plan.items.length) {
      body.innerHTML = `<tr><td colspan="5" class="text-muted" style="text-align:center;padding:24px;">Everything in this folder is already neatly organized (or enable "Include subfolders" to sort nested files).</td></tr>`;
      document.getElementById("org-apply-btn").disabled = true;
      return;
    }

    const previewSlice = plan.items.slice(0, 250);
    body.innerHTML = previewSlice.map((it) => `
      <tr>
        <td><strong>${App.escapeHtml(it.name)}</strong></td>
        <td><span class="badge badge-purple">${App.escapeHtml(it.category)}</span></td>
        <td class="tabular">${App.escapeHtml(it.size_formatted)}</td>
        <td class="path-cell" title="${App.escapeHtml(it.source)}">${App.escapeHtml(it.source)}</td>
        <td class="path-cell" title="${App.escapeHtml(it.destination)}">${App.escapeHtml(it.destination)}</td>
      </tr>
    `).join("") + (plan.items.length > 250
      ? `<tr><td colspan="5" class="text-muted" style="text-align:center;padding:12px;">Showing first 250 of ${plan.items.length.toLocaleString()} planned moves.</td></tr>`
      : "");

    document.getElementById("org-apply-btn").disabled = false;
  }

  async function preview(silent = false) {
    const folder = document.getElementById("org-folder").value.trim().replace(/^["']|["']$/g, "");
    if (!folder) {
      if (!silent) App.toast("Folder Required", "Select a folder to preview organization.", "warning");
      return null;
    }
    const mode = document.getElementById("org-mode").value;
    const includeSub = document.getElementById("org-subfolders").checked;
    App.setActiveFolder(folder);

    try {
      const resp = await API.post("/api/organizer/preview", {
        folder_path: folder,
        mode,
        include_subfolders: includeSub,
      });
      renderPlan(resp.plan);
      if (!silent && resp.plan.total_files > 0) {
        App.toast("Preview Ready", `${resp.plan.total_files.toLocaleString()} files ready to organize.`, "info");
      }
      return resp.plan;
    } catch (err) {
      currentPlan = null;
      document.getElementById("org-apply-btn").disabled = true;
      App.toast("Preview Failed", err.message, "error");
      return null;
    }
  }

  async function apply() {
    const folder = document.getElementById("org-folder").value.trim().replace(/^["']|["']$/g, "");
    if (!folder) {
      App.toast("Folder Required", "Select a folder first.", "warning");
      return;
    }

    const mode = document.getElementById("org-mode").value;
    const includeSub = document.getElementById("org-subfolders").checked;

    // Auto-preview if user clicked Apply directly without previewing first
    if (!currentPlan || currentPlan.folder_path !== folder || currentPlan.mode !== mode) {
      const plan = await preview(true);
      if (!plan || !plan.total_files) {
        App.toast("Nothing to Organize", "No unorganized files were found in that folder.", "info");
        return;
      }
    }

    const ok = await App.confirmModal(
      "Apply File Organization",
      `Move ${currentPlan.total_files.toLocaleString()} file(s) inside "${currentPlan.folder_path}"? Existing files will never be overwritten, and you can undo anytime.`,
      "Organize Files"
    );
    if (!ok) return;

    try {
      const result = await App.runJobWithProgress(
        () => API.post("/api/organizer/apply", {
          folder_path: folder,
          mode,
          include_subfolders: includeSub,
          async: true,
        }),
        "Organizing files..."
      );

      if (result.errors && result.errors.length) {
        App.toast(
          "Organized with Warnings",
          `Moved ${result.files_moved.toLocaleString()}, skipped ${result.files_skipped} (${result.errors[0]}).`,
          "warning",
          5500
        );
      } else {
        App.toast(
          "Organization Complete",
          `Moved ${result.files_moved.toLocaleString()} file(s), skipped ${result.files_skipped}.`,
          "success"
        );
      }
      document.getElementById("org-apply-btn").disabled = true;
      currentPlan = null;
      await loadHistory();
      await Dashboard.refresh();
    } catch (err) {
      App.toast("Organization Error", err.message, "error");
    }
  }

  async function undoRun(id) {
    const ok = await App.confirmModal(
      "Undo Organization",
      `Restore all files from organization run #${id} back to their original paths?`,
      "Undo Run"
    );
    if (!ok) return;
    try {
      const resp = await API.post(`/api/organizer/undo/${id}`);
      App.toast("Undo Complete", `Restored ${resp.result.files_restored.toLocaleString()} file(s).`, "success");
      await loadHistory();
      await Dashboard.refresh();
    } catch (err) {
      App.toast("Undo Failed", err.message, "error");
    }
  }

  async function loadHistory() {
    try {
      const resp = await API.get("/api/organizer/history");
      const rows = resp.history || [];
      const body = document.getElementById("org-history-body");
      if (!rows.length) {
        body.innerHTML = `<tr><td colspan="7" class="text-muted" style="text-align:center;padding:20px;">No organization history recorded yet.</td></tr>`;
        return;
      }
      body.innerHTML = rows.map((h) => `
        <tr>
          <td class="tabular">${App.escapeHtml(h.created_at)}</td>
          <td class="path-cell" title="${App.escapeHtml(h.folder_path)}">${App.escapeHtml(h.folder_path)}</td>
          <td><span class="badge">${App.escapeHtml(h.mode)}</span></td>
          <td class="tabular">${h.files_moved.toLocaleString()}</td>
          <td class="tabular">${h.files_skipped.toLocaleString()}</td>
          <td>${h.undone ? '<span class="badge badge-amber">Undone</span>' : '<span class="badge badge-emerald">Applied</span>'}</td>
          <td>
            ${h.undone ? '<span class="text-muted">—</span>' : `<button class="btn btn-sm btn-cyan" data-undo-org="${h.id}">Undo</button>`}
          </td>
        </tr>
      `).join("");
      body.querySelectorAll("[data-undo-org]").forEach((btn) => {
        btn.addEventListener("click", () => undoRun(Number(btn.dataset.undoOrg)));
      });
    } catch (err) {
      App.toast("History Error", err.message, "error");
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    document.getElementById("org-browse").addEventListener("click", async () => {
      const chosen = await App.pickFolderInto("org-folder");
      if (chosen) await preview(true);
    });
    document.getElementById("org-preview-btn").addEventListener("click", () => preview(false));
    document.getElementById("org-apply-btn").addEventListener("click", apply);
    document.getElementById("org-mode").addEventListener("change", () => {
      if (document.getElementById("org-folder").value.trim()) preview(true);
    });
    document.getElementById("org-subfolders").addEventListener("change", () => {
      if (document.getElementById("org-folder").value.trim()) preview(true);
    });
    document.getElementById("org-refresh-history").addEventListener("click", loadHistory);
    App.registerPage("organizer", () => {
      const s = App.getSettings();
      if (s.organize_mode) document.getElementById("org-mode").value = s.organize_mode;
      if (typeof s.organize_include_subfolders === "boolean") {
        document.getElementById("org-subfolders").checked = s.organize_include_subfolders;
      }
      loadHistory();
      if (document.getElementById("org-folder").value.trim()) preview(true);
    });
  });

  return { preview, apply, loadHistory };
})();
