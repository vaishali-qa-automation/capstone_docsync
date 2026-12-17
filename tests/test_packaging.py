import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_pyproject_metadata():
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    if sys.version_info >= (3, 11):
        import tomllib

        data = tomllib.loads(text)
        assert data["project"]["scripts"]["docsync"] == "docsync.cli:main"
        assert data["project"]["requires-python"] == ">=3.10"
        assert data["project"]["dependencies"] == []
        assert "pytest" in " ".join(data["project"]["optional-dependencies"]["dev"])
        assert data["build-system"]["build-backend"] == "setuptools.build_meta"
    else:
        assert 'docsync = "docsync.cli:main"' in text
        assert 'requires-python = ">=3.10"' in text
        assert re.search(r"^dependencies = \[\]$", text, re.MULTILINE)


def test_gitattributes_forces_lf_for_markdown():
    lines = (ROOT / ".gitattributes").read_text(encoding="utf-8").splitlines()
    assert "*.md text eol=lf" in lines


def test_import_docsync():
    import docsync

    assert isinstance(docsync.__version__, str) and docsync.__version__


def test_conftest_make_project(tmp_path):
    from conftest import make_project

    make_project(tmp_path, {"a/b.py": "x = 1\n", "c.bin": b"\xff"})
    assert (tmp_path / "a" / "b.py").read_bytes() == b"x = 1\n"
    assert (tmp_path / "c.bin").read_bytes() == b"\xff"
