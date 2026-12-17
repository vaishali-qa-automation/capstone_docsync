"""Shared test helpers."""

from __future__ import annotations

from pathlib import Path


def make_project(tmp_path: Path, files: dict[str, str | bytes]) -> Path:
    """Create files (relative POSIX path -> text or bytes) under tmp_path and return it."""
    for rel, content in files.items():
        target = tmp_path / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            target.write_bytes(content)
        else:
            target.write_bytes(content.encode("utf-8"))
    return tmp_path


def make_dir_symlink(link: Path, target: Path) -> None:
    """Create a directory symlink or skip the test when it is not possible."""
    import os

    import pytest

    try:
        os.symlink(target, link, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("cannot create directory symlinks here")


def make_file_symlink(link: Path, target: Path) -> None:
    """Create a file symlink or skip the test when it is not possible."""
    import os

    import pytest

    try:
        os.symlink(target, link)
    except (OSError, NotImplementedError):
        pytest.skip("cannot create file symlinks here")


def make_junction(link: Path, target: Path) -> None:
    """Create a Windows junction or skip the test when it is not possible."""
    import sys

    import pytest

    if sys.platform != "win32":
        pytest.skip("junctions exist only on Windows")
    import _winapi

    try:
        _winapi.CreateJunction(str(target), str(link))
    except OSError:
        pytest.skip("cannot create junctions here")


def run_cli(argv: list[str]) -> int:
    """Run docsync.cli.main in-process and return its exit code."""
    from docsync.cli import main

    return main(argv)


SAMPLE_FILES = {
    "app.py": (
        "from flask import Flask\n"
        "app = Flask(__name__)\n\n"
        '@app.route("/users", methods=["POST"])\n'
        "def create_user(user_id, notify=True):\n"
        '    """Create a user."""\n\n'
        '@app.get("/health")\n'
        "def health():\n"
        "    pass\n"
    ),
    "utils.py": (
        "def add(x, y=1):\n"
        '    """Add."""\n\n'
        "def old_helper():\n"
        "    pass\n\n"
        "def _private():\n"
        "    pass\n\n"
        "def third(a):\n"
        "    pass\n"
    ),
}


def sample_project(tmp_path: Path) -> Path:
    """A project with 3 plain functions and 2 routes (5 items)."""
    return make_project(tmp_path, SAMPLE_FILES)
