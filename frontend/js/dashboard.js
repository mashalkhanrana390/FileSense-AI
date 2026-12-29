/**
 * FileSense AI — Dashboard Module & Chart.js Visualizations
 */
const Dashboard = (() => {
  let chartCategory = null;
  let chartCount = null;
  let chartExt = null;
  let lastData = null;

  const CAT_COLORS = {
    Images: "#831843",
    Documents: "#be123c",
    Videos: "#e11d48",
    Audio: "#fb7185",
    Archives: "#f59e0b",
    Code: "#10b981",
    Others: "#9ca3af",
  };

  function getChartColors() {
    const isDark = document.documentElement.getAttribute("data-theme") === "dark";
    return {
      text: isDark ? "#f3c4cf" : "#4b5563",
      grid: isDark ? "rgba(251,207,232,0.12)" : "rgba(159,18,57,0.10)",
    };
  }

  function updateGreetingAndCalendar(activities = []) {
    const hr = new Date().getHours();
    const part = hr < 12 ? "Good morning" : hr < 17 ? "Good afternoon" : "Good evening";
    const greetEl = document.getElementById("dash-greeting");
    if (greetEl) greetEl.textContent = `${part}, Mashal`;

    const today = new Date();
    const todayLabel = document.getElementById("cal-today-label");
    if (todayLabel) todayLabel.textContent = today.toDateString();

    const strip = document.getElementById("cal-strip");
    if (strip && !strip.dataset.ready) {
      const days = [-3, -2, -1, 0, 1, 2, 3].map((offset) => {
        const d = new Date(today);
        d.setDate(d.getDate() + offset);
        return d.getDate();
      });
      strip.innerHTML = days
        .map((d, i) => `<button class="cal-day ${i === 3 ? "active" : ""}" data-cal-idx="${i}">${d}</button>`)
        .join("");
      strip.querySelectorAll(".cal-day").forEach((btn) => {
        btn.addEventListener("click", () => {
          strip.querySelectorAll(".cal-day").forEach((b) => b.classList.remove("active"));
          btn.classList.add("active");
        });
      });
      strip.dataset.ready = "true";
    }

    const evEl = document.getElementById("cal-events");
    if (evEl && activities.length) {
      evEl.innerHTML = activities.slice(0, 3).map((a) => `
        <div class="cal-event-item">
          ${App.escapeHtml(a.title)}
          <span>${App.escapeHtml((a.created_at || "").slice(11, 16) || a.action_type)}</span>
        </div>
      `).join("");
    }
  }

  function animateValue(el, target, formatter = (v) => v.toLocaleString()) {
    const start = 0;
    const duration = 520;
    const startTime = performance.now();
    function tick(now) {
      const t = Math.min(1, (now - startTime) / duration);
      const eased = 1 - Math.pow(1 - t, 3);
      const val = Math.round(start + (target - start) * eased);
      el.textContent = formatter(val);
      if (t < 1) requestAnimationFrame(tick);
    }
    requestAnimationFrame(tick);
  }

  function renderCharts(data) {
    if (typeof Chart === "undefined") return;
    const theme = getChartColors();
    const cats = data.categories || {};
    const labels = Object.keys(CAT_COLORS);
    const sizeValues = labels.map((c) => ((cats[c]?.size || 0) / (1024 * 1024)).toFixed(2));
    const countValues = labels.map((c) => cats[c]?.count || 0);
    const colors = labels.map((c) => CAT_COLORS[c]);

    // 1. Storage by Category (Doughnut)
    if (chartCategory) chartCategory.destroy();
    const ctx1 = document.getElementById("chart-dash-category").getContext("2d");
    chartCategory = new Chart(ctx1, {
      type: "doughnut",
      data: {
        labels,
        datasets: [{
          data: sizeValues,
          backgroundColor: colors,
          borderWidth: 0,
          hoverOffset: 8,
        }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: "66%",
        plugins: {
          legend: { position: "right", labels: { color: theme.text, boxWidth: 11, font: { size: 11.5 } } },
          tooltip: {
            callbacks: {
              label: (ctx) => `${ctx.label}: ${ctx.raw} MB`,
            },
          },
        },
      },
    });

    // 2. File Count by Category (Bar)
    if (chartCount) chartCount.destroy();
    const ctx2 = document.getElementById("chart-dash-count").getContext("2d");
    chartCount = new Chart(ctx2, {
      type: "bar",
      data: {
        labels,
        datasets: [{
          label: "Files",
          data: countValues,
          backgroundColor: colors.map((c) => c + "cc"),
          borderRadius: 6,
          maxBarThickness: 36,
        }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: {
          x: { ticks: { color: theme.text, font: { size: 11 } }, grid: { display: false } },
          y: { ticks: { color: theme.text, precision: 0 }, grid: { color: theme.grid } },
        },
      },
    });

    // 3. Top Extensions by Size (Horizontal Bar)
    const extItems = Object.values(data.extensions || {})
      .sort((a, b) => (b.size || 0) - (a.size || 0))
      .slice(0, 8);
    if (chartExt) chartExt.destroy();
    const ctx3 = document.getElementById("chart-dash-ext").getContext("2d");
    chartExt = new Chart(ctx3, {
      type: "bar",
      data: {
        labels: extItems.length ? extItems.map((e) => e.extension) : ["No Data"],
        datasets: [{
          label: "MB",
          data: extItems.length ? extItems.map((e) => ((e.size || 0) / (1024 * 1024)).toFixed(2)) : [0],
          backgroundColor: "rgba(34, 211, 238, 0.78)",
          borderRadius: 6,
        }],
      },
      options: {
        indexAxis: "y",
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: {
          x: { ticks: { color: theme.text }, grid: { color: theme.grid } },
          y: { ticks: { color: theme.text, font: { size: 11.5 } }, grid: { display: false } },
        },
      },
    });
  }

  function renderActivities(activities) {
    const container = document.getElementById("dash-activity-list");
    if (!activities || !activities.length) {
      container.innerHTML = `<div class="empty-state" style="padding:24px 12px;"><p>No activity recorded yet. Scan a folder to populate real telemetry.</p></div>`;
      return;
    }
    container.innerHTML = activities.map((a) => `
      <div class="activity-item">
        <div class="activity-dot ${App.escapeHtml(a.action_type)}"></div>
        <div class="activity-content">
          <strong>${App.escapeHtml(a.title)}</strong>
          <span>${App.escapeHtml(a.details || a.folder_path || "")}</span>
        </div>
        <div class="activity-time">${App.escapeHtml((a.created_at || "").slice(11, 16))}</div>
      </div>
    `).join("");
  }

  function renderRibbon(data) {
    const bar = document.getElementById("ribbon-bar");
    const legend = document.getElementById("ribbon-legend");
    const summary = document.getElementById("ribbon-summary");
    if (!bar || !legend || !summary) return;

    const cats = data.categories || {};
    const total = Number(data.total_size || 0);
    if (!total) {
      bar.innerHTML = `<div class="ribbon-seg" style="flex-grow:1;background:rgba(148,163,184,0.18);"></div>`;
      legend.innerHTML = "";
      summary.textContent = "Scan a folder to visualize live disk distribution";
      return;
    }

    const entries = Object.entries(CAT_COLORS)
      .map(([cat, color]) => ({
        cat,
        color,
        size: cats[cat]?.size || 0,
        pct: cats[cat]?.percentage || 0,
        fmt: cats[cat]?.size_formatted || "0 B",
      }))
      .filter((e) => e.size > 0);

    bar.innerHTML = entries.map((e) =>
      `<div class="ribbon-seg" style="flex-grow:${Math.max(e.size, total * 0.01)};background:${e.color};" title="${e.cat}: ${e.fmt} (${e.pct}%)"></div>`
    ).join("");

    legend.innerHTML = entries.map((e) =>
      `<span class="legend-item"><span class="legend-dot" style="background:${e.color};"></span>${e.cat} <strong style="color:var(--text-primary);">${e.pct}%</strong></span>`
    ).join("");

    summary.textContent = `${data.total_size_formatted} across ${entries.length} categories`;
  }

  async function refresh() {
    try {
      const resp = await API.get("/api/dashboard");
      const d = resp.dashboard;
      lastData = d;

      animateValue(document.getElementById("kpi-files"), d.total_files || 0);
      document.getElementById("kpi-folders-meta").innerHTML = `${icon("arrowUpRight", 14)} ${(d.total_folders || 0).toLocaleString()} folders indexed`;
      document.getElementById("kpi-storage").textContent = d.total_size_formatted || "0 B";
      document.getElementById("kpi-last-scan").innerHTML = `${icon("arrowUpRight", 14)} Last scan: ${App.escapeHtml(d.last_scan_date || "Never")}`;
      animateValue(document.getElementById("kpi-duplicates"), d.duplicate_files || 0);
      document.getElementById("kpi-savings-meta").innerHTML = `${icon("arrowUpRight", 14)} Potential savings: ${App.escapeHtml(d.potential_savings_formatted || "0 B")}`;
      animateValue(document.getElementById("kpi-large"), d.large_files_count || 0);
      document.getElementById("kpi-ops-meta").innerHTML = `${icon("arrowUpRight", 14)} ${d.org_count || 0} organization runs`;

      if (d.folder_path && !App.getActiveFolder()) {
        App.setActiveFolder(d.folder_path);
      }

      renderRibbon(d);
      renderCharts(d);
      renderActivities(d.activities);
      updateGreetingAndCalendar(d.activities);

      // Update Wine Banner conic health ring based on real clean-file ratio
      const totalFiles = Number(d.total_files || 0);
      const dupFiles = Number(d.duplicate_files || 0);
      const healthPct = totalFiles > 0 ? Math.max(0, Math.min(100, Math.round(((totalFiles - dupFiles) / totalFiles) * 100))) : 100;
      const ring = document.getElementById("storage-health-ring");
      if (ring) {
        ring.style.background = `conic-gradient(#ffffff ${healthPct}%, rgba(255,255,255,0.22) 0%)`;
      }
      const pctEl = document.getElementById("storage-health-pct");
      if (pctEl) pctEl.textContent = `${healthPct}%`;
      const headline = document.getElementById("hero-headline");
      const sub = document.getElementById("hero-sub");
      if (headline && sub) {
        if (totalFiles > 0) {
          headline.textContent = `${healthPct}% of your scanned files are unique`;
          sub.textContent = `${d.total_files.toLocaleString()} files (${d.total_size_formatted}) indexed. ${dupFiles} duplicate(s) could save ${d.potential_savings_formatted}.`;
        } else {
          headline.textContent = "Your storage overview is ready, Mashal";
          sub.textContent = "Select a folder and scan to calculate storage health, duplicate waste, and optimization opportunities.";
        }
      }
    } catch (err) {
      App.toast("Dashboard Error", err.message, "error");
    }
  }

  async function runScan() {
    const folder = document.getElementById("dash-folder").value.trim();
    if (!folder) {
      App.toast("Select a Folder", "Choose a folder path before starting a scan.", "warning");
      return;
    }
    App.setActiveFolder(folder);
    try {
      const result = await App.runJobWithProgress(
        () => API.post("/api/scan", { folder_path: folder, async: true }),
        "Scanning folder..."
      );
      if (result && !result.cancelled) {
        App.toast(
          "Scan Complete",
          `Indexed ${result.total_files.toLocaleString()} files (${result.total_size_formatted}).`,
          "success"
        );
        await refresh();
      }
    } catch (err) {
      App.toast("Scan Stopped", err.message, "warning");
    }
  }

  function refreshChartsTheme() {
    if (lastData) renderCharts(lastData);
  }

  document.addEventListener("DOMContentLoaded", () => {
    document.getElementById("dash-browse").addEventListener("click", () => App.pickFolderInto("dash-folder"));
    document.getElementById("dash-scan-btn").addEventListener("click", runScan);
    document.getElementById("qa-scan").addEventListener("click", () => {
      if (document.getElementById("dash-folder").value.trim()) runScan();
      else App.pickFolderInto("dash-folder");
    });
    document.getElementById("qa-organize").addEventListener("click", () => App.navigate("organizer"));
    document.getElementById("qa-duplicates").addEventListener("click", () => App.navigate("duplicates"));
    document.getElementById("qa-storage").addEventListener("click", () => App.navigate("storage"));
    document.getElementById("hero-organize-btn")?.addEventListener("click", () => App.navigate("organizer"));
    document.getElementById("hero-dup-btn")?.addEventListener("click", () => App.navigate("duplicates"));
    updateGreetingAndCalendar([]);
    App.registerPage("dashboard", refresh);
  });

  return { refresh, refreshChartsTheme };
})();
