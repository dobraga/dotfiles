---
name: plan-tasks
description: >-
  Plan and run a multi-task job with a Task Table (effort, model tier, file ownership, parallel groups) and
  subagents per task. TRIGGER when the user asks to plan something that takes 3+ steps ("let's plan it", "plan this"),
  when writing docs/tasks/plan-<slug>.md, or when executing an approved plan with subagents. Invoke this skill
  first, before any search or file lookup, even when the user links a repo or research is still to do (the planner
  subagent does the research).
---

# Plan with a Task Table, run with subagents

## 1. Write the plan (always via a subagent)
Start a subagent on the **strong** tier at `high` effort (pass `model` and `effort` explicitly; the session only orchestrates, even if it could plan itself). It writes `docs/tasks/plan-<slug>.md`, returns the path, and does nothing else: it must not ask for approval (the revu hook skips subagents).

The plan has one table, one row per task:

`task | effort (low/med/high) | model (cheap/mid/strong/xstrong) | owns (files) | depends on | group | check`

- **Check:** one yes/no, runnable check per task (a command with an expected result, e.g. `pytest tests/x.py` passes, `rg foo` returns nothing), written before execution. "Looks right" or "is clean" is not a check. A task with no check is not ready.

- **Effort:** score it from ambiguity, blast radius, ease of verification and files touched; never guess. Raise effort before switching model.
- **Groups:** tasks share a group only if their `owns` are disjoint and neither depends on the other; otherwise serial.
- **Tiers:**
  - Claude Code: cheap = Haiku, mid = Sonnet, strong = Opus, xstrong = Fable.
  - AGY: cheap = Gemini Hydrogen, mid = Gemini Argon, strong = Gemini Neon.
- **Plan template:** sections in order: Scope (repo, branch, what is touched), Task Table, Tests, Verification, Todo, Rollback. An architectural change (a new skill, hook, module or service; a changed public interface; or 3+ production files) also has Alternatives considered (each with a concrete rejection reason), Non-goals and Risks.
- **owns:** exact repo-relative paths, each prefixed `Create`, `Modify` or `Delete` (a directory glob only for generated output whose names cannot be known). A task never touches a file outside its owns.
- **Groups leave the repo buildable and testable:** after any group, the existing tests still pass.
- **Tests:** per task, the cases its worker adds or runs (happy path and at least one edge case), or `n/a: <reason>`.
- **Assumptions:** a claim with no evidence in the repo or in a command output is tagged `[UNVERIFIED]` with the check that will verify it, or `[ACK]` (accepted without evidence) with the empirical test scheduled for it.
- **Last row is always a verify task** (`cheap`, `low`, read-only): it runs every task's `check` plus every command in the plan's Verification section, reports pass/fail with evidence per line, and sends failures back to the owning task. Nothing in Verification may be left without an owner.
- Workers use the cheapest tier that fits. `xstrong` only after `strong` at `xhigh` fell short.

## 2. Review the plan (goldfish)
After the planner returns and before the gate, the orchestrating session runs `/plan-review <plan path>` when any of these holds:
- owns lists 2+ production files (anything outside `docs/` and `README*`; skill, agent and rule `.md` files count);
- the plan touches concurrency (async, threads, locks, parallel processes, a file written by more than one process);
- it changes a public API (CLI flags or subcommands, hook input or output, a skill's name or trigger, a config schema, a function another module imports);
- it has any `[UNVERIFIED]` or `[ACK]` tag.
Otherwise skip it and write `plan-review skipped: routine` in the plan report; run it anyway if the user asks. plan-review applies its own fixes through a subagent and prints one report path; put that path in the plan report. If its reviewers were all `not run`, report `plan-review not run`, never a pass.

## 3. Stop at the gate
The orchestrating session (not the planner) calls `revu_review` on the plan file once and reports the plan once, with the plan-review report path or the skip reason. Execution starts only on the approval described in AGENTS.md (Verification Gate).

## 4. Execute
Launch each group as concurrent subagents, one per task, in a single step. Always pass that row's `model` and `effort` (map the tier above). Groups run in `depends on` order. Never run a multi-group plan inline.

Escalate a task (effort first, then tier) only when its check fails.
- **Baseline:** each worker's first action is `git rev-parse HEAD` and `git status --porcelain`; it returns both in its final report.
- **Diff review:** for a task with effort `high` or 2+ production files in owns, after its worker returns, start a fresh read-only reviewer (`mid`, `medium`, the read-only subagent type named in plan-review's Isolation section). Give it only: the task row and its Tests, the owns of every task in its group, and the worker's baseline. It runs `git diff <baseline sha>` and `git ls-files --others --exclude-standard` and reports: a changed path outside the group's owns that was not in the baseline status = Blocker (write allowlist; parallel workers share the tree, so the group's owns are the unit); new logic without a test from the task's Tests = Major; code deletable without breaking the task (YAGNI) = Major; an `[UNVERIFIED]`/`[ACK]` tag whose scheduled check is missing = Major. Blocker and Major go back to the task's worker once; if the second review still has one, escalate (effort first, then tier).
- **No silent passes:** a worker, verify task or reviewer that fails, times out or returns an empty report is retried once, then reported `not run`; never count it as ok or as zero findings.

Do not report "done" while the verify task or any checklist item is open: either run it, or say exactly which items were not run and why.

## 5. Close the plan
After the verify task passes, a `cheap`, `low` subagent updates the plan file (the main session never edits `docs/tasks/plan-*.md`; the revu hook would open on it). Give it the plan path, the commit range and the verification counts. It sets the Status line (implemented, commit range, what is verified, what is NOT tested live), ticks the Todo boxes of finished tasks (leaves live-check boxes for the person), notes any open question as decided or still open, and adds an `## As built (deviations)` section when the build differs from the plan (added exports or fields, changed contracts, follow-ups the user asked for, tags still `[UNVERIFIED]`). It changes nothing else and does not move the file to `archive/`; that happens in the PR once the live checks pass. The orchestrating session commits the result.

## 6. Feedback
Log any row whose effort was wrong in `docs/tasks/lessons.md`.
