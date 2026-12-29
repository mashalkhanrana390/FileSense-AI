"""Advanced multi-criteria file search engine for FileSense AI."""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from backend.config import categorize_file, format_bytes


def search_files(
    folder_path: Path,
    query: str = "",
    extension: str = "",
    category: str = "",
    min_size_mb: Optional[float] = None,
    max_size_mb: Optional[float] = None,
    date_from: str = "",
    date_to: str = "",
    sort_by: str = "size",
    sort_order: str = "desc",
    skip_hidden: bool = True,
    limit: int = 300,
) -> dict[str, Any]:
    """Search files recursively with filtering and sorting."""
    q = query.strip().lower()
    ext_filter = extension.strip().lower()
    if ext_filter and not ext_filter.startswith("."):
        ext_filter = "." + ext_filter
    cat_filter = category.strip()

    min_bytes = int(min_size_mb * 1024 * 1024) if min_size_mb is not None and min_size_mb != "" else None
    max_bytes = int(max_size_mb * 1024 * 1024) if max_size_mb is not None and max_size_mb != "" else None

    dt_from = datetime.strptime(date_from, "%Y-%m-%d").timestamp() if date_from else None
    dt_to = (datetime.strptime(date_to, "%Y-%m-%d").timestamp() + 86399) if date_to else None

    matches: list[dict[str, Any]] = []
    scanned = 0

    for root, dirs, files in os.walk(folder_path, topdown=True, onerror=lambda _: None):
        if skip_hidden:
            dirs[:] = [d for d in dirs if not d.startswith(".")]
        for fname in files:
            if skip_hidden and fname.startswith("."):
                continue
            scanned += 1
            if q and q not in fname.lower():
                continue

            fpath = Path(root) / fname
            ext = fpath.suffix.lower()
            if ext_filter and ext != ext_filter:
                continue

            cat = categorize_file(fname)
            if cat_filter and cat_filter.lower() != "all" and cat.lower() != cat_filter.lower():
                continue

            try:
                stat = fpath.stat()
            except (PermissionError, OSError):
                continue

            if min_bytes is not None and stat.st_size < min_bytes:
                continue
            if max_bytes is not None and stat.st_size > max_bytes:
                continue
            if dt_from is not None and stat.st_mtime < dt_from:
                continue
            if dt_to is not None and stat.st_mtime > dt_to:
                continue

            matches.append({
                "name": fname,
                "path": str(fpath),
                "folder": str(fpath.parent),
                "extension": ext or "(no ext)",
                "category": cat,
                "size": stat.st_size,
                "size_formatted": format_bytes(stat.st_size),
                "modified_ts": stat.st_mtime,
                "modified": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
            })

    key_map = {
        "name": lambda x: x["name"].lower(),
        "size": lambda x: x["size"],
        "modified": lambda x: x["modified_ts"],
        "extension": lambda x: x["extension"],
        "category": lambda x: x["category"],
    }
    matches.sort(key=key_map.get(sort_by, key_map["size"]), reverse=(sort_order == "desc"))

    total_size = sum(m["size"] for m in matches)
    for m in matches:
        m.pop("modified_ts", None)

    return {
        "folder_path": str(folder_path),
        "scanned_files": scanned,
        "count": len(matches),
        "total_size": total_size,
        "total_size_formatted": format_bytes(total_size),
        "results": matches[:limit],
    }
