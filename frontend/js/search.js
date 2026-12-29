/**
 * FileSense AI — Advanced File Search Module
 */
const FileSearch = (() => {
  async function run() {
    const folder = document.getElementById("search-folder").value.trim();
    if (!folder) {
      App.toast("Select a Folder", "Choose a folder to search.", "warning");
      return;
    }
    App.setActiveFolder(folder);
    const [sortBy, sortOrder] = document.getElementById("search-sort").value.split(":");

    try {
      const resp = await API.post("/api/search", {
        folder_path: folder,
        query: document.getElementById("search-query").value,
        extension: document.getElementById("search-ext").value,
        category: document.getElementById("search-cat").value,
        min_size_mb: document.getElementById("search-min-mb").value,
        max_size_mb: document.getElementById("search-max-mb").value,
        date_from: document.getElementById("search-date-from").value,
        date_to: document.getElementById("search-date-to").value,
        sort_by: sortBy,
        sort_order: sortOrder,
      });
      const data = resp.result;
      document.getElementById("search-count-badge").textContent =
        `${data.count} matches (${data.total_size_formatted})`;

      const body = document.getElementById("search-body");
      if (!data.results.length) {
        body.innerHTML = `<tr><td colspan="7" class="text-muted" style="text-align:center;padding:24px;">No matching files found for these filters.</td></tr>`;
        return;
      }
      body.innerHTML = data.results.map((f) => `
        <tr>
          <td><strong>${App.escapeHtml(f.name)}</strong></td>
          <td><span class="badge badge-cyan">${App.escapeHtml(f.category)}</span></td>
          <td class="mono">${App.escapeHtml(f.extension)}</td>
          <td class="tabular">${App.escapeHtml(f.size_formatted)}</td>
          <td class="tabular text-muted">${App.escapeHtml(f.modified)}</td>
          <td class="path-cell" title="${App.escapeHtml(f.folder)}">${App.escapeHtml(f.folder)}</td>
          <td><button class="btn btn-sm btn-icon" title="Open location" data-open="${App.escapeHtml(f.path)}">${icon("open", 13)}</button></td>
        </tr>
      `).join("");
      body.querySelectorAll("[data-open]").forEach((btn) => {
        btn.addEventListener("click", () => API.openLocation(btn.dataset.open));
      });
    } catch (err) {
      App.toast("Search Error", err.message, "error");
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    document.getElementById("search-browse").addEventListener("click", () => App.pickFolderInto("search-folder"));
    document.getElementById("search-run-btn").addEventListener("click", run);
    document.getElementById("search-query").addEventListener("keydown", (e) => {
      if (e.key === "Enter") run();
    });
  });

  return { run };
})();
