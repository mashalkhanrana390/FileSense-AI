"""Smart File Organizer — high-speed preview, safe atomic move, never overwrite, and undo."""

from __future__ import annotations

import os
import shutil
from collections import defaultdict
from pathlib import Path
from typing import Any, Optional

from backend.config import categorize_file, ensure_unique_path, format_bytes
from backend.core.job_manager import JobContext
from backend.database import (
    get_organization_by_id,
    log_activity,
    mark_organization_undone,
    save_organization,
)

CATEGORY_FOLDERS = {"Images", "Documents", "Videos", "Audio", "Archives", "Code", "Others"}


def _fast_is_inside(root_norm: str, target_path: str) -> bool:
    """Fast cross-platform containment check using pre-normalized root string."""
    t_norm = os.path.normcase(os.path.abspath(target_path))
    return t_norm == root_norm or t_norm.startswith(root_norm + os.sep)


def _fast_unique_dest(dest_dir: Path, filename: str, existing_cache: dict[str, set[str]]) -> Path:
    """Generate a non-colliding destination path using an in-memory directory cache."""
    dir_key = os.path.normcase(str(dest_dir))
    if dir_key not in existing_cache:
        names: set[str] = set()
        if dest_dir.exists():
            try:
                with os.scandir(dest_dir) as it:
                    for entry in it:
                        names.add(entry.name.lower())
            except OSError:
                pass
        existing_cache[dir_key] = names

    taken = existing_cache[dir_key]
    if filename.lower() not in taken:
        taken.add(filename.lower())
        return dest_dir / filename

    stem, suffix = os.path.splitext(filename)
    counter = 1
    while True:
        cand = f"{stem} ({counter}){suffix}"
        if cand.lower() not in taken:
            taken.add(cand.lower())
            return dest_dir / cand
        counter += 1


def build_organization_plan(
    folder_path: Path,
    mode: str = "category",
    include_subfolders: bool = False,
    skip_hidden: bool = True,
) -> dict[str, Any]:
    """Build a fast, non-destructive preview of how files will be organized."""
    root_str = os.path.abspath(str(folder_path))
    root_norm = os.path.normcase(root_str)

    plan: list[dict[str, Any]] = []
    category_counts: dict[str, int] = defaultdict(int)
    existing_cache: dict[str, set[str]] = {}
    total_size = 0

    def _scan_dir(dir_path: str, is_root: bool) -> None:
        nonlocal total_size
        try:
            with os.scandir(dir_path) as it:
                for entry in it:
                    name = entry.name
                    if skip_hidden and name.startswith("."):
                        continue
                    try:
                        if entry.is_dir(follow_symlinks=False):
                            if not include_subfolders:
                                continue
                            if is_root and mode == "category" and name in CATEGORY_FOLDERS:
                                continue
                            _scan_dir(entry.path, False)
                            continue
                        if not entry.is_file(follow_symlinks=False):
                            continue
                        size = entry.stat(follow_symlinks=False).st_size
                    except (PermissionError, OSError):
                        continue

                    if mode == "extension":
                        _, ext = os.path.splitext(name)
                        ext_clean = ext.lower().lstrip(".")
                        bucket = f"{ext_clean.upper()} Files" if ext_clean else "No Extension"
                    else:
                        bucket = categorize_file(name)

                    dest_dir = Path(root_str) / bucket
                    if os.path.normcase(dir_path) == os.path.normcase(str(dest_dir)):
                        continue

                    dest = _fast_unique_dest(dest_dir, name, existing_cache)
                    if not _fast_is_inside(root_norm, str(dest)):
                        continue

                    category_counts[bucket] += 1
                    total_size += size
                    plan.append({
                        "name": name,
                        "source": entry.path,
                        "destination": str(dest),
                        "category": bucket,
                        "size": size,
                        "size_formatted": format_bytes(size),
                    })
        except (PermissionError, OSError):
            return

    _scan_dir(root_str, True)

    return {
        "folder_path": root_str,
        "mode": mode,
        "include_subfolders": include_subfolders,
        "total_files": len(plan),
        "total_size": total_size,
        "total_size_formatted": format_bytes(total_size),
        "category_counts": dict(sorted(category_counts.items())),
        "items": plan,
    }


def _fast_move(src: str, dest: str) -> None:
    """Use atomic os.rename when on the same volume, falling back to shutil.move."""
    try:
        os.rename(src, dest)
    except OSError:
        shutil.move(src, dest)


def execute_organization(
    folder_path: Path,
    mode: str = "category",
    include_subfolders: bool = False,
    skip_hidden: bool = True,
    ctx: Optional[JobContext] = None,
) -> dict[str, Any]:
    """Execute the file organization plan fast & safely without overwriting existing files."""
    if ctx:
        ctx.update(5, "Scanning & building organization plan...")

    plan_data = build_organization_plan(
        folder_path=folder_path,
        mode=mode,
        include_subfolders=include_subfolders,
        skip_hidden=skip_hidden,
    )
    items = plan_data["items"]
    total = len(items)

    if total == 0:
        return {
            "org_id": None,
            "folder_path": str(folder_path),
            "mode": mode,
            "files_moved": 0,
            "files_skipped": 0,
            "errors": [],
            "message": "No files needed organizing.",
        }

    root_norm = os.path.normcase(os.path.abspath(str(folder_path)))
    created_dirs: set[str] = set()
    operations: list[dict[str, str]] = []
    errors: list[str] = []
    moved = 0
    skipped = 0
    progress_step = max(1, min(25, total // 20))

    for idx, item in enumerate(items, start=1):
        if ctx and ctx.is_cancelled():
            break

        src_str = item["source"]
        dest_str = item["destination"]
        try:
            if not _fast_is_inside(root_norm, src_str) or not _fast_is_inside(root_norm, dest_str):
                skipped += 1
                errors.append(f"Skipped unsafe path: {item['name']}")
                continue

            dest_parent = os.path.dirname(dest_str)
            if dest_parent not in created_dirs:
                os.makedirs(dest_parent, exist_ok=True)
                created_dirs.add(dest_parent)

            final_dest = dest_str
            if os.path.exists(final_dest):
                final_dest = str(ensure_unique_path(Path(final_dest)))

            _fast_move(src_str, final_dest)
            operations.append({"source": src_str, "destination": final_dest})
            moved += 1
        except (PermissionError, OSError) as exc:
            skipped += 1
            errors.append(f"{item['name']}: {exc}")

        if ctx and (idx % progress_step == 0 or idx == total):
            ctx.update(
                10.0 + (idx / total) * 88.0,
                f"Organized {moved:,}/{total:,} files...",
                processed=idx,
                total=total,
            )

    org_id = None
    if operations:
        org_id = save_organization(
            folder_path=str(folder_path),
            mode=mode,
            files_moved=moved,
            files_skipped=skipped,
            operations=operations,
        )
        log_activity(
            "organize",
            f"Organized {moved:,} files",
            f"Mode: {mode} | Skipped: {skipped}",
            str(folder_path),
        )

    return {
        "org_id": org_id,
        "folder_path": str(folder_path),
        "mode": mode,
        "files_moved": moved,
        "files_skipped": skipped,
        "errors": errors[:50],
        "cancelled": bool(ctx and ctx.is_cancelled()),
    }


def undo_organization(org_id: int) -> dict[str, Any]:
    """Undo a previous organization run by moving files back to their original paths."""
    record = get_organization_by_id(org_id)
    if not record:
        raise ValueError(f"Organization record #{org_id} not found.")
    if record.get("undone"):
        raise ValueError(f"Organization #{org_id} has already been undone.")

    restored = 0
    errors: list[str] = []
    touched_dirs: set[str] = set()
    created_dirs: set[str] = set()

    for op in reversed(record["operations"]):
        src = op["destination"]
        original = op["source"]
        try:
            if not os.path.exists(src):
                errors.append(f"Missing file: {os.path.basename(src)}")
                continue
            touched_dirs.add(os.path.dirname(src))
            orig_dir = os.path.dirname(original)
            if orig_dir not in created_dirs:
                os.makedirs(orig_dir, exist_ok=True)
                created_dirs.add(orig_dir)

            final_dest = original
            if os.path.exists(final_dest):
                final_dest = str(ensure_unique_path(Path(final_dest)))

            _fast_move(src, final_dest)
            restored += 1
        except (PermissionError, OSError) as exc:
            errors.append(f"{os.path.basename(src)}: {exc}")

    # Remove empty folders created during organization
    for d in sorted(touched_dirs, key=len, reverse=True):
        try:
            if os.path.isdir(d) and not os.listdir(d):
                os.rmdir(d)
        except OSError:
            pass

    mark_organization_undone(org_id)
    log_activity(
        "undo",
        f"Undid organization #{org_id}",
        f"Restored {restored:,} files to original locations",
        record["folder_path"],
    )
    return {
        "org_id": org_id,
        "files_restored": restored,
        "errors": errors[:50],
    }
