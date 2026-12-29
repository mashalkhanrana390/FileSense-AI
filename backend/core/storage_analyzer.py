"""Storage Analyzer and Large File Finder for FileSense AI."""

from __future__ import annotations

import os
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from backend.config import categorize_file, format_bytes
from backend.core.job_manager import JobContext
from backend.database import get_latest_duplicate_scan


def find_large_files(
    folder_path: Path,
    min_size_mb: float = 10.0,
    skip_hidden: bool = True,
    limit: int = 250,
    ctx: Optional[JobContext] = None,
) -> dict[str, Any]:
    """Find all files larger than or equal to min_size_mb, sorted largest to smallest."""
    min_bytes = int(max(0.0, min_size_mb) * 1024 * 1024)
    results: list[dict[str, Any]] = []
    scanned = 0

    for root, dirs, files in os.walk(folder_path, topdown=True, onerror=lambda _: None):
        if ctx and ctx.is_cancelled():
            return {"cancelled": True}
        if skip_hidden:
            dirs[:] = [d for d in dirs if not d.startswith(".")]
        for fname in files:
            if ctx and ctx.is_cancelled():
                return {"cancelled": True}
            if skip_hidden and fname.startswith("."):
                continue
            fpath = Path(root) / fname
            try:
                stat = fpath.stat()
            except (PermissionError, OSError):
                continue
            scanned += 1
            if stat.st_size >= min_bytes:
                results.append({
                    "name": fname,
                    "path": str(fpath),
                    "folder": str(fpath.parent),
                    "size": stat.st_size,
                    "size_formatted": format_bytes(stat.st_size),
                    "category": categorize_file(fname),
                    "extension": fpath.suffix.lower() or "(no ext)",
                    "modified": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
                })

            if ctx and scanned % 300 == 0:
                ctx.update(50, f"Scanned {scanned:,} files, found {len(results)} large files...", processed=scanned)

    results.sort(key=lambda x: x["size"], reverse=True)
    total_large_size = sum(x["size"] for x in results)

    return {
        "folder_path": str(folder_path),
        "min_size_mb": min_size_mb,
        "files_scanned": scanned,
        "count": len(results),
        "total_size": total_large_size,
        "total_size_formatted": format_bytes(total_large_size),
        "files": results[:limit],
    }


def analyze_storage(
    folder_path: Path,
    skip_hidden: bool = True,
    ctx: Optional[JobContext] = None,
) -> dict[str, Any]:
    """Deep storage breakdown: categories, extensions, top subfolders, largest files."""
    total_size = 0
    total_files = 0
    total_folders = 0

    categories: dict[str, dict[str, Any]] = defaultdict(lambda: {"count": 0, "size": 0})
    extensions: dict[str, dict[str, Any]] = defaultdict(lambda: {"count": 0, "size": 0})
    top_folders: dict[str, int] = defaultdict(int)
    all_large_candidates: list[dict[str, Any]] = []

    for root, dirs, files in os.walk(folder_path, topdown=True, onerror=lambda _: None):
        if ctx and ctx.is_cancelled():
            return {"cancelled": True}
        if skip_hidden:
            dirs[:] = [d for d in dirs if not d.startswith(".")]
        total_folders += len(dirs)

        root_p = Path(root)
        try:
            rel_parts = root_p.relative_to(folder_path).parts
            bucket_folder = rel_parts[0] if rel_parts else "(Root Folder)"
        except ValueError:
            bucket_folder = "(Root Folder)"

        for fname in files:
            if ctx and ctx.is_cancelled():
                return {"cancelled": True}
            if skip_hidden and fname.startswith("."):
                continue
            fpath = root_p / fname
            try:
                stat = fpath.stat()
            except (PermissionError, OSError):
                continue

            size = stat.st_size
            cat = categorize_file(fname)
            ext = fpath.suffix.lower() or "(no ext)"

            total_files += 1
            total_size += size
            categories[cat]["count"] += 1
            categories[cat]["size"] += size
            extensions[ext]["count"] += 1
            extensions[ext]["size"] += size
            top_folders[bucket_folder] += size

            all_large_candidates.append({
                "name": fname,
                "path": str(fpath),
                "size": size,
                "size_formatted": format_bytes(size),
                "category": cat,
                "extension": ext,
                "modified": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
            })

            if ctx and total_files % 300 == 0:
                ctx.update(60, f"Analyzing {total_files:,} files ({format_bytes(total_size)})...", processed=total_files)

    all_large_candidates.sort(key=lambda x: x["size"], reverse=True)

    categories_list = []
    for cat in ["Images", "Documents", "Videos", "Audio", "Archives", "Code", "Others"]:
        entry = categories.get(cat, {"count": 0, "size": 0})
        categories_list.append({
            "category": cat,
            "count": entry["count"],
            "size": entry["size"],
            "size_formatted": format_bytes(entry["size"]),
            "percentage": round(entry["size"] / total_size * 100.0, 1) if total_size else 0.0,
        })

    extensions_list = sorted(
        [
            {
                "extension": ext,
                "count": d["count"],
                "size": d["size"],
                "size_formatted": format_bytes(d["size"]),
                "percentage": round(d["size"] / total_size * 100.0, 1) if total_size else 0.0,
            }
            for ext, d in extensions.items()
        ],
        key=lambda x: x["size"],
        reverse=True,
    )[:20]

    folders_list = sorted(
        [
            {
                "name": name,
                "size": size,
                "size_formatted": format_bytes(size),
                "percentage": round(size / total_size * 100.0, 1) if total_size else 0.0,
            }
            for name, size in top_folders.items()
        ],
        key=lambda x: x["size"],
        reverse=True,
    )[:15]

    latest_dup = get_latest_duplicate_scan()
    dup_wasted = 0
    if latest_dup and Path(latest_dup["folder_path"]).resolve() == folder_path.resolve():
        dup_wasted = latest_dup.get("wasted_bytes", 0)

    return {
        "folder_path": str(folder_path),
        "total_files": total_files,
        "total_folders": total_folders,
        "total_size": total_size,
        "total_size_formatted": format_bytes(total_size),
        "duplicate_wasted_bytes": dup_wasted,
        "duplicate_wasted_formatted": format_bytes(dup_wasted),
        "categories": categories_list,
        "extensions": extensions_list,
        "top_folders": folders_list,
        "largest_files": all_large_candidates[:20],
    }
