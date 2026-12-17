"""Compare expected and existing sections (architecture 5.1). Pure, no I/O."""

from __future__ import annotations

from docsync.models import DiffResult


def diff(
    expected: dict[str, str],
    existing: dict[str, str],
    document: str,
    existing_text: str | None,
) -> DiffResult:
    added = sorted(k for k in expected if k not in existing)
    updated = sorted(k for k in expected if k in existing and expected[k] != existing[k])
    removed = sorted(k for k in existing if k not in expected)
    layout_differs = existing_text is None or existing_text != document
    return DiffResult(tuple(added), tuple(updated), tuple(removed), layout_differs)
