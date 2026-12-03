# Spec: plan-tasks planner explores through cheap subagents, cheap/mid planners consult a strong one

Plan: [plan-plan-tasks-advisor.md](plan-plan-tasks-advisor.md)

Terms: **planner** = the subagent `plan-tasks` section 1 starts to write the plan and spec; **explorer** = a `cheap`/`low` read-only subagent the planner starts for one narrow question; **consult** = the one `strong`/`high` subagent a `cheap`/`mid` planner asks before Decisions (the explicit advisor pattern); **native advisor** = Claude Code's advisor tool (`/advisor`, `advisorModel`, `--advisor`); **PTI**, **APT**, **PRS** = the measured runs `plan-tasks-improvements`, `archive-plan-tests`, `plan-review-slim`.

Line numbers are from `HEAD` `31a2e1e`, read on 2026-12-03: `skills/plan-tasks/SKILL.md` 54 lines / 1400 words (`wc -l -w`); `python3 -m unittest discover -s tests` -> `Ran 213 tests`, `OK`; Claude Code 2.1.335.

## Context

### Research (read with WebFetch on 2026-12-03)
| # | Source | What was taken | Used in |
|---|---|---|---|
| R1 | https://code.claude.com/docs/pt/advisor | Experimental; Anthropic API, Claude Platform on AWS, Google Cloud (Anthropic managed) only, not Bedrock/Vertex/Foundry. Enable with `/advisor <fable\|opus\|sonnet\|off>`, setting `advisorModel`, or `claude --advisor <model>`; disable all with `CLAUDE_CODE_DISABLE_ADVISOR_TOOL=1`. "Claude decide quando chamá-lo" (before committing to an approach, on a recurring error, before declaring done); "Não há configuração para limitar ou forçar chamadas"; you can ask for a consult in the prompt. The advisor "recebe a conversa completa, incluindo cada chamada de ferramenta e resultado". "Subagentes herdam o advisor configurado" and re-check pairing against their own model. Pairing: advisor ranked >= main; Opus 5/5.5 main accepts only Fable or Opus 5+; Sonnet 5.5 main accepts Fable, Opus 5+, Sonnet 5.5; Haiku 5.5 main accepts Fable, Opus 4.7+, Sonnet 5+, Haiku 5.5. Cost: advisor tokens at advisor rates; "A própria leitura do advisor da conversa não é armazenada em cache. Cada chamada do advisor processa a transcrição completa novamente". Needs the feature-flag fetch (off with e.g. `DISABLE_TELEMETRY`). | D3, D4, Alternatives |
| R2 | https://platform.claude.com/docs/en/agents-and-tools/tool-use/advisor-tool | API tool `advisor_20260301`, beta header `advisor-tool-2026-03-01`; params `model`, `max_uses` (per turn), `max_tokens` (min 1024), `caching`; advisor has no tools, sees the full transcript, "Nothing the executor puts in `input` reaches the advisor"; output "typically 400 to 700 text tokens, or 1,400 to 1,800 tokens total including thinking"; on Sonnet a nudge to call it "had no measurable effect"; "a Sonnet executor at medium effort with an Opus advisor achieves intelligence comparable to Sonnet at default effort, at lower cost". Claude Code exposes none of `max_uses`, `max_tokens`, `caching`. | D3 (300-word answer cap mirrors the 400-700 token norm), D4 |
| R3 | https://claude.com/blog/the-advisor-strategy | Sonnet 4.6 + Opus advisor: SWE-bench Multilingual +2.7 pp, cost per task -11.9%; Haiku 4.5 + Opus advisor on BrowseComp 41.2% vs 19.7% solo, 85% cheaper than Sonnet solo; "This inverts the usual sub-agent pattern". Evaluate against executor solo, executor+advisor, and strong solo. | D3, Measurement |
| R4 | https://code.claude.com/docs/en/sub-agents | Nested subagents allowed "up to three layers below the main conversation" (`CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH`). Explore runs on "the parent conversation's model" unless the per-invocation `model` is passed (highest priority). Frontmatter has no advisor field. | D1 |
| R5 | https://platform.claude.com/docs/en/about-claude/pricing | Per MTok input / 5m cache write / cache hit / output: Opus 5.5 $4 / $5 / $0.20 / $20; Sonnet 5.5 $2 / $2.50 / $0.10 / $10; Haiku 5.5 (prompt <= 100k) $0.10 / $0.125 / $0.01 / $0.50, over 100k $0.50 / $0.625 / $0.05 / $2.50. | Cost model |
| R6 | probe: `~/.local/bin/claude -p "/advisor"` (run in a scratch dir) | Printed `Advisor: off` and `Usage: /advisor <fable\|opus\|sonnet\|off>`: the command and feature flag are available here; `.claude/settings.json` has no `advisorModel`; main model is `opusplan` (`env.ANTHROPIC_MODEL`). | D4, V7 |

### Audit (repo evidence)
| id | Where | Finding | Change |
|---|---|---|---|
| A1 | `skills/plan-tasks/SKILL.md:16-18` | The planner runs on the saved tier (`~/.claude/plan-tasks-planner.json` = `{"model": "strong", "effort": "high"}`) and does all reading, searching and writing itself. Measured planner runs (`docs/tasks/plan-plan-tasks-slim.spec.md` Audit table): 65.6k tokens (APT, no web), 174k (PTI, 16 web sources), 204.9k (PRS, 13 web sources), all strong/high. Size tracks research, not tier (same file, A5). | D1, D2 |
| A2 | this planner run | Context for this plan came from ~10 file reads and 6 web pages; the strong model kept every page summary and file dump (pricing page alone is several thousand tokens) though the plan cites a few lines of each. | D1, D2 |
| A3 | `skills/plan-review/SKILL.md:28`, `skills/qa-roaster/SKILL.md:20` | Both use `subagent_type: "Explore"` with their own `model`; a user-scope `Explore` override would change them. | Alternatives (per-call `model`) |
| A4 | `skills/plan-tasks/SKILL.md:42` | plan-review runs after the planner for any 2+ production files, public API or `[UNVERIFIED]` tag; its lenses already read Decisions and Risks. | D3 (no consult for a strong planner), Alternatives (no extra strong check) |
| A5 | `skills/plan-tasks/SKILL.md:20-39`, `:41-52` | Table rules, tiers, plan-review, gate and execution need no change for D1-D5. | D6, V5, V6 |
| A6 | `.claude/hooks/revu-plan.sh:4` | `[ -n "$(printf '%s' "$in" \| jq -r '.agent_id // empty')" ] && exit 0`: only subagents skip revu; a headless `claude -p` planner would open it. | Alternatives (headless rejected) |
| A7 | `skills/plan-tasks/SKILL.md:54` | As built holds deviations only; no planner cost is recorded anywhere, so tier choices rest on three numbers from completion notices. | D5 |
| A8 | `skills/plan-tasks/SKILL.md:31`; `docs/tasks/plan-agents-to-skills.md:228` | AGY tiers are Gemini; `invoke_subagent` isolation is `[UNVERIFIED]`; the native advisor is Anthropic-API-only (R1), so AGY can only use the explicit consult. | D3, D4, Manual 3 |

### Cost model [UNVERIFIED] (check: Manual 1)
Assumptions (not measured): a research-heavy planner ends at 200k context over 40 turns, average context 100k, 20k output; with D1 its own context ends near 60k over 25 turns. Cache writes at 1.25x input, reads at the cache-hit price (R5). Subscription plans count the same tokens against usage limits; the ratios hold [UNVERIFIED].

| Setup | Calculation | Cost |
|---|---|---|
| Today: Opus planner, research-heavy | writes 200k x $5 = $1.00; reads 4M x $0.20 = $0.80; output 20k x $20 = $0.40 | ~$2.20 |
| A: Opus planner + 5 Haiku explorers + 1 Sonnet web researcher | planner: 60k x $5 + 0.875M x $0.20 + $0.40 = $0.88; explorers ~$0.01 each (40k context, 15 turns) = $0.05; researcher 100k x $2.5 + 1.25M x $0.10 + 5k x $10 = $0.43 | ~$1.36 (-38%) |
| A, no web research (APT-like, 65k today) | today ~$0.79; with D1 planner ~$0.56 + explorers $0.05 | ~$0.61 (-23%) |
| B native: Sonnet planner + Opus advisor, 3 calls | Sonnet 200k path $1.10; each call re-reads ~120k at $4 uncached = $0.48 + ~1.6k output x $20 = $0.03; x3 = $1.53 | ~$2.63 (+20%) |
| B explicit + A: Sonnet planner + explorers + researcher + one Opus consult | planner 60k x $2.5 + 0.875M x $0.10 + 20k x $10 = $0.44; explorers $0.05; researcher $0.43; consult ~25k context, 5 turns, 2k output = $0.19 | ~$1.11 (-50%; -18% vs A) |

Reading: Haiku 5.5 input is 40x cheaper than Opus 5.5 under 100k (R5), so moving reading off the strong model is the main lever; Sonnet is only 2x cheaper than Opus, so swapping the planner model buys less than moving the reading; output (the written plan) stays the largest fixed cost. The native advisor loses on a read-heavy planner because each call re-reads the whole transcript uncached.

### Measurement (D5)
- Baseline (strong/high, before this plan): planner tokens 65.6k / 174k / 204.9k (A1); fixed plan-review Majors PTI 7, APT 10 (`docs/tasks/plan-plan-review-slim.spec.md:40`).
- Per new plan, the `Planner:` line in As built: tier/effort, planner tokens from the Agent completion notice, explorers and consult from the planner's return line, plan-review Blocker/Major/Nit counts or `skipped`.
- Quality signals, in order: plan-review Blocker+Major count; revu rounds before approval; check-driven escalations in `docs/tasks/lessons.md`. Cost signal: planner tokens weighted by the tier price (R5), plus explorers when visible (Manual 2).
- Decision rule for Q1: after 3 plans, compare a `mid` + consult run with `strong` runs (R3's three-arm comparison).

## Target text
T1 applies four edits to `skills/plan-tasks/SKILL.md` with the Edit tool; text inside each block is exact (the fence lines are not part of it).

### E1: line 18, replace the clause
Old: `returns both paths, and does nothing else`
New:
```text
returns both paths plus one line `explorers: <n>, consult: <yes|no>`, and does nothing else
```

### E2 and E3: insert after line 18, in this order: a blank line, E2, a blank line, E3, then the existing blank line 19 and `The plan has one table`
```text
The planner gathers Context through `cheap`/`low` read-only subagents started in one step, one narrow question each (Claude Code: `subagent_type: "Explore"` with `model` passed, or it runs on the planner's model; AGY: `invoke_subagent`); each returns at most 40 lines of `path:line: <verbatim line>` and a one-line answer. Web research goes to one `mid`/`low` subagent that returns Research rows (source, quote, use). The planner reads a file itself only to confirm a fact a Decision rests on. If a subagent cannot be started (AGY without a per-call tier, or a planner that cannot nest subagents), read the files yourself and report `explorers: 0`.

A `cheap` or `mid` planner, before writing Decisions, consults one `strong`/`high` subagent: a brief of at most 150 lines (goal, findings, candidate decisions as one line each, alternatives, risks, tiers) that asks for objections, missed alternatives and wrong tiers in at most 300 words; the spec's Context records what it took or rejected and why. Not the `/advisor` tool: it is session-wide, has no call cap and re-reads the whole transcript on each call.
```

### E4: line 54, replace the clause
Old: ``under `## As built` in the spec;``
New:
```text
under `## As built` in the spec, plus one line `Planner: <tier>/<effort>, <tokens> tokens, explorers <n>, consult <yes|no>, plan-review <blockers>/<majors>/<nits> or skipped`;
```

Result: 58 lines, about 1600 words (dry run in a scratch copy on 2026-12-03: V1-V7 pass on the edited copy; V1 and V2 fail on `HEAD`).

## Task detail
- **T1 (cheap/low):** apply E1-E4 exactly; touch nothing else (lines 1-17 and from `The plan has one table` to `## 5.` must stay byte-identical, V5/V6). Run V1-V8 last and return their output.
- **T2 (cheap/low, run by the session):** before the script, the session writes the `Planner:` line for this plan under `## As built` in the spec (its only edit; this run: `strong/high`, tokens from the notice, explorers 0, consult no; plan-review result). It never edits the plan file. `python3 -I skills/plan-tasks/verify_plan.py docs/tasks/plan-plan-tasks-advisor.md` is the only writer of Status and of the archive move. Exit 3: back to T1. Exit 1: only the Manual boxes (Todo boxes that cite no V id) are open; re-run after the person ticks them.

## Tests
- **T1:** n/a for new tests: prompt text only, no code path changes. Runs V8 (the full suite, 213 tests today) as the regression check; V5/V6 are the edge case (unchanged regions stay byte-identical).
- **T2:** n/a: runs the existing `verify_plan.py`.

## Manual steps
1. **Manual 1 (next 3 plans):** run `/plan-tasks` with the new text (at least one with web research, one without, one at `mid` so the consult fires). For each, read the `Planner:` line and compare with the baseline and the Cost model; note wrong `path:line` citations found by plan-review. Pass: planner cost down at least 20% on the research-heavy run and Blocker+Major not above baseline.
2. **Manual 2:** in one run, compare the planner's Agent completion token count with the sum of its explorers' notices (the explorers' own completion notices) to learn whether nested tokens are included; record the answer in `docs/tasks/lessons.md`.
3. **Manual 3 (AGY):** run `/plan-tasks` in AGY once; record whether the planner can call `invoke_subagent` with a cheap tier. If not, note it; the planner reads files itself there.

## Todo
- [x] T1 SKILL.md edits E1-E4 applied (V1-V8)
- [ ] Manual 1: three plans measured against the baseline
- [ ] Manual 2: nested token reporting known
- [ ] Manual 3: AGY explorer behaviour known

## As built

## Baseline
```text
31a2e1edd82367acabee44c17eb732a20188a780
 M .claude/settings.json
?? .claude/hooks/notify.log.2026-12-01
?? .claude/hooks/perm-probe.py
?? docs/tasks/plan-plan-tasks-advisor.md
?? docs/tasks/plan-plan-tasks-advisor.spec.md
?? skills/.agent-usage.json
```

Planner: strong/high, 128930 tokens, explorers 0, consult no, plan-review 1/6/3 (round 2 left 0/1/3 open: Scope "Touched" omits the plan/spec edited by T2; diagram says "at close"; exit 3 and subagent_tokens not named in the plan)

T1 ran on cheap/low (Haiku); V1-V8 passed, SKILL.md is 58 lines, 1597 words. No escalations.
