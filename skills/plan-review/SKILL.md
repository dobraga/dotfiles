---
name: plan-review
description: >-
  Goldfish review of a written plan by two or three fresh read-only subagents (comprehension, implementation readiness, zoom-out), merged into one Blocker/Major/Nit report and resolved under strict rules. TRIGGER when plan-tasks reaches its review step, when the user runs /plan-review, or when the user asks to review, audit, goldfish or sanity-check a written plan (a plan file or a plan just written) or whether it is implementable by a fresh reader. Invoke this skill first, before any search or file lookup, even when the user points at an existing file. Not for git diffs or PRs (use code-review), browser annotation (use revu) or writing a new plan (use plan-tasks).
---

# Plan review (goldfish)

Reviewers see the plan, not the conversation, so they catch what the author and the user both assume (unstated terms, choices left to the worker, files that do not exist, code that already does the job). The author resolves their findings under strict rules; the human gate stays in `plan-tasks`.

## Inputs
- Plan path (required): make it absolute.
- Spec path: the plan path with .md replaced by .spec.md; when it exists (a legacy plan) it is part of the plan, else `none` and the spec is the part of the plan from its `# Spec` line.
- Repo root: default `git -C <plan dir> rev-parse --show-toplevel`.
- Skill dir: the directory holding this SKILL.md (`~/.claude/skills/plan-review` or `~/.gemini/skills/plan-review`).
- Report path: `$HOME/.cache/plan-review/<slug>/round-<n>.md`, `<slug>` = plan file name without `.md` and without a leading `plan-`.
- Planner tier: the tier the user names, else the tier this session started this plan's planner on (`plan-tasks` section 1: the `model` passed to the planner's Agent call, if that call is still in this conversation); otherwise unknown (never guess from saved config when unknown).

## 0. Guard
No subagent tool (Claude `Agent`, AGY `invoke_subagent`): print `plan-review not run: a same-context review is not a goldfish review` and stop.

## 1. Reviewers
| Lens | File | Tier | Effort | Runs |
|---|---|---|---|---|
| comprehension | [agents/comprehension.md](agents/comprehension.md) | cheap | low | always |
| implementation readiness | [agents/implementation-readiness.md](agents/implementation-readiness.md) | strong if the planner tier is cheap or mid (the late strong check), else mid | medium | always |
| zoom-out | [agents/zoom-out.md](agents/zoom-out.md) | mid | medium | if owns has a `Create` outside `docs/` and `tests/`, or a `Modify` on 3+ production files (outside `docs/`, `tests/` and `README*`), or the user asks |

Launch the running lenses in one message. Claude Code: `subagent_type: "Explore"` (it sees neither the conversation nor `CLAUDE.md`/`AGENTS.md`), plus `model` and `effort` from the active harness's `workers.<tier>` in `~/.config/herdr-delegate/routing.json` (via `herdr_delegate.py discover`; default `haiku`/`sonnet`/`opus` if unconfigured). AGY: `invoke_subagent` (isolation [UNVERIFIED]). Prompt, verbatim, nothing else added (no conversation, no author justification):

`You are a fresh, read-only plan reviewer with no conversation history; do not ask questions. Read <SKILL_DIR>/agents/<lens>.md and follow it exactly. Plan: <ABS_PLAN_PATH> (read all of it). Spec: <ABS_SPEC_PATH or none> (read all of it; it is part of the plan; prefix each Scope with plan: or spec:). Repository root: <REPO_ROOT> (read and search it; never edit or write files, never run commands that change files). Return your report as your final message.`

## 2. Failed reviewers
An error, timeout or empty reply (or one with neither findings nor `NO FINDINGS`) means the reviewer did not review: retry once, then status `not run`. Never count it as zero findings. If every launched reviewer is `not run`, the chat line says `plan-review not run`.

## 3. Synthesize
Merge duplicates (same scope, same defect) into one finding that lists every lens and keeps the highest severity. Write it to the report path:
- `# Plan review: <plan path>`, then `Round: <n> | Previous: <path or none> | Date: <YYYY-MM-DD>`.
- `## Reviewer Status`: `| Lens | Status | Tier |`, status `completed`, `skipped` or `not run`.
- `## Escalated`: filled in section 4.
- `## Paraphrase (comprehension)`: verbatim (round 1 only).
- `## Blocker`, `## Major`, `## Nit` (`None.` when empty). Each finding is `### B1 <title>` (M1, N1, ...) with `- **Lens:**`, `- **Scope:**`, `- **Finding:**`, `- **Category:**`, then `- **Proposed edit:**` for PROPOSE FIX or `- **Justification:**` for any other category.
- `## Applied`: finding ids, or `none`; then `## Lint`: filled in section 5.

## 4. Resolve
The session that ran the review (it holds the user's context) gives each finding exactly one category, written into the report:
- PROPOSE FIX: valid; give the exact replacement text and where. An edit that adds, removes or renumbers an item (task, check, test, Todo box) also fixes every count or range that names it.
- CONTEST: wrong; cite evidence the reviewer could read (repo path and symbol or line, or a plan section). "Intentional" or the wish to contest is not evidence.
- ESCALATE: wrong, but the evidence is outside anything the reviewer could read (a verbal decision, a team convention), or it is context only a zero-context reviewer needs; goes to the user: add `- <id>: <question> Default: <your recommendation>` under `## Escalated`, or `- Gate <id>: <question>` when no default is safe.
- DECLINE: a Nit not worth fixing (a Nit may also get PROPOSE FIX).

Never contest a comprehension gap. Never change a severity; if you disagree, CONTEST with the reason.

## 5. Apply
Never edit the plan in this session. One fresh subagent (`cheap`, low) gets only the plan path, the spec path and the report path, with: "Apply exactly the Proposed edit of every PROPOSE FIX finding, in the file its Scope names (plan or spec). Copy every line under the report's `## Escalated` to `## Open questions` in the plan file (create it just before the `# Spec` line, legacy: the last line `Spec:`, if missing), `Gate` lines before every other question. Then run `python3 -I <PLAN_TASKS_DIR>/verify_plan.py --lint <plan path>` and fix only the count, id, range, Scope or Prerequisites entry, or question order each `lint` line names; run it once more. Change nothing else. Return the ids you applied and the last lint output." Write the ids under `## Applied` and that output under `## Lint` (`skipped` on exit 2, a legacy plan; `<PLAN_TASKS_DIR>` = `<SKILL_DIR>/../plan-tasks`). A failed or empty reply: retry once, then `## Applied: not run`.

## 6. Re-check the edits (at most once)
If any Blocker or Major was applied, run round 2 on the edited plan: comprehension (`cheap`, low) always, plus implementation readiness (its section 1 tier, effort medium) when an applied edit changed the Task Table, a `verify` line or Target text; zoom-out never runs in round 2. Each gets the section 1 prompt plus: `Round 2: skip the prelude; report only defects in these applied edits or caused by them (a count, range, id, name or rule elsewhere in the plan or spec that no longer matches): <the Proposed edit text of every applied id>.` Write `round-2.md` (sections 2-3, a lens that did not run is `skipped (round 2)`; no paraphrase, no resolve or apply). Never a third round; what remains goes to the user at the gate.

## 7. Output
The chat shows only `plan-review: <path of the last round's report> (open: <n> Blocker, <n> Major; escalated: <ids or none>)` (open = the last round's Blocker and Major findings that no applied edit fixed and that were not contested; ESCALATEd findings, findings whose edit is `not run`, every round-2 finding and each line left under round 1's `## Lint` count as open), plus a second line `not run: <lens>, ...` when any reviewer did not run. Before printing, check that every escalated id is under the plan's `## Open questions`; if one is missing, run the section 5 subagent once more for those lines only. Never paste findings into the chat.
