#!/usr/bin/env python3
"""PreToolUse hook for Bash: block dangerous commands. Exit 2 = block, message goes back to Claude."""
import json
import re
import subprocess
import sys

RULES = [
    (r"git\s+push\b.*(--force|\s-f\b)", "Force push is blocked."),
    (r"\brm\s+-[a-zA-Z]*r[a-zA-Z]*f|\brm\s+-[a-zA-Z]*f[a-zA-Z]*r", "Recursive force delete is blocked."),
    (r"(curl|wget)[^|]*\|\s*(sh|bash|python)", "Piping a download into a shell is blocked."),
    (r"\b(cat|type|more|less|head|tail|Get-Content|gc)\b[^;&|]*\.env\b", "Reading .env files is blocked."),
    (r"\b(echo|printf)\b[^;&|]*\$\{?(JIRA_PERSONAL_TOKEN|JIRA_API_TOKEN|GITHUB_PAT)", "Printing secrets is blocked."),
    (r"\b(printenv|env)\s*$", "Dumping the environment (may contain secrets) is blocked."),
]


def block(message):
    print(message, file=sys.stderr)
    sys.exit(2)


def main():
    try:
        data = json.load(sys.stdin)
    except json.JSONDecodeError:
        sys.exit(0)
    cmd = (data.get("tool_input") or {}).get("command", "")

    for pattern, message in RULES:
        if re.search(pattern, cmd):
            block(message)

    if re.search(r"\bgit\s+commit\b", cmd):
        result = subprocess.run(
            ["git", "symbolic-ref", "--short", "HEAD"],
            capture_output=True, text=True,
        )
        if result.stdout.strip() in ("main", "master"):
            block("Do not commit on main/master. Switch to the feature/<STORY-ID> branch first.")
    sys.exit(0)


if __name__ == "__main__":
    main()
