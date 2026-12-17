---
description: Show the pipeline status for the current story
---
Read the story ID from `.claude/current-story`, then read every file in `docs/stories/<STORY-ID>/checkpoints/` and show a compact table: phase, status, iteration, loop count, last updated, output file. Say which orchestrator is active (Planning for 01-04, Build for 05-08) and what the human should do next (`/approve`, `/revise <feedback>`, answer questions, or `/start-build` after planning). Do not start any phase.
