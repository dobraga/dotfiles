# Spec: plan-review runs the implementation-readiness lens on strong after a cheap or mid planner

Plan: [plan-plan-review-lens-tier.md](plan-plan-review-lens-tier.md)

Line numbers read on 2026-12-03 at `HEAD` `31a2e1e` with the working tree of the open advisor plan (`skills/plan-tasks/SKILL.md` modified, uncommitted). `skills/plan-review/SKILL.md`: 59 lines / 1040 words (`wc -l -w`), last changed in `ec5f040`, clean against it. `python3 -m unittest discover -s tests` -> `Ran 213 tests`, `OK`.

## Context

| id | Where | Finding | Used in |
|---|---|---|---|
| C1 | `skills/plan-review/SKILL.md:11-16` | Inputs: plan path, spec path, repo root, skill dir, report path. No planner tier. | E1, D2 |
| C2 | `skills/plan-review/SKILL.md:25` | `\| implementation readiness \| [agents/implementation-readiness.md](agents/implementation-readiness.md) \| mid \| medium \| always \|` | E2, D1 |
| C3 | `skills/plan-review/SKILL.md:28` | "plus `model` and `effort` mapped from the tier as in `plan-tasks`": `strong` maps to Opus (Claude Code) or Gemini Neon (AGY's `strong` tier, `plan-tasks` section 1) with no further edit. The phrase is pinned by other plans' checks (`docs/tasks/plan-plan-tasks-slim.spec.md:600`). | V6 |
| C4 | `skills/plan-review/SKILL.md:38` | Reviewer Status is `\| Lens \| Status \| Tier \|`: the report already records which tier each lens ran on. | D6 |
| C5 | `skills/plan-review/SKILL.md:44` | "The session that ran the review (it holds the user's context)": plan-review runs in the orchestrating session, not a subagent. | D2 |
| C6 | `skills/plan-tasks/SKILL.md:16` | Tier and effort saved in `~/.claude/plan-tasks-planner.json`; "A tier or effort named in the request wins"; "Write every new choice to the file". The file is the default, not this plan's tier (today `{"model": "strong", "effort": "high"}`). | D4 |
| C7 | `skills/plan-tasks/SKILL.md:18` | The session starts the planner "(pass `model` and `effort` explicitly; the session only orchestrates ...)", and the planner returns `explorers: <n>, consult: <yes\|no>`. | D2, Alternatives |
| C8 | `skills/plan-tasks/SKILL.md:22` | "A `cheap` or `mid` planner, before writing Decisions, consults one `strong`/`high` subagent": the early strong checkpoint. | D1 |
| C9 | `skills/plan-tasks/SKILL.md:46` | Section 2: "the orchestrating session runs `/plan-review <plan path>`" under its triggers, else `plan-review skipped: routine`. | D2, Q2 |
| C10 | `skills/plan-tasks/SKILL.md:58` | The `Planner:` line (`... plan-review <blockers>/<majors>/<nits> or skipped`) is written before the verify task, after plan-review. | D6, Alternatives |
| C11 | `docs/tasks/plan-plan-tasks-advisor.spec.md:14` (R1) | Claude Code advisor docs: the model calls the advisor "before committing to an approach, on a recurring error, before declaring done". | Rationale |
| C12 | `docs/tasks/plan-plan-tasks-advisor.spec.md:18` (R5) | Opus 5.5 $4 input / $20 output per MTok; Sonnet 5.5 $2 / $10: a 2x ratio on input, output and cache prices. | Cost note |
| C13 | `docs/tasks/plan-plan-tasks-advisor.spec.md:39,42` | Cost model: Opus planner + explorers ~$1.36; Sonnet planner + explorers + one Opus consult ~$1.11 (about $0.25 less). [UNVERIFIED] there (Manual 1 of that plan). | Cost note |
| C14 | `docs/tasks/plan-plan-tasks-advisor.md:42` (D5), `docs/tasks/plan-plan-tasks-advisor.spec.md:46-50` | Measurement: the `Planner:` line per plan; Q1 compares `mid` + consult runs with `strong` runs by plan-review Blocker+Major. | Measurement |
| C15 | `docs/tasks/plan-plan-review-slim.spec.md:169,171` | Open legacy plan: V1 "T1 block is the file" (exact equality) and V3 "at most 60 and ... at most 1040" words. Both fail after E1/E2. | Q1, Risks |
| C16 | `rg -l plan-review tests/` | No output: no test reads `skills/plan-review`. `skills/plan-review/evals/triggers.jsonl` is gitignored and covers the description, which does not change. | D5 |

### Rationale
The advisor docs (C11) describe a strong consult at two points: before committing to an approach (early) and before declaring done (late). For a `cheap`/`mid` planner, the early point is the consult (C8); the late point is plan-review, which reads the finished plan with no conversation. Making its readiness lens `strong` gives the weaker planner a strong late check without a second consult in the planner. "Early and late checkpoints" is our reading of C11, not a quoted recommendation [ACK] (accepted; Manual 1 measures whether it pays).

### Tier source
Options weighed: (a) the session's own knowledge (C5, C7: the same session started the planner with an explicit `model`); (b) an explicit argument from `plan-tasks` section 2; (c) the `Planner:` line (C10: written too late); (d) `~/.claude/plan-tasks-planner.json` (C6: a default, overridden by a tier named in the request, and changed by later plans); (e) the planner's `consult: yes` (a proxy). Chosen: (a), with a tier the user names taking precedence, and "unknown" otherwise. Unknown falls into the "else mid" branch of the table cell, so every path the session cannot vouch for behaves as today.

### Cost note [UNVERIFIED] (check: Manual 1)
One lens moves `mid` -> `strong`, and only after a `cheap`/`mid` planner. Per token Opus 5.5 is 2x Sonnet 5.5 (C12), effort unchanged. Assumption (not measured): a readiness run has about 60k fresh input tokens, about 0.6M cached input tokens (about 20 turns averaging 30k) and 5k output tokens. Priced at Sonnet 5.5 (C12) with cached input at 10% of the input price [UNVERIFIED]: 60k x $2/MTok = $0.12, 0.6M x $0.20/MTok = $0.12, 5k x $10/MTok = $0.05, about $0.29; on Opus about $0.58: about +$0.29 per review. That is about the whole saving C13 predicts for `mid` + consult over `strong`, so advisor plan Q1 must count it in the `mid` run's cost.

### Measurement
No new field. The `Planner:` line (C10, C14) already holds plan-review Blocker/Major/Nit, and the report's Reviewer Status (C4) shows `strong` or `mid` for readiness. For advisor plan Q1: compare a `mid` + consult run (readiness `strong`) with `strong` runs (readiness `mid`) on Blocker+Major, and add the readiness lens's `subagent_tokens` x tier price to the `mid` run's cost.

## Target text
T1 applies two edits to `skills/plan-review/SKILL.md` with the Edit tool; text inside each block is exact (fence lines excluded). Dry run on a scratch copy (2026-12-03): 60 lines, about 1100 words, `numstat` `2 1`, V1 and V2 pass on the copy and V1 fails on `HEAD`.

### E1: insert a new line after line 16 (the `- Report path:` line), before the blank line 17
```text
- Planner tier: the tier the user names, else the tier this session started this plan's planner on (`plan-tasks` section 1: the `model` passed to the planner's Agent call, if that call is still in this conversation); otherwise unknown (never read from `~/.claude/plan-tasks-planner.json`).
```

### E2: line 25, replace the whole line
Old:
```text
| implementation readiness | [agents/implementation-readiness.md](agents/implementation-readiness.md) | mid | medium | always |
```
New:
```text
| implementation readiness | [agents/implementation-readiness.md](agents/implementation-readiness.md) | strong if the planner tier is cheap or mid (the late strong check), else mid | medium | always |
```

## Task detail
- **T1 (cheap/low):** apply E1 and E2 exactly; touch nothing else in the file (V3, V4) and no other file. Run V1-V8 last and return their output.
- **T2 (cheap/low, run by the session):** before the script, the session writes under `## As built` here: the `Planner:` line for this plan, and one line "plan-review-slim V1/V3 superseded by this plan" (Q1 default) unless the person chose otherwise. It never edits the plan file. `python3 -I skills/plan-tasks/verify_plan.py docs/tasks/plan-plan-review-lens-tier.md` is the only writer of Status and of the archive move. Exit 3: back to T1. Exit 1: only Manual boxes are open; re-run after the person ticks them.

## Tests
- **T1:** n/a for new tests: prompt text only, no code path changes, and no test reads `skills/plan-review` (C16); a test that greps SKILL.md would only duplicate V1-V3 and pin wording. Runs V7 (213 tests today) as the regression check. Edge cases are covered by checks: V3 (other rows unchanged), V4 + V8 (exactly 2 lines added and 1 removed against `ec5f040`, the removed one being the readiness row), V6 (agents untouched, cross-reference phrase kept).
- **T2:** n/a: runs the existing `verify_plan.py`.

## Manual steps
1. **Manual 1 (next plan with a `cheap` or `mid` planner that triggers plan-review):** open the report; Reviewer Status must show readiness `strong`. Record in this spec's As built the readiness reviewer's `subagent_tokens` (the usage block of its completion notice, shown when the Agent call finishes) and its Blocker/Major count; compare with the Cost note. On the next `strong` planner run, readiness must show `mid`.
2. **Manual 2 (unknown tier):** in a new session, run `/plan-review` on any open plan without naming a tier; Reviewer Status must show readiness `mid`.

## Todo
- [x] T1 E1 and E2 applied, other text unchanged (V1, V2, V3, V4, V5, V6, V7, V8)
- [ ] Manual 1: readiness runs `strong` after a `cheap`/`mid` planner and `mid` after a `strong` one; cost recorded
- [ ] Manual 2: unknown tier keeps readiness on `mid`

## As built

## Baseline
```text
31a2e1edd82367acabee44c17eb732a20188a780
 M .claude/settings.json
 M skills/plan-tasks/SKILL.md
?? .claude/hooks/notify.log.2026-12-01
?? .claude/hooks/perm-probe.py
?? docs/tasks/plan-plan-review-lens-tier.md
?? docs/tasks/plan-plan-review-lens-tier.spec.md
?? docs/tasks/plan-plan-tasks-advisor.md
?? docs/tasks/plan-plan-tasks-advisor.spec.md
?? skills/.agent-usage.json
```

Planner: strong/high, 80064 tokens, explorers 0, consult no, plan-review 0/8/3 (round 2 left 1 Major + 1 Nit open at the gate: Cost note used a 10% cache price, the cited Sonnet 5.5 cache price is $0.10/MTok so the delta is about +$0.23 not +$0.29; Rollback hard-codes the 2026-12 archive prefix, archive_plan.py uses the month of the move)

T1 ran on cheap/low (Haiku); V1-V8 passed. No escalations.

plan-review-slim V1/V3 superseded by this plan (Q1 default).
