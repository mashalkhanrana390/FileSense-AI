"""FileSense AI — SQLite Database Manager."""

from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime
from typing import Any, Optional

from backend.config import DB_PATH

_lock = threading.Lock()


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH), timeout=30.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


def now_iso() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def init_db() -> None:
    """Initialize all SQLite tables and default settings automatically."""
    with _lock:
        conn = _connect()
        try:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS scan_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    folder_path TEXT NOT NULL,
                    total_files INTEGER NOT NULL DEFAULT 0,
                    total_folders INTEGER NOT NULL DEFAULT 0,
                    total_size INTEGER NOT NULL DEFAULT 0,
                    large_files_count INTEGER NOT NULL DEFAULT 0,
                    categories_json TEXT NOT NULL DEFAULT '{}',
                    extensions_json TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS organization_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    folder_path TEXT NOT NULL,
                    mode TEXT NOT NULL,
                    files_moved INTEGER NOT NULL DEFAULT 0,
                    files_skipped INTEGER NOT NULL DEFAULT 0,
                    operations_json TEXT NOT NULL DEFAULT '[]',
                    undone INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS duplicate_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    folder_path TEXT NOT NULL,
                    files_scanned INTEGER NOT NULL DEFAULT 0,
                    duplicate_groups INTEGER NOT NULL DEFAULT 0,
                    duplicate_files INTEGER NOT NULL DEFAULT 0,
                    wasted_bytes INTEGER NOT NULL DEFAULT 0,
                    groups_json TEXT NOT NULL DEFAULT '[]',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS ignored_duplicates (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    file_hash TEXT NOT NULL,
                    file_path TEXT NOT NULL UNIQUE,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS rename_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    folder_path TEXT NOT NULL,
                    files_renamed INTEGER NOT NULL DEFAULT 0,
                    operations_json TEXT NOT NULL DEFAULT '[]',
                    undone INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS backup_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source_dir TEXT NOT NULL,
                    backup_dir TEXT NOT NULL,
                    destination_path TEXT NOT NULL,
                    files_copied INTEGER NOT NULL DEFAULT 0,
                    total_size INTEGER NOT NULL DEFAULT 0,
                    status TEXT NOT NULL DEFAULT 'completed',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS activities (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    action_type TEXT NOT NULL,
                    title TEXT NOT NULL,
                    details TEXT NOT NULL DEFAULT '',
                    folder_path TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                );
                """
            )

            default_settings = {
                "theme": "light",
                "default_folder": "",
                "auto_scan_on_launch": "false",
                "confirm_before_delete": "true",
                "organize_include_subfolders": "false",
                "organize_mode": "category",
                "large_file_threshold_mb": "50",
                "skip_hidden_files": "true",
            }
            for k, v in default_settings.items():
                conn.execute(
                    "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
                    (k, v),
                )
            conn.commit()
        finally:
            conn.close()


def log_activity(action_type: str, title: str, details: str = "", folder_path: str = "") -> None:
    with _lock:
        conn = _connect()
        try:
            conn.execute(
                "INSERT INTO activities (action_type, title, details, folder_path, created_at) VALUES (?, ?, ?, ?, ?)",
                (action_type, title, details, folder_path, now_iso()),
            )
            conn.commit()
        finally:
            conn.close()


def get_settings() -> dict[str, Any]:
    with _lock:
        conn = _connect()
        try:
            rows = conn.execute("SELECT key, value FROM settings").fetchall()
            out: dict[str, Any] = {}
            for r in rows:
                val = r["value"]
                if val in ("true", "false"):
                    out[r["key"]] = val == "true"
                else:
                    out[r["key"]] = val
            return out
        finally:
            conn.close()


def update_settings(updates: dict[str, Any]) -> dict[str, Any]:
    with _lock:
        conn = _connect()
        try:
            for k, v in updates.items():
                if isinstance(v, bool):
                    stored = "true" if v else "false"
                else:
                    stored = str(v)
                conn.execute(
                    "INSERT INTO settings (key, value) VALUES (?, ?) "
                    "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                    (k, stored),
                )
            conn.commit()
        finally:
            conn.close()
    return get_settings()


def save_scan(
    folder_path: str,
    total_files: int,
    total_folders: int,
    total_size: int,
    large_files_count: int,
    categories: dict[str, Any],
    extensions: dict[str, Any],
) -> int:
    with _lock:
        conn = _connect()
        try:
            cur = conn.execute(
                """
                INSERT INTO scan_history
                (folder_path, total_files, total_folders, total_size, large_files_count, categories_json, extensions_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    folder_path,
                    total_files,
                    total_folders,
                    total_size,
                    large_files_count,
                    json.dumps(categories),
                    json.dumps(extensions),
                    now_iso(),
                ),
            )
            conn.commit()
            return int(cur.lastrowid)
        finally:
            conn.close()


def get_latest_scan() -> Optional[dict[str, Any]]:
    with _lock:
        conn = _connect()
        try:
            row = conn.execute(
                "SELECT * FROM scan_history ORDER BY id DESC LIMIT 1"
            ).fetchone()
            if not row:
                return None
            d = dict(row)
            d["categories"] = json.loads(d.pop("categories_json") or "{}")
            d["extensions"] = json.loads(d.pop("extensions_json") or "{}")
            return d
        finally:
            conn.close()


def get_scan_history(limit: int = 30) -> list[dict[str, Any]]:
    with _lock:
        conn = _connect()
        try:
            rows = conn.execute(
                "SELECT id, folder_path, total_files, total_folders, total_size, large_files_count, created_at "
                "FROM scan_history ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()


def save_organization(
    folder_path: str,
    mode: str,
    files_moved: int,
    files_skipped: int,
    operations: list[dict[str, str]],
) -> int:
    with _lock:
        conn = _connect()
        try:
            cur = conn.execute(
                """
                INSERT INTO organization_history
                (folder_path, mode, files_moved, files_skipped, operations_json, undone, created_at)
                VALUES (?, ?, ?, ?, ?, 0, ?)
                """,
                (folder_path, mode, files_moved, files_skipped, json.dumps(operations), now_iso()),
            )
            conn.commit()
            return int(cur.lastrowid)
        finally:
            conn.close()


def get_organization_history(limit: int = 30) -> list[dict[str, Any]]:
    with _lock:
        conn = _connect()
        try:
            rows = conn.execute(
                "SELECT id, folder_path, mode, files_moved, files_skipped, undone, created_at "
                "FROM organization_history ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()


def get_organization_by_id(org_id: int) -> Optional[dict[str, Any]]:
    with _lock:
        conn = _connect()
        try:
            row = conn.execute(
                "SELECT * FROM organization_history WHERE id = ?",
                (org_id,),
            ).fetchone()
            if not row:
                return None
            d = dict(row)
            d["operations"] = json.loads(d.pop("operations_json") or "[]")
            return d
        finally:
            conn.close()


def mark_organization_undone(org_id: int) -> None:
    with _lock:
        conn = _connect()
        try:
            conn.execute("UPDATE organization_history SET undone = 1 WHERE id = ?", (org_id,))
            conn.commit()
        finally:
            conn.close()


def save_duplicate_scan(
    folder_path: str,
    files_scanned: int,
    duplicate_groups: int,
    duplicate_files: int,
    wasted_bytes: int,
    groups: list[dict[str, Any]],
) -> int:
    with _lock:
        conn = _connect()
        try:
            cur = conn.execute(
                """
                INSERT INTO duplicate_history
                (folder_path, files_scanned, duplicate_groups, duplicate_files, wasted_bytes, groups_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    folder_path,
                    files_scanned,
                    duplicate_groups,
                    duplicate_files,
                    wasted_bytes,
                    json.dumps(groups[:200]),
                    now_iso(),
                ),
            )
            conn.commit()
            return int(cur.lastrowid)
        finally:
            conn.close()


def get_latest_duplicate_scan() -> Optional[dict[str, Any]]:
    with _lock:
        conn = _connect()
        try:
            row = conn.execute(
                "SELECT * FROM duplicate_history ORDER BY id DESC LIMIT 1"
            ).fetchone()
            if not row:
                return None
            d = dict(row)
            d["groups"] = json.loads(d.pop("groups_json") or "[]")
            return d
        finally:
            conn.close()


def get_duplicate_history(limit: int = 30) -> list[dict[str, Any]]:
    with _lock:
        conn = _connect()
        try:
            rows = conn.execute(
                "SELECT id, folder_path, files_scanned, duplicate_groups, duplicate_files, wasted_bytes, created_at "
                "FROM duplicate_history ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()


def add_ignored_duplicate(file_hash: str, file_path: str) -> None:
    with _lock:
        conn = _connect()
        try:
            conn.execute(
                "INSERT OR IGNORE INTO ignored_duplicates (file_hash, file_path, created_at) VALUES (?, ?, ?)",
                (file_hash, file_path, now_iso()),
            )
            conn.commit()
        finally:
            conn.close()


def get_ignored_duplicates() -> set[str]:
    with _lock:
        conn = _connect()
        try:
            rows = conn.execute("SELECT file_path FROM ignored_duplicates").fetchall()
            return {r["file_path"] for r in rows}
        finally:
            conn.close()


def save_rename_history(folder_path: str, files_renamed: int, operations: list[dict[str, str]]) -> int:
    with _lock:
        conn = _connect()
        try:
            cur = conn.execute(
                """
                INSERT INTO rename_history (folder_path, files_renamed, operations_json, undone, created_at)
                VALUES (?, ?, ?, 0, ?)
                """,
                (folder_path, files_renamed, json.dumps(operations), now_iso()),
            )
            conn.commit()
            return int(cur.lastrowid)
        finally:
            conn.close()


def get_rename_history(limit: int = 30) -> list[dict[str, Any]]:
    with _lock:
        conn = _connect()
        try:
            rows = conn.execute(
                "SELECT id, folder_path, files_renamed, undone, created_at "
                "FROM rename_history ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()


def get_rename_by_id(rename_id: int) -> Optional[dict[str, Any]]:
    with _lock:
        conn = _connect()
        try:
            row = conn.execute("SELECT * FROM rename_history WHERE id = ?", (rename_id,)).fetchone()
            if not row:
                return None
            d = dict(row)
            d["operations"] = json.loads(d.pop("operations_json") or "[]")
            return d
        finally:
            conn.close()


def mark_rename_undone(rename_id: int) -> None:
    with _lock:
        conn = _connect()
        try:
            conn.execute("UPDATE rename_history SET undone = 1 WHERE id = ?", (rename_id,))
            conn.commit()
        finally:
            conn.close()


def save_backup_history(
    source_dir: str,
    backup_dir: str,
    destination_path: str,
    files_copied: int,
    total_size: int,
    status: str = "completed",
) -> int:
    with _lock:
        conn = _connect()
        try:
            cur = conn.execute(
                """
                INSERT INTO backup_history
                (source_dir, backup_dir, destination_path, files_copied, total_size, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (source_dir, backup_dir, destination_path, files_copied, total_size, status, now_iso()),
            )
            conn.commit()
            return int(cur.lastrowid)
        finally:
            conn.close()


def get_backup_history(limit: int = 30) -> list[dict[str, Any]]:
    with _lock:
        conn = _connect()
        try:
            rows = conn.execute(
                "SELECT * FROM backup_history ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()


def get_activities(limit: int = 50) -> list[dict[str, Any]]:
    with _lock:
        conn = _connect()
        try:
            rows = conn.execute(
                "SELECT * FROM activities ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()


def clear_all_history() -> None:
    with _lock:
        conn = _connect()
        try:
            conn.executescript(
                """
                DELETE FROM scan_history;
                DELETE FROM organization_history;
                DELETE FROM duplicate_history;
                DELETE FROM rename_history;
                DELETE FROM backup_history;
                DELETE FROM activities;
                DELETE FROM ignored_duplicates;
                """
            )
            conn.commit()
        finally:
            conn.close()
