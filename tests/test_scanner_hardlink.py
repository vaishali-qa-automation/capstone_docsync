"""Tests for the scanner hard-link guard (T-23)."""

from __future__ import annotations

import builtins
import os

import pytest

from conftest import make_project
from docsync.scanner import find_python_files


def _link_or_skip(src, dst):
    try:
        os.link(src, dst)
    except (OSError, NotImplementedError, AttributeError):
        pytest.skip("cannot create hard links here")


def test_hard_linked_py_skipped_with_warning_and_env_not_opened(tmp_path, monkeypatch):
    make_project(tmp_path, {".env": "TOKEN=abc123", "ok.py": "x = 1\n"})
    _link_or_skip(tmp_path / ".env", tmp_path / "config.py")
    opened: list[object] = []
    real_open = builtins.open

    def recording_open(*args, **kwargs):
        opened.append(args[0] if args else None)
        return real_open(*args, **kwargs)

    monkeypatch.setattr(builtins, "open", recording_open)
    files, warnings = find_python_files(tmp_path)
    monkeypatch.undo()
    assert [f.name for f in files] == ["ok.py"]
    assert warnings == ["Warning: skipped config.py: file has multiple hard links"]
    assert opened == []


def test_ordinary_files_unaffected(tmp_path):
    make_project(tmp_path, {"a.py": "", "pkg/b.py": ""})
    files, warnings = find_python_files(tmp_path)
    assert [f.name for f in files] == ["a.py", "b.py"]
    assert warnings == []


def test_hard_link_between_two_py_files_skips_both(tmp_path):
    make_project(tmp_path, {"a.py": "x = 1\n"})
    _link_or_skip(tmp_path / "a.py", tmp_path / "b.py")
    files, warnings = find_python_files(tmp_path)
    assert files == []
    assert len(warnings) == 2
