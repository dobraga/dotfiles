# Plan: plan-tasks planner explores through cheap subagents, cheap/mid planners consult a strong one

Status: checks pass (V1, V2, V3, V4, V5, V6, V7, V8, owns) on 2026-12-03; validated by checks only, NOT tested live.

## Scope
- **Repo / branch:** dotfiles, `master`.
- **Touched:** `skills/plan-tasks/SKILL.md` only: section 1 (one sentence changed, two paragraphs added) and section 5 (one clause extended). Frontmatter, description, table rules and sections 2-4 unchanged.
- **Not touched:** `verify_plan.py`, `archive_plan.py` and their tests (no new logic: D1-D3 are prompt rules), `skills/plan-review/**`, `.claude/settings.json` (no `advisorModel`), `AGENTS.md`, hooks, the open plan `plan-plan-tasks-slim` (section 4/5 execution text, kept as is).
- **Result:** the strong planner stops holding file and web dumps (65.6k-204.9k tokens per run today, all at Opus prices); reading moves to Haiku/Sonnet subagents that return `path:line` findings. A person who picks a `cheap`/`mid` planner gets one bounded strong consult. Each plan records its planner cost and plan-review counts so the next choice rests on data. Estimated planner cost -20% (no research) to -40% (research-heavy) at equal quality [UNVERIFIED] (spec: Cost model; check: Manual 1).
- **Basis:** the advisor docs (Claude Code, API, blog), pricing, sub-agents docs, the three measured planner runs (spec: Research, Audit).
- **Terms:** AGY = the Gemini-based agent with its own tiers (Gemini Hydrogen/Argon/Neon, `skills/plan-tasks/SKILL.md` section 1); revu = the browser review tool; the gate = the revu approval step before execution (SKILL.md section 3); plan-review lenses = the reviewers in `skills/plan-review/agents/`; `opusplan` = the Claude Code model alias that plans on Opus and executes on Sonnet.

## Diagrams
```mermaid
sequenceDiagram
  participant S as Session (orchestrates)
  participant P as Planner (saved tier/effort)
  participant E as Explorers (cheap/low, Explore, parallel)
  participant W as Web researcher (mid/low)
  participant C as Strong consult (strong/high)
  S->>P: request + tier/effort
  par one narrow question each
    P->>E: files, path:line, lessons, past plans
    E-->>P: <=40 lines path:line: verbatim + answer
  and
    P->>W: sources to read
    W-->>P: Research rows (source, quote, use)
  end
  opt planner is cheap or mid
    P->>C: <=150-line brief: findings + candidate decisions/alternatives/risks/tiers
    C-->>P: <=300 words: objections, missed alternatives, wrong tiers
  end
  P-->>S: both paths + "explorers: n, consult: yes|no"
  Note over S: As built at close gets one Planner: line (tier, tokens, plan-review counts)
```

## Decisions
- D1 The planner gathers Context through `cheap`/`low` read-only subagents, one narrow question each, started in one step; each returns at most 40 lines of `path:line: <verbatim line>` plus a one-line answer. Claude Code passes `model` explicitly: built-in Explore otherwise runs on its parent's model (spec: Research R4, Cost model)
- D2 Web research goes to one `mid`/`low` subagent that returns Research rows; the planner reads a file itself only to confirm a fact a Decision rests on (spec: Audit A2)
- D3 A `cheap` or `mid` planner consults one `strong`/`high` subagent before Decisions with a brief of at most 150 lines and a 300-word answer; it records taken or rejected advice in the spec. A `strong`/`xstrong` planner does not: plan-review already gives the second read (spec: Research R1, R3; Audit A4)
- D4 Not the native advisor tool (`/advisor`, `advisorModel`, `--advisor`): it is session-wide, inherited by every subagent, has no call cap in Claude Code, re-reads the whole transcript uncached on each call, and does not exist on AGY (spec: Research R1-R2, R5; Cost model)
- D5 Measure: the planner reports `explorers: <n>, consult: <yes|no>`; the session writes one `Planner:` line (tier/effort, tokens, explorers, consult, plan-review Blocker/Major/Nit) in the spec's As built before the verify task runs; tokens = `subagent_tokens` in the planner's Agent completion notice (spec: Measurement)
- D6 Kept: the tier question and its `strong`/`high` recommendation, `~/.claude/plan-tasks-planner.json`, table rules, plan-review triggers, gate, execution, verify script (spec: Audit A5)

## Alternatives considered
- **B native: Sonnet planner + `/advisor opus`:** rejected; per-session not per-Agent-call (would also attach to every worker and reviewer), no `max_uses` in Claude Code, and each call re-reads a 100k-200k transcript at $4/MTok uncached: about $0.4-0.8 per call, so 2-3 calls cost more than the Opus planner it replaces (spec: Cost model).
- **B native via headless `claude -p --model sonnet --advisor opus`:** rejected; a headless run is a main session (no `agent_id`), so `.claude/hooks/revu-plan.sh:4` opens revu on its plan write, and the session loses the Agent completion token count.
- **B explicit as the new default (mid planner + strong consult):** deferred (Q1); Opus 5.5 is only 2x Sonnet 5.5 per token, so after D1 the extra saving is about 18% (spec: Cost model) and the quality risk unmeasured. D3 lets the person try it by picking `mid`.
- **C with a final strong check of Decisions/Risks for every plan:** rejected; a strong planner would review itself, and plan-review (zoom-out and readiness lenses) already reads Decisions and Risks after the planner.
- **A user-scope `Explore` agent with `model: haiku`:** rejected; it would silently cheapen plan-review and qa-roaster too, which use `Explore` with their own tiers. Passing `model` per call is local.
- **A `path:line` validator in `verify_plan.py`:** rejected; Context line numbers go stale once workers edit the files, so a verify-time check would fail on correct plans; plan-review readiness already opens cited files.

## Non-goals
- Enabling `advisorModel`/`/advisor` anywhere; changing the main session model (`opusplan`).
- Changing the recommended planner tier now (Q1 decides after Manual 1).
- plan-review, qa-roaster, execution workers, `verify_plan.py`, `archive_plan.py`, AGY tier names.

## Risks
- A Haiku explorer misreads or misnumbers a line. Mitigation: verbatim line text with each `path:line`, the planner confirms Decision-critical facts itself, plan-review opens cited files. [UNVERIFIED] check: Manual 1 counts plan-review findings about wrong citations.
- Fan-out adds overhead (each explorer has a fixed system prompt and tool list) and can exceed the saving on a tiny plan. [UNVERIFIED] check: Manual 1 compares planner+explorer tokens with the 65.6k no-research baseline.
- Explorer prompts over 100k tokens cost 5x on Haiku 5.5; narrow questions keep them small. [UNVERIFIED] check: Manual 1.
- The Agent completion token count may exclude nested explorers, under-reporting the planner cost. [UNVERIFIED] check: Manual 2.
- AGY `invoke_subagent` nesting and per-call tier are unknown; if absent, the AGY planner reads files itself as today. [UNVERIFIED] check: Manual 3.
- The skill grows 54 -> 58 lines, 1400 -> about 1600 words (about 230 tokens once per session). Accepted.

## Task Table
| task | effort | model | owns | depends on | group | check |
|---|---|---|---|---|---|---|
| T1 Apply the four SKILL.md edits from Target text | low | cheap | Modify `skills/plan-tasks/SKILL.md` | - | A | V1-V8 |
| T2 Verify and set Status | low | cheap | Modify `docs/tasks/plan-plan-tasks-advisor.md`; Modify `docs/tasks/plan-plan-tasks-advisor.spec.md` | T1 | B | `python3 -I skills/plan-tasks/verify_plan.py docs/tasks/plan-plan-tasks-advisor.md` exits 0, or exits 1 listing only Todo boxes that cite no V id (Manual 1-3, for the person) |

## Checks
Needs `rg` on PATH and commit `31a2e1e` in local history (V5, V6 compare against it).
```verify
V1: rg -qF 'subagent_type: "Explore"' skills/plan-tasks/SKILL.md
V2: rg -qF 'consults one `strong`/`high` subagent' skills/plan-tasks/SKILL.md
V3: rg -qF 'explorers: <n>, consult: <yes|no>' skills/plan-tasks/SKILL.md && rg -qF 'Planner: <tier>/<effort>, <tokens> tokens' skills/plan-tasks/SKILL.md
V4: test "$(wc -l < skills/plan-tasks/SKILL.md)" -le 60 && test "$(wc -w < skills/plan-tasks/SKILL.md)" -le 1650
V5: test "$(git show 31a2e1e:skills/plan-tasks/SKILL.md | sed -n 1,17p)" = "$(sed -n 1,17p skills/plan-tasks/SKILL.md)"
V6: test "$(git show 31a2e1e:skills/plan-tasks/SKILL.md | sed -n '/^The plan has one table/,/^## 5\./p')" = "$(sed -n '/^The plan has one table/,/^## 5\./p' skills/plan-tasks/SKILL.md)"
V7: ! rg -q advisorModel .claude/settings.json
V8: python3 -m unittest discover -s tests
```

## Rollback
Before commit: `git restore skills/plan-tasks/SKILL.md`. After: `git revert <sha>`. No settings, scripts or tests change. T2 archives nothing while Manual 1-3 are open; verify_plan.py moves plan and spec after the person ticks them (rollback then: `mv` the two archive files back to `docs/tasks/`).

## Open questions
- **Q1:** After Manual 1 (3 plans), should the recommended planner default move from `strong/high` to `mid/high` + consult? Default: only if a `mid` + consult run costs at least 15% less than a `strong` run with explorers (the model predicts about 18%) and its plan-review Blocker+Major count is not higher (baseline: 7 and 10 fixed Majors in PTI and APT).
- **Q2:** Should plan-review's applier and the escalation path also use explorers? Default: no, out of scope until Manual 1 shows the pattern holds.

Spec: [plan-plan-tasks-advisor.spec.md](plan-plan-tasks-advisor.spec.md)
