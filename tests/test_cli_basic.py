import io
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import make_project, run_cli
from docsync import cli


@pytest.mark.parametrize("argv", [[], ["bogus", "x"], ["sync"], ["check"]])
def test_usage_errors_exit_2(argv, capsys):
    assert run_cli(argv) == 2
    captured = capsys.readouterr()
    assert "usage:" in captured.err
    assert captured.out == ""


def test_help_exits_0(capsys):
    assert run_cli(["--help"]) == 0
    assert "usage:" in capsys.readouterr().out


@pytest.mark.parametrize("command", ["sync", "check"])
def test_missing_path(command, tmp_path, capsys):
    missing = str(tmp_path / "nope")
    assert run_cli([command, missing]) == 2
    captured = capsys.readouterr()
    assert captured.err == f"Error: path not found: {missing}\n"
    assert captured.out == ""
    assert not (tmp_path / "nope").exists()


def test_path_is_file(tmp_path, capsys):
    target = tmp_path / "f.py"
    target.write_text("x = 1\n")
    assert run_cli(["sync", str(target)]) == 2
    assert capsys.readouterr().err == f"Error: not a directory: {target}\n"


@pytest.mark.parametrize("value", ["", "  "])
def test_empty_path_is_not_found(value, capsys, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert run_cli(["sync", value]) == 2
    assert capsys.readouterr().err == f"Error: path not found: {value}\n"
    assert not (tmp_path / "docs").exists()


def test_unexpected_failure_prints_type_only(tmp_path, monkeypatch, capsys):
    def boom(root):
        raise RuntimeError("secret-message")

    monkeypatch.setitem(cli.COMMANDS, "sync", boom)
    assert run_cli(["sync", str(tmp_path)]) == 2
    captured = capsys.readouterr()
    assert captured.err == "Error: unexpected failure (RuntimeError)\n"
    assert "secret-message" not in captured.out + captured.err


def test_non_ascii_output_on_cp1252_streams(tmp_path, monkeypatch):
    make_project(tmp_path, {"caf\u00e9\u4e2d.py": "def f():\n    pass\n"})
    out = io.TextIOWrapper(io.BytesIO(), encoding="cp1252", errors="strict")
    err = io.TextIOWrapper(io.BytesIO(), encoding="cp1252", errors="strict")
    monkeypatch.setattr(sys, "stdout", out)
    monkeypatch.setattr(sys, "stderr", err)
    assert run_cli(["check", str(tmp_path)]) == 1
    out.flush()
    text = out.buffer.getvalue().decode("cp1252")
    assert "\\u4e2d" in text


def test_python_dash_m_help():
    src = str(Path(__file__).parents[1] / "src")
    code = (
        "import runpy, sys; sys.path.insert(0, sys.argv[1]); sys.argv = ['docsync', '--help']; "
        "runpy.run_module('docsync', run_name='__main__')"
    )
    proc = subprocess.run(
        [sys.executable, "-I", "-c", code, src], capture_output=True, text=True, check=False
    )
    assert proc.returncode == 0
    assert "sync" in proc.stdout and "check" in proc.stdout
    assert proc.stderr == ""
