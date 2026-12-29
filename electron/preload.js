/**
 * FileSense AI — Secure Preload Bridge
 * Exposes only approved desktop operations to the renderer with contextIsolation enabled.
 */
const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("electronAPI", {
  getConfig: () => ipcRenderer.invoke("fs:get-config"),
  minimize: () => ipcRenderer.invoke("fs:minimize"),
  maximize: () => ipcRenderer.invoke("fs:maximize"),
  close: () => ipcRenderer.invoke("fs:close"),
  selectFolder: () => ipcRenderer.invoke("fs:select-folder"),
  openLocation: (targetPath) => ipcRenderer.invoke("fs:open-location", targetPath),
});
