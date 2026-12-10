"""Safe file management, unique naming, and storage cleanup utilities."""

from datetime import datetime
from pathlib import Path
import uuid

import config
from utils.logger import get_logger
from utils.validators import sanitize_filename

logger = get_logger("file_manager")


def generate_unique_filename(stem: str, extension: str, directory: Path) -> Path:
    """Generate a collision-free file path inside the given directory."""
    directory.mkdir(parents=True, exist_ok=True)
    safe_stem = sanitize_filename(stem)
    ext = extension.lstrip(".").lower()
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    short_id = uuid.uuid4().hex[:6]
    candidate = directory / f"{safe_stem}_{timestamp}_{short_id}.{ext}"
    while candidate.exists():
        short_id = uuid.uuid4().hex[:6]
        candidate = directory / f"{safe_stem}_{timestamp}_{short_id}.{ext}"
    return candidate


def ensure_safe_path(target_path: Path | str, allowed_root: Path) -> Path:
    """Resolve target_path and ensure it resides within allowed_root."""
    root = allowed_root.resolve()
    resolved = Path(target_path).resolve()
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise PermissionError(f"Access denied outside storage directory: {resolved}") from exc
    return resolved


def safe_delete_file(path: Path | str | None) -> bool:
    """Safely delete a file if it exists inside STORAGE_DIR."""
    if not path:
        return False
    try:
        target = ensure_safe_path(path, config.STORAGE_DIR)
        if target.exists() and target.is_file():
            target.unlink()
            return True
    except Exception as exc:
        logger.warning("Failed to delete file %s: %s", path, exc)
    return False


def _dir_size_and_count(directory: Path) -> tuple[int, int]:
    """Return (total_bytes, file_count) for all files recursively in directory."""
    if not directory.exists():
        return 0, 0
    total_bytes = 0
    count = 0
    for item in directory.rglob("*"):
        if item.is_file():
            count += 1
            try:
                total_bytes += item.stat().st_size
            except OSError:
                pass
    return total_bytes, count


def get_storage_stats() -> dict[str, int]:
    """Return storage usage statistics in bytes and file counts."""
    ab_bytes, ab_count = _dir_size_and_count(config.AUDIOBOOKS_DIR)
    ch_bytes, ch_count = _dir_size_and_count(config.CHAPTERS_DIR)
    tmp_bytes, tmp_count = _dir_size_and_count(config.TEMP_DIR)
    return {
        "audiobooks_bytes": ab_bytes,
        "audiobooks_files": ab_count,
        "chapters_bytes": ch_bytes,
        "chapters_files": ch_count,
        "temp_bytes": tmp_bytes,
        "temp_files": tmp_count,
        "total_bytes": ab_bytes + ch_bytes + tmp_bytes,
        "total_files": ab_count + ch_count + tmp_count,
    }


def clear_temp_files() -> tuple[int, int]:
    """Remove all files in TEMP_DIR and return (deleted_count, freed_bytes)."""
    deleted = 0
    freed = 0
    if not config.TEMP_DIR.exists():
        return 0, 0
    for item in config.TEMP_DIR.rglob("*"):
        if item.is_file():
            try:
                size = item.stat().st_size
                item.unlink()
                deleted += 1
                freed += size
            except OSError as exc:
                logger.warning("Could not delete temp file %s: %s", item, exc)
    return deleted, freed
