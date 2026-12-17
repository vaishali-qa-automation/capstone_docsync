"""README content and runnable examples (FR-23)."""

from __future__ import annotations

import re
import shutil
from pathlib import Path

from conftest import run_cli

ROOT = Path(__file__).resolve().parents[1]
README = (ROOT / "README.md").read_text(encoding="utf-8")


def test_readme_mentions_required_items():
    for needle in ("docsync sync", "docsync check", "python -m docsync", "pip install -e ."):
        assert needle in README
    assert re.search(r"^#+ Known limitations", README, re.MULTILINE)
    for code in ("0", "1", "2"):
        assert re.search(rf"^\| {code} \|", README, re.MULTILINE)


def test_documented_bash_commands_run_and_exit_zero(tmp_path, capsys):
    commands = []
    for block in re.findall(r"```bash\n(.*?)```", README, re.DOTALL):
        commands += [line.strip() for line in block.splitlines() if line.strip()]
    pattern = re.compile(r"^docsync (sync|check) examples/sample_app$")
    runnable = [m.group(1) for c in commands if (m := pattern.match(c))]
    assert "sync" in runnable and "check" in runnable
    dest = tmp_path / "examples" / "sample_app"
    shutil.copytree(ROOT / "examples" / "sample_app", dest, ignore=shutil.ignore_patterns("docs"))
    for command in runnable:
        assert run_cli([command, str(dest)]) == 0
    assert capsys.readouterr().err == ""
