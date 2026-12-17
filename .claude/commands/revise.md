---
description: Send the current phase back to its agent with feedback
argument-hint: <feedback for the agent>
---
Revise the current phase with this feedback: $ARGUMENTS

1. Read the story ID from `.claude/current-story` and find the checkpoint with status READY_FOR_APPROVAL (or ESCALATED). Use the orchestrator that owns that phase (01-04 Planning, 05-08 Build).
2. If feedback is empty, ask the human what to change and stop.
3. Check the caps in CLAUDE.md and the orchestrator's file. If a cap is reached, set ESCALATED and ask how to proceed.
4. Otherwise set CHANGES_REQUESTED, increment `iteration`, re-run the same subagent with the feedback and the paths of its previous output, then set READY_FOR_APPROVAL and stop.
