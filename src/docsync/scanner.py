"""File discovery: walk a project root and return the Python files to document.

The scanner never opens any file. It prunes excluded, linked and junction
directories, skips symlinked files and hard-linked files, and reports
problems as warning strings instead of raising.
"""

from __future__ import annotations

import os
from pathlib import Path

EXCLUDED_DIRS = frozenset({"venv", ".venv", "__pycache__", ".git", "site-packages", "tests", "docs"})


def is_link_or_junction(path: Path) -> bool:
    """Return True if path is a symlink or a Windows junction (works on 3.10+)."""
    if os.path.islink(path):  # symlinks (files and dirs), all versions
        return True
    isjunction = getattr(os.path, "isjunction", None)
    if isjunction is not None:  # 3.12+
        return bool(isjunction(path))
    if not os.path.isdir(path):  # junctions are always directories
        return False
    # 3.10/3.11 fallback: realpath resolves junctions on Windows
    parent_real = os.path.realpath(os.path.dirname(path))
    expected = os.path.join(parent_real, os.path.basename(path))
    return os.path.normcase(os.path.realpath(path)) != os.path.normcase(expected)


def _is_inside(resolved_root: Path, path: Path) -> bool:
    try:
        resolved = path.resolve()
    except (OSError, RuntimeError):
        return False
    try:
        resolved.relative_to(resolved_root)
    except ValueError:
        return False
    return True


def _has_multiple_hard_links(path: Path) -> bool:
    try:
        return os.lstat(path).st_nlink > 1
    except OSError:
        return False


def _rel_posix(root: Path, path: Path) -> str:
    return path.relative_to(root).as_posix()


def _is_valid_utf8(text: str) -> bool:
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def find_python_files(root: Path) -> tuple[list[Path], list[str]]:
    """Return (files sorted by POSIX relative path, warnings)."""
    root = Path(root)
    warnings: list[str] = []
    found: list[tuple[str, Path]] = []
    resolved_root = root.resolve()

    def on_error(exc: OSError) -> None:
        filename = getattr(exc, "filename", None)
        try:
            reldir = _rel_posix(root, Path(filename)) if filename else "."
        except ValueError:
            reldir = str(filename)
        reason = exc.strerror or type(exc).__name__
        warnings.append(f"Warning: skipped {reldir}/: cannot read directory ({reason})")

    for dirpath, dirnames, filenames in os.walk(root, followlinks=False, onerror=on_error):
        current = Path(dirpath)
        dirnames[:] = [
            d for d in dirnames if d not in EXCLUDED_DIRS and not is_link_or_junction(current / d)
        ]
        for name in filenames:
            if Path(name).suffix != ".py":
                continue
            path = current / name
            if os.path.islink(path):
                continue
            rel = _rel_posix(root, path)
            if not _is_valid_utf8(rel):
                warnings.append(f"Warning: skipped {rel}: file name is not valid UTF-8")
                continue
            if not _is_inside(resolved_root, path):
                continue
            if _has_multiple_hard_links(path):
                warnings.append(f"Warning: skipped {rel}: file has multiple hard links")
                continue
            found.append((rel, path))

    found.sort(key=lambda item: item[0])
    return [p for _, p in found], warnings
