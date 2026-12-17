import os

import pytest

from conftest import make_dir_symlink, make_file_symlink, make_junction
from docsync.docfile import DocsLinkError, check_confined


def test_no_docs_returns(tmp_path):
    check_confined(tmp_path)


def test_plain_docs_and_api(tmp_path):
    (tmp_path / "docs").mkdir()
    check_confined(tmp_path)
    (tmp_path / "docs" / "API.md").write_text("x")
    check_confined(tmp_path)


def test_docs_regular_file_passes(tmp_path):
    (tmp_path / "docs").write_text("x")
    check_confined(tmp_path)


def test_docs_symlink_outside(tmp_path):
    root, out = tmp_path / "root", tmp_path / "out"
    root.mkdir()
    out.mkdir()
    make_dir_symlink(root / "docs", out)
    with pytest.raises(DocsLinkError) as e:
        check_confined(root)
    assert e.value.path == root / "docs"


def test_docs_symlink_inside_root_refused(tmp_path):
    (tmp_path / "real").mkdir()
    make_dir_symlink(tmp_path / "docs", tmp_path / "real")
    with pytest.raises(DocsLinkError):
        check_confined(tmp_path)


def test_api_symlink(tmp_path):
    (tmp_path / "docs").mkdir()
    (tmp_path / "secret.txt").write_text("s")
    make_file_symlink(tmp_path / "docs" / "API.md", tmp_path / "secret.txt")
    with pytest.raises(DocsLinkError) as e:
        check_confined(tmp_path)
    assert e.value.path == tmp_path / "docs" / "API.md"


@pytest.mark.parametrize("inside", [True, False])
@pytest.mark.parametrize("no_isjunction", [False, True])
def test_junction_docs(tmp_path, monkeypatch, inside, no_isjunction):
    root, out = tmp_path / "root", tmp_path / "out"
    root.mkdir()
    out.mkdir()
    target = root / "real" if inside else out
    target.mkdir(exist_ok=True)
    make_junction(root / "docs", target)
    if no_isjunction:
        monkeypatch.delattr(os.path, "isjunction", raising=False)
    with pytest.raises(DocsLinkError):
        check_confined(root)


def test_broken_docs_symlink(tmp_path):
    make_dir_symlink(tmp_path / "docs", tmp_path / "missing")
    with pytest.raises(DocsLinkError):
        check_confined(tmp_path)


def test_broken_docs_junction(tmp_path):
    target = tmp_path / "gone"
    target.mkdir()
    make_junction(tmp_path / "docs", target)
    target.rmdir()
    with pytest.raises(DocsLinkError):
        check_confined(tmp_path)


def test_error_is_oserror(tmp_path):
    assert isinstance(DocsLinkError(tmp_path), OSError)
