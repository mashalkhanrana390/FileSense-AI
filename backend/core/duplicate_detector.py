"""Duplicate File Detector using size pre-grouping + chunked SHA-256 hashing."""

from __future__ import annotations

import hashlib
import os
import shutil
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from backend.config import (
    categorize_file,
    ensure_unique_path,
    format_bytes,
    move_to_recycle_bin,
    validate_file_path,
)
from backend.core.job_manager import JobContext
from backend.database import (
    add_ignored_duplicate,
    get_ignored_duplicates,
    log_activity,
    save_duplicate_scan,
)

CHUNK_SIZE = 1024 * 1024  # 1 MB


def compute_sha256(file_path: Path, ctx: Optional[JobContext] = None) -> str:
    """Compute SHA-256 hash of a file in chunks."""
    hasher = hashlib.sha256()
    with open(file_path, "rb") as f:
        while True:
            if ctx and ctx.is_cancelled():
                return ""
            chunk = f.read(CHUNK_SIZE)
            if not chunk:
                break
            hasher.update(chunk)
    return hasher.hexdigest()


def find_duplicates(
    folder_path: Path,
    min_size_bytes: int = 1,
    skip_hidden: bool = True,
    ctx: Optional[JobContext] = None,
) -> dict[str, Any]:
    """Recursively find exact duplicate files via size grouping + SHA-256."""
    if ctx:
        ctx.update(5, "Indexing files by size...")

    size_map: dict[int, list[Path]] = defaultdict(list)
    total_scanned = 0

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
                size = fpath.stat().st_size
            except (PermissionError, OSError):
                continue
            total_scanned += 1
            if size >= max(1, min_size_bytes):
                size_map[size].append(fpath)

            if ctx and total_scanned % 300 == 0:
                ctx.update(20, f"Indexed {total_scanned:,} files...", processed=total_scanned)

    candidates: list[Path] = []
    for size, paths in size_map.items():
        if len(paths) > 1:
            candidates.extend(paths)

    ignored_paths = get_ignored_duplicates()
    hash_map: dict[str, list[dict[str, Any]]] = defaultdict(list)
    total_candidates = len(candidates)

    if ctx:
        ctx.update(
            30,
            f"Hashing {total_candidates:,} potential duplicates with SHA-256...",
            processed=0,
            total=total_candidates,
        )

    for idx, fpath in enumerate(candidates, start=1):
        if ctx and ctx.is_cancelled():
            return {"cancelled": True}
        if str(fpath) in ignored_paths:
            continue
        try:
            digest = compute_sha256(fpath, ctx=ctx)
            if not digest:
                continue
            stat = fpath.stat()
            hash_map[digest].append({
                "name": fpath.name,
                "path": str(fpath),
                "size": stat.st_size,
                "size_formatted": format_bytes(stat.st_size),
                "category": categorize_file(fpath.name),
                "modified": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
                "hash": digest,
            })
        except (PermissionError, OSError):
            continue

        if ctx and (idx % 5 == 0 or idx == total_candidates):
            ctx.update(
                30.0 + (idx / max(total_candidates, 1)) * 66.0,
                f"Hashed {idx:,}/{total_candidates:,} candidate files...",
                processed=idx,
                total=total_candidates,
            )

    groups: list[dict[str, Any]] = []
    total_duplicate_files = 0
    total_wasted_bytes = 0

    for digest, items in hash_map.items():
        if len(items) < 2:
            continue
        # Sort oldest first so user sees original first
        items.sort(key=lambda x: x["modified"])
        file_size = items[0]["size"]
        extra_count = len(items) - 1
        wasted = file_size * extra_count
        total_duplicate_files += extra_count
        total_wasted_bytes += wasted
        groups.append({
            "hash": digest,
            "file_size": file_size,
            "file_size_formatted": format_bytes(file_size),
            "count": len(items),
            "wasted_bytes": wasted,
            "wasted_formatted": format_bytes(wasted),
            "files": items,
        })

    groups.sort(key=lambda g: g["wasted_bytes"], reverse=True)

    scan_id = save_duplicate_scan(
        folder_path=str(folder_path),
        files_scanned=total_scanned,
        duplicate_groups=len(groups),
        duplicate_files=total_duplicate_files,
        wasted_bytes=total_wasted_bytes,
        groups=groups,
    )

    log_activity(
        "duplicates",
        f"Found {total_duplicate_files:,} duplicates",
        f"{len(groups)} groups | Potential savings: {format_bytes(total_wasted_bytes)}",
        str(folder_path),
    )

    return {
        "scan_id": scan_id,
        "folder_path": str(folder_path),
        "files_scanned": total_scanned,
        "candidates_hashed": total_candidates,
        "duplicate_groups": len(groups),
        "duplicate_files": total_duplicate_files,
        "wasted_bytes": total_wasted_bytes,
        "wasted_formatted": format_bytes(total_wasted_bytes),
        "groups": groups,
    }


def apply_duplicate_action(
    action: str,
    file_paths: list[str],
    review_folder: Optional[str] = None,
    file_hashes: Optional[dict[str, str]] = None,
) -> dict[str, Any]:
    """Perform safe action on selected duplicates: recycle | review | ignore."""
    if action not in ("recycle", "review", "ignore"):
        raise ValueError("Invalid action. Use 'recycle', 'review', or 'ignore'.")

    review_dir: Optional[Path] = None
    if action == "review":
        if not review_folder:
            raise ValueError("Please select a review folder destination.")
        review_dir = Path(review_folder).expanduser().resolve()
        review_dir.mkdir(parents=True, exist_ok=True)

    succeeded: list[str] = []
    errors: list[str] = []
    reclaimed_bytes = 0

    for raw in file_paths:
        try:
            if action == "ignore":
                h = (file_hashes or {}).get(raw, "")
                add_ignored_duplicate(h, str(Path(raw).resolve()))
                succeeded.append(raw)
                continue

            fpath = validate_file_path(raw)
            size = fpath.stat().st_size

            if action == "recycle":
                move_to_recycle_bin(fpath)
                succeeded.append(str(fpath))
                reclaimed_bytes += size
            elif action == "review" and review_dir is not None:
                dest = ensure_unique_path(review_dir / fpath.name)
                shutil.move(str(fpath), str(dest))
                succeeded.append(str(fpath))
                reclaimed_bytes += size
        except Exception as exc:
            errors.append(f"{Path(raw).name}: {exc}")

    label_map = {
        "recycle": "Moved duplicates to Recycle Bin",
        "review": "Moved duplicates to Review Folder",
        "ignore": "Ignored duplicate files",
    }
    log_activity(
        "duplicate_action",
        f"{label_map[action]} ({len(succeeded)})",
        f"Space affected: {format_bytes(reclaimed_bytes)}" if action != "ignore" else "Added to ignore list",
        str(review_dir) if review_dir else "",
    )

    return {
        "action": action,
        "processed_count": len(succeeded),
        "reclaimed_bytes": reclaimed_bytes,
        "reclaimed_formatted": format_bytes(reclaimed_bytes),
        "succeeded": succeeded,
        "errors": errors,
    }
