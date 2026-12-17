"""Read, normalise and parse docs/API.md (architecture 5.4, 5.5)."""

from __future__ import annotations

import os
import re
import sys
import tempfile
import time
from pathlib import Path

from docsync.scanner import is_link_or_junction

BEGIN_RE = re.compile(r"<!-- docsync:begin (.+) -->")
END_LINE = "<!-- docsync:end -->"
MALFORMED_PREFIX = "Warning: ignored malformed section in docs/API.md: "


IS_WINDOWS = sys.platform == "win32"
REPLACE_RETRIES = 3
REPLACE_RETRY_DELAY = 0.1


class DocsLinkError(OSError):
    """Raised when docs or docs/API.md is a link or junction (DR-9, DR-21)."""

    def __init__(self, path: Path) -> None:
        super().__init__(f"refusing to follow link: {path}")
        self.path = path


def doc_path(root: Path) -> Path:
    return root / "docs" / "API.md"


def read_existing(root: Path) -> bytes | None:
    """Return the bytes of docs/API.md, or None if absent. Raises OSError."""
    docs = root / "docs"
    if os.path.lexists(docs) and not os.path.isdir(docs):
        raise OSError("not a directory")
    try:
        return doc_path(root).read_bytes()
    except FileNotFoundError:
        return None


def normalise(raw: bytes) -> str:
    """Strict UTF-8 decode, then CRLF and lone CR become LF (never splitlines)."""
    return raw.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")


def parse_sections(text: str) -> tuple[dict[str, str], list[str]]:
    """Return ({key: section text}, warnings) using whole-line markers only."""
    sections: dict[str, str] = {}
    duplicates: set[str] = set()
    warnings: list[str] = []
    key: str | None = None
    current: list[str] = []

    def warn(reason: str) -> None:
        warnings.append(MALFORMED_PREFIX + reason)

    for line in text.split("\n"):
        begin = BEGIN_RE.fullmatch(line)
        if begin:
            if key is not None:
                warn(f"unterminated section {key}")
            key, current = begin.group(1), [line]
        elif line == END_LINE:
            if key is None:
                warn("end marker without begin marker")
                continue
            current.append(line)
            if key in sections or key in duplicates:
                if key not in duplicates:
                    warn(f"duplicate section {key}")
                duplicates.add(key)
                sections.pop(key, None)
            else:
                sections[key] = "\n".join(current)
            key, current = None, []
        elif key is not None:
            current.append(line)
    if key is not None:
        warn(f"unterminated section {key}")
    return sections, warnings


def check_confined(root: Path) -> None:
    """Refuse a linked/junction/escaping docs dir or a linked API.md (5.5)."""
    docs = root / "docs"
    if not os.path.lexists(docs):
        return
    expected = os.path.join(os.path.realpath(root), "docs")
    if is_link_or_junction(docs) or os.path.normcase(
        os.path.realpath(docs)
    ) != os.path.normcase(expected):
        raise DocsLinkError(docs)
    api = doc_path(root)
    if os.path.lexists(api) and is_link_or_junction(api):
        raise DocsLinkError(api)


def _default_mode() -> int:
    umask = os.umask(0)
    os.umask(umask)
    return 0o644 & ~umask


def _write_temp(fd: int, data: bytes) -> None:
    with os.fdopen(fd, "wb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())


def _replace_with_retry(src: str, dst: Path) -> None:
    for attempt in range(REPLACE_RETRIES + 1):
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            if attempt == REPLACE_RETRIES or not IS_WINDOWS:
                raise
            time.sleep(REPLACE_RETRY_DELAY)


def write_atomic(root: Path, text: str) -> None:
    """Atomically write text to <root>/docs/API.md (5.5). Raises OSError."""
    check_confined(root)
    docs = root / "docs"
    docs.mkdir(exist_ok=True)
    check_confined(root)
    data = text.encode("utf-8")
    target = doc_path(root)
    fd, tmp = tempfile.mkstemp(dir=docs, prefix=".API.md.", suffix=".tmp")
    try:
        _write_temp(fd, data)
        try:
            mode = os.stat(target).st_mode & 0o7777
        except FileNotFoundError:
            mode = _default_mode()
        os.chmod(tmp, mode)
        _replace_with_retry(tmp, target)
    finally:
        if os.path.lexists(tmp):
            os.unlink(tmp)
