"""T-05: annotation sanitiser."""

from __future__ import annotations

import ast

import pytest

from docsync.extractor import sanitize_annotation


def sanitized(src: str) -> str:
    node = ast.parse(src, mode="eval").body
    return ast.unparse(sanitize_annotation(node))


@pytest.mark.parametrize(
    ("src", "expected"),
    [
        ('Literal["abc123"]', "Literal[...]"),
        ('"abc123"', "..."),
        ('dict[str, "abc123"]', "dict[str, ...]"),
        ('Annotated[str, Query(default="abc123")]', "str"),
        ("typing.Annotated[int, 1]", "int"),
        ("Annotated[int]", "int"),
        ("Annotated[()]", "..."),
        ("int | None", "int | None"),
        ("list[int]", "list[int]"),
        ("a.b.C", "a.b.C"),
        ("Callable[[int], str]", "Callable[[int], str]"),
        ("tuple[int, ...]", "tuple[int, ...]"),
        ("b'abc123'", "..."),
        ("12345", "..."),
        ("True", "..."),
        ('make("abc123")', "..."),
        ('lambda: "abc123"', "..."),
        ('f"abc123{x}"', "..."),
        ('[c for c in "abc123"]', "..."),
        ("None", "None"),
    ],
)
def test_sanitize(src, expected):
    result = sanitized(src)
    assert result == expected
    assert "abc123" not in result


def test_nested_annotated_inside_generic():
    assert sanitized('list[Annotated[str, "abc123"]]') == "list[str]"
