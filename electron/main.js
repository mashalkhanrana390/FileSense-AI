/**
 * FileSense AI — Electron Main Process
 * Developer: Mashal Khan
 * Version: 1.0.0
 */
const { app, BrowserWindow, dialog, ipcMain, shell } = require("electron");
const path = require("path");
const fs = require("fs");
const http = require("http");
const net = require("net");
const crypto = require("crypto");
const { spawn } = require("child_process");

const APP_ID = "com.mashalkhan.filesenseai";
const API_HOST = "127.0.0.1";
const API_TOKEN = crypto.randomBytes(24).toString("hex");

let mainWindow = null;
let splashWindow = null;
let backendProcess = null;
let apiPort = 51789;
let isQuitting = false;

app.setAppUserModelId(APP_ID);

function getIconPath() {
  const candidates = [
    path.join(process.resourcesPath || "", "icon.ico"),
    path.join(__dirname, "..", "build", "icon.ico"),
  ];
  for (const p of candidates) {
    if (fs.existsSync(p)) return p;
  }
  return undefined;
}

function findAvailablePort(preferredPort) {
  return new Promise((resolve) => {
    const server = net.createServer();
    server.once("error", () => {
      const fallback = net.createServer();
      fallback.listen(0, API_HOST, () => {
        const port = fallback.address().port;
        fallback.close(() => resolve(port));
      });
    });
    server.listen(preferredPort, API_HOST, () => {
      const port = server.address().port;
      server.close(() => resolve(port));
    });
  });
}

function checkHealth(port) {
  return new Promise((resolve) => {
    const req = http.get(
      { hostname: API_HOST, port, path: "/api/health", timeout: 1000 },
      (res) => {
        res.resume();
        resolve(res.statusCode === 200);
      }
    );
    req.on("error", () => resolve(false));
    req.on("timeout", () => {
      req.destroy();
      resolve(false);
    });
  });
}

async function waitForBackend(port, timeoutMs = 25000) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    if (await checkHealth(port)) return true;
    await new Promise((r) => setTimeout(r, 300));
  }
  return false;
}

function startPythonBackend(port) {
  const env = {
    ...process.env,
    FILESENSE_HOST: API_HOST,
    FILESENSE_PORT: String(port),
    FILESENSE_API_TOKEN: API_TOKEN,
    PYTHONUNBUFFERED: "1",
  };

  if (app.isPackaged) {
    const exePath = path.join(process.resourcesPath, "backend", "filesense-backend.exe");
    if (!fs.existsSync(exePath)) {
      throw new Error(`Packaged backend executable not found at: ${exePath}`);
    }
    backendProcess = spawn(exePath, ["--host", API_HOST, "--port", String(port)], {
      env,
      windowsHide: true,
      stdio: "ignore",
    });
  } else {
    const scriptPath = path.join(__dirname, "..", "backend", "app.py");
    const pythonCmd = process.platform === "win32" ? "python" : "python3";
    backendProcess = spawn(pythonCmd, [scriptPath, "--host", API_HOST, "--port", String(port)], {
      env,
      windowsHide: true,
      stdio: "pipe",
    });
    backendProcess.stdout?.on("data", (d) => console.log(`[backend] ${d.toString().trim()}`));
    backendProcess.stderr?.on("data", (d) => console.error(`[backend] ${d.toString().trim()}`));
  }

  backendProcess.on("exit", (code) => {
    if (!isQuitting && code !== 0 && code !== null) {
      console.error(`Backend exited unexpectedly with code ${code}`);
    }
    backendProcess = null;
  });
}

function stopPythonBackend() {
  if (!backendProcess || backendProcess.killed) return;
  const pid = backendProcess.pid;
  try {
    if (process.platform === "win32" && pid) {
      spawn("taskkill", ["/pid", String(pid), "/T", "/F"], { windowsHide: true });
    } else {
      backendProcess.kill("SIGTERM");
    }
  } catch (err) {
    console.error("Failed to stop backend:", err);
  }
  backendProcess = null;
}

function createSplashWindow() {
  splashWindow = new BrowserWindow({
    width: 440,
    height: 310,
    frame: false,
    transparent: true,
    resizable: false,
    alwaysOnTop: true,
    center: true,
    icon: getIconPath(),
    webPreferences: {
      contextIsolation: true,
      nodeIntegration: false,
    },
  });
  splashWindow.loadFile(path.join(__dirname, "..", "frontend", "splash.html"));
}

function createMainWindow() {
  mainWindow = new BrowserWindow({
    width: 1320,
    height: 820,
    minWidth: 960,
    minHeight: 620,
    frame: false,
    show: false,
    backgroundColor: "#fff1f2",
    icon: getIconPath(),
    webPreferences: {
      preload: path.join(__dirname, "preload.js"),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
      spellcheck: false,
    },
  });

  mainWindow.loadFile(path.join(__dirname, "..", "frontend", "index.html"));

  mainWindow.once("ready-to-show", () => {
    if (splashWindow && !splashWindow.isDestroyed()) {
      splashWindow.close();
      splashWindow = null;
    }
    mainWindow.show();
  });

  mainWindow.on("closed", () => {
    mainWindow = null;
  });
}

// IPC Handlers (strictly scoped desktop operations)
ipcMain.handle("fs:get-config", () => ({
  apiUrl: `http://${API_HOST}:${apiPort}`,
  apiToken: API_TOKEN,
  version: app.getVersion(),
}));

ipcMain.handle("fs:minimize", () => {
  mainWindow?.minimize();
});

ipcMain.handle("fs:maximize", () => {
  if (!mainWindow) return;
  if (mainWindow.isMaximized()) mainWindow.unmaximize();
  else mainWindow.maximize();
});

ipcMain.handle("fs:close", () => {
  mainWindow?.close();
});

ipcMain.handle("fs:select-folder", async () => {
  const result = await dialog.showOpenDialog(mainWindow, {
    title: "Select Folder — FileSense AI",
    properties: ["openDirectory", "dontAddToRecent"],
  });
  if (result.canceled || !result.filePaths.length) return "";
  return result.filePaths[0];
});

ipcMain.handle("fs:open-location", async (_event, targetPath) => {
  if (!targetPath || typeof targetPath !== "string") return false;
  const resolved = path.resolve(targetPath);
  if (!fs.existsSync(resolved)) return false;
  const stat = fs.statSync(resolved);
  if (stat.isFile()) {
    shell.showItemInFolder(resolved);
  } else {
    await shell.openPath(resolved);
  }
  return true;
});

// Single instance lock
const gotLock = app.requestSingleInstanceLock();
if (!gotLock) {
  app.quit();
} else {
  app.on("second-instance", () => {
    if (mainWindow) {
      if (mainWindow.isMinimized()) mainWindow.restore();
      mainWindow.focus();
    }
  });

  app.whenReady().then(async () => {
    createSplashWindow();
    try {
      apiPort = await findAvailablePort(51789);
      startPythonBackend(apiPort);
      const healthy = await waitForBackend(apiPort, 25000);
      if (!healthy) {
        throw new Error("The local FileSense AI Python backend did not respond in time.");
      }
      createMainWindow();
    } catch (err) {
      if (splashWindow && !splashWindow.isDestroyed()) splashWindow.close();
      dialog.showErrorBox(
        "FileSense AI — Startup Failed",
        `Could not start the FileSense AI engine.\n\nDetails: ${err.message}`
      );
      stopPythonBackend();
      app.quit();
    }
  });

  app.on("before-quit", () => {
    isQuitting = true;
    stopPythonBackend();
  });

  app.on("window-all-closed", () => {
    stopPythonBackend();
    if (process.platform !== "darwin") app.quit();
  });
}
