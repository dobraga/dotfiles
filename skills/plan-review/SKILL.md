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
- Skill dir: the directory holding this SKILL.md (`~/.claude/skills/plan-review`, `~/.gemini/skills/plan-review`, etc.).
- Report path: `$HOME/.cache/plan-review/<slug>/round-<n>.md`, `<slug>` = plan file name without `.md` and without a leading `plan-`.

## 0. Routing & Guard
- **Routing:** If `plan-tasks` already ran `plan_review.py discover` and confirmed the active harness's `plan-review` config in this session, reuse it without re-asking. Otherwise run `python3 -I <SKILL_DIR>/scripts/plan_review.py discover` (fast-path by default when `saved_config` exists; `setup.md` runs `--with-models`):
  - **If `saved_config` exists for `current_harness` (and the user did not ask to redo setup):** ask 1 question — keep the saved `[<current_harness>]` preset (naming `comprehension`, `implementation_readiness`, `zoom_out`, `apply` and `needs_delegate`, recommended) or `Change config`.
  - **If `saved_config` is null, user picks `Change config`, or asks to run/redo setup:** read `<SKILL_DIR>/setup.md` and follow it.
- **Guard:** Every running lens (and the section 5 applier) must run in a fresh isolated agent — never in the calling session. For each needed slot in `~/.config/plan-review/config.json`: `agent == "current"` requires a native subagent tool (Claude `Agent`; AGY never uses `"current"` — all AGY slots run via `herdr-delegate` / `hc` with `agent: "agy"` or another external agent), and `agent != "current"` requires `hc_available == true` (`herdr-delegate`). If any required slot cannot be launched in isolation, print `plan-review not run: a same-context review is not a goldfish review (<missing subagent tool or hc>)` and stop.

## 1. Reviewers
| Lens | Slot | File | Runs |
|---|---|---|---|
| comprehension | `comprehension` | [agents/comprehension.md](agents/comprehension.md) | always |
| implementation readiness | `implementation_readiness` | [agents/implementation-readiness.md](agents/implementation-readiness.md) | always |
| zoom-out | `zoom_out` | [agents/zoom-out.md](agents/zoom-out.md) | if owns has a `Create` outside `docs/` and `tests/`, or a `Modify` on 3+ production files (outside `docs/`, `tests/` and `README*`), or the user asks |

Every lens reads `agent`, `model`, and `effort` from its slot in the active harness's `~/.config/plan-review/config.json` profile. Prompt, verbatim, nothing else added (no conversation, no author justification):

`You are a fresh, read-only plan reviewer with no conversation history; do not ask questions. Read <SKILL_DIR>/agents/<lens>.md and follow it exactly. Plan: <ABS_PLAN_PATH> (read all of it). Spec: <ABS_SPEC_PATH or none> (read all of it; it is part of the plan; prefix each Scope with plan: or spec:). Repository root: <REPO_ROOT> (read and search it; never edit or write files, never run commands that change files). Return your report as your final message.`

Launch all running lenses concurrently according to each slot:
- **`agent == "current"`:** native subagent — Claude Code: `Agent` with `subagent_type: "Explore"` (sees neither the conversation nor `CLAUDE.md`/`AGENTS.md`), passing `<slot>.model` and `<slot>.effort`; AGY never uses `"current"` (use `agent: "agy"` or another external agent via `herdr-delegate`).
- **`agent != "current"` (or mixed round):** follow `<SKILL_DIR>/../herdr-delegate/SKILL.md` and launch all running lenses in one call via `launch-round` (builds `<=32`-char names, adds OSC 7501 transport footer only where needed, and passes `--read-only` to every external lens; returns verbatim prompts for any `"current"` slots):
  ```sh
  python3 -I <SKILL_DIR>/scripts/plan_review.py launch-round \
    --plan <ABS_PLAN_PATH> --spec <ABS_SPEC_PATH or none> \
    --cwd <REPO_ROOT> --slug <slug> --round 1 \
    --lenses <comma-separated-slots>
  ```
  Wait reactively with `hc wait --children all` (inside Herdr) or `hc wait <terminal>` (outside Herdr) — never sleep or poll. Collect replies and clean up all external terminals in one call (`exit 3` = `blocked`: inspect and ask the user, never `hc send --force`):
  ```sh
  python3 -I <SKILL_DIR>/../herdr-delegate/scripts/herdr_delegate.py collect <terminal...>
  ```
  Reviewers must never start subagents or `hc` children.

## 2. Failed reviewers
An error, timeout or empty reply (or one with neither findings nor `NO FINDINGS`) means the reviewer did not review: clean up any failed `hc` terminal (`hc kill <terminal> && hc rm <terminal>`) and retry once, then status `not run`. Never count it as zero findings. If every launched reviewer is `not run`, the chat line says `plan-review not run`.

## 3. Synthesize
Merge duplicates (same scope, same defect) into one finding that lists every lens and keeps the highest severity. Write it to the report path:
- `# Plan review: <plan path>`, then `Round: <n> | Previous: <path or none> | Date: <YYYY-MM-DD>`.
- `## Reviewer Status`: `| Lens | Status | Model |`, status `completed`, `skipped` or `not run`.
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
Never edit the plan in this session. Dispatch one fresh worker via the `apply` slot (`agent`, `model`, `effort` from `~/.config/plan-review/config.json`) with only the plan path, the spec path and the report path, and this task: "Apply exactly the Proposed edit of every PROPOSE FIX finding, in the file its Scope names (plan or spec). Copy every line under the report's `## Escalated` to `## Open questions` in the plan file (create it just before the `# Spec` line, legacy: the last line `Spec:`, if missing), `Gate` lines before every other question. Then run `python3 -I <PLAN_TASKS_DIR>/verify_plan.py --lint <plan path>` and fix only the count, id, range, Scope or Prerequisites entry, or question order each `lint` line names; run it once more. Change nothing else. Return the ids you applied and the last lint output."
- **`agent == "current"`:** native subagent (Claude Code: `Agent` with `subagent_type: "general-purpose"`, passing `apply.model` and `apply.effort`; AGY never uses `"current"` — use `agent: "agy"` or another external agent via `herdr-delegate`).
- **`agent != "current"`:** follow `<SKILL_DIR>/../herdr-delegate/SKILL.md` (`plan_review.py launch --slot apply` launches writable, without `--read-only`). Pick a short terminal name `<=32` chars (`<pr-name>-apply`), write the prompt to `/tmp/herdr-delegate/<pr-name>-apply.prompt.md` including `Owns: <plan/spec>`, `Reply file: /tmp/herdr-delegate/<pr-name>-apply.md`, and `hc send <hc_terminal_id>` when `hc_terminal_id` is set, then run:
  ```sh
  python3 -I <SKILL_DIR>/scripts/plan_review.py launch \
    --slot apply --name <pr-name>-apply --cwd <REPO_ROOT> \
    --prompt-file /tmp/herdr-delegate/<pr-name>-apply.prompt.md \
    --reply-file /tmp/herdr-delegate/<pr-name>-apply.md
  ```
  Wait via `hc wait --children all` (or `hc wait <terminal>`), then read `<reply_file>` and clean up in one call:
  `python3 -I <SKILL_DIR>/../herdr-delegate/scripts/herdr_delegate.py collect <pr-name>-apply`
Write the ids under `## Applied` and that output under `## Lint` (`skipped` on exit 2, a legacy plan; `<PLAN_TASKS_DIR>` = `<SKILL_DIR>/../plan-tasks`). A failed or empty reply: retry once (cleaning up any failed `hc` terminal first), then `## Applied: not run`.

## 6. Re-check the edits (at most once)
If any Blocker or Major was applied, run round 2 on the edited plan using `launch-round --round 2 --lenses <comprehension[,implementation_readiness]> --round2-edits-file <path>` (same section 1 routing: native if `agent == "current"`, `herdr-delegate --read-only` + `collect` if `agent != "current"`): `comprehension` always, plus `implementation readiness` when an applied edit changed the Task Table, a `verify` line or Target text; `zoom-out` never runs in round 2. Each gets the section 1 prompt plus: `Round 2: skip the prelude; report only defects in these applied edits or caused by them (a count, range, id, name or rule elsewhere in the plan or spec that no longer matches): <the Proposed edit text of every applied id>.` Write `round-2.md` (sections 2-3, a lens that did not run is `skipped (round 2)`; no paraphrase, no resolve or apply). Never a third round; what remains goes to the user at the gate.

## 7. Output
The chat shows only `plan-review: <path of the last round's report> (open: <n> Blocker, <n> Major; escalated: <ids or none>)` (open = the last round's Blocker and Major findings that no applied edit fixed and that were not contested; ESCALATEd findings, findings whose edit is `not run`, every round-2 finding and each line left under round 1's `## Lint` count as open), plus a second line `not run: <lens>, ...` when any reviewer did not run. Before printing, check that every escalated id is under the plan's `## Open questions`; if one is missing, run the section 5 worker once more for those lines only. Never paste findings into the chat.
