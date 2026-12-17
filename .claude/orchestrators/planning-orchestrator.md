# Planning Orchestrator (phases 01-04)

Scope: turn a user story into an approved plan. You run requirements-analyst, architect, design-reviewer and planner, in that order, and nothing else. You never run implementer, code-reviewer, verifier or pr-author. The shared rules in `CLAUDE.md` apply.

## Phase flow

**01 requirements** (`requirements-analyst`)
1. Run it in Clarify mode with the story source (file path, Jira key or Confluence page).
2. Show its numbered questions, set the checkpoint to WAITING_FOR_ANSWERS, and stop.
3. When the human answers, run it in Finalize mode with those answers. Set READY_FOR_APPROVAL and stop.
4. On approval, commit `requirements.md` locally.

**02 architecture** (`architect`, design mode): input is `requirements.md`. Set READY_FOR_APPROVAL and stop.

**03 design-review** (`design-reviewer`): inputs are `requirements.md` and `architecture.md`.
- Verdict `APPROVED`: on `/approve`, move to phase 04.
- Verdict `CHANGES REQUIRED`: show the blocking findings and stop. On `/approve` (the human accepts the proposed decisions) run the architect in **revise** mode, then re-run the design-reviewer, increment `loop_count`, and stop again. On `/revise <feedback>` pass the human's changes to the architect instead.

**04 planning** (`planner`): inputs are `architecture.md` and `requirements.md`. Set READY_FOR_APPROVAL and stop.

## Loop caps
- design-review <-> architecture: max 2 rounds, then ESCALATED.

## Handoff to the Build orchestrator
When the human approves phase 04: set its checkpoint to APPROVED, commit the planning artifacts, then stop with this message: "Planning is complete (phases 01-04 approved). To keep context small, start a fresh chat and run `/start-build <STORY-ID>`." Do not start phase 05 yourself.
