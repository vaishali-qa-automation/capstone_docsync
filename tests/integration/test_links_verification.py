"""Verification-phase tests for FR-24 / the excluded-directories-and-symlinks scenario.

Real symlinks need a privilege this machine lacks (WinError 1314), so the symlink
paths are exercised by simulating ``os.path.islink`` for chosen paths, and the
directory-link case is also run end to end with a REAL Windows junction.
"""

from __future__ import annotations

import os
from pathlib import Path

from conftest import make_junction, make_project, run_cli

BODY = "def {name}(x):\n    pass\n"


def _doc(root: Path) -> str:
    return (root / "docs" / "API.md").read_text(encoding="utf-8")


def test_real_junction_outside_root_not_documented(tmp_path, capsys):
    outside = make_project(tmp_path / "outside", {"leak.py": BODY.format(name="leaked")})
    root = make_project(tmp_path / "root", {"ok.py": BODY.format(name="kept")})
    make_junction(root / "linked", outside)
    assert run_cli(["sync", str(root)]) == 0
    doc = _doc(root)
    assert "kept" in doc
    assert "leaked" not in doc
    assert "leak.py" not in doc


def test_simulated_dir_symlink_pruned_and_file_symlink_skipped(tmp_path, monkeypatch, capsys):
    root = make_project(
        tmp_path / "root",
        {
            "ok.py": BODY.format(name="kept"),
            "linkdir/inner.py": BODY.format(name="from_linkdir"),
            "linkfile.py": BODY.format(name="from_linkfile"),
        },
    )
    fake_links = {(root / "linkdir").resolve(), (root / "linkfile.py").resolve()}
    real_islink = os.path.islink

    def fake_islink(path):
        try:
            if Path(path).resolve() in fake_links:
                return True
        except OSError:
            pass
        return real_islink(path)

    monkeypatch.setattr(os.path, "islink", fake_islink)
    assert run_cli(["sync", str(root)]) == 0
    doc = _doc(root)
    assert "kept" in doc
    assert "from_linkdir" not in doc
    assert "from_linkfile" not in doc


def test_simulated_links_control_without_patch_documents_everything(tmp_path):
    root = make_project(
        tmp_path / "root",
        {"ok.py": BODY.format(name="kept"), "linkdir/inner.py": BODY.format(name="from_linkdir")},
    )
    assert run_cli(["sync", str(root)]) == 0
    assert "from_linkdir" in _doc(root)
