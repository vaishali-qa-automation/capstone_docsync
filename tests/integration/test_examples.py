"""The committed sample project and its tool-generated docs/API.md (FR-22)."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from conftest import run_cli

SAMPLE = Path(__file__).resolve().parents[2] / "examples" / "sample_app"
COMMITTED = SAMPLE / "docs" / "API.md"


@pytest.fixture
def sample_copy(tmp_path: Path) -> Path:
    dest = tmp_path / "sample_app"
    shutil.copytree(SAMPLE, dest, ignore=shutil.ignore_patterns("docs", "__pycache__"))
    return dest


def test_fresh_sync_is_byte_identical_to_committed_doc(sample_copy, capsys):
    assert run_cli(["sync", str(sample_copy)]) == 0
    captured = capsys.readouterr()
    assert "5 added, 0 updated, 0 removed" in captured.out
    assert captured.err == ""
    assert (sample_copy / "docs" / "API.md").read_bytes() == COMMITTED.read_bytes()


def test_check_on_committed_example_exits_zero(capsys):
    assert run_cli(["check", str(SAMPLE)]) == 0
    captured = capsys.readouterr()
    assert "Docs are in sync" in captured.out
    assert captured.err == ""


def test_committed_doc_has_five_sections_and_no_cr():
    raw = COMMITTED.read_bytes()
    assert b"\r" not in raw
    assert raw.count(b"<!-- docsync:begin ") == 5
    assert raw.endswith(b"\n") and not raw.endswith(b"\n\n")


def test_sample_has_three_functions_and_two_routes():
    text = COMMITTED.read_text(encoding="utf-8")
    assert text.count("- **Type:** function") == 3
    assert text.count("- **Type:** route") == 2
