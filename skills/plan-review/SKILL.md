---
name: plan-review
description: >-
  Goldfish review of a written plan by one fresh read-only subagent covering semantic ambiguity, reuse/YAGNI/root cause and verification gaps, reported as Blocker/Major/Nit and resolved under strict rules. TRIGGER when plan-tasks reaches its review step, when the user runs /plan-review, or when the user asks to review, audit, goldfish or sanity-check a written plan (a plan file or a plan just written) or whether it is implementable by a fresh reader. Invoke this skill first, before any search or file lookup, even when the user points at an existing file. Not for git diffs or PRs (use code-review) or writing a new plan (use plan-tasks).
---

# Plan review (goldfish)

The reviewer sees the plan, not the conversation, so it catches what the author and the user both assume (unstated terms, choices left to the worker, files that do not exist, code that already does the job). The author resolves its findings under strict rules; the human gate stays in `plan-tasks`.

## Inputs
- Plan path (required): make it absolute.
- Spec path: the plan path with .md replaced by .spec.md; when it exists (a legacy plan) it is part of the plan, else `none` and the spec is the part of the plan from its `# Spec` line.
- Repo root: default `git -C <plan dir> rev-parse --show-toplevel`.
- Skill dir: the directory holding this SKILL.md (`~/.claude/skills/plan-review`, `~/.gemini/skills/plan-review`, etc.).
- Report path: `$HOME/.cache/plan-review/<slug>/round-<n>.md`, `<slug>` = plan file name without `.md` and without a leading `plan-`.

## 0. Routing & Guard
- **Routing:** If `plan-tasks` already ran `plan_review.py discover` for the active harness in this session, reuse it. Otherwise run `python3 -I <SKILL_DIR>/scripts/plan_review.py discover` (fast-path by default when `saved_config` exists; `setup.md` runs `--with-models`):
  - **`saved_config` exists for `current_harness`:** ask nothing; print one line with the saved `[<current_harness>]` `reviewer` preset and `needs_delegate`, and continue.
  - **`saved_config` is null, or the user asks to change it or run/redo setup:** read `<SKILL_DIR>/setup.md` and follow it.
- **Guard:** The reviewer must run in a fresh isolated agent — never in the calling session. For the `reviewer` slot in `~/.config/plan-review/config.json`: `agent == "current"` requires a native subagent tool (Claude `Agent`; AGY never uses `"current"` — all AGY slots run via `herdr-delegate` / `hc` with `agent: "agy"` or another external agent), and `agent != "current"` requires `hc_available == true` (`herdr-delegate`). If it cannot be launched in isolation, print `plan-review not run: a same-context review is not a goldfish review (<missing subagent tool or hc>)` and stop.

## 1. Reviewer
| Lens | Slot | File | Runs |
|---|---|---|---|
| reviewer | `reviewer` | [agents/reviewer.md](agents/reviewer.md) | always |

It reads `agent`, `model` and `effort` from the `reviewer` slot of the active harness's profile. Prompt, verbatim, nothing else added (no conversation, no author justification):

`You are a fresh, read-only plan reviewer with no conversation history; do not ask questions. Read <SKILL_DIR>/agents/reviewer.md and follow it exactly. Plan: <ABS_PLAN_PATH> (read all of it). Spec: <ABS_SPEC_PATH or none> (read all of it; it is part of the plan; prefix each Scope with plan: or spec:). Repository root: <REPO_ROOT> (read and search it; never edit or write files, never run commands that change files). Return your report as your final message.`

Launch it according to the slot:
- **`agent == "current"`:** native subagent — Claude Code: `Agent` with `subagent_type: "Explore"` (sees neither the conversation nor `CLAUDE.md`/`AGENTS.md`), passing the slot's `model` and `effort`.
- **`agent != "current"`:** follow `<SKILL_DIR>/../herdr-delegate/SKILL.md` and launch via `launch-round` (builds a `<=32`-char name, adds the OSC 7501 transport footer only where needed, passes `--read-only`; for a `"current"` slot it only returns the verbatim prompt):
  ```sh
  python3 -I <SKILL_DIR>/scripts/plan_review.py launch-round \
    --plan <ABS_PLAN_PATH> --spec <ABS_SPEC_PATH or none> \
    --cwd <REPO_ROOT> --slug <slug> --round 1 --lenses reviewer
  ```
  Wait reactively with `hc wait --children all` (inside Herdr) or `hc wait <terminal>` (outside Herdr) — never sleep or poll. Collect the reply and clean up the terminal in one call (`exit 3` = `blocked`: inspect and ask the user, never `hc send --force`):
  ```sh
  python3 -I <SKILL_DIR>/../herdr-delegate/scripts/herdr_delegate.py collect <terminal>
  ```
The reviewer must never start subagents or `hc` children.

## 2. Failed review
An error, timeout or empty reply (or one with neither findings nor `NO FINDINGS`) means it did not review: clean up any failed `hc` terminal (`hc kill <terminal> && hc rm <terminal>`) and retry once, then status `not run`. Never count it as zero findings. If it is `not run`, the chat line says `plan-review not run`.

## 3. Report
Write it to the report path:
- `# Plan review: <plan path>`, then `Round: <n> | Previous: <path or none> | Date: <YYYY-MM-DD>`.
- `## Reviewer Status`: `| Lens | Status | Model |`, status `completed` or `not run`.
- `## Escalated`: filled in section 4.
- `## Blocker`, `## Major`, `## Nit` (`None.` when empty). Each finding is `### B1 <title>` (M1, N1, ...) with `- **Scope:**`, `- **Finding:**`, `- **Category:**`, then `- **Proposed edit:**` for PROPOSE FIX or `- **Justification:**` for any other category.
- `## Applied`: finding ids, or `none`; then `## Lint`: filled in section 5.

## 4. Resolve
The session that ran the review (it holds the user's context) gives each finding exactly one category, written into the report:
- PROPOSE FIX: valid; give the exact replacement text and where. An edit that adds, removes or renumbers an item (task, check, test, Todo box) also fixes every count or range that names it.
- CONTEST: wrong; cite evidence the reviewer could read (repo path and symbol or line, or a plan section). "Intentional" or the wish to contest is not evidence.
- ESCALATE: wrong, but the evidence is outside anything the reviewer could read (a verbal decision, a team convention), or it is context only a zero-context reviewer needs; goes to the user: add `- <id>: <question> Default: <your recommendation>` under `## Escalated`, or `- Gate <id>: <question>` when no default is safe.
- DECLINE: a Nit not worth fixing (a Nit may also get PROPOSE FIX).

Never contest a finding that the plan is unclear. Never change a severity; if you disagree, CONTEST with the reason.

## 5. Apply
This session does it, with no worker:
1. Apply exactly the Proposed edit of every PROPOSE FIX finding, in the file its Scope names (plan or spec).
2. Copy every line under the report's `## Escalated` to `## Open questions` in the plan file (create it just before the `# Spec` line, legacy: the last line `Spec:`, if missing), `Gate` lines before every other question.
3. Run `python3 -I <PLAN_TASKS_DIR>/verify_plan.py --lint <plan path>` (`<PLAN_TASKS_DIR>` = `<SKILL_DIR>/../plan-tasks`), fix only the count, id, range, Scope or Prerequisites entry, or question order each `lint` line names, and run it once more.
4. Write the applied ids under `## Applied` (`not run` for an edit that could not be applied) and the last output under `## Lint` (`skipped` on exit 2, a legacy plan).

## 6. Round 2 (opt-in)
One round is the default; `--lint` covers counts, ranges and ids. Run round 2 only when the user asks or a Blocker required a structural rewrite:
```sh
python3 -I <SKILL_DIR>/scripts/plan_review.py launch-round \
  --plan <ABS_PLAN_PATH> --spec <ABS_SPEC_PATH or none> \
  --cwd <REPO_ROOT> --slug <slug> --round 2 --lenses reviewer \
  --round2-edits-file <path>
```
`<path>` holds the Proposed edit text of every applied id; without it the script sends a round 1 prompt. Route as in section 1, a native subagent getting the returned prompt. Write `round-2.md` (sections 2-3; no resolve or apply). Never a third round; what remains goes to the user at the gate.

## 7. Output
The chat shows only `plan-review: <path of the last round's report> (open: <n> Blocker, <n> Major; escalated: <ids or none>)` (open = the last round's Blocker and Major findings that no applied edit fixed and that were not contested; ESCALATEd findings, findings whose edit is `not run`, every round-2 finding and each line left under round 1's `## Lint` count as open), plus a second line `not run: reviewer` when it did not run. Before printing, check that every escalated id is under the plan's `## Open questions` and add any missing line yourself. Never paste findings into the chat.
