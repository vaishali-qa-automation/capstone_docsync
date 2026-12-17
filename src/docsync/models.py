"""Data models shared across docsync modules."""

from __future__ import annotations

from dataclasses import dataclass

NOT_FOUND = "Not Found"


@dataclass(frozen=True)
class Route:
    methods: tuple[str, ...]  # e.g. ("GET",); (NOT_FOUND,) if not a valid literal
    path: str  # validated literal string or NOT_FOUND


@dataclass(frozen=True)
class Item:
    rel_path: str  # POSIX style, relative to root
    name: str
    lineno: int  # ordering only; never rendered
    is_async: bool
    params: tuple[str, ...]  # names + sanitised annotation, never defaults
    docstring: str | None  # None -> rendered as NOT_FOUND
    routes: tuple[Route, ...]  # empty -> plain function

    @property
    def key(self) -> str:
        return f"{self.rel_path}::{self.name}"


@dataclass(frozen=True)
class DiffResult:
    added: tuple[str, ...]
    updated: tuple[str, ...]
    removed: tuple[str, ...]
    layout_differs: bool  # True also when the doc file is absent

    @property
    def in_sync(self) -> bool:
        return not (self.added or self.updated or self.removed or self.layout_differs)


def is_unsafe_char(ch: str) -> bool:
    """True for characters the renderer must escape (C0 except \n and \t, DEL, C1,
    U+2028/U+2029 and lone surrogates); shared by the extractor and the renderer."""
    code = ord(ch)
    if ch in "\n\t":
        return False
    return (
        code < 0x20
        or 0x7F <= code <= 0x9F
        or code in (0x2028, 0x2029)
        or 0xD800 <= code <= 0xDFFF
    )


def single_line_value(value: str) -> str:
    """Return value unchanged if it is safe on one line, else NOT_FOUND (DR-6, DR-22)."""
    if "`" in value or "\n" in value or "\r" in value:
        return NOT_FOUND
    if any(is_unsafe_char(ch) for ch in value):
        return NOT_FOUND
    return value
