from __future__ import annotations

import pytest

from conftest import make_project
from docsync.docfile import doc_path, normalise, parse_sections, read_existing
from docsync.models import Item, Route
from docsync.renderer import render_document, render_sections


def test_missing_file_returns_none(tmp_path):
    assert read_existing(tmp_path) is None
    (tmp_path / "docs").mkdir()
    assert read_existing(tmp_path) is None


def test_present_returns_exact_bytes(tmp_path):
    make_project(tmp_path, {"docs/API.md": b"a\r\nb"})
    assert read_existing(tmp_path) == b"a\r\nb"
    assert doc_path(tmp_path) == tmp_path / "docs" / "API.md"


def test_docs_is_regular_file_raises(tmp_path):
    (tmp_path / "docs").write_text("x")
    with pytest.raises(OSError, match="not a directory"):
        read_existing(tmp_path)


def test_normalise_line_endings():
    assert normalise(b"a\r\nb\rc") == "a\nb\nc"


def test_normalise_keeps_other_line_breaks():
    assert normalise("a\x0cb\x85c".encode()) == "a\x0cb\x85c"


def test_invalid_utf8_raises():
    with pytest.raises(UnicodeDecodeError):
        normalise(b"\xff\xfe")


DOCSTRINGS = [
    "a\x0cb",
    "x\x85y",
    "u v",
    "s\ud800t",
    "close --> now",
    "`ticks`",
    "<!-- docsync:end -->\n<!-- docsync:begin app.py::g -->\nmore",
    "line\r\nbreak\rhere",
    None,
]


def _items() -> list[Item]:
    return [
        Item(
            "app.py", f"f{i}", i, i % 2 == 0, ("x",) if i % 3 else (), doc,
            (Route(("GET",), "/p"),) if i % 2 else (),
        )
        for i, doc in enumerate(DOCSTRINGS, start=1)
    ]


def test_round_trip_invariant():
    items = _items()
    sections, warnings = parse_sections(render_document(items))
    assert sections == render_sections(items)
    assert warnings == []


def test_round_trip_empty():
    assert parse_sections(render_document([])) == ({}, [])


def test_text_outside_markers_ignored_without_warning():
    text = "junk\n<!-- docsync:begin k -->\nbody\n<!-- docsync:end -->\nmore junk\n"
    sections, warnings = parse_sections(text)
    assert sections == {"k": "<!-- docsync:begin k -->\nbody\n<!-- docsync:end -->"}
    assert warnings == []


def test_unterminated_section_warns():
    sections, warnings = parse_sections("<!-- docsync:begin k -->\nbody\n")
    assert sections == {}
    assert len(warnings) == 1
    assert warnings[0].startswith("Warning: ignored malformed section in docs/API.md: ")


def test_unterminated_before_next_begin():
    text = "<!-- docsync:begin a -->\n<!-- docsync:begin b -->\nx\n<!-- docsync:end -->"
    sections, warnings = parse_sections(text)
    assert list(sections) == ["b"]
    assert len(warnings) == 1


def test_duplicate_key_ignored_with_warning():
    block = "<!-- docsync:begin k -->\nbody\n<!-- docsync:end -->"
    sections, warnings = parse_sections(f"{block}\n\n{block}\n\n{block}\n")
    assert sections == {}
    assert len(warnings) == 1
    assert warnings[0].startswith("Warning: ignored malformed section in docs/API.md: ")


def test_stray_end_marker_warns():
    sections, warnings = parse_sections("<!-- docsync:end -->\n")
    assert sections == {}
    assert len(warnings) == 1


def test_vertical_tab_and_form_feed_do_not_split_lines():
    text = "<!-- docsync:begin k -->\na\x0bb\x0cc\n<!-- docsync:end -->"
    sections, _ = parse_sections(text)
    assert sections["k"].split("\n")[1] == "a\x0bb\x0cc"


def test_indented_marker_is_not_a_marker():
    text = "<!-- docsync:begin k -->\n    <!-- docsync:end -->\n<!-- docsync:end -->"
    sections, warnings = parse_sections(text)
    assert sections["k"].count("\n") == 2
    assert warnings == []
