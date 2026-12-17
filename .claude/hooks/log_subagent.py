#!/usr/bin/env python3
"""SubagentStop hook: append an audit line to docs/stories/<STORY-ID>/pipeline-log.md."""
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path


def main():
    try:
        data = json.load(sys.stdin)
    except json.JSONDecodeError:
        data = {}
    marker = Path(".claude/current-story")
    if not marker.exists():
        sys.exit(0)
    story = marker.read_text(encoding="utf-8").strip()
    if not re.fullmatch(r"[A-Za-z0-9-]+", story):
        sys.exit(0)
    folder = Path("docs/stories") / story
    folder.mkdir(parents=True, exist_ok=True)
    agent = data.get("agent_type") or data.get("subagent_type") or "subagent"
    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with (folder / "pipeline-log.md").open("a", encoding="utf-8") as log:
        log.write(f"- {stamp} {agent} finished\n")
    sys.exit(0)


if __name__ == "__main__":
    main()
