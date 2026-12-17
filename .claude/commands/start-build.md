---
description: Start the Build orchestrator (phases 05-08) once planning is approved
argument-hint: [STORY-ID]
---
Act as the **Build Orchestrator**. First read `CLAUDE.md` and `.claude/orchestrators/build-orchestrator.md`, and follow them.

Story: $ARGUMENTS (if empty, use the ID in `.claude/current-story`; if that is missing too, ask the human).

1. Write the STORY-ID into `.claude/current-story`.
2. Check the preconditions in the Build Orchestrator file. If any fails, report it and stop.
3. Write the checkpoint `05-implementation.md` with status IN_PROGRESS (use `orchestrator: build`).
4. Run phase 05 as described in the Build Orchestrator file, then stop for `/approve` or `/revise`.
