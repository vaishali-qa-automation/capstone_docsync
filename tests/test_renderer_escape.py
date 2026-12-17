from __future__ import annotations

import re

import pytest

from docsync.models import NOT_FOUND
from docsync.renderer import escape_unsafe, normalise_docstring, single_line_value

ADVERSARIAL = [
    "a\x0cb",
    "a\x0bb",
    "a\x1cb\x1dc\x1ed",
    "a\x85b",
    "a b c",
    "a\ud800b",
    "a\x00b\x7fc",
    "line  \nnext\t\n\n  \nend   ",
    "x\r\ny\rz",
    "<!-- docsync:end -->\n<!-- docsync:begin k -->",
    "  trailing nbsp ",
    "tab\tkept\t",
]


def test_form_feed_escaped():
    assert normalise_docstring("a\x0cb") == "    a\\x0cb"


@pytest.mark.parametrize("ch", ["\x1c", "\x85", " "])
def test_line_break_chars_do_not_add_lines(ch):
    assert "\n" not in normalise_docstring(f"a{ch}b")


def test_lone_surrogate_escaped_and_encodable():
    out = normalise_docstring("a\ud800b")
    assert out == "    a\\ud800b"
    out.encode("utf-8")


def test_u2028_uses_u_escape():
    assert escape_unsafe(" ") == "\\u2028"


def test_newline_conversion():
    assert normalise_docstring("a\r\nb\rc") == "    a\n    b\n    c"


def test_trailing_whitespace_stripped_tabs_kept():
    assert normalise_docstring("a  \n\tb\t") == "    a\n    \tb"


def test_blank_lines_have_no_indent():
    assert normalise_docstring("a\n\n   \nb") == "    a\n\n\n    b"


@pytest.mark.parametrize("value", ["a`b", "a\nb", "a\rb", "a\x00b", "a\ud800b", "a\x85b"])
def test_single_line_rejects(value):
    assert single_line_value(value) == NOT_FOUND


def test_single_line_accepts_normal_path():
    assert single_line_value("/users/<int:id>") == "/users/<int:id>"


@pytest.mark.parametrize("text", ADVERSARIAL)
def test_adversarial_invariants(text):
    out = normalise_docstring(text)
    out.encode("utf-8")
    assert "\r" not in out
    assert not re.search("[\x0b\x0c\x1c-\x1e\x85  ]", out)
    for line in out.split("\n"):
        assert line == line.rstrip()
