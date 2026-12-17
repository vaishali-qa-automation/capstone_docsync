"""NFR Performance: sync and check on ~100 small files each finish in under 5 seconds."""

import time

import pytest

from conftest import make_project, run_cli

LIMIT_SECONDS = 5.0
FILE_COUNT = 100


def _make_large_project(root):
    files = {}
    for i in range(FILE_COUNT):
        files[f"pkg{i % 10}/mod{i}.py"] = (
            f"def func_{i}(a, b=1, *args, **kwargs):\n"
            f'    """Function {i}."""\n\n'
            f'@app.route("/r{i}", methods=["GET", "POST"])\n'
            f"def route_{i}(x):\n"
            "    return x\n\n"
            f"def _private_{i}():\n    pass\n"
        )
    return make_project(root, files)


def _timed(argv, capsys):
    start = time.perf_counter()
    code = run_cli(argv)
    elapsed = time.perf_counter() - start
    captured = capsys.readouterr()
    return code, captured, elapsed


@pytest.mark.perf
def test_sync_and_check_under_five_seconds(tmp_path, capsys):
    root = _make_large_project(tmp_path)

    code, captured, elapsed = _timed(["sync", str(root)], capsys)
    assert code == 0 and captured.err == ""
    assert f"{2 * FILE_COUNT} added, 0 updated, 0 removed" in captured.out
    assert elapsed < LIMIT_SECONDS

    code, captured, elapsed = _timed(["check", str(root)], capsys)
    assert code == 0 and captured.err == ""
    assert captured.out.startswith("Docs are in sync")
    assert elapsed < LIMIT_SECONDS
