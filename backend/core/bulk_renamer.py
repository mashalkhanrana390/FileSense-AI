"""Bulk File Renamer with live preview, conflict prevention, and undo."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from backend.config import is_safe_child_path
from backend.database import (
    get_rename_by_id,
    log_activity,
    mark_rename_undone,
    save_rename_history,
)


INVALID_WIN_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def list_folder_files(folder_path: Path, extension: str = "", skip_hidden: bool = True) -> list[dict[str, Any]]:
    ext_filter = extension.strip().lower()
    if ext_filter and not ext_filter.startswith("."):
        ext_filter = "." + ext_filter

    files = []
    for entry in sorted(folder_path.iterdir(), key=lambda p: p.name.lower()):
        if not entry.is_file():
            continue
        if skip_hidden and entry.name.startswith("."):
            continue
        if ext_filter and entry.suffix.lower() != ext_filter:
            continue
        files.append({
            "name": entry.name,
            "stem": entry.stem,
            "extension": entry.suffix,
            "path": str(entry),
            "size": entry.stat().st_size,
        })
    return files


def preview_bulk_rename(
    folder_path: Path,
    selected_files: list[str] | None = None,
    prefix: str = "",
    suffix: str = "",
    find_text: str = "",
    replace_text: str = "",
    case_sensitive: bool = False,
    add_numbering: bool = False,
    start_number: int = 1,
    padding: int = 3,
    separator: str = "_",
    extension_filter: str = "",
) -> dict[str, Any]:
    """Compute exact old -> new filenames and detect conflicts before applying."""
    all_files = list_folder_files(folder_path, extension=extension_filter)
    if selected_files:
        selected_set = {str(Path(p).resolve()) for p in selected_files}
        targets = [f for f in all_files if str(Path(f["path"]).resolve()) in selected_set]
    else:
        targets = all_files

    existing_names = {f["name"].lower() for f in all_files}
    moving_names = {f["name"].lower() for f in targets}
    used_new_names: set[str] = set()

    plan: list[dict[str, Any]] = []
    conflicts = 0
    changed_count = 0

    for idx, item in enumerate(targets):
        stem = item["stem"]
        ext = item["extension"]

        new_stem = stem
        if find_text:
            if case_sensitive:
                new_stem = new_stem.replace(find_text, replace_text)
            else:
                new_stem = re.sub(re.escape(find_text), replace_text, new_stem, flags=re.IGNORECASE)

        new_stem = f"{prefix}{new_stem}{suffix}"

        if add_numbering:
            num_str = str(start_number + idx).zfill(max(1, min(8, int(padding))))
            new_stem = f"{new_stem}{separator}{num_str}"

        new_stem = INVALID_WIN_CHARS.sub("_", new_stem).strip().rstrip(".")
        if not new_stem:
            new_stem = stem

        new_name = f"{new_stem}{ext}"
        new_lower = new_name.lower()
        old_lower = item["name"].lower()

        conflict_reason = ""
        if new_lower in used_new_names:
            conflict_reason = "Duplicate target name in batch"
        elif new_lower != old_lower and new_lower in existing_names and new_lower not in moving_names:
            conflict_reason = "File already exists in folder"

        if conflict_reason:
            conflicts += 1
        elif new_name != item["name"]:
            changed_count += 1

        used_new_names.add(new_lower)

        plan.append({
            "source": item["path"],
            "old_name": item["name"],
            "new_name": new_name,
            "destination": str(folder_path / new_name),
            "changed": new_name != item["name"],
            "conflict": bool(conflict_reason),
            "conflict_reason": conflict_reason,
        })

    return {
        "folder_path": str(folder_path),
        "total_files": len(plan),
        "changed_count": changed_count,
        "conflicts": conflicts,
        "items": plan,
    }


def apply_bulk_rename(folder_path: Path, **kwargs: Any) -> dict[str, Any]:
    """Apply bulk rename safely using two-phase temp names to avoid collisions."""
    preview = preview_bulk_rename(folder_path, **kwargs)
    if preview["conflicts"] > 0:
        raise ValueError(
            f"Resolved {preview['conflicts']} filename conflict(s) are required before renaming."
        )

    to_rename = [item for item in preview["items"] if item["changed"]]
    if not to_rename:
        return {"rename_id": None, "files_renamed": 0, "errors": []}

    # Phase 1: move to unique temporary names so swaps (a->b, b->a) never collide
    staged: list[tuple[Path, Path, Path]] = []
    errors: list[str] = []
    for idx, item in enumerate(to_rename):
        src = Path(item["source"])
        dest = Path(item["destination"])
        if not is_safe_child_path(folder_path, src) or not is_safe_child_path(folder_path, dest):
            errors.append(f"Unsafe path skipped: {src.name}")
            continue
        tmp = folder_path / f".__fs_rename_tmp_{idx}_{src.name}"
        try:
            src.rename(tmp)
            staged.append((src, tmp, dest))
        except OSError as exc:
            errors.append(f"{src.name}: {exc}")

    # Phase 2: move temp names to final names
    operations: list[dict[str, str]] = []
    for orig_src, tmp, dest in staged:
        try:
            if dest.exists():
                tmp.rename(orig_src)
                errors.append(f"Target already exists: {dest.name}")
                continue
            tmp.rename(dest)
            operations.append({"source": str(orig_src), "destination": str(dest)})
        except OSError as exc:
            try:
                tmp.rename(orig_src)
            except OSError:
                pass
            errors.append(f"{orig_src.name}: {exc}")

    rename_id = None
    if operations:
        rename_id = save_rename_history(str(folder_path), len(operations), operations)
        log_activity(
            "rename",
            f"Bulk renamed {len(operations):,} files",
            f"Errors: {len(errors)}",
            str(folder_path),
        )

    return {
        "rename_id": rename_id,
        "files_renamed": len(operations),
        "errors": errors,
    }


def undo_bulk_rename(rename_id: int) -> dict[str, Any]:
    """Undo a previous bulk rename batch."""
    record = get_rename_by_id(rename_id)
    if not record:
        raise ValueError(f"Rename record #{rename_id} not found.")
    if record.get("undone"):
        raise ValueError(f"Rename #{rename_id} has already been undone.")

    ops = record["operations"]
    folder_path = Path(record["folder_path"])
    staged: list[tuple[Path, Path, Path]] = []
    errors: list[str] = []

    for idx, op in enumerate(ops):
        current = Path(op["destination"])
        original = Path(op["source"])
        if not current.exists():
            errors.append(f"Missing file: {current.name}")
            continue
        tmp = folder_path / f".__fs_undo_tmp_{idx}_{current.name}"
        try:
            current.rename(tmp)
            staged.append((current, tmp, original))
        except OSError as exc:
            errors.append(f"{current.name}: {exc}")

    restored = 0
    for current, tmp, original in staged:
        try:
            if original.exists():
                tmp.rename(current)
                errors.append(f"Cannot restore, name exists: {original.name}")
                continue
            tmp.rename(original)
            restored += 1
        except OSError as exc:
            try:
                tmp.rename(current)
            except OSError:
                pass
            errors.append(f"{current.name}: {exc}")

    mark_rename_undone(rename_id)
    log_activity(
        "undo",
        f"Undid bulk rename #{rename_id}",
        f"Restored {restored:,} filenames",
        str(folder_path),
    )
    return {
        "rename_id": rename_id,
        "files_restored": restored,
        "errors": errors,
    }
