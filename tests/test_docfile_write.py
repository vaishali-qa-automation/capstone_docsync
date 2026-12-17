import os
import sys
import time
from pathlib import Path

import pytest

from conftest import make_dir_symlink
from docsync import docfile
from docsync.docfile import DocsLinkError, write_atomic

posix_only = pytest.mark.skipif(sys.platform == "win32", reason="POSIX modes")


def no_tmp(root):
    return not list((root / "docs").glob(".API.md.*.tmp"))


def test_creates_docs_and_file(tmp_path):
    write_atomic(tmp_path, "a\nb\n")
    assert (tmp_path / "docs" / "API.md").read_bytes() == b"a\nb\n"
    assert no_tmp(tmp_path)


def test_lf_only_bytes(tmp_path):
    write_atomic(tmp_path, "x\ny\né\n")
    assert b"\r" not in (tmp_path / "docs" / "API.md").read_bytes()


def test_replaces_existing(tmp_path):
    write_atomic(tmp_path, "old\n")
    write_atomic(tmp_path, "new\n")
    assert (tmp_path / "docs" / "API.md").read_bytes() == b"new\n"


@posix_only
def test_existing_mode_preserved(tmp_path):
    write_atomic(tmp_path, "old\n")
    api = tmp_path / "docs" / "API.md"
    os.chmod(api, 0o600)
    write_atomic(tmp_path, "new\n")
    assert api.stat().st_mode & 0o777 == 0o600


@posix_only
def test_new_mode_uses_umask(tmp_path):
    old = os.umask(0o027)
    try:
        write_atomic(tmp_path, "x\n")
    finally:
        os.umask(old)
    assert (tmp_path / "docs" / "API.md").stat().st_mode & 0o777 == 0o640


def test_replace_failure_keeps_original(tmp_path, monkeypatch):
    write_atomic(tmp_path, "orig\n")

    def boom(*a, **k):
        raise OSError("boom")

    monkeypatch.setattr(os, "replace", boom)
    with pytest.raises(OSError):
        write_atomic(tmp_path, "new\n")
    assert (tmp_path / "docs" / "API.md").read_bytes() == b"orig\n"
    assert no_tmp(tmp_path)


def test_docs_is_file(tmp_path):
    (tmp_path / "docs").write_text("x")
    with pytest.raises(OSError):
        write_atomic(tmp_path, "x\n")


def test_symlinked_docs_untouched(tmp_path):
    root, out = tmp_path / "root", tmp_path / "out"
    root.mkdir()
    out.mkdir()
    make_dir_symlink(root / "docs", out)
    with pytest.raises(DocsLinkError):
        write_atomic(root, "x\n")
    assert list(out.iterdir()) == []


def test_docs_swapped_to_link_after_mkdir(tmp_path, monkeypatch):
    root, out = tmp_path / "root", tmp_path / "out"
    root.mkdir()
    out.mkdir()
    make_dir_symlink(tmp_path / "probe", out)  # skips when links are unsupported
    real_mkdir = Path.mkdir

    def swap(self, *a, **k):
        real_mkdir(self, *a, **k)
        self.rmdir()
        os.symlink(out, self, target_is_directory=True)

    monkeypatch.setattr(Path, "mkdir", swap)
    with pytest.raises(DocsLinkError):
        write_atomic(root, "x\n")
    assert list(out.iterdir()) == []


def test_permission_error_retried(tmp_path, monkeypatch):
    real = os.replace
    calls = []

    def flaky(src, dst):
        calls.append(1)
        if len(calls) < 3:
            raise PermissionError("locked")
        real(src, dst)

    monkeypatch.setattr(docfile, "IS_WINDOWS", True)
    monkeypatch.setattr(os, "replace", flaky)
    monkeypatch.setattr(time, "sleep", lambda s: None)
    write_atomic(tmp_path, "x\n")
    assert len(calls) == 3
    assert (tmp_path / "docs" / "API.md").read_bytes() == b"x\n"


def test_permission_error_gives_up(tmp_path, monkeypatch):
    calls = []

    def locked(src, dst):
        calls.append(1)
        raise PermissionError("locked")

    monkeypatch.setattr(docfile, "IS_WINDOWS", True)
    monkeypatch.setattr(os, "replace", locked)
    monkeypatch.setattr(time, "sleep", lambda s: None)
    with pytest.raises(PermissionError):
        write_atomic(tmp_path, "x\n")
    assert len(calls) == 4
    assert no_tmp(tmp_path)
