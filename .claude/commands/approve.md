---
description: Approve the current phase and run the next one
argument-hint: [optional note]
---
Approve the current phase. Note from the human: $ARGUMENTS

1. Read the story ID from `.claude/current-story` and find the checkpoint with status READY_FOR_APPROVAL. If there is none, say so and stop.
2. Phases 01-04 belong to the Planning Orchestrator, 05-08 to the Build Orchestrator. Read that orchestrator's rules file and follow its flow for this phase, including the loop rules for a negative verdict and the handoff after phase 04.
3. Otherwise set the checkpoint to APPROVED with a timestamp, commit that phase's files locally (CLAUDE.md rule 5), and start the next phase's subagent in the correct mode, but only if it belongs to the same orchestrator. Update its checkpoint to IN_PROGRESS, then READY_FOR_APPROVAL when it returns.
4. Summarize in a few lines and stop for the next human decision.
