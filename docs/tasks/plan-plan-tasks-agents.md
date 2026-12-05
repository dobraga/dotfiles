# Plan: plan-tasks roles as prompt files, a Roles table, explorer follow-ups and a two-level consult

Status: checks pass (V1, V2, V3, V4, V5, V6, V7, V8, V9, owns) on 2026-12-03; validated by checks only, NOT tested live.

## Scope
- **Repo / branch:** dotfiles, `master` (HEAD `b1f871d`).
- **Touched:** `skills/plan-tasks/SKILL.md` section 1 (line 18 rewritten, the explorer and consult paragraphs at lines 20-22 replaced by a Roles table) and one clause of section 5; new `skills/plan-tasks/agents/{planner,explorer,researcher,consultant}.md`; this plan's spec (T1 records a probe line).
- **Not touched:** frontmatter, lines 1-17, `The plan has one table` to `## 5.`, `verify_plan.py`, `archive_plan.py`, `tests/`, `skills/plan-review/**`, settings.
- **Result:** the planner works as an orchestrator: cheap explorers fetch facts and answer up to 2 follow-ups each by SendMessage; a `cheap`/`mid` planner asks consultant 1 (`mid`/`high`), which can escalate once to consultant 2 (`strong`/`high`); every role states objective, output, boundaries, limits, who it may ask and when it escalates, once, in its own file.
- **Terms:** AGY = the Gemini-based agent (tiers in SKILL.md section 1); revu = the browser review tool; the gate = the revu approval step (SKILL.md section 3); advisor plan = `docs/tasks/plan-plan-tasks-advisor.md` + `.spec.md` (research R1-R6, Cost model, Measurement, Q1 default tier); lens-tier plan = `docs/tasks/plan-plan-review-lens-tier.md` + `.spec.md` (readiness lens on `strong` after a `cheap`/`mid` planner); depth = subagent layers below the session (limit 3, advisor R4); SendMessage = the harness tool that sends a message to a started agent by name and keeps its context (deferred: load it with ToolSearch `select:SendMessage` before calling); `subagent_tokens` = the field in the usage block of an Agent completion notice (the notice the session receives when an Agent call finishes); verify_plan.py = `skills/plan-tasks/verify_plan.py <plan>`: runs every V check, ticks the Todo boxes whose cited checks passed, sets Status and archives plan and spec (exit 0 = archived, 1 = only boxes for the person still open, 2 = legacy plan, 3 = a check failed and nothing was written); plan-review = `skills/plan-review/SKILL.md`: fresh read-only reviewers that read the plan after the planner and report Blocker/Major/Nit findings.

## Diagrams
```mermaid
sequenceDiagram
  participant S as Session
  participant P as Planner (saved tier)
  participant E as Explorers / researcher (cheap or mid, low)
  participant C1 as Consultant 1 (mid/high)
  participant C2 as Consultant 2 (strong/high)
  S->>P: agents/planner.md + request
  P->>E: one narrow brief each (<=6 explorers, 1 researcher)
  E-->>P: <=40 path:line lines + answer, or blocked: reason
  P->>E: SendMessage follow-up (<=2 per agent)
  opt planner is cheap or mid
    P->>C1: brief <=150 lines, Level: 1 (before Decisions)
    C1->>E: fact it lacks (<=2 calls), or needs: lines
    C1-->>P: <=300 words + escalate: none|reason
    opt escalate: reason
      P->>C2: brief + C1 answer <=200 lines, Level: 2
      C2-->>P: <=300 words + unresolved: none|what is missing
    end
    P->>C1: one follow-up before returning (changed Decision, close call)
  end
  P-->>S: 2 paths + explorers/follow-ups/consult line
```

## Decisions
- D1 A Roles table (`role | summary | model tier | effort | prompt file | may ask | escalation | when it runs`) replaces the two prose paragraphs; one row each for planner, explorer, researcher, consultant 1, consultant 2 (spec: E2)
- D2 Four prompt files, each with Objective, Input, Output, Boundaries, Limits, May ask, Escalation; consultant 2 is `Level: 2` in the consultant brief, not a fifth file (spec: Rationale)
- D3 The planner gets `agents/planner.md`: its orchestration rules leave SKILL.md (word cap) and the session starts it with a fixed prompt (spec: E1, Rationale)
- D4 Follow-ups go by SendMessage to the named explorer or researcher, at most 2 each; caps 6 explorers and 1 researcher per planner, 2 subagent calls per consultant (spec: Rationale)
- D5 Escalation up: explorer/researcher reply `blocked: <reason>`; a cheap/mid planner asks consultant 1 before Decisions plus one follow-up before returning; consultant 1 ends `escalate: none|<reason>` under three named conditions; consultant 2 never escalates, `unresolved:` becomes an Open question (spec: Escalation)
- D6 Delegation down: planner and consultants ask explorers/researcher for facts with the same brief and output caps; only the planner starts consultants, so depth stays 3; a consultant that cannot nest writes `needs:` lines (spec: Delegation)
- D7 A consult that fails or is empty is not retried: `consult: failed`, an `[UNVERIFIED]` tag in the spec Context, which already triggers plan-review (spec: Escalation)
- D8 Return line `explorers: <n>, follow-ups: <n>, consult: <0|1|2|failed>`, same fields in the `Planner:` line; nothing parses either (spec: Repo evidence C9, Measurement)
- D9 No subagent tool: the planner returns `questions:`, the session runs them and answers by SendMessage (spec: Fallback)
- D10 T1 probes nesting and SendMessage from a planner-like subagent before any edit and gates T2 (spec: Probe)
- D11 Kept: tier question and `strong`/`high` recommendation (until advisor Manual 1), no `/advisor`, plan-review unchanged, strong/xstrong planners do not consult (spec: Cost note)

## Alternatives considered
- **A fifth file `consultant-2.md`:** rejected; same objective and output, only the input and last line differ, and a copy would state the rules twice.
- **Consultant 1 starts consultant 2:** rejected; depth 4 is over the limit, so consultant 2 could not start explorers, and the planner would not count it.
- **One `strong` consult as today (advisor D3):** kept as the comparison arm; two levels cost less only when escalation is rare (spec: Cost note).
- **A new explorer per question:** rejected; it re-reads the same files, a follow-up keeps them.
- **Table plus the old paragraphs:** rejected; SKILL.md would pass 1650 words (dry run 1803).
- **The probe as a V check via headless `claude -p`:** rejected; that is a main session (depth 0, not a planner), costs tokens on every verify run and is not deterministic.

## Non-goals
- Changing the recommended planner tier, plan-review, verify/archive scripts, tests, AGY tier names, or how workers run.

## Risks
- Nested Agent and SendMessage inside a planner are seen in the tool list, not exercised. [UNVERIFIED] check: T1 (V1), Manual 1.
- More roles add fixed per-subagent overhead; a `general-purpose` consultant also loads CLAUDE.md and AGENTS.md. [UNVERIFIED] check: Manual 2.
- Escalation condition (b) (public interface) fires on most skill plans, so consultant 2 runs often and the mid route costs more than a strong planner. [UNVERIFIED] check: Manual 2, Q3.
- A `mid` consultant 1 judging a `mid` planner adds less than a `strong` one. [ACK] Manual 2 compares Blocker+Major.
- Consultants run as `general-purpose` (Edit/Write available); read-only by prompt only. [ACK] check: `git status` before the gate shows any stray edit.
- SKILL.md ends at 1649 words against a 1700-word cap (V6): later edits have about 50 words of room.
- Advisor plan V1-V4 fail after T2 (Q1).
- The researcher as `Explore` may lack web tools; it then replies `blocked: no web tool` and the planner restarts it as `general-purpose`. [UNVERIFIED] check: Manual 2.

## Task Table
| task | effort | model | owns | depends on | group | check |
|---|---|---|---|---|---|---|
| T1 Probe nested Agent and SendMessage, record Probe line | low | cheap | Modify `docs/tasks/plan-plan-tasks-agents.spec.md` | - | A | V1 |
| T2 Apply SKILL.md edits E1-E3, create four role files | low | cheap | Modify `skills/plan-tasks/SKILL.md`; Create `skills/plan-tasks/agents/planner.md`; Create `skills/plan-tasks/agents/explorer.md`; Create `skills/plan-tasks/agents/researcher.md`; Create `skills/plan-tasks/agents/consultant.md` | T1 | B | V2-V9 |
| T3 Run verify_plan.py (the script, not a hand edit, sets Status) | low | cheap | Modify `docs/tasks/plan-plan-tasks-agents.md`; Modify `docs/tasks/plan-plan-tasks-agents.spec.md` | T2 | C | `python3 -I skills/plan-tasks/verify_plan.py docs/tasks/plan-plan-tasks-agents.md` exits 0, or 1 listing only the Manual boxes |

## Checks
Needs `rg` on PATH and commits `fb3a94b`, `b1f871d` in local history (V7, V8). Dry run on a scratch clone: V1-V9 pass after T1-T2 (verify_plan.py exit 1, only Manual 1-2 open); V2-V6, V8 fail on `HEAD`.
```verify
V1: rg -q '^Probe: nest yes, message yes, nest2 yes$' docs/tasks/plan-plan-tasks-agents.spec.md
V2: rg -qF '| role | summary | model tier | effort | prompt file | may ask | escalation | when it runs |' skills/plan-tasks/SKILL.md && rg -q '^\| planner \|[^|]+\| saved \| saved \| \[agents/planner\.md\]' skills/plan-tasks/SKILL.md && rg -q '^\| explorer \|[^|]+\| cheap \| low \| \[agents/explorer\.md\]' skills/plan-tasks/SKILL.md && rg -q '^\| researcher \|[^|]+\| mid \| low \| \[agents/researcher\.md\]' skills/plan-tasks/SKILL.md && rg -q '^\| consultant 1 \|[^|]+\| mid \| high \| \[agents/consultant\.md\]' skills/plan-tasks/SKILL.md && rg -q '^\| consultant 2 \|[^|]+\| strong \| high \| \[agents/consultant\.md\]' skills/plan-tasks/SKILL.md
V3: for f in planner explorer researcher consultant; do rg -q '^## Escalation$' "skills/plan-tasks/agents/$f.md" || exit 1; done && rg -qF 'blocked: <reason>' skills/plan-tasks/agents/explorer.md && rg -qF 'blocked: <reason>' skills/plan-tasks/agents/researcher.md && rg -qF 'escalate: <reason>' skills/plan-tasks/agents/consultant.md && rg -qF 'Level 2: never escalate' skills/plan-tasks/agents/consultant.md && rg -qF 'unresolved: <what is missing>' skills/plan-tasks/agents/consultant.md && rg -qF 'before writing Decisions' skills/plan-tasks/agents/planner.md && rg -qF 'consult: failed' skills/plan-tasks/agents/planner.md && test "$(rg -c 'escalate: <reason>|blocked: <reason>|unresolved: <what is missing>|before Decisions' skills/plan-tasks/SKILL.md)" -ge 5
V4: for f in planner explorer researcher consultant; do rg -q '^## May ask$' "skills/plan-tasks/agents/$f.md" || exit 1; done && rg -qF 'You ask nobody' skills/plan-tasks/agents/explorer.md && rg -qF 'You ask nobody' skills/plan-tasks/agents/researcher.md && rg -qF 'needs: <question>' skills/plan-tasks/agents/consultant.md && rg -qF 'Never start another consultant' skills/plan-tasks/agents/consultant.md && rg -qF 'Only the planner starts consultants' skills/plan-tasks/SKILL.md && rg -q '^\| consultant 2 \|.*\| explorer, researcher \|' skills/plan-tasks/SKILL.md
V5: rg -qF 'explorers: <n>, follow-ups: <n>, consult: <0|1|2|failed>' skills/plan-tasks/SKILL.md && rg -qF 'explorers: <n>, follow-ups: <n>, consult: <0|1|2|failed>' skills/plan-tasks/agents/planner.md && rg -qF 'Planner: <tier>/<effort>, <tokens> tokens, explorers <n>, follow-ups <n>, consult <0|1|2|failed>, plan-review' skills/plan-tasks/SKILL.md && ! rg -qF 'consult: <yes|no>' skills/plan-tasks/SKILL.md
V6: ! rg -qF 'The planner gathers Context through' skills/plan-tasks/SKILL.md && ! rg -qF 'consults one `strong`/`high` subagent' skills/plan-tasks/SKILL.md && test "$(wc -w < skills/plan-tasks/SKILL.md)" -le 1700 && test "$(wc -l < skills/plan-tasks/SKILL.md)" -le 66 && for f in planner explorer researcher consultant; do test "$(wc -l < "skills/plan-tasks/agents/$f.md")" -le 40 || exit 1; done
V7: test "$(git show fb3a94b:skills/plan-tasks/SKILL.md | sed -n 1,17p)" = "$(sed -n 1,17p skills/plan-tasks/SKILL.md)" && test "$(git show fb3a94b:skills/plan-tasks/SKILL.md | sed -n '/^The plan has one table/,$p')" = "$(sed -n '/^The plan has one table/,$p' skills/plan-tasks/SKILL.md | sed 's/explorers <n>, follow-ups <n>, consult <0|1|2|failed>/explorers <n>, consult <yes|no>/')"
V8: git diff --quiet b1f871d -- skills/plan-review skills/plan-tasks/verify_plan.py skills/plan-tasks/archive_plan.py tests && ! rg -q advisorModel .claude/settings.json && test "$(ls skills/plan-tasks/agents | sort | tr '\n' ' ')" = "consultant.md explorer.md planner.md researcher.md "
V9: python3 -m unittest discover -s tests
```

## Rollback
Before commit: `git restore skills/plan-tasks/SKILL.md && rm -r skills/plan-tasks/agents`. After: `git revert <sha>`. If verify_plan.py archived the plan (only after Manual 1-2 are ticked), `mv` `docs/tasks/archive/YYYY-MM-plan-tasks-agents.md` and its `.spec.md` back to `docs/tasks/plan-plan-tasks-agents[.spec].md`.

## Open questions
- **Q1:** Advisor plan V1-V4 pin the old paragraphs, return line and a 60-line cap. Default: superseded by this plan; T3's As built records it; whoever closes the advisor plan runs its V5-V8 only.
- **Q2:** If T1 records any `no` (nest, message or nest2): stop; the person decides (re-plan, or accept `nest2 no` with consultants using `needs:`, which changes V1 through a new revu round). Default: stop.
- **Q3:** Is escalation condition (b) too broad? Default: keep; narrow it if Manual 2 shows `consult 2` on 2 of 3 plans.
- **M1:** Keep the two-level consult as requested, or ship consultant 1 + a single strong consult first? Default: keep (user's design); Manual 2 compares cost and Blocker+Major.
- **M2:** Should consultants start explorers themselves (as requested), or only list `needs:` for the planner to fetch? Default: as requested; fall back to `needs:` if the T1 nest2 probe fails.
- **M3:** Ship everything in one plan (T1 probe gates it) or split: Roles table + prompt files now, follow-ups/escalation after the advisor Manual 1 data? Default: one plan.
- **M4:** Close the advisor plan before T2 (tick its Manual 1-3 or mark them superseded), or fold this plan into it? Default: superseded (Q1), recorded in As built.

Spec: [plan-plan-tasks-agents.spec.md](plan-plan-tasks-agents.spec.md)
