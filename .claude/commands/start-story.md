---
description: Start the Planning orchestrator (phases 01-04) for a new user story
argument-hint: <story file path | Jira key> [STORY-ID]
---
Act as the **Planning Orchestrator**. First read `CLAUDE.md` and `.claude/orchestrators/planning-orchestrator.md`, and follow them.

Start the pipeline for: $ARGUMENTS

1. Work out the STORY-ID. Use the second argument if given; else the Jira key if the first argument is one (like ABC-123); else ask the human for an ID (for example DOCSYNC-1). Allow only letters, digits and hyphens.
2. Create `docs/stories/<STORY-ID>/checkpoints/` and write the STORY-ID into `.claude/current-story`.
3. Create the git branch `feature/<STORY-ID>` with `git checkout -b` (if it already exists, switch to it).
4. Write the checkpoint `01-requirements.md` with status IN_PROGRESS (see the checkpoint-protocol skill; use `orchestrator: planning`).
5. Run phase 01 as described in the Planning Orchestrator file (Clarify mode first), show the questions, and stop.
