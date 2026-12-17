# Agentic SDLC pipeline: Automated Documentation Sync

Implements the GitHub Copilot Capstone brief with Claude agents in VS Code, using two orchestrators.

## Two orchestrators

| Orchestrator | Phases | Rules | Start with |
|---|---|---|---|
| Planning | 01 requirements, 02 architecture, 03 design review, 04 planning | `.claude/orchestrators/planning-orchestrator.md` | `/start-story` |
| Build | 05 implementation, 06 review, 07 verify, 08 PR | `.claude/orchestrators/build-orchestrator.md` | `/start-build` |

Both are run by the main Claude session (subagents cannot call other subagents), so each orchestrator is a rules file the session follows, loaded by its start command. The Build orchestrator refuses to start unless phases 01-04 are APPROVED. Run Build in a fresh chat to keep context small.

## How the brief maps to this kit

| Brief step | Agent | Output |
|---|---|---|
| 1 Requirements | requirements-analyst | requirements.md |
| 2 Architecture | architect | architecture.md |
| 3 Design Review | design-reviewer | design-review.md (+ revised architecture.md) |
| 4 Implementation Planning | planner | impl-plan.md |
| 5 Implementation | implementer | code + tests |
| 6 Review | code-reviewer | code-review.md |
| 7 Verify | verifier | verification-report.md |
| 8 PR | pr-author | pr-description.md, CHANGELOG.md, PR |

| Capstone feature | Claude Code equivalent in this repo |
|---|---|
| Agents | `.claude/agents/*.md` (8 phase agents); two orchestrators in `.claude/orchestrators/` |
| Prompts | `.claude/commands/` (`/start-story`, `/start-build`, `/approve`, `/revise`, `/status`) |
| Instructions | `CLAUDE.md` (shared rules, gates, orchestrator selection) |
| Skills | `.claude/skills/requirements-template`, `.claude/skills/checkpoint-protocol` |
| Hooks | `.claude/settings.json` + `.claude/hooks/` (block risky commands, lint after edits, audit log) |

## Run it

1. Put the story in `input/` (.md or .docx) or use a Jira key.
2. **Planning:** `/start-story input/my-story.md DOCSYNC-1`. Answer the analyst's questions, then `/approve` or `/revise <feedback>` after each phase until phase 04 is approved.
3. **Build:** open a fresh chat and run `/start-build DOCSYNC-1`. Continue with `/approve` and `/revise` through phase 08.
4. `/status` shows where you are and which orchestrator is active.

## Per-story layout

```
docs/stories/<STORY-ID>/
  requirements.md  architecture.md  design-review.md  impl-plan.md
  code-review.md   verification-report.md  pr-description.md
  checkpoints/01-requirements.md ... 08-pr.md
  pipeline-log.md
```

## Setup checklist

- `python` must be on PATH (hooks and scripts use it). Install dev tools: `pip install -r requirements-dev.txt`.
- Add to `.gitignore`: `.claude/settings.local.json` and `.claude/current-story`.
- MCP: keep your `.mcp.json` (servers named `github` and `atlassian`). Run `/mcp` and check that the tool names in each agent's `tools:` line exist; a wrong name means the agent silently lacks that tool.
- Jira REST fallback (optional): set `JIRA_BASE_URL`, `JIRA_EMAIL`, `JIRA_API_TOKEN` as environment variables.
- Restart VS Code after changing environment variables.

## Safety built in

- Pushes, PR creation and Jira issue creation always ask for permission.
- Force push, recursive delete, `.env` reads and commits on main/master are blocked by hooks.
- Reviewer agents write only their report; the verifier never edits source.
- Each orchestrator refuses to run the other's phases.
