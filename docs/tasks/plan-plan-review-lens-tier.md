# Plan: plan-review runs the implementation-readiness lens on strong after a cheap or mid planner

Status: checks pass (V1, V2, V3, V4, V5, V6, V7, V8, owns) on 2026-12-03; validated by checks only, NOT tested live.

## Scope
- **Repo / branch:** dotfiles, `master`.
- **Touched:** `skills/plan-review/SKILL.md` only: one line added to Inputs (the planner tier) and the Tier cell of the implementation-readiness row in the section 1 Reviewers table. Effort stays `medium`; every other line stays byte-identical (V4, V8).
- **Not touched:** `skills/plan-review/agents/**`, the comprehension and zoom-out rows, round 2 and the applier (both stay `cheap`), `skills/plan-tasks/SKILL.md` (section 2 already runs plan-review in the session that started the planner), scripts, tests, settings.
- **Result:** a plan written by a `cheap` or `mid` planner gets its late check from a `strong` readiness reviewer; a `strong`/`xstrong` planner, or an unknown tier, keeps `mid` as today.
- **Basis:** the advisor research already recorded in `docs/tasks/plan-plan-tasks-advisor.spec.md` (R1, R2, R5, Cost model, Measurement) (spec: Context). This plan reads, but does not edit, `skills/plan-tasks/SKILL.md` as changed by the advisor plan (uncommitted at review time): commit or land that first so the cited lines exist.
- **Terms:** planner = the subagent `plan-tasks` section 1 starts to write the plan; planner tier = the `model` tier it ran on; consult = the early `strong`/`high` subagent a `cheap`/`mid` planner asks (advisor plan D3); lens = one plan-review reviewer (`skills/plan-review/agents/`); AGY = the Gemini-based agent with its own tiers; revu = the browser review tool; the gate = the revu approval step before execution (`plan-tasks` section 3); advisor plan = `docs/tasks/plan-plan-tasks-advisor.md` (its D3 is the consult, D5 the `Planner:` line, Q1 the default-tier question); `plan-plan-review-slim` = the open legacy plan `docs/tasks/plan-plan-review-slim.md`, whose spec checks V1 and V3 are at `docs/tasks/plan-plan-review-slim.spec.md:169,171`.

## Diagrams
None: the change is one input line and one table cell; prose is clearer than a picture.

## Decisions
- D1 The readiness lens tier becomes "strong if the planner tier is cheap or mid (the late strong check), else mid"; effort stays `medium`. A weaker planner gets the early strong consult (advisor plan D3) and now a late strong check; plan-review is that late checkpoint, so no second consult is added to `plan-tasks` (spec: Rationale)
- D2 plan-review learns the tier from the session, not a file: the tier the user names, else the tier this session started this plan's planner on (`plan-tasks` section 1, which passes `model` explicitly); otherwise unknown (spec: Tier source)
- D3 Unknown tier keeps `mid` (the "else" branch): a standalone `/plan-review` in a new session, a hand-written plan, or a legacy plan behaves exactly as today (spec: Tier source)
- D4 Never read `~/.claude/plan-tasks-planner.json` for this: it holds the saved default, not the tier of this plan (a tier named in the request wins over it, and it changes between plans) (spec: Tier source)
- D5 No new test: no test under `tests/` reads `skills/plan-review` and the change is prompt text; V1-V6 and V8 pin the text and V7 runs the suite (spec: Tests)
- D6 Measure with what exists: the `Planner:` line (advisor plan D5) already records plan-review Blocker/Major/Nit, and the report's Reviewer Status table already has a Tier column, so each run shows which tier the readiness lens used (spec: Measurement)

## Alternatives considered
- **Explicit argument (`/plan-review <plan> planner=<tier>`) passed by `plan-tasks` section 2:** rejected; a second file and a new argument syntax for a fact the same session already holds (it started the planner with that `model`). Revisit if Manual 1 shows the session loses the tier.
- **Read the tier from the spec's `Planner:` line:** rejected; the session writes it at close (`plan-tasks` section 5), after plan-review has run.
- **Infer it from the planner's `consult: yes` return line:** rejected as the primary source; it is a proxy for D3 (consult fires only for `cheap`/`mid`) and says nothing when the consult failed to start. The tier itself is in the same session.
- **Readiness on `strong` for every plan:** rejected; a `strong` planner's plan would pay 2x on the lens for a check on its own tier, and the advisor plan's Alternatives already rejected an extra strong check for strong planners.
- **Also move zoom-out to `strong`:** rejected; zoom-out runs only for wide changes and judges scope, while readiness is the lens that decides whether a worker can execute the plan; one lens keeps the cost delta to one subagent.
- **A second strong consult inside the planner, late:** rejected; it duplicates plan-review, which already reads the finished plan with fresh eyes.

## Non-goals
- Changing when plan-review runs (`plan-tasks` section 2 triggers) or forcing it for `cheap`/`mid` planner plans (Q2).
- Changing the comprehension or zoom-out tiers, round 2, the applier, or any lens prompt in `agents/`.
- Changing the recommended planner tier (advisor plan Q1).

## Risks
- After context compaction the session may not recall the planner tier; D3 then falls back to `mid` (today's behaviour, never worse). [UNVERIFIED] check: Manual 1.
- Cost: the readiness lens moves `mid` -> `strong` only after a `cheap`/`mid` planner; Opus 5.5 is 2x Sonnet 5.5 per input and output token (advisor spec R5), so that lens costs about 2x, roughly +$0.2-0.3 per review, which can absorb most of the ~$0.25 a `mid` + consult planner saves over a `strong` one (advisor spec Cost model). [UNVERIFIED] check: Manual 1 (spec: Cost note).
- The open legacy plan `plan-plan-review-slim` has spec checks V1 (SKILL.md equals its T1 block) and V3 (at most 1040 words) that will fail after this change (60 lines, about 1100 words in a dry run). Q1.
- If plan-review is skipped (`plan-review skipped: routine`), a `cheap`/`mid` planner plan gets no late strong check. Accepted (Q2).

## Task Table
| task | effort | model | owns | depends on | group | check |
|---|---|---|---|---|---|---|
| T1 Apply E1 and E2 to plan-review SKILL.md | low | cheap | Modify `skills/plan-review/SKILL.md` | - | A | V1-V8 |
| T2 Run verify_plan.py (the script, not a hand edit, sets Status) | low | cheap | Modify `docs/tasks/plan-plan-review-lens-tier.md`; Modify `docs/tasks/plan-plan-review-lens-tier.spec.md` | T1 | B | `python3 -I skills/plan-tasks/verify_plan.py docs/tasks/plan-plan-review-lens-tier.md` exits 0, or exits 1 listing only Todo boxes that cite no V id (Manual 1-2, for the person) |

## Checks
Needs `rg` on PATH and commit `ec5f040` (last change to `skills/plan-review/`) in local history (V4, V6 compare against it). V5's word cap is the dry-run count plus about 10 words.
```verify
V1: rg -qF '| strong if the planner tier is cheap or mid (the late strong check), else mid | medium | always |' skills/plan-review/SKILL.md
V2: rg -qF -- "- Planner tier: the tier the user names, else the tier this session started this plan's planner on" skills/plan-review/SKILL.md && rg -qF 'never read from `~/.claude/plan-tasks-planner.json`' skills/plan-review/SKILL.md
V3: rg -qF '| comprehension | [agents/comprehension.md](agents/comprehension.md) | cheap | low | always |' skills/plan-review/SKILL.md && rg -qF '| zoom-out | [agents/zoom-out.md](agents/zoom-out.md) | mid | medium |' skills/plan-review/SKILL.md
V4: test "$(git diff --numstat ec5f040 -- skills/plan-review/SKILL.md | cut -f1,2)" = "$(printf '2\t1')"
V5: test "$(wc -l < skills/plan-review/SKILL.md)" -le 60 && test "$(wc -w < skills/plan-review/SKILL.md)" -le 1110
V6: rg -qF 'mapped from the tier as in `plan-tasks`' skills/plan-review/SKILL.md && git diff --quiet ec5f040 -- skills/plan-review/agents
V7: python3 -m unittest discover -s tests
V8: test "$(git diff -U0 ec5f040 -- skills/plan-review/SKILL.md | rg '^-[^-]')" = "-| implementation readiness | [agents/implementation-readiness.md](agents/implementation-readiness.md) | mid | medium | always |"
```

## Rollback
Before commit: `git restore skills/plan-review/SKILL.md`. After: `git revert <sha>`. No script, test or setting changes. If verify_plan.py archived the plan (only after Manual 1-2 are ticked), `mv docs/tasks/archive/2026-12-plan-review-lens-tier.md docs/tasks/plan-plan-review-lens-tier.md` and the same for `.spec.md`.

## Open questions
- **Q1:** `plan-plan-review-slim` (open, Manual 1 pending) pins the exact SKILL.md text and a 1040-word cap. Close it before T1, or treat its V1/V3 as superseded by this plan? Default: superseded; T2's As built records it, and whoever closes `plan-review-slim` checks its V2 and V4-V8 only.
- **Q2:** Should `plan-tasks` section 2 always run plan-review when the planner was `cheap` or `mid`, so the late strong check never skips? Default: no; decide after Manual 1 of the advisor plan.

Spec: [plan-plan-review-lens-tier.spec.md](plan-plan-review-lens-tier.spec.md)
