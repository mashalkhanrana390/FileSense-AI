"""FileSense AI — Local Flask REST API Server.

Developer: Mashal Khan
Version: 1.0.0
Tagline: Intelligent File Management & Storage Optimization
"""

from __future__ import annotations

import argparse
import logging
import os
import secrets
import subprocess
import sys
from pathlib import Path
from typing import Any

# Ensure project root is on sys.path when executed as `python backend/app.py`
_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from flask import Flask, jsonify, request, send_file, send_from_directory

from backend.config import (
    APP_DATA_DIR,
    APP_DEVELOPER,
    APP_NAME,
    APP_TAGLINE,
    APP_VERSION,
    DB_PATH,
    DEFAULT_HOST,
    DEFAULT_PORT,
    FRONTEND_DIR,
    LOG_PATH,
    REPORTS_DIR,
    format_bytes,
    validate_directory_path,
    validate_file_path,
)
from backend.core.backup_manager import create_backup, restore_backup
from backend.core.bulk_renamer import (
    apply_bulk_rename,
    preview_bulk_rename,
    undo_bulk_rename,
)
from backend.core.duplicate_detector import apply_duplicate_action, find_duplicates
from backend.core.file_organizer import (
    build_organization_plan,
    execute_organization,
    undo_organization,
)
from backend.core.file_scanner import scan_folder
from backend.core.file_search import search_files
from backend.core.job_manager import job_manager
from backend.core.storage_analyzer import analyze_storage, find_large_files
from backend.database import (
    clear_all_history,
    get_activities,
    get_backup_history,
    get_duplicate_history,
    get_latest_duplicate_scan,
    get_latest_scan,
    get_organization_history,
    get_rename_history,
    get_scan_history,
    get_settings,
    init_db,
    log_activity,
    update_settings,
)
from backend.reports.report_generator import generate_report

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(str(LOG_PATH), encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger("filesense")

# Initialize SQLite database automatically
init_db()

# Local API token (Electron passes FILESENSE_API_TOKEN; standalone generates one)
API_TOKEN = os.environ.get("FILESENSE_API_TOKEN") or secrets.token_hex(24)

app = Flask(
    __name__,
    static_folder=str(FRONTEND_DIR),
    static_url_path="",
)
app.config["JSON_SORT_KEYS"] = False


def _is_authorized() -> bool:
    """Validate local API token on /api/* endpoints (except /api/health and /api/auth-bootstrap)."""
    req_token = request.headers.get("X-FileSense-Token") or request.args.get("token")
    return bool(req_token) and secrets.compare_digest(req_token, API_TOKEN)


@app.before_request
def _security_guard():
    # Reject non-API static requests straight through
    if not request.path.startswith("/api/"):
        return None
    # Allow CORS preflight requests from Electron file:// renderer (no custom token header on OPTIONS)
    if request.method == "OPTIONS":
        return ("", 204)
    if request.path in ("/api/health", "/api/session"):
        return None
    if not _is_authorized():
        return jsonify({"ok": False, "error": "Unauthorized local API request."}), 401
    return None


@app.after_request
def _add_security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Cache-Control"] = "no-store" if request.path.startswith("/api/") else "no-cache"

    # Safe loopback-only CORS for Electron file:// renderer (Origin is 'null' or 'file://')
    origin = request.headers.get("Origin")
    if request.path.startswith("/api/") and origin:
        if origin in ("null", "file://") or origin.startswith("http://127.0.0.1:") or origin.startswith("http://localhost:"):
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS"
            response.headers["Access-Control-Allow-Headers"] = "Content-Type, X-FileSense-Token"
            response.headers["Access-Control-Max-Age"] = "600"
    return response


@app.errorhandler(ValueError)
def _handle_value_error(exc):
    return jsonify({"ok": False, "error": str(exc)}), 400


@app.errorhandler(FileNotFoundError)
def _handle_not_found(exc):
    return jsonify({"ok": False, "error": str(exc)}), 404


@app.errorhandler(PermissionError)
def _handle_perm_error(exc):
    return jsonify({"ok": False, "error": f"Permission denied: {exc}"}), 403


@app.errorhandler(Exception)
def _handle_generic(exc):
    logger.exception("Unhandled API error: %s", exc)
    return jsonify({"ok": False, "error": str(exc)}), 500


# ---------------------------------------------------------------------------
# Static Frontend Routes
# ---------------------------------------------------------------------------
@app.route("/")
def serve_index():
    return send_from_directory(str(FRONTEND_DIR), "index.html")


@app.route("/<path:filename>")
def serve_static(filename: str):
    target = FRONTEND_DIR / filename
    if target.exists() and target.is_file():
        return send_from_directory(str(FRONTEND_DIR), filename)
    return send_from_directory(str(FRONTEND_DIR), "index.html")


# ---------------------------------------------------------------------------
# Health, Session & System Info
# ---------------------------------------------------------------------------
@app.route("/api/health", methods=["GET"])
def api_health():
    return jsonify({
        "ok": True,
        "status": "healthy",
        "app": APP_NAME,
        "version": APP_VERSION,
        "developer": APP_DEVELOPER,
    })


@app.route("/api/session", methods=["GET"])
def api_session():
    """Provide session token only to same-origin local loopback callers."""
    remote = request.remote_addr or ""
    if remote not in ("127.0.0.1", "::1"):
        return jsonify({"ok": False, "error": "Local loopback access only."}), 403
    return jsonify({
        "ok": True,
        "token": API_TOKEN,
        "app": APP_NAME,
        "version": APP_VERSION,
        "developer": APP_DEVELOPER,
        "tagline": APP_TAGLINE,
        "data_dir": str(APP_DATA_DIR),
        "db_path": str(DB_PATH),
    })


@app.route("/api/system/info", methods=["GET"])
def api_system_info():
    return jsonify({
        "ok": True,
        "app_name": APP_NAME,
        "version": APP_VERSION,
        "developer": APP_DEVELOPER,
        "tagline": APP_TAGLINE,
        "platform": sys.platform,
        "python_version": sys.version.split()[0],
        "data_dir": str(APP_DATA_DIR),
        "db_path": str(DB_PATH),
        "reports_dir": str(REPORTS_DIR),
        "log_path": str(LOG_PATH),
        "home_dir": str(Path.home()),
    })


@app.route("/api/system/select-folder", methods=["POST"])
def api_select_folder():
    """Fallback native folder picker when running outside Electron."""
    try:
        import tkinter as tk
        from tkinter import filedialog

        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        selected = filedialog.askdirectory(title="Select Folder — FileSense AI")
        root.destroy()
        return jsonify({"ok": True, "path": selected or ""})
    except Exception as exc:
        return jsonify({"ok": False, "error": f"Folder dialog unavailable: {exc}"}), 500


@app.route("/api/system/open-location", methods=["POST"])
def api_open_location():
    """Open file location in Windows Explorer (never executes the file)."""
    data = request.get_json(force=True, silent=True) or {}
    raw = data.get("path", "")
    target = Path(raw).expanduser().resolve()
    if not target.exists():
        raise FileNotFoundError(f"Path not found: {target}")

    if sys.platform == "win32":
        if target.is_file():
            subprocess.Popen(["explorer", f"/select,{target}"])
        else:
            subprocess.Popen(["explorer", str(target)])
    elif sys.platform == "darwin":
        subprocess.Popen(["open", "-R", str(target)])
    else:
        subprocess.Popen(["xdg-open", str(target if target.is_dir() else target.parent)])
    return jsonify({"ok": True})


# ---------------------------------------------------------------------------
# Jobs (Progress & Cancellation)
# ---------------------------------------------------------------------------
@app.route("/api/jobs/<job_id>", methods=["GET"])
def api_job_status(job_id: str):
    job = job_manager.get_job(job_id)
    if not job:
        return jsonify({"ok": False, "error": "Job not found."}), 404
    return jsonify({"ok": True, "job": job})


@app.route("/api/jobs/<job_id>/cancel", methods=["POST"])
def api_job_cancel(job_id: str):
    cancelled = job_manager.cancel_job(job_id)
    return jsonify({"ok": True, "cancelled": cancelled})


# ---------------------------------------------------------------------------
# Dashboard & Scanning
# ---------------------------------------------------------------------------
@app.route("/api/dashboard", methods=["GET"])
def api_dashboard():
    latest_scan = get_latest_scan()
    latest_dup = get_latest_duplicate_scan()
    activities = get_activities(limit=12)
    settings = get_settings()

    summary = {
        "has_scan": latest_scan is not None,
        "folder_path": latest_scan["folder_path"] if latest_scan else settings.get("default_folder", ""),
        "total_files": latest_scan["total_files"] if latest_scan else 0,
        "total_folders": latest_scan["total_folders"] if latest_scan else 0,
        "total_size": latest_scan["total_size"] if latest_scan else 0,
        "total_size_formatted": format_bytes(latest_scan["total_size"]) if latest_scan else "0 B",
        "large_files_count": latest_scan["large_files_count"] if latest_scan else 0,
        "last_scan_date": latest_scan["created_at"] if latest_scan else "Never",
        "duplicate_files": latest_dup["duplicate_files"] if latest_dup else 0,
        "duplicate_groups": latest_dup["duplicate_groups"] if latest_dup else 0,
        "potential_savings": latest_dup["wasted_bytes"] if latest_dup else 0,
        "potential_savings_formatted": format_bytes(latest_dup["wasted_bytes"]) if latest_dup else "0 B",
        "categories": latest_scan["categories"] if latest_scan else {},
        "extensions": latest_scan["extensions"] if latest_scan else {},
        "activities": activities,
        "scan_history_count": len(get_scan_history(limit=100)),
        "backup_count": len(get_backup_history(limit=100)),
        "org_count": len(get_organization_history(limit=100)),
    }
    return jsonify({"ok": True, "dashboard": summary})


@app.route("/api/scan", methods=["POST"])
def api_scan():
    data = request.get_json(force=True, silent=True) or {}
    folder = validate_directory_path(data.get("folder_path"))
    settings = get_settings()
    threshold = float(data.get("large_file_threshold_mb", settings.get("large_file_threshold_mb", 50)))
    skip_hidden = bool(data.get("skip_hidden", settings.get("skip_hidden_files", True)))
    async_mode = bool(data.get("async", True))

    if async_mode:
        job_id = job_manager.start_job(
            "scan",
            lambda ctx: scan_folder(folder, large_file_threshold_mb=threshold, skip_hidden=skip_hidden, ctx=ctx),
        )
        return jsonify({"ok": True, "job_id": job_id})

    result = scan_folder(folder, large_file_threshold_mb=threshold, skip_hidden=skip_hidden)
    return jsonify({"ok": True, "result": result})


# ---------------------------------------------------------------------------
# Smart File Organizer
# ---------------------------------------------------------------------------
@app.route("/api/organizer/preview", methods=["POST"])
def api_organizer_preview():
    data = request.get_json(force=True, silent=True) or {}
    folder = validate_directory_path(data.get("folder_path"))
    mode = data.get("mode", "category")
    include_subfolders = bool(data.get("include_subfolders", False))
    skip_hidden = bool(data.get("skip_hidden", True))

    plan = build_organization_plan(
        folder_path=folder,
        mode=mode,
        include_subfolders=include_subfolders,
        skip_hidden=skip_hidden,
    )
    return jsonify({"ok": True, "plan": plan})


@app.route("/api/organizer/apply", methods=["POST"])
def api_organizer_apply():
    data = request.get_json(force=True, silent=True) or {}
    folder = validate_directory_path(data.get("folder_path"))
    mode = data.get("mode", "category")
    include_subfolders = bool(data.get("include_subfolders", False))
    skip_hidden = bool(data.get("skip_hidden", True))
    async_mode = bool(data.get("async", True))

    if async_mode:
        job_id = job_manager.start_job(
            "organize",
            lambda ctx: execute_organization(
                folder_path=folder,
                mode=mode,
                include_subfolders=include_subfolders,
                skip_hidden=skip_hidden,
                ctx=ctx,
            ),
        )
        return jsonify({"ok": True, "job_id": job_id})

    result = execute_organization(
        folder_path=folder,
        mode=mode,
        include_subfolders=include_subfolders,
        skip_hidden=skip_hidden,
    )
    return jsonify({"ok": True, "result": result})


@app.route("/api/organizer/undo/<int:org_id>", methods=["POST"])
def api_organizer_undo(org_id: int):
    result = undo_organization(org_id)
    return jsonify({"ok": True, "result": result})


@app.route("/api/organizer/history", methods=["GET"])
def api_organizer_history():
    return jsonify({"ok": True, "history": get_organization_history(limit=50)})


# ---------------------------------------------------------------------------
# Duplicate Detector
# ---------------------------------------------------------------------------
@app.route("/api/duplicates/scan", methods=["POST"])
def api_duplicates_scan():
    data = request.get_json(force=True, silent=True) or {}
    folder = validate_directory_path(data.get("folder_path"))
    min_size_kb = float(data.get("min_size_kb", 0))
    skip_hidden = bool(data.get("skip_hidden", True))
    async_mode = bool(data.get("async", True))

    if async_mode:
        job_id = job_manager.start_job(
            "duplicates",
            lambda ctx: find_duplicates(
                folder_path=folder,
                min_size_bytes=max(1, int(min_size_kb * 1024)),
                skip_hidden=skip_hidden,
                ctx=ctx,
            ),
        )
        return jsonify({"ok": True, "job_id": job_id})

    result = find_duplicates(
        folder_path=folder,
        min_size_bytes=max(1, int(min_size_kb * 1024)),
        skip_hidden=skip_hidden,
    )
    return jsonify({"ok": True, "result": result})


@app.route("/api/duplicates/latest", methods=["GET"])
def api_duplicates_latest():
    return jsonify({"ok": True, "latest": get_latest_duplicate_scan()})


@app.route("/api/duplicates/action", methods=["POST"])
def api_duplicates_action():
    data = request.get_json(force=True, silent=True) or {}
    action = data.get("action", "")
    file_paths = data.get("file_paths") or []
    review_folder = data.get("review_folder")
    file_hashes = data.get("file_hashes") or {}

    if not file_paths:
        raise ValueError("Please select at least one duplicate file.")

    result = apply_duplicate_action(
        action=action,
        file_paths=file_paths,
        review_folder=review_folder,
        file_hashes=file_hashes,
    )
    return jsonify({"ok": True, "result": result})


# ---------------------------------------------------------------------------
# Large File Finder & Storage Analyzer
# ---------------------------------------------------------------------------
@app.route("/api/large-files", methods=["POST"])
def api_large_files():
    data = request.get_json(force=True, silent=True) or {}
    folder = validate_directory_path(data.get("folder_path"))
    min_size_mb = float(data.get("min_size_mb", 10))
    skip_hidden = bool(data.get("skip_hidden", True))
    result = find_large_files(folder, min_size_mb=min_size_mb, skip_hidden=skip_hidden)
    return jsonify({"ok": True, "result": result})


@app.route("/api/storage/analyze", methods=["POST"])
def api_storage_analyze():
    data = request.get_json(force=True, silent=True) or {}
    folder = validate_directory_path(data.get("folder_path"))
    skip_hidden = bool(data.get("skip_hidden", True))
    async_mode = bool(data.get("async", False))

    if async_mode:
        job_id = job_manager.start_job(
            "storage",
            lambda ctx: analyze_storage(folder, skip_hidden=skip_hidden, ctx=ctx),
        )
        return jsonify({"ok": True, "job_id": job_id})

    result = analyze_storage(folder, skip_hidden=skip_hidden)
    return jsonify({"ok": True, "result": result})


# ---------------------------------------------------------------------------
# Advanced File Search
# ---------------------------------------------------------------------------
@app.route("/api/search", methods=["POST"])
def api_search():
    data = request.get_json(force=True, silent=True) or {}
    folder = validate_directory_path(data.get("folder_path"))
    result = search_files(
        folder_path=folder,
        query=data.get("query", ""),
        extension=data.get("extension", ""),
        category=data.get("category", ""),
        min_size_mb=float(data["min_size_mb"]) if data.get("min_size_mb") not in (None, "") else None,
        max_size_mb=float(data["max_size_mb"]) if data.get("max_size_mb") not in (None, "") else None,
        date_from=data.get("date_from", ""),
        date_to=data.get("date_to", ""),
        sort_by=data.get("sort_by", "size"),
        sort_order=data.get("sort_order", "desc"),
    )
    return jsonify({"ok": True, "result": result})


# ---------------------------------------------------------------------------
# Bulk File Renamer
# ---------------------------------------------------------------------------
@app.route("/api/renamer/preview", methods=["POST"])
def api_renamer_preview():
    data = request.get_json(force=True, silent=True) or {}
    folder = validate_directory_path(data.get("folder_path"))
    result = preview_bulk_rename(
        folder_path=folder,
        selected_files=data.get("selected_files"),
        prefix=data.get("prefix", ""),
        suffix=data.get("suffix", ""),
        find_text=data.get("find_text", ""),
        replace_text=data.get("replace_text", ""),
        case_sensitive=bool(data.get("case_sensitive", False)),
        add_numbering=bool(data.get("add_numbering", False)),
        start_number=int(data.get("start_number", 1)),
        padding=int(data.get("padding", 3)),
        separator=data.get("separator", "_"),
        extension_filter=data.get("extension_filter", ""),
    )
    return jsonify({"ok": True, "preview": result})


@app.route("/api/renamer/apply", methods=["POST"])
def api_renamer_apply():
    data = request.get_json(force=True, silent=True) or {}
    folder = validate_directory_path(data.get("folder_path"))
    result = apply_bulk_rename(
        folder_path=folder,
        selected_files=data.get("selected_files"),
        prefix=data.get("prefix", ""),
        suffix=data.get("suffix", ""),
        find_text=data.get("find_text", ""),
        replace_text=data.get("replace_text", ""),
        case_sensitive=bool(data.get("case_sensitive", False)),
        add_numbering=bool(data.get("add_numbering", False)),
        start_number=int(data.get("start_number", 1)),
        padding=int(data.get("padding", 3)),
        separator=data.get("separator", "_"),
        extension_filter=data.get("extension_filter", ""),
    )
    return jsonify({"ok": True, "result": result})


@app.route("/api/renamer/undo/<int:rename_id>", methods=["POST"])
def api_renamer_undo(rename_id: int):
    result = undo_bulk_rename(rename_id)
    return jsonify({"ok": True, "result": result})


@app.route("/api/renamer/history", methods=["GET"])
def api_renamer_history():
    return jsonify({"ok": True, "history": get_rename_history(limit=50)})


# ---------------------------------------------------------------------------
# Backup Manager
# ---------------------------------------------------------------------------
@app.route("/api/backup/create", methods=["POST"])
def api_backup_create():
    data = request.get_json(force=True, silent=True) or {}
    source = validate_directory_path(data.get("source_dir"))
    dest = validate_directory_path(data.get("backup_dir"))
    async_mode = bool(data.get("async", True))

    if async_mode:
        job_id = job_manager.start_job(
            "backup",
            lambda ctx: create_backup(source, dest, ctx=ctx),
        )
        return jsonify({"ok": True, "job_id": job_id})

    result = create_backup(source, dest)
    return jsonify({"ok": True, "result": result})


@app.route("/api/backup/restore", methods=["POST"])
def api_backup_restore():
    data = request.get_json(force=True, silent=True) or {}
    backup_folder = validate_directory_path(data.get("backup_folder"))
    restore_target = Path(data.get("restore_target", "")).expanduser().resolve()
    conflict_mode = data.get("conflict_mode", "rename")
    async_mode = bool(data.get("async", True))

    if async_mode:
        job_id = job_manager.start_job(
            "restore",
            lambda ctx: restore_backup(backup_folder, restore_target, conflict_mode=conflict_mode, ctx=ctx),
        )
        return jsonify({"ok": True, "job_id": job_id})

    result = restore_backup(backup_folder, restore_target, conflict_mode=conflict_mode)
    return jsonify({"ok": True, "result": result})


@app.route("/api/backup/history", methods=["GET"])
def api_backup_history():
    return jsonify({"ok": True, "history": get_backup_history(limit=50)})


# ---------------------------------------------------------------------------
# Reports
# ---------------------------------------------------------------------------
@app.route("/api/reports/generate", methods=["POST"])
def api_reports_generate():
    data = request.get_json(force=True, silent=True) or {}
    report_type = data.get("report_type", "scan_summary")
    fmt = data.get("format", "xlsx")
    meta = generate_report(report_type, fmt=fmt)
    return jsonify({"ok": True, "report": meta})


@app.route("/api/reports/list", methods=["GET"])
def api_reports_list():
    items = []
    for f in sorted(REPORTS_DIR.glob("*"), key=lambda p: p.stat().st_mtime, reverse=True):
        if f.is_file():
            items.append({
                "filename": f.name,
                "path": str(f),
                "format": f.suffix.lstrip(".").lower(),
                "size": f.stat().st_size,
                "size_formatted": format_bytes(f.stat().st_size),
            })
    return jsonify({"ok": True, "reports": items[:50]})


@app.route("/api/reports/download/<filename>", methods=["GET"])
def api_reports_download(filename: str):
    safe_path = validate_file_path(str(REPORTS_DIR / Path(filename).name))
    return send_file(str(safe_path), as_attachment=True, download_name=safe_path.name)


# ---------------------------------------------------------------------------
# History & Settings
# ---------------------------------------------------------------------------
@app.route("/api/history", methods=["GET"])
def api_history():
    return jsonify({
        "ok": True,
        "activities": get_activities(limit=80),
        "scans": get_scan_history(limit=40),
        "organizations": get_organization_history(limit=40),
        "duplicates": get_duplicate_history(limit=40),
        "renames": get_rename_history(limit=40),
        "backups": get_backup_history(limit=40),
    })


@app.route("/api/history/clear", methods=["POST"])
def api_history_clear():
    clear_all_history()
    log_activity("system", "Cleared activity history", "All scan and operation records reset")
    return jsonify({"ok": True})


@app.route("/api/settings", methods=["GET"])
def api_settings_get():
    return jsonify({"ok": True, "settings": get_settings()})


@app.route("/api/settings", methods=["PUT", "POST"])
def api_settings_update():
    data = request.get_json(force=True, silent=True) or {}
    allowed_keys = {
        "theme",
        "default_folder",
        "auto_scan_on_launch",
        "confirm_before_delete",
        "organize_include_subfolders",
        "organize_mode",
        "large_file_threshold_mb",
        "skip_hidden_files",
    }
    filtered = {k: v for k, v in data.items() if k in allowed_keys}
    updated = update_settings(filtered)
    log_activity("settings", "Updated application settings", ", ".join(filtered.keys()))
    return jsonify({"ok": True, "settings": updated})


def main() -> None:
    parser = argparse.ArgumentParser(description=f"{APP_NAME} Local API Server")
    parser.add_argument("--host", default=os.environ.get("FILESENSE_HOST", DEFAULT_HOST))
    parser.add_argument("--port", type=int, default=int(os.environ.get("FILESENSE_PORT", DEFAULT_PORT)))
    args = parser.parse_args()

    logger.info("Starting %s v%s on http://%s:%d", APP_NAME, APP_VERSION, args.host, args.port)
    app.run(host=args.host, port=args.port, debug=False, threaded=True, use_reloader=False)


if __name__ == "__main__":
    main()
