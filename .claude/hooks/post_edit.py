#!/usr/bin/env python3
"""PostToolUse hook for Write/Edit: lint edited Python files with ruff (if installed).
Exit 2 sends the lint output back to Claude so it fixes the problem."""
import json
import shutil
import subprocess
import sys


def main():
    try:
        data = json.load(sys.stdin)
    except json.JSONDecodeError:
        sys.exit(0)
    path = (data.get("tool_input") or {}).get("file_path", "")
    if not path.endswith(".py") or not shutil.which("ruff"):
        sys.exit(0)
    result = subprocess.run(["ruff", "check", path], capture_output=True, text=True)
    if result.returncode != 0:
        print(f"ruff found problems in {path}:\n{result.stdout}{result.stderr}", file=sys.stderr)
        sys.exit(2)
    sys.exit(0)


if __name__ == "__main__":
    main()
