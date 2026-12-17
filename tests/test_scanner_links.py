"""Tests for scanner.is_link_or_junction (T-03)."""

from __future__ import annotations

import os

import pytest

from conftest import make_dir_symlink, make_file_symlink, make_junction
from docsync.scanner import is_link_or_junction


@pytest.fixture(params=["native", "no_isjunction"])
def isjunction_mode(request, monkeypatch):
    if request.param == "no_isjunction":
        monkeypatch.delattr(os.path, "isjunction", raising=False)
    return request.param


def test_plain_dir_is_not_link(tmp_path, isjunction_mode):
    d = tmp_path / "plain"
    d.mkdir()
    assert is_link_or_junction(d) is False


def test_plain_file_is_not_link(tmp_path, isjunction_mode):
    f = tmp_path / "a.py"
    f.write_text("x = 1\n")
    assert is_link_or_junction(f) is False


def test_nonexistent_path_is_false(tmp_path, isjunction_mode):
    assert is_link_or_junction(tmp_path / "missing") is False


def test_symlinked_dir_is_link(tmp_path, isjunction_mode):
    target = tmp_path / "target"
    target.mkdir()
    link = tmp_path / "link"
    make_dir_symlink(link, target)
    assert is_link_or_junction(link) is True


def test_symlinked_file_is_link(tmp_path, isjunction_mode):
    target = tmp_path / "t.txt"
    target.write_text("x")
    link = tmp_path / "l.txt"
    make_file_symlink(link, target)
    assert is_link_or_junction(link) is True


def test_in_root_junction_is_link(tmp_path, isjunction_mode):
    root = tmp_path / "root"
    (root / "real").mkdir(parents=True)
    link = root / "junc"
    make_junction(link, root / "real")
    assert is_link_or_junction(link) is True


def test_outside_root_junction_is_link(tmp_path, isjunction_mode):
    root = tmp_path / "root"
    root.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    link = root / "junc"
    make_junction(link, outside)
    assert is_link_or_junction(link) is True


def test_broken_junction_does_not_raise(tmp_path, isjunction_mode):
    target = tmp_path / "gone"
    target.mkdir()
    link = tmp_path / "junc"
    make_junction(link, target)
    target.rmdir()
    assert isinstance(is_link_or_junction(link), bool)


def test_broken_symlink_is_link(tmp_path, isjunction_mode):
    target = tmp_path / "gone"
    target.mkdir()
    link = tmp_path / "sym"
    make_dir_symlink(link, target)
    target.rmdir()
    assert is_link_or_junction(link) is True
