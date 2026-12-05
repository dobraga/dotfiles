# Plan: consultant ladder on one model (strong/medium, then strong/high)

Status: checks pass (V1, V2, V3, V4, V5, owns) on 2026-12-05; validated by checks only, NOT tested live.

## Scope
- **Repo / branch:** dotfiles, `master`; no commit (the person commits).
- **Goal:** the planner's consultant ladder changes from a tier ladder (consultant 1 = mid/high, consultant 2 = strong/high) to an effort ladder on one model (consultant 1 = strong/medium, consultant 2 = strong/high). Who consults (only a cheap or mid planner), the start and follow-up caps, `escalate:`, `unresolved:` and the `consult:` line stay as they are.
- **Touched (2 production files):** `skills/plan-tasks/agents/planner.md:20` (Roles row of consultant 1: `mid | high` to `strong | medium`), behaviour change: yes; `skills/plan-tasks/agents/consultant.md:3` (level labels name tier and effort), behaviour change: no (label only: the tier and effort come from the planner's Roles row).
- **Not touched:** plan-tasks `SKILL.md`, plan-review `SKILL.md` and lens files, `docs/tasks/lessons.md`, `tests/`, `verify_plan.py`, `skills/plan-tasks/evals/planner-bench/` (read-only, never committed): none states a consultant tier or effort (spec: Where the ladder is stated).
- **Prerequisites:** HEAD `0521302`; `git status --short` (2026-12-05): `skills/plan-tasks/agents/planner.md` is ` M` with the applied, uncommitted `plan-skills-slim-tokens` edits (this plan edits on top of them; `skills/plan-tasks/SKILL.md` and `skills/plan-review/agents/comprehension.md` are also ` M` from that plan, not owned here), `skills/plan-tasks/agents/consultant.md` is clean, this plan and its spec are untracked. Tools: `python3` (3.14.3), `git`, `rg` (15.1.0), `bash`, `wc`. The hard benchmark pin `~/.cache/planner-bench-hard/inputs.sha256` hashes `skills/plan-tasks/agents/*.md` and already fails (7 FAILED, `sha256sum -c`, 2026-12-05); this plan adds `consultant.md` to the failures: rebuild it after T1 and before the next hard benchmark run (Manual 1, run by the person, no task owns it; removing the leftover reply dirs under `${TMPDIR:-/tmp}/plan-tasks` is part of that step; accepted by the person on 2026-12-05, see As built of plan-skills-slim-tokens). Open plans whose checks or owns name an owned path, every check of every open plan run before and after this edit in a copy of the working tree (2026-12-05, spec: Open plans): no result changes. `plan-skills-slim-tokens` `V1` (word caps) and `V3` (pins `| consultant 2 | strong | high |`) still pass; `plan-plan-tasks-analyst` `V5`, `V7` and `plan-plan-review-feedback` `V7` keep their results; `plan-plan-tasks-agents` `V2`-`V4` (consultant rows pinned in SKILL.md) and `plan-planner-benchmark` `V4` (sha256 of `planner.md`) already fail.

## Diagrams
```mermaid
sequenceDiagram
  participant P as planner (cheap or mid only)
  participant C1 as consultant 1 (strong/medium)
  participant C2 as consultant 2 (strong/high)
  P->>C1: brief, Level: 1 (after Context, before Decisions)
  C1-->>P: points + escalate: none | escalate: reason
  alt escalate: reason
    P->>C2: same brief + C1 answer, Level: 2
    C2-->>P: points + unresolved: none | what is missing
  end
  P-->>P: consult: 1 or 2 (highest level that answered)
```

## Decisions
- D1 Consultant 1 runs on `strong` at `medium` effort: the Roles row `planner.md:20` becomes `| consultant 1 | strong | medium | ... |`; the planner passes `model` and `effort` from that row (`planner.md:24`) (spec: Target text)
- D2 Consultant 2 stays `strong`/`high` (`planner.md:21`, `:39`); escalation triggers, start caps, follow-up rule and the `consult: <0|1|2|failed>` line keep their text; `1`/`2` now mean strong/medium and strong/high (spec: Unchanged rules)
- D3 `consultant.md:3` names both tier and effort per level, so the consultant's own label matches the Roles table (spec: Target text)
- D4 Who consults stays: only a `cheap` or `mid` planner (`planner.md:34`); plan-review's readiness lens rule (`skills/plan-review/SKILL.md:26`) keys on the planner tier, not the consultant, and stays (spec: Unchanged rules)
- D5 Word caps of `plan-skills-slim-tokens` `V1` hold without moving text: the row swap is word-neutral (planner.md 1687, SKILL.md 982 untouched); consultant.md goes 457 to 461 and has no cap (spec: Word budget)
- D6 Cost and quality are not measured in this repo for the consultant role: every cost or quality claim is `[UNVERIFIED]` with its check, and the benchmark cannot separate consultant cost as it stands (spec: Cost and quality)

## Alternatives considered
- A consultant 0 (a cheaper first level before strong/medium): rejected, it adds a third level, start cap and `consult:` value, it would rarely run (the saved planner default `strong/high` consults nobody), and no measurement shows a need.
- Keep the tier ladder (mid/high, then strong/high): rejected, the person asked for one model with an effort ladder; no consultant-level evidence favours mid/high (the only proxy, planner arms a2 vs a3, is in the spec).
- Move Roles text into `consultant.md` to save planner.md words: rejected, not needed (the swap adds 0 words to planner.md).

## Non-goals
- No change to who consults, the caps, the `consult:` format, plan-review lens tiers, the benchmark files or `docs/tasks/lessons.md` (a design choice, not a correction).

## Risks
- Both levels now run the same model, so consultant 2 reviews consultant 1's answer with correlated blind spots; the tier ladder gave a second model's view. [ACK] (the person's choice); test: Open question 1.
- Past `consult: 1` values (`skills/plan-tasks/evals/planner-bench/results.md:40-42`, archived As built lines) meant mid/high; comparisons across this change are not like for like.

## Task Table
| task | effort | model | owns | depends on | group | check |
|---|---|---|---|---|---|---|
| T1 Apply the effort-ladder text to planner and consultant files | low | cheap | Modify `skills/plan-tasks/agents/planner.md`; Modify `skills/plan-tasks/agents/consultant.md` | - | A | V1, V2, V3, V4, V5 |
| T2 Verify and close: run verify_plan.py | low | cheap | Modify `docs/tasks/plan-consultant-effort-ladder.md`; Modify `docs/tasks/plan-consultant-effort-ladder.spec.md` | T1 | B | `python3 -I skills/plan-tasks/verify_plan.py docs/tasks/plan-consultant-effort-ladder.md` exits 0 or 1 (run by the session; read-only except the plan, its spec and their archive/ paths) |

## Checks
V4 holds only while the uncommitted `plan-skills-slim-tokens` edits stay in the working tree; once they are committed, recompute the numstat.

```verify
V1: p=skills/plan-tasks/agents/planner.md; rg -qxF '| consultant 1 | strong | medium | [consultant.md](consultant.md), `Level: 1` |' $p && rg -qxF '| consultant 2 | strong | high | [consultant.md](consultant.md), `Level: 2` |' $p && ! rg -q 'consultant 1 \| mid' $p && rg -qF 'start consultant 2 once (`strong`/`high`, first line `Level: 2`)' $p
V2: c=skills/plan-tasks/agents/consultant.md; rg -qF '`Level: 1` (tier `strong`, effort `medium`) or `Level: 2` (tier `strong`, effort `high`, after level 1 escalated)' $c && ! rg -qF 'tier `mid`' $c && test "$(git diff --numstat 0521302 -- $c | cut -f1-2)" = "$(printf '1\t1')"
V3: test "$(wc -w < skills/plan-tasks/SKILL.md)" -le 1000 && test "$(wc -w < skills/plan-tasks/agents/planner.md)" -le 1700
V4: test "$(git diff --numstat 0521302 -- skills/plan-tasks/agents/planner.md | cut -f1-2)" = "$(printf '34\t11')"
V5: python3 -m unittest discover -s tests
```

## Rollback
- `git checkout 0521302 -- skills/plan-tasks/agents/consultant.md`; in `planner.md` put the Old row of spec Target text back by hand (never `git checkout` it: that drops the uncommitted `plan-skills-slim-tokens` edits). Then rebuild the hard pin again (Manual 1).

## Open questions
- Q1 Measure the change (per-agent cost and a quality score for consultant runs, which needs a `bench_run.py` change, then rerun the mid-planner arms a3 and a4)? Default: no; a separate plan if the person wants numbers (the benchmark dir is read-only here).
- Q2 Should a `strong` planner below `high` effort now consult strong/high? Default: no, unchanged (`planner.md:34`; plan-review gives it the second read).

Spec: [plan-consultant-effort-ladder.spec.md](plan-consultant-effort-ladder.spec.md)
