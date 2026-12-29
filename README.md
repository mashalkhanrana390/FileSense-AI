<div align="center">

<img src="frontend/assets/images/logo.svg" alt="FileSense AI Logo" width="112" height="112" />

# FileSense AI

**Intelligent File Management & Storage Optimization**

*A modern, full-stack Windows 10/11 desktop application built with Python, Flask, SQLite, HTML/CSS/JavaScript, Chart.js, and Electron.*

**Developed by [Mashal Khan](https://github.com/mashalkhanrana390)** &nbsp;|&nbsp; Version **1.0.0**

![Platform](https://img.shields.io/badge/Platform-Windows%2010%20%2F%2011-7D1D3F?style=for-the-badge)
![Python](https://img.shields.io/badge/Python-3.10%2B-A83A5E?style=for-the-badge&logo=python&logoColor=white)
![Electron](https://img.shields.io/badge/Electron-Desktop-2A0F19?style=for-the-badge&logo=electron&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-REST%20API-7D1D3F?style=for-the-badge&logo=flask&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-059669?style=for-the-badge)
![Release](https://img.shields.io/github/v/release/mashalkhanrana390/FileSense-AI?style=for-the-badge&color=7D1D3F)
![Downloads](https://img.shields.io/github/downloads/mashalkhanrana390/FileSense-AI/total?style=for-the-badge&color=A83A5E)

### [Download FileSense AI for Windows (Latest Release)](https://github.com/mashalkhanrana390/FileSense-AI/releases/latest)

</div>

---

## Download Windows EXE (No Python or Node.js Required)

Get the ready-to-run Windows 10 / 11 builds from the [**GitHub Releases**](https://github.com/mashalkhanrana390/FileSense-AI/releases/latest) page:

| Package | Description |
|---------|-------------|
| **`FileSense-AI-Setup.exe`** | Full Windows NSIS Installer with Desktop & Start Menu shortcuts and custom icon. |
| **`FileSense-AI-Portable.exe`** | Standalone Portable EXE — run directly without installation. |

> Application data, SQLite database, logs, and exported reports are saved automatically in `%APPDATA%\FileSense AI\`.

---

## Application Preview

<div align="center">
  <img src="docs/preview.png" alt="FileSense AI Dashboard Preview" width="100%" />
</div>

> **Burgundy `#7D1D3F` & Rose `#A83A5E` Glassmorphism UI** featuring frosted white cards, a floating rounded sidebar with live tool search, a dynamic Clean Files Health Ring, a 7-day activity calendar, mini SVG sparkline stat cards, and an optional **Deep Wine Dark** mode.

---

## All 12 Working Features

| # | Module | Description |
|---|--------|-------------|
| 1 | **Dashboard** | Live storage telemetry, Clean Files health ring, 7-day calendar & activity card, sparkline KPI cards, and interactive Chart.js visualizations. |
| 2 | **Smart File Organizer** | Fast `os.scandir` + atomic `os.rename` categorization (`Images`, `Documents`, `Videos`, `Audio`, `Archives`, `Code`, `Others`) or sort by extension, with live preview, conflict-free moves, and full **Undo**. |
| 3 | **Duplicate File Detector** | Two-stage size pre-grouping + chunked **SHA-256** content hashing. Safe actions only: **Move to Recycle Bin**, **Move to Review Folder**, or **Ignore**. Never deletes automatically. |
| 4 | **Large File Finder** | Filter files larger than `10 MB`, `50 MB`, `100 MB`, `500 MB`, `1 GB`, or any custom size, sorted largest first, with **Open File Location**. |
| 5 | **Storage Analyzer** | Deep category breakdown, extension statistics, top subfolders, duplicate footprint, and interactive charts. |
| 6 | **Advanced File Search** | Recursive search by file name, extension, category, min/max size, and modified date range with sorting. |
| 7 | **Bulk File Renamer** | Prefix, suffix, find/replace, and sequential numbering with live preview, conflict prevention, two-phase safe rename, and **Undo**. |
| 8 | **Backup Manager** | Timestamped safe copies (`FileSense_Backup_<Folder>_YYYYMMDD_HHMMSS`), backup history, progress bar, and non-overwriting restore. |
| 9 | **Report Generator** | Branded exports in **Excel (`.xlsx`)**, **CSV**, and **PDF** for Scan Summary, Duplicates, Storage Extensions, Organization History, and Large Files. |
| 10 | **Activity History** | Complete SQLite audit log of all scans, organizations, duplicate actions, renames, backups, and exports. |
| 11 | **Settings** | Rose & Wine / Deep Wine Dark theme switch, default folder, safety toggles, data directory access, and history reset. |
| 12 | **About FileSense AI** | Architecture overview, live runtime diagnostics, version info, and developer credits. |

---

## Architecture

```text
┌────────────────────────────────────────────────────────────────┐
│                  Electron Desktop Shell (main.js)              │
│   Custom Titlebar • Native Folder Dialog • Splash Screen       │
│   contextIsolation: true • nodeIntegration: false              │
└──────────────────────────┬─────────────────────────────────────┘
                           │ Secure IPC (preload.js)
                           ▼
┌────────────────────────────────────────────────────────────────┐
│            HTML5 / CSS3 / JavaScript ES6+ Frontend             │
│   Rose & Wine Glassmorphism UI • Chart.js • Offline SVG Icons  │
└──────────────────────────┬─────────────────────────────────────┘
                           │ Loopback HTTP (127.0.0.1 + Token)
                           ▼
┌────────────────────────────────────────────────────────────────┐
│             Python Flask REST API (PyInstaller EXE)            │
│   Organizer • SHA-256 Duplicates • Search • Renamer • Backup   │
│   Reports (OpenPyXL XLSX • Pandas CSV • ReportLab PDF)         │
└──────────────────────────┬─────────────────────────────────────┘
                           │ WAL Mode
                           ▼
┌────────────────────────────────────────────────────────────────┐
│               SQLite Database (%APPDATA%\FileSense AI)         │
└────────────────────────────────────────────────────────────────┘
```

---

## Project Structure

```text
FileSense-AI/
├── backend/
│   ├── app.py                   # Flask REST API, token auth & loopback CORS
│   ├── config.py                # Categories, %APPDATA% paths & safety helpers
│   ├── database.py              # Auto-initialized SQLite WAL database
│   ├── core/
│   │   ├── job_manager.py       # Background threads, progress & cancel
│   │   ├── file_scanner.py      # Recursive scanner & analytics
│   │   ├── file_organizer.py    # High-speed organizer (os.scandir + os.rename)
│   │   ├── duplicate_detector.py# Size grouping + SHA-256 + safe actions
│   │   ├── storage_analyzer.py  # Deep storage breakdown & large files
│   │   ├── file_search.py       # Multi-criteria recursive search
│   │   ├── bulk_renamer.py      # Preview, conflict-free rename & undo
│   │   └── backup_manager.py    # Timestamped backups & restore
│   └── reports/
│       └── report_generator.py  # Branded XLSX, CSV & PDF exports
├── frontend/
│   ├── index.html               # Main dashboard & all 12 views
│   ├── splash.html              # Animated startup splash screen
│   ├── css/                     # style.css, dashboard.css, animations.css
│   ├── js/                      # api.js, app.js, icons.js & feature modules
│   └── assets/images/           # Unique Optical Strata Prism logo (SVG & PNG)
├── electron/
│   ├── main.js                  # Manages Python backend lifecycle & window
│   └── preload.js               # Restricted contextBridge IPC API
├── build/
│   ├── icon.ico                 # Multi-size Windows icon
│   └── installer.nsh            # Custom NSIS installer script
├── docs/
│   └── preview.png              # README showcase image
├── scripts/
│   ├── generate_assets.py       # Generates logo.svg, logo.png & icon.ico
│   ├── generate_preview.py      # Generates docs/preview.png
│   └── test_api.py              # Automated API & CORS test suite
├── run.bat                      # One-click Windows launcher
├── requirements.txt
├── package.json
└── .gitignore
```

---

## Quick Start

### Option 1: Double-Click Windows Launcher
Run `run.bat` — it automatically launches the packaged EXE if built, or starts Electron dev mode.

### Option 2: Run from Source (Development)
```powershell
# 1. Clone repository
git clone https://github.com/mashalkhanrana390/FileSense-AI.git
cd FileSense-AI

# 2. Install Python dependencies
pip install -r requirements.txt

# 3. Run API test suite (17 checks)
python scripts/test_api.py

# 4. Install Node dependencies & launch Electron app
npm install
npm start
```

### Option 3: Build Windows EXEs
```powershell
npm run build:win
```
Outputs:
- `dist/FileSense-AI-Setup.exe` — NSIS Windows Installer (Desktop & Start Menu shortcuts)
- `dist/FileSense-AI-Portable.exe` — Standalone Portable EXE (no installation needed)

End users do **not** need Python or Node.js installed.

---

## Security & Safety Guarantees
- **Loopback-Only API**: Flask binds strictly to `127.0.0.1` with a random per-session `X-FileSense-Token`.
- **Safe CORS**: Only `null`, `file://`, `127.0.0.1`, and `localhost` origins are permitted.
- **No Silent Overwrites**: Existing files are automatically renamed with `(1)`, `(2)`, etc.
- **No Auto-Deletion**: Duplicate detector uses Recycle Bin, Review Folder, or Ignore — never permanent silent delete.
- **Path Traversal Protection**: All file moves and reads are validated inside the selected directory.
- **Hardened Electron**: `contextIsolation: true`, `nodeIntegration: false`, and `sandbox: true`.

---

## License & Developer

**FileSense AI v1.0.0** — Copyright © 2026 **Mashal Khan**  
Licensed under the **MIT License**.

If you find **FileSense AI** helpful, consider giving the repository a ⭐ on GitHub!
