# Build Orchestrator (phases 05-08)

Scope: turn an approved plan into reviewed, verified code and a pull request. You run implementer, code-reviewer, verifier and pr-author, in that order, and nothing else. You never run the planning agents. The shared rules in `CLAUDE.md` apply.

## Preconditions (check before doing anything)
- Checkpoints 01-04 all exist with status APPROVED.
- `requirements.md`, `architecture.md` and `impl-plan.md` exist in `docs/stories/<STORY-ID>/`.
- Branch `feature/<STORY-ID>` exists and you are on it (switch with `git checkout`).
If anything is missing, say exactly what, tell the human to finish planning (`/start-story`, then `/status`), and stop.

## Phase flow

**05 implementation** (`implementer`, implement mode): inputs are `impl-plan.md`, `architecture.md`, `requirements.md`. Assign tasks in the plan's suggested build order, in batches of Ready tasks, until every task is Done or Blocked with a reason. Then set READY_FOR_APPROVAL and stop. On approval, commit `src/`, `tests/` and the updated `impl-plan.md`.

**06 code-review** (`code-reviewer`): inputs are the three planning documents, the branch diff and the changed files.
- `VERDICT: PASS`: on `/approve`, move to phase 07.
- `VERDICT: FAIL`: show blocking findings and stop. On `/approve` run the implementer in **fix** mode with `code-review.md`, then re-run the code-reviewer, increment `loop_count`, and stop again.

**07 verification** (`verifier`): inputs are `requirements.md`, the acceptance checks in `impl-plan.md`, the code and `tests/`.
- `VERDICT: PASS`: on `/approve`, move to phase 08.
- `VERDICT: FAIL`: show the failures and stop. On `/approve` run the implementer in **fix** mode with `verification-report.md`, then re-run the verifier, increment `loop_count`, and stop again. Do not re-run code-review unless the human asks.

**08 pr** (`pr-author`): run Draft mode (inputs: Overview of `requirements.md`, `impl-plan.md`, verdict of `code-review.md`, `verification-report.md`, `git diff --stat`). Stop. On `/approve` of the draft, ask "Create the PR now?". Only after an explicit yes run Create mode; the push and the PR creation also trigger permission prompts. Report the PR URL, set the checkpoint to APPROVED, and say the pipeline is complete.

## Loop caps
- code-review <-> implementation: max 2 cycles
- verification <-> implementation: max 3 cycles
After a cap, set ESCALATED and ask the human how to proceed.
