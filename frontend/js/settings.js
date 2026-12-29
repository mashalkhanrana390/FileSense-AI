/**
 * FileSense AI — Settings Module
 */
const SettingsPage = (() => {
  async function load() {
    try {
      const resp = await API.get("/api/settings");
      const s = resp.settings || {};
      App.setSettings(s);
      document.getElementById("set-theme").value = s.theme || "dark";
      document.getElementById("set-default-folder").value = s.default_folder || "";
      document.getElementById("set-large-mb").value = s.large_file_threshold_mb || 50;
      document.getElementById("set-confirm-delete").checked = s.confirm_before_delete !== false;
      document.getElementById("set-skip-hidden").checked = s.skip_hidden_files !== false;
      document.getElementById("set-org-subfolders").checked = Boolean(s.organize_include_subfolders);
      document.getElementById("set-org-mode").value = s.organize_mode || "category";
    } catch (err) {
      App.toast("Settings Error", err.message, "error");
    }
  }

  async function save() {
    const payload = {
      theme: document.getElementById("set-theme").value,
      default_folder: document.getElementById("set-default-folder").value.trim(),
      large_file_threshold_mb: Number(document.getElementById("set-large-mb").value || 50),
      confirm_before_delete: document.getElementById("set-confirm-delete").checked,
      skip_hidden_files: document.getElementById("set-skip-hidden").checked,
      organize_include_subfolders: document.getElementById("set-org-subfolders").checked,
      organize_mode: document.getElementById("set-org-mode").value,
    };
    try {
      const resp = await API.put("/api/settings", payload);
      App.setSettings(resp.settings);
      App.setTheme(payload.theme);
      if (payload.default_folder) App.setActiveFolder(payload.default_folder);
      App.toast("Settings Saved", "Your preferences have been persisted to SQLite.", "success");
    } catch (err) {
      App.toast("Save Failed", err.message, "error");
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    document.getElementById("set-browse").addEventListener("click", () => App.pickFolderInto("set-default-folder"));
    document.getElementById("set-save-btn").addEventListener("click", save);
    document.getElementById("set-theme").addEventListener("change", (e) => App.setTheme(e.target.value));
    document.getElementById("set-open-data").addEventListener("click", () => {
      const dir = document.getElementById("set-data-dir").textContent;
      if (dir && dir !== "Loading...") API.openLocation(dir);
    });
    document.getElementById("set-clear-history").addEventListener("click", () => HistoryPage.clearAll());
    App.registerPage("settings", load);
  });

  return { load, save };
})();
