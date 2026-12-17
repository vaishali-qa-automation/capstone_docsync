---
name: checkpoint-protocol
description: Format and rules for per-phase checkpoint files in docs/stories/<STORY-ID>/checkpoints/. Use when starting, finishing, approving, or sending back a pipeline phase.
---
# Checkpoint protocol

One file per phase, written only by the orchestrator: `docs/stories/<STORY-ID>/checkpoints/<NN>-<phase>.md`
Names: 01-requirements, 02-architecture, 03-design-review, 04-planning, 05-implementation, 06-code-review, 07-verification, 08-pr.

```markdown
---
story: <STORY-ID>
phase: 02-architecture
agent: architect
orchestrator: planning      # planning (01-04) | build (05-08)
status: PENDING            # PENDING | IN_PROGRESS | WAITING_FOR_ANSWERS | READY_FOR_APPROVAL | CHANGES_REQUESTED | APPROVED | ESCALATED
iteration: 1               # times this phase's agent has run
loop_count: 0              # review/fix cycles (reviewing phases only)
max_iterations: 3
inputs: [requirements.md]
outputs: [architecture.md]
updated: 2026-01-01T10:00:00Z
approved_by_human: false
---
## Notes
Short factual notes: verdicts, blocking findings, what was sent back and why.
```

Rules:
- Create the file with status IN_PROGRESS when the phase starts; set READY_FOR_APPROVAL when the agent returns.
- Set APPROVED (with approved_by_human: true) only after the human runs `/approve`.
- Use ISO 8601 UTC timestamps.
- Never delete checkpoints; a re-run updates the same file and increments `iteration`.
- If a session is interrupted, resume from the first phase that is not APPROVED.
