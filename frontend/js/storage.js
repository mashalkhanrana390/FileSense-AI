/**
 * FileSense AI — Large File Finder & Storage Analyzer Module
 */
const Storage = (() => {
  let chartCat = null;
  let chartFolders = null;

  async function scanLargeFiles() {
    const folder = document.getElementById("large-folder").value.trim();
    if (!folder) {
      App.toast("Select a Folder", "Choose a folder to search for large files.", "warning");
      return;
    }
    const minMb = Number(document.getElementById("large-custom-mb").value || 10);
    App.setActiveFolder(folder);

    try {
      const resp = await API.post("/api/large-files", { folder_path: folder, min_size_mb: minMb });
      const data = resp.result;
      document.getElementById("large-count-badge").textContent =
        `${data.count} files | ${data.total_size_formatted}`;

      const body = document.getElementById("large-body");
      if (!data.files.length) {
        body.innerHTML = `<tr><td colspan="6" class="text-muted" style="text-align:center;padding:26px;">No files larger than ${minMb} MB found in this folder.</td></tr>`;
        return;
      }

      body.innerHTML = data.files.map((f) => `
        <tr>
          <td><strong>${App.escapeHtml(f.name)}</strong></td>
          <td class="tabular"><span class="badge badge-amber">${App.escapeHtml(f.size_formatted)}</span></td>
          <td><span class="badge badge-cyan">${App.escapeHtml(f.category)}</span></td>
          <td class="tabular text-muted">${App.escapeHtml(f.modified)}</td>
          <td class="path-cell" title="${App.escapeHtml(f.path)}">${App.escapeHtml(f.path)}</td>
          <td><button class="btn btn-sm" data-open="${App.escapeHtml(f.path)}">Open Location</button></td>
        </tr>
      `).join("");

      body.querySelectorAll("[data-open]").forEach((btn) => {
        btn.addEventListener("click", () => API.openLocation(btn.dataset.open));
      });
    } catch (err) {
      App.toast("Large File Scan Failed", err.message, "error");
    }
  }

  async function analyzeStorage() {
    const folder = document.getElementById("storage-folder").value.trim();
    if (!folder) {
      App.toast("Select a Folder", "Choose a folder to analyze storage.", "warning");
      return;
    }
    App.setActiveFolder(folder);

    try {
      const data = await App.runJobWithProgress(
        () => API.post("/api/storage/analyze", { folder_path: folder, async: true }),
        "Analyzing storage breakdown..."
      );
      if (!data || data.cancelled) return;

      document.getElementById("st-total-size").textContent = data.total_size_formatted;
      document.getElementById("st-total-files").textContent = data.total_files.toLocaleString();
      document.getElementById("st-total-folders").textContent = data.total_folders.toLocaleString();
      document.getElementById("st-dup-size").textContent = data.duplicate_wasted_formatted;

      // Extension stats table
      document.getElementById("st-ext-body").innerHTML = (data.extensions || []).map((e) => `
        <tr>
          <td class="mono"><strong>${App.escapeHtml(e.extension)}</strong></td>
          <td class="tabular">${e.count.toLocaleString()}</td>
          <td class="tabular">${App.escapeHtml(e.size_formatted)}</td>
          <td class="tabular">${e.percentage}%</td>
        </tr>
      `).join("") || `<tr><td colspan="4" class="text-muted" style="text-align:center;padding:18px;">No data.</td></tr>`;

      // Largest files table
      const largeBody = document.getElementById("st-largest-body");
      largeBody.innerHTML = (data.largest_files || []).map((f) => `
        <tr>
          <td title="${App.escapeHtml(f.path)}"><strong>${App.escapeHtml(f.name)}</strong></td>
          <td><span class="badge">${App.escapeHtml(f.category)}</span></td>
          <td class="tabular">${App.escapeHtml(f.size_formatted)}</td>
          <td><button class="btn btn-sm btn-icon" data-open="${App.escapeHtml(f.path)}">${icon("open", 13)}</button></td>
        </tr>
      `).join("") || `<tr><td colspan="4" class="text-muted" style="text-align:center;padding:18px;">No data.</td></tr>`;
      largeBody.querySelectorAll("[data-open]").forEach((btn) => {
        btn.addEventListener("click", () => API.openLocation(btn.dataset.open));
      });

      if (typeof Chart !== "undefined") {
        const isLight = document.documentElement.getAttribute("data-theme") === "light";
        const textColor = isLight ? "#475569" : "#94a3b8";
        const gridColor = isLight ? "rgba(15,23,42,0.08)" : "rgba(148,163,184,0.12)";

        if (chartCat) chartCat.destroy();
        chartCat = new Chart(document.getElementById("chart-storage-cat").getContext("2d"), {
          type: "polarArea",
          data: {
            labels: data.categories.map((c) => c.category),
            datasets: [{
              data: data.categories.map((c) => (c.size / (1024 * 1024)).toFixed(2)),
              backgroundColor: [
                "rgba(34,211,238,0.72)", "rgba(59,130,246,0.72)", "rgba(139,92,246,0.72)",
                "rgba(16,185,129,0.72)", "rgba(245,158,11,0.72)", "rgba(236,72,153,0.72)", "rgba(100,116,139,0.72)",
              ],
              borderWidth: 0,
            }],
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { position: "right", labels: { color: textColor } } },
            scales: { r: { ticks: { display: false }, grid: { color: gridColor } } },
          },
        });

        if (chartFolders) chartFolders.destroy();
        const topF = (data.top_folders || []).slice(0, 8);
        chartFolders = new Chart(document.getElementById("chart-storage-folders").getContext("2d"), {
          type: "bar",
          data: {
            labels: topF.map((f) => f.name.length > 18 ? f.name.slice(0, 16) + "…" : f.name),
            datasets: [{
              label: "Size (MB)",
              data: topF.map((f) => (f.size / (1024 * 1024)).toFixed(2)),
              backgroundColor: "rgba(139, 92, 246, 0.80)",
              borderRadius: 6,
            }],
          },
          options: {
            indexAxis: "y",
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { display: false } },
            scales: {
              x: { ticks: { color: textColor }, grid: { color: gridColor } },
              y: { ticks: { color: textColor }, grid: { display: false } },
            },
          },
        });
      }
      App.toast("Analysis Complete", `Analyzed ${data.total_files.toLocaleString()} files.`, "success");
    } catch (err) {
      App.toast("Analysis Error", err.message, "error");
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    document.getElementById("large-browse").addEventListener("click", () => App.pickFolderInto("large-folder"));
    document.getElementById("large-scan-btn").addEventListener("click", scanLargeFiles);
    document.getElementById("large-export-btn").addEventListener("click", async () => {
      try {
        const resp = await API.post("/api/reports/generate", { report_type: "large_files", format: "xlsx" });
        App.toast("Report Exported", resp.report.filename, "success");
      } catch (err) {
        App.toast("Export Failed", err.message, "error");
      }
    });
    document.querySelectorAll("#large-presets .chip-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.querySelectorAll("#large-presets .chip-btn").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        document.getElementById("large-custom-mb").value = btn.dataset.mb;
        if (document.getElementById("large-folder").value.trim()) scanLargeFiles();
      });
    });

    document.getElementById("storage-browse").addEventListener("click", () => App.pickFolderInto("storage-folder"));
    document.getElementById("storage-analyze-btn").addEventListener("click", analyzeStorage);
  });

  return { scanLargeFiles, analyzeStorage };
})();
