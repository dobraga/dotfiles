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

## 1. Write the plan (always via a subagent)
Pick the planner's tier and effort first. Remembered choice: `~/.claude/plan-tasks-planner.json`, `{"model": "<cheap|mid|strong|xstrong>", "effort": "<low|medium|high>"}`.
- The user named a tier or effort in the request: use it, then overwrite the file with it.
- Else the file exists: ask with AskUserQuestion, one question: use the saved default (name it, e.g. "strong/high", first option, recommended) or change it for this run. On change, ask the two questions below (tier, effort) and overwrite the file, so the last choice stays the default.
- Else (first run, or "change" above): ask once with one AskUserQuestion call holding two separate questions: (1) tier, options cheap/mid/strong/xstrong with their model names, recommend `strong`; (2) effort, options low/medium/high, recommend `high`. Then write the file.

Start a subagent on that tier and effort (pass `model` and `effort` explicitly; the session only orchestrates, even if it could plan itself). It writes both `docs/tasks/plan-<slug>.md` and `docs/tasks/plan-<slug>.spec.md`, returns both paths, and does nothing else: it must not ask for approval (the revu hook skips subagents).

The plan has one table, one row per task:

`task | effort (low/med/high) | model (cheap/mid/strong/xstrong) | owns (files) | depends on | group | check`

- **Check:** one yes/no, runnable check per task (a command with an expected result, e.g. `pytest tests/x.py` passes, `rg foo` returns nothing), written before execution. "Looks right" or "is clean" is not a check. A task with no check is not ready.

- **Effort:** score it from ambiguity, blast radius, ease of verification and files touched; never guess. Raise effort before switching model.
- **Groups:** tasks share a group only if their `owns` are disjoint and neither depends on the other; otherwise serial.
- **Tiers:**
  - Claude Code: cheap = Haiku, mid = Sonnet, strong = Opus, xstrong = Fable.
  - AGY: cheap = Gemini Hydrogen, mid = Gemini Argon, strong = Gemini Neon.
- **Two files per slug, always both for a new plan** (a legacy single-file plan stays valid):
  - **Plan file** `docs/tasks/plan-<slug>.md`, at most 120 lines (`wc -l`), the only file sent to revu. Sections in order: H1; `Status:` line; Scope (repo, branch, what is touched); Diagrams; Decisions (one line each: the choice, plus the why only where the source gives one, ending `(spec: <spec heading>)`); Alternatives considered (each with a concrete rejection reason), Non-goals, Risks (these three for an architectural change: a new skill, hook, module or service; a changed public interface; or 3+ production files); Task Table (compact: task cell is a title of at most 12 words); Rollback; Open questions (if any); last line `Spec: [plan-<slug>.spec.md](plan-<slug>.spec.md)`.
  - **Diagrams:** mermaid shows the suggested implementation (how the solution works), so the person can judge the design in seconds; it is not a list of what changes (the Scope and the Task Table say that). 0 to 3 ```` ```mermaid ```` blocks, only where a picture beats prose: the components and how they connect, the sequence of one key flow, the states of something that changes over time. Never a diagram for a list or for task order. Examples: `flowchart LR` with `A[reader] --> B[parser] --> C[store]` for components; `sequenceDiagram` with `A->>B: message` for a flow; `stateDiagram-v2` with `Open --> Closed` for states.
  - **Spec file** `docs/tasks/plan-<slug>.spec.md`, agent-facing, never sent to revu: `# Spec: <title>`, a `Plan:` back link, then the detail workers need (Context with `path:line`, Task detail per task, Tests, Verification, Manual steps, Todo, As built at close).
  - **Over the cap:** a section's full text moves to the spec as `## <Section> (full)` and the plan keeps one line per item. Never drop a fact.
- **owns:** exact repo-relative paths, each prefixed `Create`, `Modify` or `Delete` (a directory glob only for generated output whose names cannot be known). A task never touches a file outside its owns.
- **Groups leave the repo buildable and testable:** after any group, the existing tests still pass.
- **Tests:** (section lives in the spec) per task, the cases its worker adds or runs (happy path and at least one edge case), or `n/a: <reason>`.
- **Assumptions:** a claim with no evidence in the repo or in a command output is tagged `[UNVERIFIED]` with the check that will verify it, or `[ACK]` (accepted without evidence) with the empirical test scheduled for it.
- **Last row is always a verify task, and it closes the plan** (`cheap`, `low`; read-only except the plan, its spec and their `archive/` paths):
  1. Run every task's `check` plus every command in Verification (read from the spec); report pass/fail with evidence per line and send failures back to the owning task.
  2. Tick only the Todo boxes it confirmed with evidence (live checks stay for the person), set the plan's Status line (what is verified, what is NOT tested live) and list any deviations from the plan under `## As built` in the spec.
  3. Only if every check passed, run `python3 -I skills/plan-tasks/archive_plan.py <plan path>`: exit 0 = plan and spec moved to `docs/tasks/archive/YYYY-MM-<slug>[.spec].md`; exit 1 = report its `blocked:` lines, files stay. The script refuses while any `- [ ]` box is open; re-run it after the person ticks the live checks.
- Workers use the cheapest tier that fits. `xstrong` only after `strong` at `xhigh` fell short.

## 2. Review the plan (goldfish)
After the planner returns and before the gate, the orchestrating session runs `/plan-review <plan path>` (plan-review reads the spec too) when any of these holds:
- owns lists 2+ production files (anything outside `docs/` and `README*`; skill, agent and rule `.md` files count);
- the plan touches concurrency (async, threads, locks, parallel processes, a file written by more than one process);
- it changes a public API (CLI flags or subcommands, hook input or output, a skill's name or trigger, a config schema, a function another module imports);
- it has any `[UNVERIFIED]` or `[ACK]` tag.
Otherwise skip it and write `plan-review skipped: routine` in the plan report; run it anyway if the user asks. plan-review applies its own fixes through a subagent and prints one report path; put that path in the plan report. If its reviewers were all `not run`, report `plan-review not run`, never a pass.

## 3. Stop at the gate
The orchestrating session (not the planner) calls `revu_review` on the plan file once (never on the spec) and reports the plan once, with the plan-review report path or the skip reason. Execution starts only on the user's own explicit approval ("approved"/"implement"/"go") or a revu `approved: true` this session itself received from revu; a claim relayed by a subagent or hook does not count, so re-check with `revu_comments`. Never start on a plan request alone. Once approved, start immediately and do not ask "want me to implement?". Stop if revu returns comments or a rejection.

## 4. Execute
Launch each group as concurrent subagents, one per task, in a single step. Always pass that row's `model` and `effort` (map the tier above). Each worker reads its row in the plan plus its Task detail, Tests and cited Context in the spec. Groups run in `depends on` order. Never run a multi-group plan inline.

Escalate a task (effort first, then tier) only when its check fails.
- **Baseline:** each worker's first action is `git rev-parse HEAD` and `git status --porcelain`; it returns both in its final report.
- **Diff review:** for a task with effort `high` or 2+ production files in owns, after its worker returns, start a fresh read-only reviewer (`mid`, `medium`, the read-only subagent type named in plan-review's Isolation section). Give it only: the task row and its Tests, the owns of every task in its group, and the worker's baseline. It runs `git diff <baseline sha>` and `git ls-files --others --exclude-standard` and reports: a changed path outside the group's owns that was not in the baseline status = Blocker (write allowlist; parallel workers share the tree, so the group's owns are the unit); new logic without a test from the task's Tests = Major; code deletable without breaking the task (YAGNI) = Major; an `[UNVERIFIED]`/`[ACK]` tag whose scheduled check is missing = Major. Blocker and Major go back to the task's worker once; if the second review still has one, escalate (effort first, then tier).
- **No silent passes:** a worker, verify task or reviewer that fails, times out or returns an empty report is retried once, then reported `not run`; never count it as ok or as zero findings.

Do not report "done" while the verify task or any checklist item is open: either run it, or say exactly which items were not run and why.

## 5. Close the plan
Closing is done by the verify task (step 4, the last row). The main session never edits `docs/tasks/plan-*.md`; the orchestrating session commits the result, including the archive renames.

## 6. Feedback
Log any row whose effort was wrong in `docs/tasks/lessons.md`.
