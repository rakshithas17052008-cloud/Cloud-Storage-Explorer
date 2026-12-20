"""File validation, security, formatting, and categorization helpers."""
import hashlib
import os
import re
import uuid
from pathlib import Path
from typing import BinaryIO
from werkzeug.utils import secure_filename

CATEGORY_MAP = {
    "Documents": {"pdf", "doc", "docx", "txt", "md", "rtf", "odt"},
    "Spreadsheets": {"xls", "xlsx", "csv", "ods"},
    "Presentations": {"ppt", "pptx", "odp"},
    "Images": {"png", "jpg", "jpeg", "gif", "webp", "svg", "bmp", "ico"},
    "Media": {"mp3", "wav", "ogg", "mp4", "avi", "mkv", "mov", "webm"},
    "Archives": {"zip", "tar", "gz", "rar", "7z", "bz2"},
    "Code": {"py", "js", "ts", "html", "css", "java", "c", "cpp", "go", "rs", "sh", "sql"},
    "Data": {"json", "xml", "yaml", "yml"},
}

ICON_MAP = {
    "Documents": "bi-file-earmark-text-fill text-primary",
    "Spreadsheets": "bi-file-earmark-spreadsheet-fill text-success",
    "Presentations": "bi-file-earmark-slides-fill text-warning",
    "Images": "bi-file-earmark-image-fill text-info",
    "Media": "bi-file-earmark-play-fill text-danger",
    "Archives": "bi-file-earmark-zip-fill text-secondary",
    "Code": "bi-file-earmark-code-fill text-dark",
    "Data": "bi-filetype-json text-purple",
    "Other": "bi-file-earmark-fill text-muted",
}

SPECIFIC_EXTENSION_ICONS = {
    "pdf": "bi-file-earmark-pdf-fill text-danger",
    "doc": "bi-file-earmark-word-fill text-primary",
    "docx": "bi-file-earmark-word-fill text-primary",
    "xls": "bi-file-earmark-excel-fill text-success",
    "xlsx": "bi-file-earmark-excel-fill text-success",
    "csv": "bi-filetype-csv text-success",
    "ppt": "bi-file-earmark-ppt-fill text-warning",
    "pptx": "bi-file-earmark-ppt-fill text-warning",
    "zip": "bi-file-earmark-zip-fill text-secondary",
    "py": "bi-filetype-py text-primary",
    "js": "bi-filetype-js text-warning",
    "html": "bi-filetype-html text-danger",
    "css": "bi-filetype-css text-info",
    "json": "bi-filetype-json text-secondary",
    "txt": "bi-file-earmark-text text-secondary",
    "md": "bi-filetype-md text-dark",
}

_INVALID_FOLDER_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def get_extension(filename: str) -> str:
    if not filename or "." not in filename:
        return ""
    return filename.rsplit(".", 1)[1].strip().lower()


def is_allowed_extension(filename: str, allowed_extensions: set[str]) -> bool:
    ext = get_extension(filename)
    if not ext:
        return False
    return ext in {e.lower().lstrip(".") for e in allowed_extensions}


def sanitize_display_filename(filename: str) -> str:
    """Sanitize a filename while preserving human-readable characters safely."""
    if not filename:
        return "unnamed_file"
    # Strip any directory components (handles both POSIX and Windows separators)
    cleaned = filename.replace("\\", "/").split("/")[-1]
    secured = secure_filename(cleaned)
    return secured or "unnamed_file"


def sanitize_folder_name(name: str) -> str:
    """Validate and clean a folder name, preventing path traversal."""
    if not name:
        return ""
    cleaned = name.strip()
    if cleaned in {".", ".."} or ".." in cleaned:
        return ""
    cleaned = _INVALID_FOLDER_CHARS.sub("", cleaned).strip(". ")
    if len(cleaned) > 100:
        cleaned = cleaned[:100].strip()
    return cleaned


def categorize_extension(ext: str) -> str:
    ext_low = (ext or "").lower().lstrip(".")
    for category, exts in CATEGORY_MAP.items():
        if ext_low in exts:
            return category
    return "Other"


def get_bootstrap_icon(category: str, extension: str = "") -> str:
    ext_low = (extension or "").lower().lstrip(".")
    if ext_low in SPECIFIC_EXTENSION_ICONS:
        return SPECIFIC_EXTENSION_ICONS[ext_low]
    return ICON_MAP.get(category, ICON_MAP["Other"])


def format_bytes(size_bytes: int | float) -> str:
    size = float(size_bytes or 0)
    if size < 0:
        size = 0.0
    units = ["B", "KB", "MB", "GB", "TB"]
    for unit in units:
        if size < 1024.0 or unit == units[-1]:
            if unit == "B":
                return f"{int(size)} B"
            return f"{size:.2f} {unit}"
        size /= 1024.0
    return f"{size:.2f} TB"


def compute_sha256(stream: BinaryIO) -> str:
    """Compute SHA-256 checksum of a file stream and rewind to start."""
    pos = stream.tell()
    stream.seek(0)
    hasher = hashlib.sha256()
    while True:
        chunk = stream.read(65536)
        if not chunk:
            break
        hasher.update(chunk)
    stream.seek(pos)
    return hasher.hexdigest()


def generate_storage_key(user_id: int, extension: str) -> tuple[str, str]:
    """Generate a unique, path-traversal-proof stored filename and storage key."""
    safe_ext = re.sub(r"[^a-z0-9]", "", (extension or "").lower())[:16]
    stored_name = f"{uuid.uuid4().hex}.{safe_ext}" if safe_ext else uuid.uuid4().hex
    storage_key = f"user_{int(user_id)}/{stored_name}"
    return stored_name, storage_key


def safe_join_storage(base_dir: Path, relative_key: str) -> Path:
    """Safely join storage base path and object key, blocking path traversal."""
    base_resolved = Path(base_dir).resolve()
    normalized = os.path.normpath(relative_key.replace("\\", "/")).lstrip("/\\")
    target = (base_resolved / normalized).resolve()
    if base_resolved != target and base_resolved not in target.parents:
        raise ValueError("Invalid storage path: path traversal detected.")
    return target


def resolve_duplicate_filename(desired_name: str, existing_names: set[str]) -> str:
    """Return a unique filename by appending (1), (2), ... if duplicates exist."""
    if desired_name not in existing_names:
        return desired_name
    if "." in desired_name:
        stem, ext = desired_name.rsplit(".", 1)
        ext_part = f".{ext}"
    else:
        stem, ext_part = desired_name, ""
    counter = 1
    while True:
        candidate = f"{stem} ({counter}){ext_part}"
        if candidate not in existing_names:
            return candidate
        counter += 1
