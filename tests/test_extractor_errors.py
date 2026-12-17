"""T-08: extract_items orchestration and per-file failure handling."""

from __future__ import annotations

from pathlib import Path

import pytest

from conftest import make_project
from docsync import extractor
from docsync.extractor import extract_items

GOOD = "def good():\n    pass\n"


def run(tmp_path, files):
    make_project(tmp_path, files)
    return extract_items(tmp_path, [tmp_path / rel for rel in sorted(files)])


def test_syntax_error_skipped_with_exact_warning(tmp_path):
    items, warns = run(tmp_path, {"bad.py": "x = 1\ndef f(:\n    SECRETTEXT\n", "ok.py": GOOD})
    assert [i.name for i in items] == ["good"]
    assert len(warns) == 1
    assert warns[0].startswith("Warning: skipped bad.py: syntax error at line ")
    assert warns[0].removeprefix("Warning: skipped bad.py: syntax error at line ").isdigit()
    assert "SECRETTEXT" not in warns[0]


def test_syntax_error_without_lineno(tmp_path, monkeypatch):
    def boom(*args, **kwargs):
        raise SyntaxError("bad")

    monkeypatch.setattr(extractor.ast, "parse", boom)
    _, warns = run(tmp_path, {"bad.py": GOOD})
    assert warns == ["Warning: skipped bad.py: syntax error"]


def test_null_byte_file(tmp_path):
    items, warns = run(tmp_path, {"nul.py": b"x = 1\x00\n", "ok.py": GOOD})
    assert [i.name for i in items] == ["good"]
    assert len(warns) == 1
    assert warns[0].startswith("Warning: skipped nul.py: ")
    assert "syntax error" in warns[0] or "cannot parse file (ValueError)" in warns[0]


def test_bad_coding_cookie_bytes(tmp_path):
    src = b"# -*- coding: utf-8 -*-\nx = '\xff\xfe'\n" + GOOD.encode()
    items, warns = run(tmp_path, {"enc.py": src, "ok.py": GOOD})
    assert [i.rel_path for i in items] == ["ok.py"]
    assert len(warns) == 1
    assert warns[0].startswith("Warning: skipped enc.py: ")
    assert "\\xff" not in warns[0] and "\xff" not in warns[0]


def test_deeply_nested_expression_skipped(tmp_path):
    bad = "x = " + "(" * 5000 + "1" + ")" * 5000 + "\n"
    items, warns = run(tmp_path, {"deep.py": bad, "ok.py": GOOD})
    assert [i.name for i in items] == ["good"]
    assert len(warns) == 1 and warns[0].startswith("Warning: skipped deep.py: ")


def test_forced_value_error_is_reported_by_type(tmp_path, monkeypatch):
    def boom(*args, **kwargs):
        raise ValueError("secret message")

    monkeypatch.setattr(extractor.ast, "parse", boom)
    _, warns = run(tmp_path, {"a.py": GOOD})
    assert warns == ["Warning: skipped a.py: cannot parse file (ValueError)"]


def test_permission_error_on_read(tmp_path, monkeypatch):
    make_project(tmp_path, {"locked.py": GOOD, "ok.py": GOOD})
    real = Path.read_bytes

    def fake(self):
        if self.name == "locked.py":
            raise PermissionError(13, "Permission denied")
        return real(self)

    monkeypatch.setattr(Path, "read_bytes", fake)
    items, warns = extract_items(tmp_path, [tmp_path / "locked.py", tmp_path / "ok.py"])
    assert [i.rel_path for i in items] == ["ok.py"]
    assert warns == ["Warning: skipped locked.py: cannot read file (Permission denied)"]


def test_os_error_without_strerror_uses_type(tmp_path, monkeypatch):
    make_project(tmp_path, {"a.py": GOOD})

    def fake(self):
        raise PermissionError("no strerror")

    monkeypatch.setattr(Path, "read_bytes", fake)
    _, warns = extract_items(tmp_path, [tmp_path / "a.py"])
    assert warns == ["Warning: skipped a.py: cannot read file (PermissionError)"]


def test_attribute_error_during_item_building(tmp_path, monkeypatch):
    real = extractor.build_item

    def flaky(rel_path, node):
        if rel_path == "broken.py":
            raise AttributeError("internal bug text")
        return real(rel_path, node)

    monkeypatch.setattr(extractor, "build_item", flaky)
    items, warns = run(tmp_path, {"a.py": GOOD, "broken.py": GOOD, "z.py": GOOD})
    assert [i.rel_path for i in items] == ["a.py", "z.py"]
    assert warns == ["Warning: skipped broken.py: cannot parse file (AttributeError)"]


def test_keyboard_interrupt_not_swallowed(tmp_path, monkeypatch):
    def boom(*args, **kwargs):
        raise KeyboardInterrupt

    monkeypatch.setattr(extractor.ast, "parse", boom)
    make_project(tmp_path, {"a.py": GOOD})
    with pytest.raises(KeyboardInterrupt):
        extract_items(tmp_path, [tmp_path / "a.py"])


def test_duplicate_definition_keeps_last(tmp_path):
    src = "def f(a):\n    pass\n\ndef g():\n    pass\n\ndef f(a, b):\n    pass\n"
    items, warns = run(tmp_path, {"m.py": src})
    assert warns == ["Warning: duplicate definition m.py::f; using the last one"]
    by_name = {i.name: i for i in items}
    assert by_name["f"].params == ("a", "b") and by_name["f"].lineno == 7
    assert [i.name for i in items] == ["g", "f"]


def test_ordering_across_files_and_name_tiebreak(tmp_path):
    items, warns = run(
        tmp_path,
        {
            "b.py": "def z():\n    pass\n",
            "a/x.py": "def two(): pass\ndef one(): pass\n",
            "a.py": "def b(): pass\n",
        },
    )
    assert warns == []
    assert [i.key for i in items] == ["a.py::b", "a/x.py::two", "a/x.py::one", "b.py::z"]


def test_nested_dir_rel_path_is_posix(tmp_path):
    items, _ = run(tmp_path, {"pkg/sub/m.py": GOOD})
    assert items[0].rel_path == "pkg/sub/m.py"


def test_valid_fixtures_give_no_warnings(tmp_path, capsys):
    _, warns = run(tmp_path, {"a.py": GOOD, "b.py": "def f(x: int = 3): pass\n"})
    assert warns == []
    assert capsys.readouterr().err == ""


def test_empty_file_list(tmp_path):
    assert extract_items(tmp_path, []) == ([], [])
