"""T-06: plain function extraction."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from conftest import make_project
from docsync.extractor import extract_items

SRC = Path(__file__).resolve().parents[1] / "src"


def run(tmp_path, files):
    make_project(tmp_path, files)
    paths = [tmp_path / rel for rel in sorted(files)]
    return extract_items(tmp_path, paths)


def test_defaults_never_shown_and_private_excluded(tmp_path, capsys):
    items, warns = run(tmp_path, {"m.py": "def a(x, y=1):\n    pass\n\ndef _b():\n    pass\n"})
    assert [i.name for i in items] == ["a"]
    assert items[0].params == ("x", "y")
    assert items[0].routes == ()
    assert warns == []
    assert capsys.readouterr().err == ""


def test_secret_default_absent_from_item(tmp_path):
    items, _ = run(tmp_path, {"m.py": 'def connect(token="abc123"):\n    pass\n'})
    assert "abc123" not in repr(items)
    assert items[0].params == ("token",)


def test_async_flag(tmp_path):
    items, _ = run(tmp_path, {"m.py": "async def a():\n    pass\n\ndef b():\n    pass\n"})
    assert {i.name: i.is_async for i in items} == {"a": True, "b": False}


def test_nested_and_methods_excluded(tmp_path):
    src = "def outer():\n    def inner():\n        pass\n\nclass C:\n    def method(self):\n        pass\n"
    items, _ = run(tmp_path, {"m.py": src})
    assert [i.name for i in items] == ["outer"]


def test_parameter_order_and_prefixes(tmp_path):
    src = "def f(a, b, /, c, *args, d, e=2, **kw):\n    pass\n"
    items, _ = run(tmp_path, {"m.py": src})
    assert items[0].params == ("a", "b", "/", "c", "*args", "d", "e", "**kw")


def test_bare_star(tmp_path):
    items, _ = run(tmp_path, {"m.py": "def f(a, *, k):\n    pass\n"})
    assert items[0].params == ("a", "*", "k")


def test_no_params_is_empty_tuple(tmp_path):
    items, _ = run(tmp_path, {"m.py": "def f():\n    pass\n"})
    assert items[0].params == ()


def test_annotations_sanitised(tmp_path):
    src = (
        "def f(y: int, z: 'Fwd', *a: str, **k: dict[str, 'abc123']):\n    pass\n"
    )
    items, _ = run(tmp_path, {"m.py": src})
    assert items[0].params == ("y: int", "z: ...", "*a: str", "**k: dict[str, ...]")
    assert "abc123" not in repr(items)


def test_return_annotation_not_rendered(tmp_path):
    items, _ = run(tmp_path, {"m.py": "def f(x) -> 'abc123':\n    pass\n"})
    assert "abc123" not in repr(items)


def test_docstring_cleaned(tmp_path):
    src = 'def f():\n    """Summary.\n\n        Body line.\n    """\n'
    items, _ = run(tmp_path, {"m.py": src})
    assert items[0].docstring == "Summary.\n\nBody line."


def test_missing_and_whitespace_docstring_is_none(tmp_path):
    src = 'def a():\n    pass\n\ndef b():\n    """   \n   """\n'
    items, _ = run(tmp_path, {"m.py": src})
    assert [i.docstring for i in items] == [None, None]


def test_import_time_code_never_runs(tmp_path):
    marker = tmp_path / "marker.txt"
    src = f"open({str(marker)!r}, 'w').write('x')\ndef f():\n    pass\n"
    items, _ = run(tmp_path, {"m.py": src})
    assert [i.name for i in items] == ["f"]
    assert not marker.exists()


def test_invalid_escape_literal_prints_nothing(tmp_path, capsys):
    items, warns = run(tmp_path, {"m.py": 'X = "\\d"\ndef f():\n    pass\n'})
    assert [i.name for i in items] == ["f"]
    assert warns == []
    assert capsys.readouterr().err == ""


def test_invalid_escape_with_warnings_as_errors(tmp_path):
    make_project(tmp_path, {"m.py": 'X = "\\d"\ndef f():\n    pass\n'})
    code = (
        "import sys, pathlib\n"
        "from docsync.extractor import extract_items\n"
        "root = pathlib.Path(sys.argv[1])\n"
        "items, warns = extract_items(root, [root / 'm.py'])\n"
        "assert [i.name for i in items] == ['f'] and warns == []\n"
    )
    result = subprocess.run(
        [sys.executable, "-W", "error", "-c", code, str(tmp_path)],
        capture_output=True,
        text=True,
        check=False,
        env={**os.environ, "PYTHONPATH": str(SRC)},
    )
    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
