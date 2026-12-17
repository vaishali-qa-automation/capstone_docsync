import builtins
import os
import re
from pathlib import Path

import pytest

from conftest import (
    make_dir_symlink,
    make_file_symlink,
    make_junction,
    make_project,
    run_cli,
    sample_project,
)

ZERO = "0 added, 0 updated, 0 removed"


def _check(root, capsys):
    code = run_cli(["check", str(root)])
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def _synced(tmp_path, capsys):
    sample_project(tmp_path)
    assert run_cli(["sync", str(tmp_path)]) == 0
    capsys.readouterr()
    return tmp_path


def test_in_sync_after_sync(tmp_path, capsys):
    _synced(tmp_path, capsys)
    code, out, err = _check(tmp_path, capsys)
    assert code == 0
    assert out == f"Docs are in sync\n{ZERO}\n"
    assert err == ""


def test_drift_groups_in_order_and_no_write(tmp_path, capsys):
    root = _synced(tmp_path, capsys)
    api = root / "docs" / "API.md"
    # outdated: add changes; missing: third_new; removed: old_helper
    (root / "utils.py").write_text(
        "def add(x, y=1, z=2):\n    pass\n\ndef third_new(a):\n    pass\n\ndef third(a):\n    pass\n"
    )
    before, mtime = api.read_bytes(), api.stat().st_mtime_ns
    code, out, err = _check(root, capsys)
    assert code == 1
    assert out.index("Missing from docs (1):") < out.index("Outdated in docs (1):")
    assert out.index("Outdated in docs (1):") < out.index("Removed from code (1):")
    assert "  - utils.py::third_new\n" in out
    assert "  - utils.py::add\n" in out
    assert "  - utils.py::old_helper\n" in out
    assert out.endswith("1 added, 1 updated, 1 removed\n")
    assert "docs/API.md not found" not in out
    assert err == ""
    assert api.read_bytes() == before and api.stat().st_mtime_ns == mtime


def test_missing_doc(tmp_path, capsys):
    sample_project(tmp_path)
    code, out, err = _check(tmp_path, capsys)
    assert code == 1
    assert out.splitlines()[0] == "docs/API.md not found"
    assert out.count("  - ") == 5
    assert "Missing from docs (5):" in out
    assert out.endswith("5 added, 0 updated, 0 removed\n")
    assert err == ""
    assert not (tmp_path / "docs").exists()


def test_zero_items_no_file(tmp_path, capsys):
    make_project(tmp_path, {"readme.txt": "x"})
    code, out, err = _check(tmp_path, capsys)
    assert code == 1
    assert out == f"docs/API.md not found\n{ZERO}\n"
    assert err == ""


def test_reordered_sections_layout_line(tmp_path, capsys):
    root = _synced(tmp_path, capsys)
    api = root / "docs" / "API.md"
    text = api.read_text(encoding="utf-8")
    header, _, rest = text.partition("<!-- docsync:begin ")
    body = "<!-- docsync:begin " + rest.rstrip("\n")
    sections = re.split(r"\n\n(?=<!-- docsync:begin )", body)
    api.write_bytes((header + "\n\n".join(reversed(sections)) + "\n").encode("utf-8"))
    code, out, err = _check(root, capsys)
    assert code == 1
    assert "Document layout differs from generated output (run docsync sync)\n" in out
    assert out.endswith(ZERO + "\n")
    assert err == ""


def test_edited_header_layout_line(tmp_path, capsys):
    root = _synced(tmp_path, capsys)
    api = root / "docs" / "API.md"
    api.write_bytes(api.read_bytes().replace(b"# API Reference", b"# My API", 1))
    code, out, _ = _check(root, capsys)
    assert code == 1
    assert "Document layout differs" in out


def test_crlf_only_doc_passes(tmp_path, capsys):
    root = _synced(tmp_path, capsys)
    api = root / "docs" / "API.md"
    api.write_bytes(api.read_bytes().replace(b"\n", b"\r\n"))
    code, out, err = _check(root, capsys)
    assert code == 0 and out.startswith("Docs are in sync") and err == ""


def test_docs_is_regular_file(tmp_path, capsys):
    sample_project(tmp_path)
    (tmp_path / "docs").write_text("x")
    code, out, err = _check(tmp_path, capsys)
    assert code == 2 and out == ""
    assert err == f"Error: cannot read {tmp_path / 'docs' / 'API.md'}: not a directory\n"


def test_non_utf8_doc(tmp_path, capsys):
    sample_project(tmp_path)
    make_project(tmp_path, {"docs/API.md": b"\xff\xfe bad"})
    code, out, err = _check(tmp_path, capsys)
    assert code == 2 and out == ""
    assert err.startswith(f"Error: cannot read {tmp_path / 'docs' / 'API.md'}:")


def _record_opens(monkeypatch):
    opened = []
    real_open, real_read = builtins.open, Path.read_bytes

    def fake_open(file, *a, **k):
        opened.append(str(file))
        return real_open(file, *a, **k)

    def fake_read(self):
        opened.append(str(self))
        return real_read(self)

    monkeypatch.setattr(builtins, "open", fake_open)
    monkeypatch.setattr(Path, "read_bytes", fake_read)
    return opened


def test_symlinked_docs_refused_and_never_opened(tmp_path, capsys, monkeypatch):
    root, out_dir = tmp_path / "root", tmp_path / "out"
    sample_project(root)
    out_dir.mkdir()
    (out_dir / "API.md").write_text("secret")
    make_dir_symlink(root / "docs", out_dir)
    opened = _record_opens(monkeypatch)
    code, out, err = _check(root, capsys)
    assert code == 2 and out == ""
    assert err == f"Error: refusing to follow link: {root / 'docs'}\n"
    assert not [p for p in opened if str(out_dir) in p]


def test_symlinked_api_refused(tmp_path, capsys, monkeypatch):
    root = tmp_path / "root"
    sample_project(root)
    secret = tmp_path / "secrets.env"
    secret.write_text("TOKEN=1")
    (root / "docs").mkdir()
    make_file_symlink(root / "docs" / "API.md", secret)
    opened = _record_opens(monkeypatch)
    code, _, err = _check(root, capsys)
    assert code == 2
    assert err == f"Error: refusing to follow link: {root / 'docs' / 'API.md'}\n"
    assert os.path.islink(root / "docs" / "API.md")
    assert not [p for p in opened if "secrets.env" in p]


@pytest.mark.parametrize("remove_isjunction", [False, True])
def test_junction_docs_refused(tmp_path, capsys, monkeypatch, remove_isjunction):
    root, out_dir = tmp_path / "root", tmp_path / "out"
    sample_project(root)
    out_dir.mkdir()
    make_junction(root / "docs", out_dir)
    if remove_isjunction:
        monkeypatch.delattr(os.path, "isjunction", raising=False)
    code, _, err = _check(root, capsys)
    assert code == 2
    assert err == f"Error: refusing to follow link: {root / 'docs'}\n"


def test_syntax_error_does_not_change_exit(tmp_path, capsys):
    root = _synced(tmp_path, capsys)
    (root / "bad.py").write_text("def (:\n")
    code, out, err = _check(root, capsys)
    assert code == 0 and out.startswith("Docs are in sync")
    assert err == "Warning: skipped bad.py: syntax error at line 1\n"
