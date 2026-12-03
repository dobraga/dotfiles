# Plan: plan-tasks second pass (a script closes the plan, fewer workers, workers read less)

Status: implemented, validated by checks only, NOT tested live (2026-12-03); Manual 1-3 open. V1-V11 pass (214 tests OK); T2 run by the session.

## Scope
- **Repo / branch:** dotfiles, `master`.
- **Touched:** `skills/plan-tasks/SKILL.md` (body; frontmatter and description unchanged), new `skills/plan-tasks/verify_plan.py`, new `tests/test_verify_plan.py`.
- **Not touched:** `skills/plan-tasks/archive_plan.py` and its tests, `skills/plan-review/**` (uncommitted slim changes in the tree), `skills/qa-roaster/**`, `AGENTS.md`, hooks, the 38 open legacy plans.
- **Result:** the verify subagent (50-57k tokens per plan) becomes a script the session runs; verbatim or same-tier serial tasks share one worker (38-47k each); workers stop loading the whole spec. Execution phase about 138-180k -> about 45k per plan in the three measured runs; whole flow -15% to -26% [UNVERIFIED] (spec: Saving estimate; check: Manual 1). Skill 54 lines / 1341 words -> 54 / 1400.
- **Basis:** 9 new web sources plus 9 reused from the two earlier plans (spec: Research); per-role tokens of the PTI, APT and PRS runs and their archived plans (spec: Audit).
- **Dry run** (done by the planner in a scratch copy): the three files written from the spec with T1's extraction command are byte-identical to the tested drafts; V1-V4, V6, V7, V9, V10 pass; V1 fails on `HEAD`; the new tests plus `test_archive_plan.py` ran 18, OK. T1's script text changed after this dry run (separate legacy-plan and missing-baseline exit 2 messages); the byte-identical claim holds for the text before that change, and V1-V3 re-check the final text.
- **Format of this plan:** it uses the old verify row (checks V1-V11 in the spec's Verification section, no `verify` block), because `verify_plan.py` does not exist until T1 runs; D2 applies from the next plan.

## Diagrams
```mermaid
flowchart LR
  G{revu gate<br/>approved} --> B[session: verify_plan.py --baseline<br/>HEAD + git status into the spec]
  B --> W[one worker per batch<br/>reads its row, check lines,<br/>its own spec sections]
  W --> AB[session writes As built<br/>in the spec if anything differed]
  AB --> V[session: verify_plan.py<br/>runs the verify block, owns check]
  V -->|exit 3: a check or owns failed| W
  V -->|all pass| T[tick boxes whose V ids passed,<br/>set Status]
  T --> A[archive_plan.py]
  A -->|exit 1: person's boxes open| P[person ticks live checks,<br/>session re-runs]
```

## Decisions
- D1 The verify row is run by the session with a new `skills/plan-tasks/verify_plan.py`: it runs every check, checks changed paths against owns, ticks boxes, sets Status and calls `archive_plan.py`. No verify subagent; a legacy plan without a `verify` block (exit 2, message starts `error: legacy plan`) falls back to a `cheap`/`low` subagent; any other exit 2 is bad input: fix it and re-run. Deterministic code graders are fast, cheap and reproducible (spec: Research N1)
- D2 Checks move into the plan file as one ```` ```verify ```` block, `V<n>: <command>`, pass = exit 0, so the person approves at the gate the exact commands the script runs; check cells and Todo boxes cite V ids; the spec's Verification section goes (spec: Audit A1, A11)
- D3 `verify_plan.py --baseline` writes HEAD and `git status --porcelain --untracked-files=all` into the spec's `## Baseline` block instead of the session passing it to a subagent; it survives a new session and is archived with the plan (spec: Audit A1)
- D4 Fewer workers: all verbatim Target text edits are one task, and serial tasks on the same tier and effort merge. 7 workers in the 3 measured plans would have been 3 (spec: Audit A2)
- D5 A worker reads its row, its check lines and only its own Task detail, Tests and Target text plus the Context lines they cite, never the whole spec; Context is 40% of both measured specs (spec: Audit A3)
- D6 One line: do not invoke plan-tasks again in the same session; a re-invocation with arguments appends the whole text again (spec: Audit A4)
- D7 The session writes `## As built` in the spec before the verify run (spec edits do not open revu); it still never edits the plan file (spec: Audit A1)
- D8 Kept: planner subagent and its tier question, two files per slug, plan-review triggers, gate, tiers, `archive_plan.py` and its tests, the description (spec: Audit A5-A10)

## Alternatives considered
- **Lower planner tier/effort for small scopes:** rejected; tokens tracked research size (65.6k without research, 174k/205k with), not tier, and the person already picks tier per run; which role is the bottleneck is domain-dependent (N7) and we have no data for a cheaper planner.
- **No planner subagent for small plans:** rejected; `.claude/hooks/revu-plan.sh` opens revu on every main-session `Edit|Write` of the plan, before plan-review and again on each fix, and the exploration would stay in the main context, re-sent each turn.
- **One file instead of plan + spec:** rejected; the three measured plans had 127, 156 and 280 lines combined, all over the 120-line cap.
- **A "no web research unless asked" rule:** rejected; both research-heavy planners were asked for research and the unasked one (APT) did none: no observed problem to fix.
- **Keep a cheap LLM verify task for judgment:** rejected; APT's six verify findings were plan-text inconsistencies made moot by running every check; the only judgment left (what differed) is known to the session.
- **Extend `archive_plan.py` instead of a new script:** rejected; its one-argument CLI and exit codes are pinned by 10 tests; a sibling script reuses it as its last step and leaves it unchanged.
- **Session applies verbatim edits inline:** rejected; the main context is the costliest tier and keeps the text for the rest of the session; one merged `cheap` worker gets most of the saving.
- **A script writes Target text, no worker at all:** deferred (Open question Q1); this plan's T1 already writes its files with an extraction command, which measures the idea first.
- **Copy the Rule of Three into the skill:** rejected; `AGENTS.md:2` already gates entry and the description says "3+ steps".
- **Use the saved planner default silently:** rejected; the person added the question in `200d0a1`, and it costs one tool call.

## Non-goals
- plan-review and its agents (mid-change in the tree), qa-roaster, the skill description and trigger evals, `AGENTS.md`, hooks.
- Converting the 38 open legacy plans; they keep the old verify path through exit 2.
- Fixing `archive_plan.py`'s missing-plan behaviour (pinned by `test_missing_plan_current_behaviour`).

## Risks
- The script runs the plan's commands under one Bash approval, so per-command permission and auto-mode checks are skipped. Mitigation: the commands sit in the plan file the person approves at revu (D2), and plan-review readiness check 7 reads them. [ACK] tested on the next plan (spec: Manual 1).
- comprehension.md:29 does not list the Checks block among the format's own terms; the next review may flag it. Accepted (Open question Q2).
- A merged task escalates as a whole and loses the earlier signal of a split check. [UNVERIFIED] check: Manual 1 counts escalations.
- A worker reading only its sections may miss a cross-reference. [UNVERIFIED] check: Manual 1.
- Paths already dirty at the baseline stay unchecked by the owns check, as before; a check that writes untracked, non-ignored files fails the owns check (exit 3).
- The estimate rests on per-role numbers from three runs. [UNVERIFIED] check: Manual 1.

## Task Table
| task | effort | model | owns | depends on | group | check |
|---|---|---|---|---|---|---|
| T1 Write SKILL.md, verify_plan.py and its tests from Target text | low | cheap | Modify `skills/plan-tasks/SKILL.md`; Create `skills/plan-tasks/verify_plan.py`; Create `tests/test_verify_plan.py` | - | A | spec V1-V10 pass |
| T2 Verify, set Status, archive | low | cheap | Modify `docs/tasks/plan-plan-tasks-slim.md`; Modify `docs/tasks/plan-plan-tasks-slim.spec.md`; Create `docs/tasks/archive/2026-12-plan-tasks-slim.md`; Create `docs/tasks/archive/2026-12-plan-tasks-slim.spec.md` (created only when the archive step exits 0; the month is the run's month) | T1 | B | spec V1-V11 pass; `python3 -I skills/plan-tasks/archive_plan.py docs/tasks/plan-plan-tasks-slim.md` exits 1 and its only `blocked:` lines are the Manual boxes (exit 0 once the person ticks them) |

## Rollback
Before committing: `git restore skills/plan-tasks/SKILL.md && rm skills/plan-tasks/verify_plan.py tests/test_verify_plan.py`. After: `git revert <sha>`. No other file changes besides T2's edits to the plan and spec, which stay in the working tree (both are untracked); if they were archived, `mv` the two `docs/tasks/archive/2026-12-plan-tasks-slim*.md` files back to `docs/tasks/plan-plan-tasks-slim.md` and `.spec.md`.

## Open questions
- **Q1:** Should a later pass let the session write whole-file Target text blocks with one command (no verbatim worker at all)? Default: not now; decide after Manual 1 records T1's tokens with its extraction command.
- **Q2:** Add the Checks block to the format terms in `skills/plan-review/agents/comprehension.md:29` once the plan-review slim changes are committed? Default: only if the next review flags it.
- **B1:** `archive_plan.py` behaviour is not described here: what its exit codes mean and what `blocked:` lines it prints (see `skills/plan-tasks/SKILL.md`, verify row step 3). Should the plan state them for a reader without that file?
- **M4:** Task T2 says "steps 2-3 of the old verify row" but neither the plan nor the spec lists them (the spec names `git show HEAD:skills/plan-tasks/SKILL.md` as the source). Should the steps be copied into the spec?
- **M6:** "plan-review readiness check 7" (Risks) and "rtk" (Verification, spec) are undefined here (check 7 is in `skills/plan-review/agents/implementation-readiness.md`; rtk is explained in `docs/tasks/lessons.md`). Define them inline, or leave the pointers?
- **M8:** `verify_plan.py` repeats the open-box regex of `archive_plan.py` (two slightly different patterns). Share it by importing from `archive_plan.py` (which this plan keeps unchanged, D8), or keep the duplicate?
- **M9:** D4 merges all verbatim Target text edits into one worker, but T1 is only an extraction command that a session could run itself. Keep the merged worker until Manual 1 records its tokens (Q1), or run the extraction inline now?

Spec: [plan-plan-tasks-slim.spec.md](plan-plan-tasks-slim.spec.md)
