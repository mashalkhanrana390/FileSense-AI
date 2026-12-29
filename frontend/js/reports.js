/**
 * FileSense AI — Report Generator Module
 */
const Reports = (() => {
  async function generate(reportType, fmt) {
    try {
      const resp = await API.post("/api/reports/generate", { report_type: reportType, format: fmt });
      const r = resp.report;
      App.toast("Report Exported", `${r.filename} (${r.size_formatted})`, "success");
      await loadList();
    } catch (err) {
      App.toast("Export Failed", err.message, "error");
    }
  }

  async function loadList() {
    try {
      const resp = await API.get("/api/reports/list");
      const items = resp.reports || [];
      const body = document.getElementById("rep-list-body");
      if (!items.length) {
        body.innerHTML = `<tr><td colspan="4" class="text-muted" style="text-align:center;padding:24px;">No reports exported yet. Click any format button above to generate one.</td></tr>`;
        return;
      }
      body.innerHTML = items.map((it) => `
        <tr>
          <td class="mono"><strong>${App.escapeHtml(it.filename)}</strong></td>
          <td><span class="badge ${it.format === "pdf" ? "badge-purple" : it.format === "xlsx" ? "badge-emerald" : "badge-cyan"}">${it.format.toUpperCase()}</span></td>
          <td class="tabular">${App.escapeHtml(it.size_formatted)}</td>
          <td>
            <div class="flex-gap">
              <a class="btn btn-sm btn-cyan" href="${API.getDownloadUrl(it.filename)}" download>Download</a>
              <button class="btn btn-sm" data-open="${App.escapeHtml(it.path)}">Show in Folder</button>
            </div>
          </td>
        </tr>
      `).join("");
      body.querySelectorAll("[data-open]").forEach((btn) => {
        btn.addEventListener("click", () => API.openLocation(btn.dataset.open));
      });
    } catch (_) {}
  }

  document.addEventListener("DOMContentLoaded", () => {
    document.querySelectorAll("[data-report]").forEach((btn) => {
      btn.addEventListener("click", () => generate(btn.dataset.report, btn.dataset.fmt));
    });
    document.getElementById("rep-refresh-btn").addEventListener("click", loadList);
    App.registerPage("reports", loadList);
  });

  return { loadList };
})();
