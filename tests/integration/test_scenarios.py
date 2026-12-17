"""End-to-end scenarios from the acceptance criteria not covered by test_sync/test_check."""

import builtins
import os
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import (
    make_dir_symlink,
    make_file_symlink,
    make_junction,
    make_project,
    run_cli,
)

SRC = Path(__file__).resolve().parents[2] / "src"
VALID = {"ok.py": 'def good(a):\n    """Fine."""\n'}


def _sync(root, capsys):
    code = run_cli(["sync", str(root)])
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def _api(root):
    return (Path(root) / "docs" / "API.md").read_text(encoding="utf-8")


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


def test_syntax_error_file_named_without_source_text(tmp_path, capsys):
    make_project(tmp_path, {**VALID, "bad.py": "def broken(:\n    SECRET_MARKER = 1\n"})
    code, _, err = _sync(tmp_path, capsys)
    assert code == 0
    assert "<!-- docsync:begin ok.py::good" in _api(tmp_path)
    assert "bad.py" in err and "SECRET_MARKER" not in err and "broken" not in err
    assert "bad.py" not in _api(tmp_path)


def test_missing_docstring_and_non_literal_route_path(tmp_path, capsys):
    source = (
        "PATH = '/x'\n"
        "@app.route(PATH)\n"
        "def dynamic():\n    pass\n\n"
        "def nodoc(a):\n    pass\n"
    )
    make_project(tmp_path, {"m.py": source})
    code, _, err = _sync(tmp_path, capsys)
    assert code == 0 and err == ""
    text = _api(tmp_path)
    routes_line = next(ln for ln in text.split("\n") if ln.startswith("- **Routes:**"))
    assert "Not Found" in routes_line and "/x" not in routes_line
    assert text.count("    Not Found") == 2  # both docstrings missing


def test_no_secrets_in_output_and_env_never_opened(tmp_path, capsys, monkeypatch):
    make_project(
        tmp_path,
        {
            "svc.py": 'def connect(token="abc123"):\n    """Connect."""\n',
            ".env": "API_TOKEN=supersecret-token-value\n",
        },
    )
    opened = _record_opens(monkeypatch)
    code, out, err = _sync(tmp_path, capsys)
    assert code == 0
    for blob in (_api(tmp_path), out, err):
        assert "abc123" not in blob and "supersecret" not in blob
    assert "`token`" in _api(tmp_path)
    assert not [p for p in opened if p.endswith(".env")]


def test_env_symlinked_as_py_is_not_read_or_documented(tmp_path, capsys, monkeypatch):
    make_project(tmp_path, {**VALID, ".env": "API_TOKEN=supersecret\n"})
    make_file_symlink(tmp_path / "config.py", tmp_path / ".env")
    opened = _record_opens(monkeypatch)
    code, out, err = _sync(tmp_path, capsys)
    assert code == 0
    assert "config.py" not in _api(tmp_path)
    assert "supersecret" not in _api(tmp_path) + out + err
    assert not [p for p in opened if p.endswith((".env", "config.py"))]


def test_scanned_code_is_never_executed(tmp_path, capsys):
    marker = tmp_path / "marker.txt"
    source = (
        f"open({str(marker)!r}, 'w').write('executed')\n"
        "def f():\n    pass\n"
    )
    make_project(tmp_path, {"boom.py": source})
    code, _, err = _sync(tmp_path, capsys)
    assert code == 0 and err == ""
    assert "boom.py::f" in _api(tmp_path)
    assert not marker.exists()


def _excluded_project(tmp_path):
    files = {"keep.py": "def keep():\n    pass\n"}
    for d in (".venv", "venv", "__pycache__", "tests", "site-packages", ".git"):
        files[f"{d}/x.py"] = f"def hidden_{d.strip('.').replace('-', '_')}():\n    pass\n"
    files["pkg/tests/deep.py"] = "def deep_hidden():\n    pass\n"
    return make_project(tmp_path / "root", files)


def _assert_only_keep(root):
    text = _api(root)
    assert text.count("docsync:begin") == 1
    assert "keep.py::keep" in text and "hidden" not in text


def test_excluded_directories_produce_no_sections(tmp_path, capsys):
    root = _excluded_project(tmp_path)
    code, _, err = _sync(root, capsys)
    assert code == 0 and err == ""
    _assert_only_keep(root)


def test_symlink_outside_root_not_scanned(tmp_path, capsys):
    root = _excluded_project(tmp_path)
    outside = make_project(tmp_path / "outside", {"leak.py": "def hidden_leak():\n    pass\n"})
    make_dir_symlink(root / "linked", outside)
    code, _, err = _sync(root, capsys)
    assert code == 0 and err == ""
    _assert_only_keep(root)


@pytest.mark.parametrize("remove_isjunction", [False, True])
def test_junction_outside_root_not_scanned(tmp_path, capsys, monkeypatch, remove_isjunction):
    root = _excluded_project(tmp_path)
    outside = make_project(tmp_path / "outside", {"leak.py": "def hidden_leak():\n    pass\n"})
    make_junction(root / "linked", outside)
    if remove_isjunction:
        monkeypatch.delattr(os.path, "isjunction", raising=False)
    code, _, err = _sync(root, capsys)
    assert code == 0 and err == ""
    _assert_only_keep(root)


def test_non_utf8_file_name_skipped_with_warning(tmp_path, capsys):
    make_project(tmp_path, VALID)
    try:
        bad = os.fsdecode(b"bad\xff.py")
        (tmp_path / bad).write_text("def other():\n    pass\n")
    except (OSError, UnicodeError):
        pytest.skip("cannot create a non-UTF-8 file name here")
    code, _, err = _sync(tmp_path, capsys)
    assert code == 0
    assert "file name is not valid UTF-8" in err
    text = _api(tmp_path)
    assert "ok.py::good" in text and "other" not in text
    text.encode("utf-8")


def test_invalid_escape_literal_prints_nothing(tmp_path, capsys):
    make_project(tmp_path, {"esc.py": 'def f():\n    """Regex \\d+."""\n    return "\\d"\n'})
    raw = b'def g():\n    return "\\d"\n'
    make_project(tmp_path, {"raw.py": raw})
    code, _, err = _sync(tmp_path, capsys)
    assert code == 0 and err == ""
    assert "esc.py::f" in _api(tmp_path) and "raw.py::g" in _api(tmp_path)


def test_idempotent_byte_identical_hash(tmp_path, capsys):
    make_project(tmp_path, VALID)
    _sync(tmp_path, capsys)
    first = (tmp_path / "docs" / "API.md").read_bytes()
    code, out, _ = _sync(tmp_path, capsys)
    assert code == 0 and "0 added, 0 updated, 0 removed" in out
    assert (tmp_path / "docs" / "API.md").read_bytes() == first


def test_invalid_path_creates_nothing(tmp_path, capsys):
    missing = tmp_path / "nope"
    code, out, err = _sync(missing, capsys)
    assert code == 2 and out == ""
    assert err == f"Error: path not found: {missing}\n"
    assert not missing.exists()
    assert list(tmp_path.iterdir()) == []


def test_subprocess_module_entry_sync_and_check(tmp_path):
    make_project(tmp_path / "proj", VALID)
    env = {**os.environ, "PYTHONPATH": str(SRC)}

    def run(cmd):
        return subprocess.run(
            [sys.executable, "-m", "docsync", cmd, str(tmp_path / "proj")],
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )

    synced = run("sync")
    assert synced.returncode == 0, synced.stderr
    assert synced.stdout == "Wrote docs/API.md\n1 added, 0 updated, 0 removed\n"
    assert synced.stderr == ""
    checked = run("check")
    assert checked.returncode == 0 and checked.stdout.startswith("Docs are in sync")
