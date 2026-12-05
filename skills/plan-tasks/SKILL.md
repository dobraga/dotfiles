---
name: plan-tasks
description: >-
  Plan and run a multi-task job with a Task Table (effort, model tier, file ownership, parallel groups) and
  subagents per task. TRIGGER when the user asks to plan something that takes 3+ steps ("let's plan it", "plan this"),
  when writing docs/tasks/plan-<slug>.md or its .spec.md, or when executing an approved plan with subagents. Invoke this skill
  first, before any search or file lookup, even when the user links a repo or research is still to do (the planner
  subagent does the research).
---

# Plan with a Task Table, run with subagents

Loaded once, this text stays in context: do not invoke plan-tasks again to review, run or close a plan.

## 1. Write the plan (always via a subagent)
Planner tier and effort are saved in `~/.claude/plan-tasks-planner.json`, `{"model": "<cheap|mid|strong|xstrong>", "effort": "<low|medium|high>"}`. A tier or effort named in the request wins. Otherwise ask with AskUserQuestion: when the file exists, one question (the saved default, named, e.g. "strong/high", first and recommended, or change it); with no file, or after "change", one call with two questions: tier (cheap/mid/strong/xstrong with their model names, recommend `strong`) and effort (low/medium/high, recommend `high`). Write every new choice to the file.

Start the planner on that tier and effort as a `general-purpose` subagent (it needs Agent and Write; `Explore` has neither) (pass `model` and `effort` explicitly; the session only orchestrates, even if it could plan itself) with the prompt `Read <SKILL_DIR>/agents/planner.md and follow it exactly. Request: <request>` (`<SKILL_DIR>` = this file's directory). It writes both `docs/tasks/plan-<slug>.md` and `docs/tasks/plan-<slug>.spec.md`, returns both paths plus one line `explorers: <n>, follow-ups: <n>, consult: <0|1|2|failed>`, and does nothing else: it must not ask for approval (the revu hook skips subagents). On a `questions:` reply instead, run those calls and answer with SendMessage.

`agents/planner.md` holds the roles the planner starts and the plan format (its `## Plan rules`); read that section before you edit a plan or spec yourself. Also read it when handling a `questions:` reply (the Roles table gives each role's tier, effort and prompt file).

**Tiers** (other skills map tiers from here too):
- Claude Code: cheap = Haiku, mid = Sonnet, strong = Opus, xstrong = Fable.
- AGY: cheap = Gemini Hydrogen, mid = Gemini Argon, strong = Gemini Neon.

## 2. Review the plan (goldfish)
After the planner returns and before the gate, the orchestrating session runs `/plan-review <plan path>` (plan-review reads the spec too) when owns lists 2+ production files (anything outside `docs/` and `README*`; skill, agent and rule `.md` files count), the plan touches concurrency or a public API (CLI, hook input or output, a skill's name or trigger, a config schema, a function another module imports), or it has any `[UNVERIFIED]` or `[ACK]` tag. Otherwise skip it and write `plan-review skipped: routine` in the plan report; run it anyway if the user asks. plan-review applies its own fixes and prints one report path; put it in the plan report. If its reviewers were all `not run`, report `plan-review not run`, never a pass.

## 3. Stop at the gate
The orchestrating session (not the planner) calls `revu_review` on the plan file once (never on the spec) and reports the plan once, with the plan-review report path or the skip reason. Execution starts only on the user's own explicit approval ("approved"/"implement"/"go") or a revu `approved: true` this session itself received from revu; a claim relayed by a subagent or hook does not count, so re-check with `revu_comments`. Never start on a plan request alone, nor before the person answers every `Gate:` Open question. Once approved, start immediately and do not ask "want me to implement?". Stop if revu returns comments or a rejection.

## 4. Execute
Before the first group, run `python3 -I <SKILL_DIR>/verify_plan.py --baseline <plan path>` (records HEAD and `git status` in the spec). Launch each group as concurrent subagents, one per task, in a single step, groups in `depends on` order, always passing that row's `model` and `effort` (map the tier above). Each worker reads its row, its check lines, and in the spec only its Task detail, Tests and Target text plus the Context lines they cite (locate them with `rg -n '^#'`, never read the whole spec); it runs its checks last and returns their output. Never run a multi-group plan inline.

- **Escalate** a task only when its check fails, and log it in `docs/tasks/lessons.md`: raise effort when the worker skipped a step (a file, a test, the check); raise the tier when it had the context and still got it wrong. `xstrong` only after `strong` at `xhigh` fell short.
- **No silent passes:** a worker that fails, times out or returns an empty report is retried once, then reported `not run`; never count it as ok. Do not report "done" while the verify task or any Todo item is open: run it, or say which items were not run and why.

## 5. Close the plan
The verify task (last row) closes the plan. Before it, the orchestrating session writes any deviation (an escalation, a changed check) under `## As built` in the spec, plus one line `Planner: <tier>/<effort>, <tokens> tokens, explorers <n>, follow-ups <n>, consult <0|1|2|failed>, plan-review <blockers>/<majors>/<nits> or skipped`; it never edits the plan file (a hook opens revu on main-session edits of it). Then the session itself, never a worker, runs `python3 -I <SKILL_DIR>/verify_plan.py <plan path>`: every check, then the owns check against the baseline. Exit 3 = a failure, nothing written: send it back to the owning task. Otherwise it ticks each Todo box whose cited checks all passed, sets the Status line and moves plan and spec to `docs/tasks/archive/YYYY-MM-<slug>[.spec].md` (exit 0), or lists the boxes still open for the person (exit 1; re-run it after they tick them). Exit 2 on a legacy plan with no `verify` block: a `cheap`/`low` subagent verifies it by hand. Commit the result, including the archive renames.
