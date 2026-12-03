# Plan: simplify the plan-tasks skill (fewer words, no diff reviewer, one escalation rule)

Status: implemented, validated by checks only, NOT tested live (2026-12-03); Manual 1 and 2 open.

## Scope
- **Repo / branch:** dotfiles, `master`.
- **Touched:** `skills/plan-tasks/SKILL.md` body only (lines 13-72). Frontmatter (name, description, triggers) unchanged.
- **Not touched:** `skills/plan-review/**`, `AGENTS.md`, `skills/plan-tasks/archive_plan.py`, hooks, legacy plans.
- **Result:** 72 lines / 1574 words -> 54 lines / 1341 words. The full new text is in the spec (Target text), so both edit
  tasks are verbatim replacements. Dry run on a scratch copy: after T1 and T2, V1-V7 pass; on `HEAD`, V1, V2, V4, V5, V6 fail.
- **Basis:** 16 web sources (spec: Research) and an audit of the skill against its real use in `docs/tasks/` (spec: Audit).

## Diagrams
```mermaid
flowchart LR
  U[request] --> P[planner subagent<br/>saved tier/effort] --> F[plan.md + spec.md]
  F -->|2+ prod files, concurrency,<br/>public API or tags| R[/plan-review/]
  F --> G{revu gate}
  R --> G
  G -->|approved| B[orchestrator records<br/>one baseline]
  B --> W[groups of workers<br/>each runs its check last]
  W -->|check fails| E[escalate: effort if a step<br/>was skipped, tier if not]
  E --> W
  W --> V[verify task: all checks +<br/>changed paths within owns]
  V --> A[archive_plan.py]
```

## Decisions
- D1 Planner default: same behaviour (ask each run, saved default first), three bullets become one paragraph (spec: Audit A1)
- D2 Effort column values become `low/medium/high/xhigh`, the Agent tool's own values, so `med` needs no mapping and the `xhigh` rule has a column value (spec: Audit A2)
- D3 One escalation rule instead of four restatements: raise effort when the worker skipped a step, raise the tier when it had the context and still failed; log it in `docs/tasks/lessons.md` (replaces section 6) (spec: Audit A3)
- D4 Remove the per-task LLM diff reviewer and the per-worker baseline; the orchestrator records one baseline and the verify task checks that every changed path is in some task's owns (spec: Audit A4)
- D5 Each worker runs its own `check` last and returns its output, so "escalate when its check fails" has a defined source (spec: Audit A5)
- D6 Diagrams bullet drops the mermaid syntax examples (spec: Audit A6)
- D7 The two Groups bullets merge; "cheapest tier that fits" moves into the Effort bullet (spec: Audit A7)
- D8 Review triggers: same four conditions, one paragraph (spec: Audit A8)
- D9 Section 5 shrinks to two sentences, section 6 is deleted (its rule lives in D3) (spec: Audit A9)
- D10 Kept unchanged: two-file split, 120-line cap, verify-and-archive row, archive script, gate text, tier map, description (spec: Audit A10)

## Alternatives considered
- **Use the saved planner default silently (no question each run):** not decided here; the person added the question in `200d0a1` yesterday (Open question Q1).
- **Optional spec (only over 120 lines):** rejected again for the reason recorded in `plan-plan-spec-split.md`: two layouts in plan-review, the verify task and the archive step.
- **Keep the diff reviewer, only for `high` effort tasks:** rejected; no plan has ever recorded one (only an open gpui Todo box), its per-worker baseline is racy in a parallel group, and a reviewer asked to find problems always finds some (Claude Code best practices). `/code-review` stays available on demand.
- **Drop the gate sentence because `AGENTS.md` repeats it:** rejected; whether `AGENTS.md` loads in other repos and in AGY is unverified, and the gate is the costliest rule to miss.
- **Always run plan-review, or reduce it to one trigger:** rejected; it costs 3-5 subagents, and single-file hook or CLI changes are exactly where a fresh reader catches interface breaks.
- **Move rules into a reference file (progressive disclosure):** rejected; the skill is 72 lines, far below the 500-line guidance, and a second file adds a read hop for every plan.
- **Adopt Kiro/spec-kit/OpenSpec file sets (requirements, design, tasks):** rejected; more markdown to review (the Fowler review), and the two-file split of 2026-12-02 already separates reviewer and worker text.
- **Plan in the main session (no planner subagent):** rejected; the session model may differ from the chosen tier, and `revu-plan.sh` opens revu on every main-session write of a plan file.
- **Keep "effort first, then tier":** rejected; the Claude model/effort guidance gives a diagnostic ("did it not try hard enough, or did it not know enough?"), not a fixed order.

## Non-goals
- The skill description and trigger evals (`skills/plan-tasks/evals/triggers.jsonl`), plan-review and its agents, `AGENTS.md`.
- Tests for `archive_plan.py` (it has none; unchanged here).
- Archiving the 37 older plans at the top of `docs/tasks/` (most have open boxes and no Status line).
- An AGY `xstrong` tier.

## Risks
- Without the diff reviewer, YAGNI code or a missing test can slip through. Mitigation: plan-review before the gate, per-task checks, the owns check, `/code-review` on demand. [ACK] tested on the next multi-task plan (spec: Manual 1).
- The owns check flags paths the person edits during execution; the verify task reports them, and no task owns them, so the person decides. Paths already dirty in the baseline are excluded, so an edit to one of them goes unnoticed.
- A worker's check may need another task's work (e.g. the full suite mid-group) and fail spuriously. [UNVERIFIED] how often; check: spec Manual 1 counts escalations on the next plan.
- Compression could drop a nuance; the spec lists every removed phrase and where its meaning went (spec: Audit).

## Task Table
| task | effort | model | owns | depends on | group | check |
|---|---|---|---|---|---|---|
| T1 Replace section 1 of plan-tasks with the target text | low | cheap | Modify `skills/plan-tasks/SKILL.md` | - | A | spec V1, V3, V4 pass |
| T2 Replace sections 2-6 of plan-tasks with the target text | low | cheap | Modify `skills/plan-tasks/SKILL.md` | T1 | B | spec V2, V3, V5 pass |
| T3 Verify, set Status, archive | low | cheap | Modify `docs/tasks/plan-plan-tasks-improvements.md`; Modify `docs/tasks/plan-plan-tasks-improvements.spec.md`; Create `docs/tasks/archive/2026-12-plan-tasks-improvements.md`; Create `docs/tasks/archive/2026-12-plan-tasks-improvements.spec.md` (the archive step renames the first two there; the month is the run's month) | T1, T2 | C | V1-V9 pass; `python3 -I skills/plan-tasks/archive_plan.py docs/tasks/plan-plan-tasks-improvements.md` exits 1 and its only `blocked:` lines are the open Manual boxes (exit 0 once the person ticks them) |

## Rollback
`git restore skills/plan-tasks/SKILL.md` before committing, or `git revert <sha>` after. No other file changes.

## Open questions
- **Q1:** Keep asking "saved default or change?" on every plan (today), or use the saved default silently and print it in the plan report? Default: keep asking (no change).
- **Q2:** Open a separate cleanup to close or archive the 37 older top-level plans? Default: not in this plan.

Spec: [plan-plan-tasks-improvements.spec.md](plan-plan-tasks-improvements.spec.md)
