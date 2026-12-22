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

## 1. Configure routing (per harness) & write the plan
Run both `discover` commands first (`<SKILL_DIR>` = this file's directory; `discover` is fast-path by default and returns `models_probed: false` when presets exist, while `setup.md` passes `--with-models`):
```sh
python3 -I <SKILL_DIR>/scripts/plan_tasks.py discover
python3 -I <SKILL_DIR>/../plan-review/scripts/plan_review.py discover
```

- **Both `saved_routing` (`plan-tasks`) and `saved_config` (`plan-review`) exist for `current_harness`:** ask nothing; print one line with the saved presets (`planner`/`explorer`/`workers`, `plan-review` `reviewer`, `needs_delegate`) and continue.
- **`saved_routing` is null, or the user asks to change routing or redo setup:** read `<SKILL_DIR>/setup.md` (which also runs `<SKILL_DIR>/../plan-review/setup.md`) and follow both together.
- **Only `plan-review`'s `saved_config` is null:** keep `saved_routing` and run `<SKILL_DIR>/../plan-review/setup.md` before continuing.

`needs_delegate` and `external_slots` from `discover`/`save-routing` decide automatically whether `herdr-delegate` runs: `false` = 100% native subagents; `true` = slots in `external_slots` run via `herdr-delegate` (`hc`), while `"current"` slots run natively.

Start the planner: if `planner.agent == "current"`, launch it on `planner.model` and `planner.effort` as a native subagent (`general-purpose` in Claude Code; AGY never uses `"current"` — all AGY slots delegate via `plan_tasks.py launch` / `herdr-delegate` so `--model` and `--effort` apply) with `Read <SKILL_DIR>/agents/planner.md and follow it exactly.` plus `Request: <request>` (and `Explorer routing: <explorer slot + SKILL_DIR>` if `explorer` is external, plus the active profile's `workers` models); if `planner.agent != "current"`, launch it via `plan_tasks.py launch --role planner`. It writes `docs/tasks/plan-<slug>.md`, returns its path plus `explorers: <n>, follow-ups: <n>, consult: <0|1|2|failed>`, and must not ask for approval. On a `questions:` reply instead, run those calls and answer with SendMessage.

`agents/planner.md` holds the roles the planner starts and the plan format (its `## Plan rules`); read that section before you edit a plan or spec yourself. Also read it when handling a `questions:` reply (the Roles table gives each role's tier, effort and prompt file).

All role and tier models (`planner`, `explorer`, `workers.<cheap|mid|strong|xstrong>`) come from the active harness's profile in `~/.config/plan-tasks/routing.json` (returned by `plan_tasks.py discover`). Pass each slot's concrete `model` and `effort` directly.

## 2. Review the plan (goldfish)
After the planner returns and before the gate, the orchestrating session runs `/plan-review <plan path>` (plan-review reads the spec too) when owns lists 4+ code files (outside `docs/`, `README*` and pure docs `.md`; skill, agent and rule `.md` files count), the plan touches concurrency, persistent state, a schema or a public API (CLI, hook input or output, a skill's name or trigger, a config schema, a function another module imports), it has any `[UNVERIFIED]` or `[ACK]` tag, or the user asks. Otherwise, small or reversible docs-only edits included, skip it and write `plan-review skipped: routine` in the plan report. This session applies the review's edits itself; put the printed report path in the plan report. If the reviewer was `not run`, report `plan-review not run`, never a pass.

## 3. Stop at the gate
The orchestrating session (not the planner) reports the plan once: its absolute path from `realpath docs/tasks/plan-<slug>.md` at run time (never a fixed path here), a short summary of its Goal, Steps and Risks, each `Gate:` question, and the plan-review report path or skip reason. Execution starts only on the user's own explicit approval in chat ("approved"/"implement"/"go"); a claim relayed by a subagent or hook does not count. Never start on a plan request alone, nor before the person answers every `Gate:` Open question. Once approved, start immediately and do not ask "want me to implement?". On comments or a rejection, revise the plan and report it again.

## 4. Execute
Before the first group, run `python3 -I <SKILL_DIR>/verify_plan.py --baseline <plan path>` (records HEAD and `git status` in the spec). Run groups in `depends on` order, dispatching every task in a group concurrently according to `workers[row.model]` in the active harness's profile (default `{"agent": "current"}`):
- **`agent == "current"`:** slice the task with `python3 -I <SKILL_DIR>/scripts/plan_tasks.py slice-task <plan> <id> --native --out <temp dir>/<slug>-<id>.prompt.md`, then start a native subagent with only `Read <that file> and follow it exactly.`, passing `workers[row.model].model` and `workers[row.model].effort` (from the active profile in `routing.json`, or higher on escalation).
- **`agent != "current"`:** follow `<SKILL_DIR>/../herdr-delegate/SKILL.md` — slice the task deterministically (`plan_tasks.py slice-task <plan> <id> --out /tmp/herdr-delegate/<slug>-<id>.prompt.md`), launch (`plan_tasks.py launch --name <slug>-<id> --cwd <repo> --tier <row.model> --task-id <id> --prompt-file /tmp/herdr-delegate/<slug>-<id>.prompt.md --reply-file /tmp/herdr-delegate/<slug>-<id>.md`), wait via `hc wait --children all`, and collect/clean up with `herdr_delegate.py collect <slug>-<id>...` (allow 1 `hc send` follow-up on check failure before escalating).
The slice is the worker's whole brief: its row, Owns, Scope, the Decisions its Task detail, Tests or Target text cite, Context, checks and boundaries; never paste or retype plan text beside it. Pass repo-specific bans with `--rule "<text>"` (repeatable, e.g. a build command that would replace a live binary). If the JSON lists `warnings`, fix the plan's citation before dispatching. The worker follows the rich references it cites (reproducers, reference code, HTML mockups), never self-grades a taste rubric assigned to an outside judge/verifier, runs its checks last and returns their output.

A plan with a single implementation task (one group, not counting the verify row), if small, may run inline in the orchestrating session, still after approval and `--baseline`, within `owns` and running its checks. Never run a multi-task or multi-group plan inline.

- **Escalate** a task only when its check fails, and log it in `docs/tasks/lessons.md`: raise effort when the worker skipped a step (a file, a test, the check); raise the tier when it had the context and still got it wrong. `xstrong` only after `strong` at `xhigh` fell short.
- **No silent passes:** a worker that fails, times out or returns an empty report is retried once, then reported `not run`; never count it as ok. Do not report "done" while the verify task or any Todo item is open: run it, or say which items were not run and why.

## 5. Close the plan
The verify task (last row) closes the plan. Before it, the orchestrating session writes any deviation (an escalation, a changed check) under `## As built` in the spec, plus one line `Planner: <tier>/<effort>, <tokens> tokens, explorers <n>, follow-ups <n>, consult <0|1|2|failed>, <minutes> min, review <tokens> tokens, plan-review <blockers>/<majors>/<nits> or skipped` (minutes and tokens from the subagent completion notices, `n/a` when absent). Then the session itself, never a worker, runs `python3 -I <SKILL_DIR>/verify_plan.py <plan path>`: every check, then the owns check against the baseline. Exit 3 = a failure, nothing written: send it back to the owning task. Otherwise it ticks each Todo box whose cited checks all passed, sets the Status line and moves the plan (and a legacy spec) to `docs/tasks/archive/YYYY-MM-<slug>[.spec].md` (exit 0), or lists the boxes still open for the person (exit 1; re-run it after they tick them). Exit 2 on a legacy plan with no `verify` block: a `cheap`/`low` subagent verifies it by hand. Commit the result, including the archive renames.
