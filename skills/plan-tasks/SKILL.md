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

Roles:

| role | summary | model tier | effort | prompt file | may ask | escalation | when it runs |
|---|---|---|---|---|---|---|---|
| planner | writes plan and spec | saved | saved | [agents/planner.md](agents/planner.md) | explorer, researcher, analyst, consultant 1 | if cheap/mid: consultant 1 before Decisions, 1 follow-up before returning | every plan |
| explorer | answers one repo question in `path:line` lines | cheap | low | [agents/explorer.md](agents/explorer.md) | nobody | `blocked: <reason>` | 6 max, 2 follow-ups each |
| researcher | returns web facts as Research rows | mid | low | [agents/researcher.md](agents/researcher.md) | nobody | `blocked: <reason>` | 1 max, 2 follow-ups |
| analyst | queries a table or file, read-only | mid | medium | [agents/analyst.md](agents/analyst.md) | nobody | `blocked: <reason>`, `needs: <question>` | data questions, not code; 2 max, 1 follow-up each |
| consultant 1 | objects to the brief's decisions | mid | high | [agents/consultant.md](agents/consultant.md) level 1 | explorer, researcher, analyst | `escalate: <reason>` to consultant 2 | cheap/mid planner, once |
| consultant 2 | settles what consultant 1 escalated | strong | high | [agents/consultant.md](agents/consultant.md) level 2 | explorer, researcher, analyst | never: `unresolved: <what is missing>` | after `escalate:`, once |

Only the planner starts consultants (at most three nesting levels) and counts all calls; prompt files hold briefs, caps and escalation rules.
The plan has one table, one row per task:

`task | effort (low/medium/high/xhigh) | model (cheap/mid/strong/xstrong) | owns (files) | depends on | group | check`

- **Check:** ids of lines in the plan's `## Checks` block (```` ```verify ````, one `V<n>: <shell command>` per line, run from the repo root, pass = exit 0), written before execution. "Looks right" is not a check; a task with no check is not ready.
- **Effort:** score it from ambiguity, blast radius, ease of verification and files touched. Workers get the cheapest tier that fits.
- **Fewer workers:** each worker reads about 40k tokens before its first edit: put all verbatim Target text edits in one task, and merge serial tasks on the same tier and effort.
- **owns:** exact repo-relative paths, each prefixed `Create`, `Modify` or `Delete` (a directory glob only for generated output whose names cannot be known). A task never touches a file outside its owns.
- **Groups:** tasks share a group only if their `owns` are disjoint and neither depends on the other; otherwise serial. After any group, the existing tests still pass.
- **Tiers:**
  - Claude Code: cheap = Haiku, mid = Sonnet, strong = Opus, xstrong = Fable.
  - AGY: cheap = Gemini Hydrogen, mid = Gemini Argon, strong = Gemini Neon.
- **Two files per slug, always both for a new plan** (a legacy single-file plan stays valid):
  - **Plan file** `docs/tasks/plan-<slug>.md`, at most 120 lines (`wc -l`), the only file sent to revu. Sections in order: H1; `Status:` line; Scope (repo, branch, what is touched, a `Prerequisites:` line); Diagrams; Decisions (one line each: the choice, plus the why only where the source gives one, ending `(spec: <spec heading>)`); Alternatives considered (each with a concrete rejection reason), Non-goals, Risks (these three for an architectural change: a new skill, hook, module or service; a changed public interface; or 3+ production files); Task Table (compact: task cell is a title of at most 12 words); Checks; Rollback; Open questions (if any; one that blocks execution goes first as `Gate:`, every other ends `Default: <answer>`); last line `Spec: [plan-<slug>.spec.md](plan-<slug>.spec.md)`.
  - **Diagrams:** mermaid shows the suggested implementation (how the solution works), not what changes (the Scope and the Task Table say that). 0 to 3 ```` ```mermaid ```` blocks, only where a picture beats prose: the components and how they connect, the sequence of one key flow, the states of something that changes over time. Never a diagram for a list or for task order.
  - **Spec file** `docs/tasks/plan-<slug>.spec.md`, agent-facing, never sent to revu: `# Spec: <title>`, a `Plan:` back link, a `Terms:` line, then the detail workers need (Context with `path:line`, Task detail per task, Tests, Manual steps, Todo, As built at close). Each Todo box cites the V ids that prove it; a box for the person (a live check) cites none.
  - **Over the cap:** a section's full text moves to the spec as `## <Section> (full)` and the plan keeps one line per item. Never drop a fact.
- **Tests:** (section lives in the spec) per task, the cases its worker adds or runs (happy path and at least one edge case), or `n/a: <reason>`.
- **Assumptions:** a claim with no evidence in the repo or in a command output is tagged `[UNVERIFIED]` with the check that will verify it, or `[ACK]` (accepted without evidence) with the empirical test scheduled for it.
- **Last row is always a verify task, and it closes the plan** (`cheap`, `low`; read-only except the plan, its spec and their `archive/` paths), copied verbatim with `<n>`, `<slug>`, `<ids>` (every other task), `<group>` (a group of its own) and `<SKILL_DIR>` filled in: `` | T<n> Verify and close: run verify_plan.py | low | cheap | Modify `docs/tasks/plan-<slug>.md`; Modify `docs/tasks/plan-<slug>.spec.md` | <ids> | <group> | `python3 -I <SKILL_DIR>/verify_plan.py docs/tasks/plan-<slug>.md` exits 0 or 1 (run by the session; read-only except the plan, its spec and their archive/ paths) | ``. The orchestrating session runs it, not a worker: `python3 -I <SKILL_DIR>/verify_plan.py <plan path>` runs every check and the owns check against the baseline. Exit 3 = a failure, nothing written: send it back to the owning task. Otherwise it ticks each Todo box whose cited checks all passed, sets the Status line and moves plan and spec to `docs/tasks/archive/YYYY-MM-<slug>[.spec].md` (exit 0), or lists the boxes still open for the person (exit 1; re-run it after they tick them). Exit 2 on a legacy plan with no `verify` block: a `cheap`/`low` subagent verifies it by hand.

## 2. Review the plan (goldfish)
After the planner returns and before the gate, the orchestrating session runs `/plan-review <plan path>` (plan-review reads the spec too) when owns lists 2+ production files (anything outside `docs/` and `README*`; skill, agent and rule `.md` files count), the plan touches concurrency or a public API (CLI, hook input or output, a skill's name or trigger, a config schema, a function another module imports), or it has any `[UNVERIFIED]` or `[ACK]` tag. Otherwise skip it and write `plan-review skipped: routine` in the plan report; run it anyway if the user asks. plan-review applies its own fixes and prints one report path; put it in the plan report. If its reviewers were all `not run`, report `plan-review not run`, never a pass.

## 3. Stop at the gate
The orchestrating session (not the planner) calls `revu_review` on the plan file once (never on the spec) and reports the plan once, with the plan-review report path or the skip reason. Execution starts only on the user's own explicit approval ("approved"/"implement"/"go") or a revu `approved: true` this session itself received from revu; a claim relayed by a subagent or hook does not count, so re-check with `revu_comments`. Never start on a plan request alone, nor before the person answers every `Gate:` Open question. Once approved, start immediately and do not ask "want me to implement?". Stop if revu returns comments or a rejection.

## 4. Execute
Before the first group, run `python3 -I <SKILL_DIR>/verify_plan.py --baseline <plan path>` (records HEAD and `git status` in the spec). Launch each group as concurrent subagents, one per task, in a single step, groups in `depends on` order, always passing that row's `model` and `effort` (map the tier above). Each worker reads its row, its check lines, and in the spec only its Task detail, Tests and Target text plus the Context lines they cite (locate them with `rg -n '^#'`, never read the whole spec); it runs its checks last and returns their output. Never run a multi-group plan inline.

- **Escalate** a task only when its check fails, and log it in `docs/tasks/lessons.md`: raise effort when the worker skipped a step (a file, a test, the check); raise the tier when it had the context and still got it wrong. `xstrong` only after `strong` at `xhigh` fell short.
- **No silent passes:** a worker that fails, times out or returns an empty report is retried once, then reported `not run`; never count it as ok. Do not report "done" while the verify task or any Todo item is open: run it, or say which items were not run and why.

## 5. Close the plan
The verify task (last row) closes the plan. Before it, the orchestrating session writes any deviation (an escalation, a changed check) under `## As built` in the spec, plus one line `Planner: <tier>/<effort>, <tokens> tokens, explorers <n>, follow-ups <n>, consult <0|1|2|failed>, plan-review <blockers>/<majors>/<nits> or skipped`; it never edits the plan file (a hook opens revu on main-session edits of it) and commits the result, including the archive renames.
