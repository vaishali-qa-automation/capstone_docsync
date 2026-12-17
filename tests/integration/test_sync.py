import os

from conftest import (
    make_dir_symlink,
    make_file_symlink,
    make_project,
    run_cli,
    sample_project,
)

ZERO = "0 added, 0 updated, 0 removed"


def _sync(root, capsys):
    code = run_cli(["sync", str(root)])
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def test_first_sync_creates_doc(tmp_path, capsys):
    sample_project(tmp_path)
    code, out, err = _sync(tmp_path, capsys)
    assert code == 0
    assert out == "Wrote docs/API.md\n5 added, 0 updated, 0 removed\n"
    assert err == ""
    data = (tmp_path / "docs" / "API.md").read_bytes()
    assert data.count(b"docsync:begin") == 5
    assert b"\r" not in data and data.endswith(b"\n") and not data.endswith(b"\n\n")
    assert all(line == line.rstrip() for line in data.decode().split("\n"))


def test_second_sync_up_to_date_not_rewritten(tmp_path, capsys):
    sample_project(tmp_path)
    _sync(tmp_path, capsys)
    api = tmp_path / "docs" / "API.md"
    before, mtime = api.read_bytes(), api.stat().st_mtime_ns
    code, out, err = _sync(tmp_path, capsys)
    assert code == 0
    assert out == f"docs/API.md is up to date\n{ZERO}\n"
    assert err == ""
    assert api.read_bytes() == before and api.stat().st_mtime_ns == mtime


def test_changed_function_only_its_section_differs(tmp_path, capsys):
    sample_project(tmp_path)
    _sync(tmp_path, capsys)
    api = tmp_path / "docs" / "API.md"
    before = api.read_text(encoding="utf-8").split("\n")
    utils = tmp_path / "utils.py"
    utils.write_text(utils.read_text().replace("def third(a):", "def third(a, b):"))
    code, out, err = _sync(tmp_path, capsys)
    assert code == 0 and err == ""
    assert out == "Wrote docs/API.md\n0 added, 1 updated, 0 removed\n"
    after = api.read_text(encoding="utf-8").split("\n")
    changed = [(a, b) for a, b in zip(before, after) if a != b]
    assert len(before) == len(after)
    assert changed == [("- **Parameters:** `a`", "- **Parameters:** `a`, `b`")]


def test_crlf_doc_rewritten_once_then_stable(tmp_path, capsys):
    sample_project(tmp_path)
    _sync(tmp_path, capsys)
    api = tmp_path / "docs" / "API.md"
    api.write_bytes(api.read_bytes().replace(b"\n", b"\r\n"))
    code, out, _ = _sync(tmp_path, capsys)
    assert code == 0 and out.startswith("Wrote docs/API.md")
    assert b"\r" not in api.read_bytes()
    _, out, _ = _sync(tmp_path, capsys)
    assert out.startswith("docs/API.md is up to date")


def test_empty_project(tmp_path, capsys):
    make_project(tmp_path, {"notes.txt": "x"})
    code, out, err = _sync(tmp_path, capsys)
    assert code == 0 and err == ""
    assert out == f"Wrote docs/API.md\n{ZERO}\n"
    text = (tmp_path / "docs" / "API.md").read_text(encoding="utf-8")
    assert "_No public functions or routes found: Not Found_" in text
    assert "docsync:begin" not in text
    assert text.startswith("# API Reference")


def test_stale_sections_removed(tmp_path, capsys):
    sample_project(tmp_path)
    _sync(tmp_path, capsys)
    (tmp_path / "utils.py").unlink()
    code, out, _ = _sync(tmp_path, capsys)
    assert code == 0
    assert out == "Wrote docs/API.md\n0 added, 0 updated, 3 removed\n"
    assert (tmp_path / "docs" / "API.md").read_text().count("docsync:begin") == 2


def _symlinked_docs(tmp_path, content_of=None):
    root, out_dir = tmp_path / "root", tmp_path / "out"
    sample_project(root)
    out_dir.mkdir()
    if content_of is not None:
        (out_dir / "API.md").write_bytes(content_of)
    make_dir_symlink(root / "docs", out_dir)
    return root, out_dir


def test_symlinked_docs_with_identical_content_still_refused(tmp_path, capsys):
    plain = tmp_path / "plain"
    sample_project(plain)
    run_cli(["sync", str(plain)])
    capsys.readouterr()
    same = (plain / "docs" / "API.md").read_bytes()
    root, _ = _symlinked_docs(tmp_path, same)
    code, out, err = _sync(root, capsys)
    assert code == 2 and out == ""
    assert err == f"Error: refusing to follow link: {root / 'docs'}\n"


def test_symlinked_docs_with_changes_is_refusal_not_write_error(tmp_path, capsys):
    root, out_dir = _symlinked_docs(tmp_path)
    code, _, err = _sync(root, capsys)
    assert code == 2
    assert err == f"Error: refusing to follow link: {root / 'docs'}\n"
    assert "cannot write" not in err
    assert list(out_dir.iterdir()) == []


def test_linked_api_refused_and_kept(tmp_path, capsys):
    root = tmp_path / "root"
    sample_project(root)
    target = tmp_path / "secrets.env"
    target.write_text("TOKEN=1")
    (root / "docs").mkdir()
    make_file_symlink(root / "docs" / "API.md", target)
    code, _, err = _sync(root, capsys)
    assert code == 2
    assert err == f"Error: refusing to follow link: {root / 'docs' / 'API.md'}\n"
    assert os.path.islink(root / "docs" / "API.md")
    assert target.read_text() == "TOKEN=1"


def test_replace_failure_reports_cannot_write(tmp_path, capsys, monkeypatch):
    sample_project(tmp_path)
    _sync(tmp_path, capsys)
    api = tmp_path / "docs" / "API.md"
    before = api.read_bytes()
    (tmp_path / "utils.py").write_text("def other():\n    pass\n")

    def fail(src, dst):
        raise OSError(5, "Input/output error")

    monkeypatch.setattr(os, "replace", fail)
    code, out, err = _sync(tmp_path, capsys)
    assert code == 2 and out == ""
    assert err == f"Error: cannot write {api}: Input/output error\n"
    assert api.read_bytes() == before
    assert [p.name for p in (tmp_path / "docs").iterdir()] == ["API.md"]


def test_docs_is_regular_file_on_sync(tmp_path, capsys):
    sample_project(tmp_path)
    (tmp_path / "docs").write_text("x")
    code, _, err = _sync(tmp_path, capsys)
    assert code == 2
    assert err == f"Error: cannot read {tmp_path / 'docs' / 'API.md'}: not a directory\n"
    assert (tmp_path / "docs").read_text() == "x"


def test_surrogate_escapes_then_check_ok(tmp_path, capsys):
    source = '@app.route("/a\\udc80")\ndef f():\n    """Doc \\ud800 end."""\n'
    make_project(tmp_path, {"m.py": source})
    code, _, err = _sync(tmp_path, capsys)
    assert code == 0 and err == ""
    text = (tmp_path / "docs" / "API.md").read_text(encoding="utf-8")
    assert "\\ud800" in text
    routes_line = next(line for line in text.split("\n") if line.startswith("- **Routes:**"))
    assert "Not Found" in routes_line and "udc80" not in routes_line
    assert run_cli(["check", str(tmp_path)]) == 0
    assert capsys.readouterr().err == ""


def test_non_utf8_doc_on_sync(tmp_path, capsys):
    sample_project(tmp_path)
    make_project(tmp_path, {"docs/API.md": b"\xff\xfe"})
    code, _, err = _sync(tmp_path, capsys)
    assert code == 2 and err.startswith("Error: cannot read ")


def test_syntax_error_warns_and_exits_0(tmp_path, capsys):
    sample_project(tmp_path)
    (tmp_path / "a.py").write_text("def (:\n")
    code, _, err = _sync(tmp_path, capsys)
    assert code == 0
    assert err == "Warning: skipped a.py: syntax error at line 1\n"
