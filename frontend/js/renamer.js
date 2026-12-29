/**
 * FileSense AI — Bulk File Renamer Module
 */
const Renamer = (() => {
  function getPayload() {
    return {
      folder_path: document.getElementById("ren-folder").value.trim(),
      extension_filter: document.getElementById("ren-ext").value.trim(),
      prefix: document.getElementById("ren-prefix").value,
      suffix: document.getElementById("ren-suffix").value,
      find_text: document.getElementById("ren-find").value,
      replace_text: document.getElementById("ren-replace").value,
      add_numbering: document.getElementById("ren-numbering").checked,
      start_number: Number(document.getElementById("ren-start").value || 1),
      padding: Number(document.getElementById("ren-pad").value || 3),
      separator: document.getElementById("ren-sep").value,
    };
  }

  async function preview() {
    const payload = getPayload();
    if (!payload.folder_path) {
      App.toast("Select a Folder", "Choose a folder to rename files.", "warning");
      return;
    }
    App.setActiveFolder(payload.folder_path);

    try {
      const resp = await API.post("/api/renamer/preview", payload);
      const p = resp.preview;
      document.getElementById("ren-stat-changed").textContent = `${p.changed_count} changes`;
      document.getElementById("ren-stat-conflicts").textContent = `${p.conflicts} conflicts`;

      const body = document.getElementById("ren-preview-body");
      if (!p.items.length) {
        body.innerHTML = `<tr><td colspan="3" class="text-muted" style="text-align:center;padding:22px;">No matching files found in this folder.</td></tr>`;
        document.getElementById("ren-apply-btn").disabled = true;
        return;
      }

      body.innerHTML = p.items.map((it) => `
        <tr>
          <td class="mono">${App.escapeHtml(it.old_name)}</td>
          <td class="mono ${it.conflict ? "text-rose" : it.changed ? "text-cyan" : "text-muted"}">${App.escapeHtml(it.new_name)}</td>
          <td>
            ${it.conflict
              ? `<span class="badge badge-rose">${App.escapeHtml(it.conflict_reason)}</span>`
              : it.changed
                ? '<span class="badge badge-emerald">Will rename</span>'
                : '<span class="badge">Unchanged</span>'}
          </td>
        </tr>
      `).join("");
      document.getElementById("ren-apply-btn").disabled = p.conflicts > 0 || p.changed_count === 0;
    } catch (err) {
      App.toast("Preview Failed", err.message, "error");
    }
  }

  async function apply() {
    const payload = getPayload();
    const ok = await App.confirmModal(
      "Apply Bulk Rename",
      "Rename all previewed files safely? You can undo this batch from Rename History.",
      "Apply Rename"
    );
    if (!ok) return;

    try {
      const resp = await API.post("/api/renamer/apply", payload);
      App.toast("Bulk Rename Complete", `Renamed ${resp.result.files_renamed} file(s).`, "success");
      document.getElementById("ren-apply-btn").disabled = true;
      await loadHistory();
      await preview();
    } catch (err) {
      App.toast("Rename Failed", err.message, "error");
    }
  }

  async function loadHistory() {
    try {
      const resp = await API.get("/api/renamer/history");
      const rows = resp.history || [];
      const body = document.getElementById("ren-history-body");
      if (!rows.length) {
        body.innerHTML = `<tr><td colspan="5" class="text-muted" style="text-align:center;padding:18px;">No bulk renames yet.</td></tr>`;
        return;
      }
      body.innerHTML = rows.map((h) => `
        <tr>
          <td class="tabular">${App.escapeHtml(h.created_at)}</td>
          <td class="path-cell">${App.escapeHtml(h.folder_path)}</td>
          <td class="tabular">${h.files_renamed}</td>
          <td>${h.undone ? '<span class="badge badge-amber">Undone</span>' : '<span class="badge badge-emerald">Applied</span>'}</td>
          <td>${h.undone ? '<span class="text-muted">—</span>' : `<button class="btn btn-sm btn-cyan" data-undo-ren="${h.id}">Undo</button>`}</td>
        </tr>
      `).join("");
      body.querySelectorAll("[data-undo-ren]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          try {
            const resp = await API.post(`/api/renamer/undo/${btn.dataset.undoRen}`);
            App.toast("Undo Complete", `Restored ${resp.result.files_restored} filename(s).`, "success");
            loadHistory();
          } catch (err) {
            App.toast("Undo Failed", err.message, "error");
          }
        });
      });
    } catch (_) {}
  }

  document.addEventListener("DOMContentLoaded", () => {
    document.getElementById("ren-browse").addEventListener("click", () => App.pickFolderInto("ren-folder"));
    document.getElementById("ren-preview-btn").addEventListener("click", preview);
    document.getElementById("ren-apply-btn").addEventListener("click", apply);
    App.registerPage("renamer", loadHistory);
  });

  return { preview, loadHistory };
})();
