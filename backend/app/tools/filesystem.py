"""Virtual project filesystem tools with path-traversal protection."""

import hashlib
from pathlib import PurePosixPath
from typing import Any


class UnsafePathError(ValueError):
    """Raised when a file path attempts directory traversal or absolute host access."""


def sanitize_relative_path(raw_path: str) -> str:
    """Validate and normalize a relative POSIX artifact path."""
    cleaned = raw_path.replace("\\", "/").strip().lstrip("/")
    if not cleaned:
        raise UnsafePathError("Empty file path is not allowed.")
    posix = PurePosixPath(cleaned)
    if posix.is_absolute() or ".." in posix.parts:
        raise UnsafePathError(f"Unsafe path rejected: {raw_path}")
    return str(posix)


def compute_checksum(content: str) -> str:
    """Return SHA-256 hex digest of file content."""
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


class VirtualProjectFS:
    """In-memory scoped workspace filesystem persisted to Artifact rows."""

    def __init__(self, initial_files: dict[str, str] | None = None) -> None:
        self._files: dict[str, str] = {}
        if initial_files:
            for path, content in initial_files.items():
                self.write_file(path, content)

    def write_file(self, path: str, content: str) -> dict[str, Any]:
        safe_path = sanitize_relative_path(path)
        self._files[safe_path] = content
        return {"file_path": safe_path, "checksum": compute_checksum(content), "bytes": len(content)}

    def read_file(self, path: str) -> str:
        safe_path = sanitize_relative_path(path)
        if safe_path not in self._files:
            raise FileNotFoundError(f"Artifact not found: {safe_path}")
        return self._files[safe_path]

    def list_files(self) -> list[str]:
        return sorted(self._files.keys())

    def snapshot(self) -> dict[str, str]:
        return dict(self._files)
