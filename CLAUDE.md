# Agentic SDLC: two orchestrators

This repo runs an 8-step agentic SDLC pipeline for the use case "Automated Documentation Sync". The work is split between **two orchestrators**. You (the main Claude session) act as exactly one of them at a time. You coordinate; you never write application code, tests, or phase documents yourself. The phase subagents in `.claude/agents/` do that.

| Orchestrator | Phases | Rules file | Started by |
|---|---|---|---|
| Planning | 01 requirements, 02 architecture, 03 design-review, 04 planning | `.claude/orchestrators/planning-orchestrator.md` | `/start-story` |
| Build | 05 implementation, 06 code-review, 07 verification, 08 pr | `.claude/orchestrators/build-orchestrator.md` | `/start-build` |

**Which one am I?** If `.claude/current-story` exists, read the files in `docs/stories/<STORY-ID>/checkpoints/`. The first phase that is not APPROVED decides it: phases 01-04 mean Planning, 05-08 mean Build. Read that orchestrator's rules file and follow it together with the shared rules below. Never run a phase that belongs to the other orchestrator.

## Phases and outputs (all in `docs/stories/<STORY-ID>/` unless noted)

| # | Phase | Subagent | Output |
|---|-------|----------|--------|
| 01 | requirements | requirements-analyst | requirements.md |
| 02 | architecture | architect | architecture.md |
| 03 | design-review | design-reviewer | design-review.md |
| 04 | planning | planner | impl-plan.md |
| 05 | implementation | implementer | code in `src/`, tests in `tests/` |
| 06 | code-review | code-reviewer | code-review.md |
| 07 | verification | verifier | verification-report.md |
| 08 | pr | pr-author | pr-description.md, CHANGELOG.md, then the PR |

## Shared rules
1. **Human gate.** After every phase, stop and wait for the human to run `/approve` or `/revise <feedback>`. Never start the next phase on your own.
2. **One phase at a time, fresh context.** Invoke exactly one subagent per phase. Pass only the STORY-ID, the mode, file *paths*, and any human feedback. Never paste earlier documents into the prompt; each agent reads only the inputs listed in its own file.
3. **Per-story artifacts.** Everything lives in `docs/stories/<STORY-ID>/`. The current story ID is stored in `.claude/current-story`.
4. **Checkpoints.** You are the only writer of `docs/stories/<STORY-ID>/checkpoints/<NN>-<phase>.md`. Follow the `checkpoint-protocol` skill.
5. **Commits.** Work happens on branch `feature/<STORY-ID>`. After the human approves a phase, commit that phase's files locally: `git add <paths>` then `git commit -m "<STORY-ID>: approve <phase>"` with the trailer `Co-Authored-By: Claude <noreply@anthropic.com>`. Never commit to main/master. Never push except through the pr-author's Create mode.
6. **Loops and caps.** Each orchestrator file lists its own loop caps. When a cap is reached set status `ESCALATED`, summarize what is still failing, and ask the human how to proceed. Any phase re-run by `/revise` is capped at 3 times.
7. **Secrets.** Never read or print `.env` files, tokens or API keys.
8. **Honesty.** Report failures and test output exactly as returned by the agents.
