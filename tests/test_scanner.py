"""Tests for scanner.find_python_files (T-04)."""

from __future__ import annotations

import builtins
import os
from pathlib import Path

import pytest

from conftest import make_dir_symlink, make_file_symlink, make_junction, make_project
from docsync import scanner
from docsync.scanner import find_python_files


def rels(root: Path, files: list[Path]) -> list[str]:
    return [f.relative_to(root).as_posix() for f in files]


def test_only_py_files_returned_and_nothing_opened(tmp_path, monkeypatch):
    make_project(tmp_path, {"a.py": "x = 1\n", "b.txt": "t", ".env": "TOKEN=abc123", "c.PY": "", "d.pyc": ""})
    opened: list[object] = []
    real_open = builtins.open

    def recording_open(*args, **kwargs):
        opened.append(args[0] if args else None)
        return real_open(*args, **kwargs)

    monkeypatch.setattr(builtins, "open", recording_open)
    files, warnings = find_python_files(tmp_path)
    monkeypatch.undo()
    assert rels(tmp_path, files) == ["a.py"]
    assert warnings == []
    assert opened == []


@pytest.mark.parametrize("name", sorted(scanner.EXCLUDED_DIRS))
def test_excluded_dirs_pruned_at_any_depth(tmp_path, name):
    make_project(
        tmp_path,
        {"keep.py": "", f"{name}/x.py": "", f"pkg/{name}/y.py": "", "pkg/z.py": ""},
    )
    files, warnings = find_python_files(tmp_path)
    assert rels(tmp_path, files) == ["keep.py", "pkg/z.py"]
    assert warnings == []


def test_sorted_deterministic_order(tmp_path):
    make_project(tmp_path, {"b.py": "", "a/z.py": "", "a/b.py": "", "A.py": "", "c.py": ""})
    first, _ = find_python_files(tmp_path)
    second, _ = find_python_files(tmp_path)
    assert first == second
    r = rels(tmp_path, first)
    assert r == sorted(r)


def test_empty_directory(tmp_path):
    assert find_python_files(tmp_path) == ([], [])


def test_symlinked_file_to_env_skipped(tmp_path):
    make_project(tmp_path, {".env": "TOKEN=abc123", "ok.py": ""})
    make_file_symlink(tmp_path / "config.py", tmp_path / ".env")
    files, warnings = find_python_files(tmp_path)
    assert rels(tmp_path, files) == ["ok.py"]
    assert warnings == []


def test_symlinked_dir_outside_root_pruned(tmp_path):
    root = tmp_path / "root"
    outside = tmp_path / "outside"
    make_project(root, {"ok.py": ""})
    make_project(outside, {"evil.py": ""})
    make_dir_symlink(root / "link", outside)
    files, _ = find_python_files(root)
    assert rels(root, files) == ["ok.py"]


def test_symlinked_dir_in_root_pruned(tmp_path):
    make_project(tmp_path, {"real/a.py": ""})
    make_dir_symlink(tmp_path / "alias", tmp_path / "real")
    files, _ = find_python_files(tmp_path)
    assert rels(tmp_path, files) == ["real/a.py"]


@pytest.mark.parametrize("mode", ["native", "no_isjunction"])
@pytest.mark.parametrize("where", ["in_root", "outside_root"])
def test_junction_dirs_pruned(tmp_path, monkeypatch, mode, where):
    root = tmp_path / "root"
    make_project(root, {"ok.py": "", "real/r.py": ""})
    target = root / "real" if where == "in_root" else tmp_path / "outside"
    make_project(tmp_path, {"outside/o.py": ""})
    make_junction(root / "junc", target)
    if mode == "no_isjunction":
        monkeypatch.delattr(os.path, "isjunction", raising=False)
    files, _ = find_python_files(root)
    assert rels(root, files) == ["ok.py", "real/r.py"]


def test_onerror_produces_directory_warning_and_walk_continues(tmp_path, monkeypatch):
    make_project(tmp_path, {"ok.py": ""})
    bad = tmp_path / "locked"
    real_walk = os.walk

    def fake_walk(top, followlinks=False, onerror=None):
        err = PermissionError(13, "Permission denied", str(bad))
        onerror(err)
        yield from real_walk(top, followlinks=followlinks, onerror=onerror)

    monkeypatch.setattr(scanner.os, "walk", fake_walk)
    files, warnings = find_python_files(tmp_path)
    assert warnings == ["Warning: skipped locked/: cannot read directory (Permission denied)"]
    assert rels(tmp_path, files) == ["ok.py"]


def test_non_utf8_name_skipped_with_warning(tmp_path):
    make_project(tmp_path, {"good.py": ""})
    try:
        bad_name = os.fsdecode(b"bad\xff.py")
        (tmp_path / bad_name).write_text("x = 1\n")
    except (OSError, UnicodeError):
        pytest.skip("cannot create a non-UTF-8 file name here")
    files, warnings = find_python_files(tmp_path)
    assert rels(tmp_path, files) == ["good.py"]
    assert len(warnings) == 1
    assert warnings[0].startswith("Warning: skipped ")
    assert warnings[0].endswith(": file name is not valid UTF-8")


def test_unresolvable_file_outside_root_is_skipped(tmp_path, monkeypatch):
    make_project(tmp_path, {"a.py": "", "b.py": ""})
    outside = tmp_path.parent
    real_inside = scanner._is_inside

    def fake_inside(resolved_root, path):
        return False if path.name == "b.py" else real_inside(resolved_root, path)

    monkeypatch.setattr(scanner, "_is_inside", fake_inside)
    files, _ = find_python_files(tmp_path)
    assert rels(tmp_path, files) == ["a.py"]
    assert outside.exists()
