"""FileSense AI — Configuration, Paths, Categories & Security Helpers."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Optional

APP_NAME = "FileSense AI"
APP_VERSION = "1.0.0"
APP_DEVELOPER = "Mashal Khan"
APP_TAGLINE = "Intelligent File Management & Storage Optimization"

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 51789


def get_app_data_dir() -> Path:
    """Return a writable per-user application data directory."""
    override = os.environ.get("FILESENSE_DATA_DIR")
    candidates: list[Path] = []
    if override:
        candidates.append(Path(override))
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
        candidates.append(Path(base) / APP_NAME)
    elif sys.platform == "darwin":
        candidates.append(Path.home() / "Library" / "Application Support" / APP_NAME)
    else:
        candidates.append(Path.home() / ".filesense_ai")

    # Fallback for restricted or portable environments
    candidates.append(Path(__file__).resolve().parent.parent / "data")

    for data_dir in candidates:
        try:
            data_dir.mkdir(parents=True, exist_ok=True)
            (data_dir / "logs").mkdir(parents=True, exist_ok=True)
            (data_dir / "reports").mkdir(parents=True, exist_ok=True)
            return data_dir
        except (PermissionError, OSError):
            continue

    raise RuntimeError("Could not find a writable data directory for FileSense AI.")


def get_frontend_dir() -> Path:
    """Locate the frontend directory in dev or PyInstaller-frozen mode."""
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        # When bundled by Electron, frontend sits alongside or in resources
        candidates = [
            exe_dir / "frontend",
            exe_dir.parent / "frontend",
            Path(getattr(sys, "_MEIPASS", exe_dir)) / "frontend",
        ]
        for candidate in candidates:
            if candidate.exists():
                return candidate
        return exe_dir
    return Path(__file__).resolve().parent.parent / "frontend"


APP_DATA_DIR = get_app_data_dir()
DB_PATH = APP_DATA_DIR / "filesense.db"
LOG_PATH = APP_DATA_DIR / "logs" / "filesense.log"
REPORTS_DIR = APP_DATA_DIR / "reports"
FRONTEND_DIR = get_frontend_dir()

# Smart File Categorization Map
FILE_CATEGORIES: dict[str, set[str]] = {
    "Images": {
        ".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".svg",
        ".tiff", ".tif", ".ico", ".heic", ".heif", ".raw", ".psd", ".ai",
    },
    "Documents": {
        ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".xlsm", ".csv",
        ".ppt", ".pptx", ".txt", ".rtf", ".odt", ".ods", ".odp",
        ".md", ".epub", ".pages", ".numbers", ".key",
    },
    "Videos": {
        ".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv", ".webm",
        ".m4v", ".mpeg", ".mpg", ".3gp", ".ts",
    },
    "Audio": {
        ".mp3", ".wav", ".flac", ".aac", ".ogg", ".wma", ".m4a",
        ".opus", ".aiff", ".mid", ".midi",
    },
    "Archives": {
        ".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz",
        ".iso", ".cab", ".dmg", ".tgz",
    },
    "Code": {
        ".py", ".js", ".ts", ".jsx", ".tsx", ".html", ".htm", ".css",
        ".scss", ".sass", ".json", ".xml", ".yaml", ".yml", ".toml",
        ".ini", ".cfg", ".sql", ".sh", ".bat", ".ps1", ".c", ".cpp",
        ".h", ".hpp", ".cs", ".java", ".kt", ".go", ".rs", ".php",
        ".rb", ".swift", ".r", ".ipynb", ".vue", ".svelte",
    },
}

EXT_TO_CATEGORY: dict[str, str] = {}
for _cat, _exts in FILE_CATEGORIES.items():
    for _ext in _exts:
        EXT_TO_CATEGORY[_ext] = _cat


def categorize_file(path_or_name: str | Path) -> str:
    """Return the category name for a file based on its extension."""
    ext = Path(path_or_name).suffix.lower()
    return EXT_TO_CATEGORY.get(ext, "Others")


def format_bytes(num_bytes: int | float) -> str:
    """Convert byte count to human-readable string."""
    size = float(max(0, num_bytes))
    for unit in ("B", "KB", "MB", "GB", "TB", "PB"):
        if size < 1024.0 or unit == "PB":
            return f"{size:.0f} B" if unit == "B" else f"{size:.2f} {unit}"
        size /= 1024.0
    return f"{size:.2f} PB"


def validate_directory_path(raw_path: Optional[str]) -> Path:
    """Validate and resolve a user-supplied directory path safely."""
    if not raw_path or not isinstance(raw_path, str):
        raise ValueError("Please provide a valid folder path.")
    cleaned = raw_path.strip().strip('"').strip("'")
    if "\x00" in cleaned:
        raise ValueError("Invalid characters in folder path.")
    resolved = Path(cleaned).expanduser().resolve()
    if not resolved.exists():
        raise FileNotFoundError(f"Folder does not exist: {resolved}")
    if not resolved.is_dir():
        raise ValueError(f"Path is not a directory: {resolved}")
    return resolved


def validate_file_path(raw_path: Optional[str]) -> Path:
    """Validate and resolve a user-supplied file path safely."""
    if not raw_path or not isinstance(raw_path, str):
        raise ValueError("Please provide a valid file path.")
    cleaned = raw_path.strip().strip('"').strip("'")
    if "\x00" in cleaned:
        raise ValueError("Invalid characters in file path.")
    resolved = Path(cleaned).expanduser().resolve()
    if not resolved.exists():
        raise FileNotFoundError(f"File does not exist: {resolved}")
    return resolved


def ensure_unique_path(destination: Path) -> Path:
    """Return a non-colliding file path by appending (1), (2), ... if needed."""
    if not destination.exists():
        return destination
    parent = destination.parent
    stem = destination.stem
    suffix = destination.suffix
    counter = 1
    while True:
        candidate = parent / f"{stem} ({counter}){suffix}"
        if not candidate.exists():
            return candidate
        counter += 1


def is_safe_child_path(parent: Path, child: Path) -> bool:
    """Verify that child resolves inside parent (prevents path traversal)."""
    try:
        child.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


def move_to_recycle_bin(file_path: Path) -> None:
    """Safely send a file to the Windows Recycle Bin (no permanent deletion)."""
    try:
        from send2trash import send2trash
        send2trash(str(file_path))
        return
    except ImportError:
        pass

    # Graceful Windows fallback via PowerShell Microsoft.VisualBasic FileIO
    if sys.platform == "win32":
        import subprocess
        escaped = str(file_path).replace("'", "''")
        ps_cmd = (
            "Add-Type -AssemblyName Microsoft.VisualBasic; "
            f"[Microsoft.VisualBasic.FileIO.FileSystem]::DeleteFile('{escaped}', "
            "'OnlyErrorDialogs', 'SendToRecycleBin')"
        )
        res = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_cmd],
            capture_output=True,
            text=True,
            timeout=20,
        )
        if res.returncode != 0:
            raise RuntimeError(res.stderr.strip() or "Failed to move file to Recycle Bin.")
    else:
        raise RuntimeError("Recycle Bin support requires the 'send2trash' package.")
