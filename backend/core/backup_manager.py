"""Backup Manager — timestamped safe copies, progress, history, and restore."""

from __future__ import annotations

import os
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from backend.config import ensure_unique_path, format_bytes
from backend.core.job_manager import JobContext
from backend.database import log_activity, save_backup_history


def create_backup(
    source_dir: Path,
    backup_dir: Path,
    skip_hidden: bool = True,
    ctx: Optional[JobContext] = None,
) -> dict[str, Any]:
    """Copy source_dir into a timestamped folder inside backup_dir."""
    if source_dir.resolve() == backup_dir.resolve():
        raise ValueError("Backup directory cannot be the same as the source directory.")
    try:
        backup_dir.resolve().relative_to(source_dir.resolve())
        raise ValueError("Backup directory cannot be inside the source directory.")
    except ValueError as exc:
        if "cannot be inside" in str(exc):
            raise

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    folder_label = source_dir.name or "Backup"
    dest_root = backup_dir / f"FileSense_Backup_{folder_label}_{timestamp}"
    dest_root.mkdir(parents=True, exist_ok=True)

    # First pass: list files for accurate progress
    files_to_copy: list[Path] = []
    for root, dirs, files in os.walk(source_dir, topdown=True, onerror=lambda _: None):
        if ctx and ctx.is_cancelled():
            return {"cancelled": True}
        if skip_hidden:
            dirs[:] = [d for d in dirs if not d.startswith(".")]
        for fname in files:
            if skip_hidden and fname.startswith("."):
                continue
            files_to_copy.append(Path(root) / fname)

    total_files = len(files_to_copy)
    copied = 0
    total_size = 0
    errors: list[str] = []

    if ctx:
        ctx.update(5, f"Backing up {total_files:,} files...", processed=0, total=total_files)

    for idx, src in enumerate(files_to_copy, start=1):
        if ctx and ctx.is_cancelled():
            break
        try:
            rel = src.relative_to(source_dir)
            dest = dest_root / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            final_dest = ensure_unique_path(dest)
            shutil.copy2(str(src), str(final_dest))
            total_size += final_dest.stat().st_size
            copied += 1
        except (PermissionError, OSError) as exc:
            errors.append(f"{src.name}: {exc}")

        if ctx and (idx % 10 == 0 or idx == total_files):
            ctx.update(
                5.0 + (idx / max(total_files, 1)) * 93.0,
                f"Backed up {copied:,}/{total_files:,} files ({format_bytes(total_size)})...",
                processed=idx,
                total=total_files,
            )

    status = "cancelled" if (ctx and ctx.is_cancelled()) else ("completed_with_warnings" if errors else "completed")
    backup_id = save_backup_history(
        source_dir=str(source_dir),
        backup_dir=str(backup_dir),
        destination_path=str(dest_root),
        files_copied=copied,
        total_size=total_size,
        status=status,
    )
    log_activity(
        "backup",
        f"Backed up {copied:,} files",
        f"Size: {format_bytes(total_size)} -> {dest_root.name}",
        str(source_dir),
    )

    return {
        "backup_id": backup_id,
        "source_dir": str(source_dir),
        "backup_dir": str(backup_dir),
        "destination_path": str(dest_root),
        "files_copied": copied,
        "total_size": total_size,
        "total_size_formatted": format_bytes(total_size),
        "status": status,
        "errors": errors[:50],
    }


def restore_backup(
    backup_folder: Path,
    restore_target: Path,
    conflict_mode: str = "rename",
    ctx: Optional[JobContext] = None,
) -> dict[str, Any]:
    """Restore files from a backup folder safely without silently overwriting."""
    restore_target.mkdir(parents=True, exist_ok=True)
    files_to_restore: list[Path] = []
    for root, _, files in os.walk(backup_folder, topdown=True, onerror=lambda _: None):
        for fname in files:
            files_to_restore.append(Path(root) / fname)

    total = len(files_to_restore)
    restored = 0
    skipped = 0
    total_size = 0
    errors: list[str] = []

    for idx, src in enumerate(files_to_restore, start=1):
        if ctx and ctx.is_cancelled():
            break
        try:
            rel = src.relative_to(backup_folder)
            dest = restore_target / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            if dest.exists():
                if conflict_mode == "skip":
                    skipped += 1
                    continue
                dest = ensure_unique_path(dest)
            shutil.copy2(str(src), str(dest))
            total_size += dest.stat().st_size
            restored += 1
        except (PermissionError, OSError) as exc:
            errors.append(f"{src.name}: {exc}")

        if ctx and (idx % 10 == 0 or idx == total):
            ctx.update(
                5.0 + (idx / max(total, 1)) * 93.0,
                f"Restored {restored:,}/{total:,} files...",
                processed=idx,
                total=total,
            )

    log_activity(
        "restore",
        f"Restored {restored:,} files from backup",
        f"Skipped: {skipped} | Size: {format_bytes(total_size)}",
        str(restore_target),
    )
    return {
        "restored_count": restored,
        "skipped_count": skipped,
        "total_size": total_size,
        "total_size_formatted": format_bytes(total_size),
        "restore_target": str(restore_target),
        "errors": errors[:50],
    }
