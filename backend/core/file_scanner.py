"""Recursive folder scanner for FileSense AI."""

from __future__ import annotations

import os
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from backend.config import categorize_file, format_bytes
from backend.core.job_manager import JobContext
from backend.database import log_activity, save_scan


def scan_folder(
    folder_path: Path,
    large_file_threshold_mb: float = 50.0,
    skip_hidden: bool = True,
    ctx: Optional[JobContext] = None,
) -> dict[str, Any]:
    """Scan a directory recursively and compute real storage & category analytics."""
    threshold_bytes = int(large_file_threshold_mb * 1024 * 1024)

    total_files = 0
    total_folders = 0
    total_size = 0
    permission_errors = 0

    category_stats: dict[str, dict[str, Any]] = defaultdict(lambda: {"count": 0, "size": 0})
    extension_stats: dict[str, dict[str, Any]] = defaultdict(lambda: {"count": 0, "size": 0})
    large_files: list[dict[str, Any]] = []

    if ctx:
        ctx.update(5, f"Scanning {folder_path}...")

    for root, dirs, files in os.walk(folder_path, topdown=True, onerror=lambda _: None):
        if ctx and ctx.is_cancelled():
            return {"cancelled": True}

        if skip_hidden:
            dirs[:] = [d for d in dirs if not d.startswith(".")]

        total_folders += len(dirs)

        for fname in files:
            if ctx and ctx.is_cancelled():
                return {"cancelled": True}
            if skip_hidden and fname.startswith("."):
                continue

            fpath = Path(root) / fname
            try:
                stat = fpath.stat()
            except (PermissionError, OSError):
                permission_errors += 1
                continue

            size = stat.st_size
            cat = categorize_file(fname)
            ext = fpath.suffix.lower() or "(no ext)"

            total_files += 1
            total_size += size

            category_stats[cat]["count"] += 1
            category_stats[cat]["size"] += size

            extension_stats[ext]["count"] += 1
            extension_stats[ext]["size"] += size

            if size >= threshold_bytes:
                large_files.append({
                    "name": fname,
                    "path": str(fpath),
                    "size": size,
                    "size_formatted": format_bytes(size),
                    "category": cat,
                    "extension": ext,
                    "modified": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
                })

            if ctx and total_files % 250 == 0:
                ctx.update(
                    min(92.0, 10.0 + (total_files / max(total_files + 500, 1)) * 82.0),
                    f"Scanned {total_files:,} files ({format_bytes(total_size)})...",
                    processed=total_files,
                )

    large_files.sort(key=lambda x: x["size"], reverse=True)

    categories_out = {}
    for cat in ["Images", "Documents", "Videos", "Audio", "Archives", "Code", "Others"]:
        entry = category_stats.get(cat, {"count": 0, "size": 0})
        categories_out[cat] = {
            "count": entry["count"],
            "size": entry["size"],
            "size_formatted": format_bytes(entry["size"]),
            "percentage": round((entry["size"] / total_size * 100.0), 1) if total_size else 0.0,
        }

    top_extensions = sorted(
        [
            {
                "extension": ext,
                "count": data["count"],
                "size": data["size"],
                "size_formatted": format_bytes(data["size"]),
            }
            for ext, data in extension_stats.items()
        ],
        key=lambda x: x["size"],
        reverse=True,
    )[:25]

    scan_id = save_scan(
        folder_path=str(folder_path),
        total_files=total_files,
        total_folders=total_folders,
        total_size=total_size,
        large_files_count=len(large_files),
        categories=categories_out,
        extensions={item["extension"]: item for item in top_extensions},
    )

    log_activity(
        "scan",
        f"Scanned {total_files:,} files",
        f"Total size {format_bytes(total_size)} across {total_folders:,} folders",
        str(folder_path),
    )

    return {
        "scan_id": scan_id,
        "folder_path": str(folder_path),
        "total_files": total_files,
        "total_folders": total_folders,
        "total_size": total_size,
        "total_size_formatted": format_bytes(total_size),
        "large_files_count": len(large_files),
        "large_files": large_files[:100],
        "categories": categories_out,
        "top_extensions": top_extensions,
        "permission_errors": permission_errors,
        "scanned_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
