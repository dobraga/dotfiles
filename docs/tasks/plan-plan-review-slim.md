# Plan: slim the plan-review skill (fewer reviewers, one cheap re-check, fewer false positives)

Status: implemented, validated by checks only, NOT tested live (2026-12-03); Manual 1 and 2 open. V1-V8 pass (T4 run at HEAD ece4624).

## Scope
- **Repo / branch:** dotfiles, `master`.
- **Touched:** `skills/plan-review/SKILL.md` (whole file; the description changes only "three" to "two or three"), `skills/plan-review/agents/comprehension.md`, `agents/implementation-readiness.md`, `agents/zoom-out.md`.
- **Not touched:** `skills/plan-tasks/**` (its trigger and wording still fit), `skills/qa-roaster/**`, `AGENTS.md`, hooks, tests.
- **Result:** SKILL.md 72 lines / 1005 words -> 59 / about 1025; agent files 242 / 334 / 289 words -> about 320 / 359 / 264. The saving is in subagents, not words: about 40% fewer subagent tokens per run (304k -> about 180k, 241k -> about 146k) [UNVERIFIED] (spec: Saving estimate; check: Manual 1).
- **Basis:** 13 web sources (spec: Research) and an audit of the two real runs, lens by lens (spec: Audit).
- **Dry run** (done by the planner: the four target texts applied to a temp copy of the four skill files, the V checks run against the copy): after T1-T3, V1-V5 and the V6 references pass; on `HEAD`, V1-V5 fail.

## Diagrams
```mermaid
flowchart LR
  P[plan + spec] --> C[comprehension<br/>cheap, always]
  P --> I[implementation readiness<br/>mid, always]
  P -->|creates a file outside docs/ and tests/<br/>or modifies 3+ production files| Z[zoom-out<br/>mid]
  C --> S[session: merge, resolve<br/>with evidence]
  I --> S
  Z --> S
  S --> A[applier<br/>cheap, exact edits]
  A -->|Blocker or Major applied| R[round 2: one comprehension<br/>reviewer, applied edits only]
  A --> O[plan-review: path<br/>open: n Blocker, n Major]
  R --> O
```

## Decisions
- D1 zoom-out runs only when the plan creates a file outside `docs/` and `tests/`, or modifies 3+ production files, or the user asks; otherwise its status is `skipped`. It had 0 unique fixed findings in both runs for 27% of the tokens (spec: Audit A1)
- D2 Round 2 is one `cheap` comprehension reviewer told to check only the applied edits and what they made stale, instead of rerunning every lens that raised an applied Major. Comprehension raised all 6 edit-caused round-2 findings; the other 11 were repeats or older points (spec: Audit A3)
- D3 Comprehension never flags the plan format's own terms (defined by `plan-tasks`) or text the plan keeps unchanged: these two patterns were 8 of the 10 contested Majors and none of the fixed ones (spec: Audit A2)
- D4 The applier runs on `cheap`/low instead of `mid`/medium: it copies exact text, which `plan-tasks` already gives to `cheap` (spec: Audit A4)
- D5 Resolve rule: an edit that adds, removes or renumbers an item also fixes every count or range naming it; the chat line adds `(open: <n> Blocker, <n> Major)` so leftovers are seen at the gate (spec: Audit A3, A5)
- D6 The Isolation section becomes one clause in section 1 (R1 documents the fact; qa-roaster keeps the probe); the two "not evidence" rules merge; "all three" wording becomes "every launched reviewer" (spec: Audit A7)
- D7 Report: each finding carries a Proposed edit (PROPOSE FIX) or a Justification (other categories), not both; `## Zoom-out searches` goes; the paraphrase is round 1 only (spec: Audit A6)
- D8 The architectural-sections check (Alternatives, Non-goals, Risks) moves from zoom-out to implementation readiness, so it still runs when zoom-out is skipped (spec: Audit A1)
- D9 Kept: the reviewer prompt (byte for byte), severities, categories, the Guard, the plan-tasks trigger, the agent file headers (spec: Audit A8, A9)

## Alternatives considered
- **Skip plan-review for small plans:** rejected; both runs had one production file in owns and still had 7 and 10 Majors fixed (spec: Audit A9).
- **One combined reviewer first, the others only on escalation:** rejected; comprehension must not search the code and implementation readiness must `test -e` every path, and they shared only 2 of the 17 fixed Majors. Escalation would also add a serial round.
- **Single strong reviewer instead of lenses:** rejected; a panel of smaller, different judges beat one large judge at a seventh of the cost (R11), and the cheap comprehension lens found the most unique fixes.
- **`cheap` tier for implementation readiness:** rejected; it was the most precise lens (9 of 9 Majors fixed, 0 contested) and there is no data on a cheaper model doing its file checks.
- **Majority voting over several passes (early Bugbot):** rejected; multiplies cost, and Bugbot itself moved to one agentic reviewer (R7). Debate and self-consistency gain little per token (R12).
- **An LLM-as-judge pass to drop weak findings:** rejected; Greptile found it "nearly random" and slower (R8). The session's evidence-based resolve already does this.
- **Not feeding reviewers the spec:** rejected; 10 of the 17 fixed Majors were in the spec.
- **Remove the applier, let the session edit:** rejected; `.claude/hooks/revu-plan.sh` opens revu on every main-session write of a plan file. Editing the spec in-session and the plan via a subagent would be two paths for one step.
- **Drop round 2:** rejected; APT round 2 caught two stale references (`V1-V4`, "all five") that later surfaced in the verify task.
- **Tell round 2 what was contested so it does not re-raise it:** rejected; that leaks author justification into a goldfish review. Scoping round 2 to the applied edits removes the repeats without it.
- **Trim the shared header of each agent file:** rejected; about 400 tokens each, about 1% of a 32-50k reviewer run (spec: Audit A8).

## Non-goals
- Changing `skills/plan-tasks/SKILL.md` section 2 (when plan-review runs) or section 3 (the gate).
- The qa-roaster skill and its Isolation probe; an AGY isolation probe.
- Re-running the gitignored trigger evals (`skills/plan-review/evals/triggers.jsonl`); the TRIGGER text is unchanged (V1).
- A findings cap or a new severity scale.

## Risks
- With zoom-out skipped, a plan that modifies 1-2 production files loses its YAGNI and root-cause checks. [ACK] in 4 runs it gave no unique fixed finding, and its two unique round-2 Majors were not acted on; Manual 1 records any defect it would have caught.
- The new comprehension exclusions could hide a real undefined term. Mitigation: they cover only the format's own terms and text the plan says it keeps; none of the 10 fixed comprehension findings falls under them.
- One `cheap` round-2 reviewer may miss a logic defect in an edit that the `mid` lens would call Major (APT M5 was a Major for implementation readiness, a Nit for comprehension). Accepted: it is still reported.
- A `cheap` applier may misapply an edit; round 2 now checks exactly the applied edits. [UNVERIFIED] check: Manual 1.
- The estimate rests on two runs. [UNVERIFIED] check: Manual 1 compares the next run with the 241k-304k baseline.

## Task Table
| task | effort | model | owns | depends on | group | check |
|---|---|---|---|---|---|---|
| T1 Replace plan-review SKILL.md with the target text | low | cheap | Modify `skills/plan-review/SKILL.md` | - | A | spec V1, V2, V3 pass |
| T2 Narrow comprehension check 1, add the kept-text and round-2 rules | low | cheap | Modify `skills/plan-review/agents/comprehension.md` | - | A | spec V4 passes |
| T3 Move the architectural-sections check to implementation readiness | low | cheap | Modify `skills/plan-review/agents/implementation-readiness.md`; Modify `skills/plan-review/agents/zoom-out.md` | - | A | spec V5 passes |
| T4 Verify, set Status, archive | low | cheap | Modify `docs/tasks/plan-plan-review-slim.md`; Modify `docs/tasks/plan-plan-review-slim.spec.md`; Create `docs/tasks/archive/2026-12-plan-review-slim.md`; Create `docs/tasks/archive/2026-12-plan-review-slim.spec.md` (created only when the archive step exits 0; the month is the run's month) | T1, T2, T3 | B | spec V1-V8 pass; `python3 -I skills/plan-tasks/archive_plan.py docs/tasks/plan-plan-review-slim.md` exits 1 and its only `blocked:` lines are the open Manual boxes (exit 0 once the person ticks them) ; T4 is complete when this check holds; the archive files appear only after the person ticks the Manual boxes and the script is re-run |

## Rollback
`git restore skills/plan-review` before committing, or `git revert <sha>` after. No other file changes.

## Open questions
- **Q1:** Should edit-caused round-2 findings be fixed by one more `cheap` applier run instead of going to the user? Default: no; the new `open:` count makes them visible at the gate, and the resolve rule (D5) prevents the stale-count kind.
- **B1** T4 follows "plan-tasks steps 2-3", which the plan does not describe: the implementer cannot finish T4 without reading another skill.
- **B2** Tier and effort mapping not stated: `cheap`, `mid`, `low` and `medium` are not mapped to a model or effort in the plan.
- **M4** Who records the baseline: the plan does not say who records it or when.
- **M6** `archive_plan.py` not described: exit codes and `blocked:` meaning not stated.
- **M7** "goldfish" undefined: the term is not defined in the plan or the spec.
- **M8** `[ACK]` and `[UNVERIFIED]` undefined: the tags are used without a definition.
- **M9** rtk undefined: `command rg` is required to bypass the rtk hook, and rtk is not defined.
- **M11** The plan does not describe what each lens checks: a reader cannot tell what a skipped lens would lose.

Spec: [plan-plan-review-slim.spec.md](plan-plan-review-slim.spec.md)
