#!/usr/bin/env python3
"""Fetch a Jira issue over REST (fallback when the Atlassian MCP server is unavailable).

Targets Jira Server / Data Center (REST API v2, Bearer personal access token).

Usage: python .claude/scripts/jira_fetch.py PROJ-123
Env:   JIRA_URL (e.g. https://jiraeu.epam.com), JIRA_PERSONAL_TOKEN
Prints summary, type, status and description as plain text. Never prints credentials.
"""
import json
import os
import re
import sys
import urllib.error
import urllib.request

KEY_RE = re.compile(r"^[A-Z][A-Z0-9_]+-\d+$")


def main():
    if len(sys.argv) != 2 or not KEY_RE.match(sys.argv[1]):
        print("Usage: jira_fetch.py <ISSUE-KEY> (for example PROJ-123)", file=sys.stderr)
        sys.exit(1)
    key = sys.argv[1]
    base = os.environ.get("JIRA_URL", "").rstrip("/")
    token = os.environ.get("JIRA_PERSONAL_TOKEN", "")
    if not (base.startswith("https://") and token):
        print("Set JIRA_URL (https://...) and JIRA_PERSONAL_TOKEN.", file=sys.stderr)
        sys.exit(1)

    request = urllib.request.Request(
        f"{base}/rest/api/2/issue/{key}?fields=summary,description,issuetype,status",
        headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            issue = json.load(response)
    except urllib.error.HTTPError as exc:
        print(f"Jira returned HTTP {exc.code} for {key}.", file=sys.stderr)
        sys.exit(1)
    except (urllib.error.URLError, TimeoutError) as exc:
        print(f"Could not reach Jira: {exc.__class__.__name__}.", file=sys.stderr)
        sys.exit(1)

    fields = issue.get("fields", {})
    print(f"Key: {key}")
    print(f"Summary: {fields.get('summary') or 'Not Found'}")
    print(f"Type: {(fields.get('issuetype') or {}).get('name', 'Not Found')}")
    print(f"Status: {(fields.get('status') or {}).get('name', 'Not Found')}")
    print("Description:")
    print((fields.get("description") or "").strip() or "Not Found")


if __name__ == "__main__":
    main()
