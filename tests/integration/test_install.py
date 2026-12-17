"""Packaging end-to-end: install into a temporary venv and run both entry points (T-22)."""

from __future__ import annotations

import shutil
import subprocess
import sys
import venv
from pathlib import Path

import pytest

from conftest import make_project

pytestmark = pytest.mark.slow

REPO = Path(__file__).resolve().parents[2]
IGNORED = (
    ".git", "docs", "tests", "input", "__pycache__", "*.egg-info",
    ".pytest_cache", ".ruff_cache", "build", "dist",
)


def _run(args):
    return subprocess.run(args, check=False, capture_output=True, text=True, timeout=300)


@pytest.fixture(scope="module")
def installed(tmp_path_factory):
    env_dir = tmp_path_factory.mktemp("venv") / "env"
    try:
        venv.EnvBuilder(with_pip=True).create(env_dir)
    except Exception as exc:  # noqa: BLE001 - any venv failure means we cannot run this test
        pytest.skip(f"cannot create venv: {type(exc).__name__}")
    scripts = env_dir / ("Scripts" if sys.platform == "win32" else "bin")
    python = scripts / ("python.exe" if sys.platform == "win32" else "python")
    # Install from a copy of the sources so no build artefacts land in the repo.
    src_copy = tmp_path_factory.mktemp("srccopy") / "docsync"
    shutil.copytree(REPO, src_copy, ignore=shutil.ignore_patterns(*IGNORED))
    result = _run([
        str(python), "-m", "pip", "install", "--disable-pip-version-check",
        "--no-deps", str(src_copy),
    ])
    if result.returncode != 0:
        pytest.skip(f"pip install unavailable (network or build tools): {result.stderr[-200:]}")
    return python, scripts


def _script(scripts: Path) -> str:
    return str(scripts / ("docsync.exe" if sys.platform == "win32" else "docsync"))


def test_console_script_check_on_sample(installed):
    _, scripts = installed
    result = _run([_script(scripts), "check", str(REPO / "examples" / "sample_app")])
    assert result.returncode == 0, result.stderr
    assert "Docs are in sync" in result.stdout


def test_module_entry_sync(installed, tmp_path):
    python, _ = installed
    project = make_project(tmp_path, {"a.py": "def f(x):\n    '''Doc.'''\n"})
    result = _run([str(python), "-m", "docsync", "sync", str(project)])
    assert result.returncode == 0, result.stderr
    assert (project / "docs" / "API.md").exists()


def test_no_args_exits_two(installed):
    _, scripts = installed
    assert _run([_script(scripts)]).returncode == 2


def test_no_runtime_dependencies(installed):
    python, _ = installed
    result = _run([str(python), "-m", "pip", "show", "docsync"])
    assert result.returncode == 0
    requires = [ln for ln in result.stdout.splitlines() if ln.startswith("Requires:")]
    assert requires and requires[0].split(":", 1)[1].strip() == ""
