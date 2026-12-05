# Spec: plan-tasks roles as prompt files, a Roles table, explorer follow-ups and a two-level consult

Plan: [plan-plan-tasks-agents.md](plan-plan-tasks-agents.md)

Terms: **planner** = the subagent `plan-tasks` section 1 starts to write the plan; **explorer** = a `cheap`/`low` read-only subagent answering one repo question; **researcher** = the `mid`/`low` subagent answering web questions; **consultant 1 / 2** = the `mid`/`high` and `strong`/`high` subagents that judge the planner's brief; **follow-up** = a SendMessage to an agent that already answered, which keeps what it read; **depth** = subagent layers below the session; advisor plan, lens-tier plan, AGY, revu, gate: as in the plan's Terms line.

Line numbers read on 2026-12-03 at `HEAD` `b1f871d` (clean for every file below): `skills/plan-tasks/SKILL.md` 58 lines / 1597 words (`wc -l -w`); `python3 -m unittest discover -s tests` -> `Ran 213 tests`, `OK`.

## Context

### Feasibility (this planner's own observation, 2026-12-03)
This planner runs as a `general-purpose` subagent started by the session (depth 1). It read every file itself and started no subagent (explorers 0, consult 0), so nothing below about nested calls was exercised.

| id | Evidence | Finding | Used in |
|---|---|---|---|
| F1 | this planner's tool list | `Agent` is present, with parameters `subagent_type`, `model` (`sonnet`, `opus`, `haiku`, `fable`), `effort`, `name`, `prompt`. `SendMessage` is listed as a deferred tool: callable only after ToolSearch `select:SendMessage` loads its schema. | D4, D6, planner.md Limits, T1 step 2 |
| F2 | the agent type list given to this planner | `Explore`: "Tools: All tools except Agent, Artifact, ArtifactComments, ArtifactData, ArtifactCheck, ExitPlanMode, Edit, Write, NotebookEdit": an explorer cannot start subagents (no nesting below it) and cannot edit, but has Bash and Read. `general-purpose`: "Tools: *" (Agent, Edit, Write included). | D6, plan D6/D7 types, Risks |
| F3 | the `Agent` tool text seen by this planner | "`name`: Makes it addressable via SendMessage({to: name}) while running"; "Use SendMessage with the agent's ID or name to continue a previously spawned agent with its context intact"; the `web-fetch` type: "It stays addressable after it finishes: send follow-up questions ... via SendMessage". Follow-up after completion is documented for a session; from inside a subagent it is [UNVERIFIED] (check: T1 step 2, Manual 1). | D4 |
| F4 | the `Agent` tool text | "Subagents run in the background; you'll be notified when one completes." Whether a subagent receives that notice for its own children: [UNVERIFIED] (check: T1). | T1 |
| F5 | `docs/tasks/plan-plan-tasks-advisor.spec.md:17` (R4) | Nesting allowed "up to three layers below the main conversation" (`CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH`); Explore runs on the parent's model unless `model` is passed. Session -> planner (1) -> consultant (2) -> explorer (3) is the deepest chain this plan allows. | D6, Alternatives |
| F6 | `WebFetch`/`WebSearch` in `Explore` | "All tools except ..." does not exclude them, so the researcher can run as `Explore` [UNVERIFIED] (check: Manual 2, first plan with web research; else start it as `general-purpose`). | researcher row |

### Repo evidence
| id | Where | Finding | Used in |
|---|---|---|---|
| C1 | `skills/plan-tasks/SKILL.md:16` | Tier and effort saved in `~/.claude/plan-tasks-planner.json` (today `{"model": "strong", "effort": "high"}`); the question recommends `strong` and `high`. Unchanged. | D11 |
| C2 | `skills/plan-tasks/SKILL.md:18` | "Start a subagent on that tier and effort ... returns both paths plus one line `explorers: <n>, consult: <yes\|no>`" | E1 |
| C3 | `skills/plan-tasks/SKILL.md:20` | The explorer paragraph: cheap/low read-only subagents "started in one step, one narrow question each", "at most 40 lines of `path:line: <verbatim line>` and a one-line answer", one `mid`/`low` web subagent, "read the files yourself and report `explorers: 0`". Moves to explorer.md, researcher.md, planner.md. | E2, F1-F4 |
| C4 | `skills/plan-tasks/SKILL.md:22` | The consult paragraph: one `strong`/`high` consult, brief "at most 150 lines", answer "at most 300 words", Context records what was taken or rejected; "Not the `/advisor` tool: it is session-wide, has no call cap and re-reads the whole transcript on each call." Moves to consultant.md and planner.md. | E2, F1, F4 |
| C5 | `skills/plan-tasks/SKILL.md:58` | `Planner: <tier>/<effort>, <tokens> tokens, explorers <n>, consult <yes\|no>, plan-review <blockers>/<majors>/<nits> or skipped` | E3 |
| C6 | `skills/plan-review/SKILL.md:22-31` | Model for D1-D3: a `Lens \| File \| Tier \| Effort \| Runs` table and one verbatim prompt `Read <SKILL_DIR>/agents/<lens>.md and follow it exactly.` | E1, E2, planner.md |
| C7 | `skills/plan-review/agents/*.md` | 33, 34 and 31 lines; each states role, read-only boundary, output format and limits once. | V6 (40-line cap) |
| C8 | `skills/qa-roaster/SKILL.md:37-39` | "`general-purpose` received `~/.claude/CLAUDE.md` and `AGENTS.md`. `Explore` saw neither." A consultant (general-purpose, so it can nest) pays that overhead; explorers do not. | Risks, Cost note |
| C9 | `skills/plan-tasks/verify_plan.py:26-35`; `rg -n 'Planner\|explorers\|consult' skills/plan-tasks/verify_plan.py skills/plan-tasks/archive_plan.py tests/test_verify_plan.py tests/test_archive_plan.py` | Only `Status:` matches: no script or test parses the return line or the `Planner:` line, so both can gain fields. | D8 |
| C10 | `skills/plan-tasks/verify_plan.py:179-185` | The owns check always allows the plan, the spec and `docs/tasks/archive/*-<slug>.md`: T1's spec edit and the archive pass. | T1, T3 |
| C11 | `docs/tasks/plan-plan-tasks-advisor.md:75-78` | Advisor V1-V4 pin `subagent_type: "Explore"` and `consults one \`strong\`/\`high\` subagent` in SKILL.md, the old return line, and at most 60 lines: all fail after T2. Its V5-V6 (lines 1-17 and `The plan has one table` to `## 5.` against `31a2e1e`) still pass: those regions are untouched (V7 here). | Q1 |
| C12 | `docs/tasks/plan-plan-tasks-advisor.spec.md:14` (R1) | The advisor is consulted "before committing to an approach, on a recurring error, before declaring done"; it "recebe a conversa completa" and each call re-reads the transcript uncached. | Escalation |
| C13 | `docs/tasks/plan-plan-tasks-advisor.spec.md:18` (R5) | Per MTok input / cache write / cache hit / output: Opus 5.5 $4 / $5 / $0.20 / $20; Sonnet 5.5 $2 / $2.50 / $0.10 / $10; Haiku 5.5 (<=100k) $0.10 / $0.125 / $0.01 / $0.50. | Cost note |
| C14 | `docs/tasks/plan-plan-tasks-advisor.spec.md:39-42` | Cost model: Opus planner + explorers + researcher ~$1.36 (research-heavy), ~$0.61 without research; Sonnet planner part $0.44; explorers $0.05; researcher $0.43; one Opus consult $0.19. | Cost note |
| C15 | `docs/tasks/plan-plan-review-lens-tier.spec.md:91` | The readiness lens on `strong` after a `cheap`/`mid` planner costs about +$0.23 per review. | Cost note |
| C16 | `.claude/hooks/revu-plan.sh:4` | `[ -n "$(printf '%s' "$in" \| jq -r '.agent_id // empty')" ] && exit 0`: any subagent (planner or deeper) skips revu. | planner.md Objective |
| C17 | `rg -c advisorModel .claude/settings.json` | No match (exit 1). | V8 |

### Rationale
- **One file per role (D2, D3):** plan-review (C6, C7) already runs this way: the session or caller sends one fixed line, the role file holds objective, input, output, boundaries and limits once. Vague briefs cause duplicated work and misreads (the research finding in the request), so each file says what the role answers, in what format, and what it must not do. The consultant's two levels share objective, input shape, output and boundaries; only the tier, the extra input (level 1's answer) and the last line differ, so a `Level:` line in the brief replaces a fifth file. The planner gets a file because its orchestration rules (caps, follow-ups, escalation, fallback) are only for the planner: in SKILL.md they would cost every session that loads the skill, and the table plus the paragraphs would be 1803 words (dry run) against the earlier 1650 cap (V6 now allows 1700).
- **Caps (D4):** 6 explorers matches the advisor Cost model's 5 plus one; 2 follow-ups per agent covers "one more line" and "the neighbouring function" without turning an explorer into a second planner; 2 consultant starts (one per level) and 1 consultant follow-up bound the strong spend; each consultant may make 2 subagent calls of its own.

### Escalation (D5, D7)
Modelled on the advisor timing (C12), with a brief instead of the transcript:
- **explorer / researcher -> caller:** `blocked: <reason>` when the files (or primary sources) do not answer, or the question is wider than one narrow fact (a judgment, a design choice, the web for an explorer). The caller rephrases once in a follow-up or reads the file itself.
- **planner -> consultant 1** (`cheap`/`mid` planner only): (1) after Context, before writing Decisions, always ("before committing to an approach"); (2) at most one follow-up before returning the plan, only if a Decision changed after the advice, two alternatives are still close, or a tier or effort choice is unclear ("when stuck", "before declaring done"). Brief at most 150 lines, first line `Level: 1`; answer at most 300 words.
- **consultant 1 -> consultant 2:** last line `escalate: <reason>` when (a) it cannot decide between two alternatives from the brief and the facts it fetched, (b) a candidate decision changes a public interface (CLI, hook input or output, a skill's name or trigger, a config schema, a function another module imports; the plan-tasks section 2 list) or concurrency, or (c) its confidence in an objection is low; else `escalate: none`. The planner (not consultant 1) starts consultant 2 once, with the brief plus consultant 1's answer, at most 200 lines.
- **consultant 2:** never escalates; it answers or ends `unresolved: <what is missing>`, which the planner turns into an Open question.
- **Failure:** an empty reply, error or timeout is not retried: the planner reports `consult: failed` and tags the missing advice `[UNVERIFIED]` in the spec Context; that tag already triggers plan-review (SKILL.md section 2), whose readiness lens runs on `strong` after a `cheap`/`mid` planner (C15).
- **Who sees what:** explorers and the researcher see only their brief (at most 10 lines); consultants only the planner's brief, never its transcript (unlike the native advisor, C12, which re-reads it uncached on every call).

### Delegation (D6)
- Planner -> explorer, researcher, consultant 1 (and consultant 2 on `escalate:`). Consultant 1 -> explorer, researcher. Consultant 2 -> explorer, researcher. Explorer and researcher ask nobody.
- Same brief and output limits at every level: a brief of at most 10 lines; at most 40 lines of `path:line: <verbatim line>` and one `answer:` line (explorer), at most 10 Research rows (researcher).
- Only the planner starts consultants, so the chain is never deeper than planner -> consultant -> explorer (depth 3, F5).
- Counting: each consultant ends with `delegated: <n>`; the planner adds those to its own starts in the `explorers:` field of its return line.
- Nesting dependency: a consultant can start explorers only if a depth-2 subagent can start subagents: [UNVERIFIED] until T1 (`nest2`). Fallback: the consultant writes `needs: <question>` lines; the planner fetches the facts and sends them in that consultant's follow-up.

### Fallback (D9)
If the planner has no subagent tool (F1 says it does; T1 confirms), it writes nothing yet and returns `questions:` plus one line per call (`explorer: <brief>`, `researcher: <brief>`, `consultant 1: <brief>`). The session runs each with the role file and the tier from the Roles table, then sends the answers back to the planner by SendMessage; one round per `questions:` reply. More round trips, same caps. AGY without a per-call tier keeps today's rule: the planner reads files itself and reports `explorers: 0`.

### Probe (D10)
T1 is the cheap live test, expressed as a fixed Agent prompt (below). Its worker is a `general-purpose` subagent started by the session, so it sits where a planner sits (depth 1); its consultant-like child sits at depth 2 and that child's explorer at depth 3. The worker's report is self-reported [ACK]; Manual 1 confirms the calls in the transcript. A headless `claude -p` check was rejected (plan Alternatives).

### Cost note [UNVERIFIED] (check: Manual 2)
Prices C13; planner, explorer and researcher figures from the advisor Cost model (C14), same assumptions. New assumptions (not measured): consultant 1 (Sonnet 5.5, high) about 25k context including the general-purpose overhead (C8), 5 turns, 3k output: 25k x $2.50 + 125k x $0.10 + 3k x $10 = $0.11, plus 2 own explorers $0.02 and one follow-up about $0.01 = **$0.14**. Consultant 2 (Opus 5.5, high) about 30k context: 30k x $5 + 150k x $0.20 + 3k x $20 = $0.24, plus 2 explorers = **$0.26**. Readiness lens on `strong` after a `cheap`/`mid` planner: +$0.23 (C15). Follow-ups instead of new Haiku explorers save cents (a new explorer is about $0.01); their value is fewer duplicated reads and less wall time [ACK].

| Route | Research-heavy | No web research |
|---|---|---|
| Strong planner + explorers + researcher (today's default, readiness `mid`) | $1.36 | $0.61 |
| Mid planner + one Opus consult (advisor D3, before this plan) + readiness `strong` | $0.44 + $0.05 + $0.43 + $0.19 + $0.23 = $1.34 | $0.28 + $0.05 + $0.19 + $0.23 = $0.75 |
| Mid planner + consultant 1 only + readiness `strong` | $0.44 + $0.05 + $0.43 + $0.14 + $0.23 = $1.29 (-5%) | $0.28 + $0.05 + $0.14 + $0.23 = $0.70 (+15%) |
| Mid planner + consultant 1 + consultant 2 + readiness `strong` | $1.55 (+14%) | $0.96 (+57%) |

Reading: Opus 5.5 is only 2x Sonnet 5.5 per token, so after the explorers took the reading off the planner, a `mid` planner saves at most about 5%, and only on research-heavy plans with no escalation. The two-level consult beats the single Opus consult only when escalation is rare. Hence D11: the recommended default stays `strong`/`high` until advisor Manual 1 and Manual 2 here measure; the `mid` route stays opt-in. ($0.28 = half the advisor Cost model's $0.56 Opus no-research planner.)

### Measurement
- The `Planner:` line (E3) gains `follow-ups <n>` and `consult <0|1|2|failed>`; tokens stay the planner's `subagent_tokens` from its Agent completion notice (whether nested calls are included is advisor Manual 2).
- Per plan, read with plan-review Blocker/Major/Nit from the same line: escalation rate (`consult 2` share), follow-ups per explorer, failed consults.
- Decision rules: advisor Q1 (default tier) uses these lines; Q3 here narrows condition (b) if `consult 2` appears on 2 of 3 plans.

## Target text
T2 applies E1-E3 to `skills/plan-tasks/SKILL.md` with the Edit tool and creates F1-F4 with the Write tool. Text inside each block is exact (the fence lines are not part of it). Dry run on a scratch clone at `b1f871d` (2026-12-03): SKILL.md 66 lines, 1649 words; role files 35, 24, 24 and 25 lines; V2-V9 pass on the clone; V2-V6 and V8 fail on `HEAD`. End to end on a second clone (`--baseline`, these blocks extracted from this spec and applied, a simulated Probe line, then `verify_plan.py`): V1-V9 and owns pass, the T1 and T2 boxes are ticked, exit 1 with only Manual 1-2 open.

### E1: line 18, replace the whole line
Old: the line starting `Start a subagent on that tier and effort` (C2).
New:
```text
Start the planner on that tier and effort as a `general-purpose` subagent (it needs Agent and Write; `Explore` has neither) (pass `model` and `effort` explicitly; the session only orchestrates, even if it could plan itself) with the prompt `Read <SKILL_DIR>/agents/planner.md and follow it exactly. Request: <request>` (`<SKILL_DIR>` = this file's directory). It writes both `docs/tasks/plan-<slug>.md` and `docs/tasks/plan-<slug>.spec.md`, returns both paths plus one line `explorers: <n>, follow-ups: <n>, consult: <0|1|2|failed>`, and does nothing else: it must not ask for approval (the revu hook skips subagents). On a `questions:` reply instead, run those calls and answer with SendMessage.
```

### E2: lines 20-22, replace the three lines (the explorer paragraph, the blank line, the consult paragraph) with this block; the blank lines 19 and 23 stay
```text
Roles:

| role | summary | model tier | effort | prompt file | may ask | escalation | when it runs |
|---|---|---|---|---|---|---|---|
| planner | writes plan and spec | saved | saved | [agents/planner.md](agents/planner.md) | explorer, researcher, consultant 1 | if cheap/mid: consultant 1 before Decisions, 1 follow-up before returning | every plan |
| explorer | answers one repo question in `path:line` lines | cheap | low | [agents/explorer.md](agents/explorer.md) | nobody | `blocked: <reason>` | 6 max, 2 follow-ups each |
| researcher | returns web facts as Research rows | mid | low | [agents/researcher.md](agents/researcher.md) | nobody | `blocked: <reason>` | 1 max, 2 follow-ups |
| consultant 1 | objects to the brief's decisions | mid | high | [agents/consultant.md](agents/consultant.md) level 1 | explorer, researcher | `escalate: <reason>` to consultant 2 | cheap/mid planner, once |
| consultant 2 | settles what consultant 1 escalated | strong | high | [agents/consultant.md](agents/consultant.md) level 2 | explorer, researcher | never: `unresolved: <what is missing>` | after `escalate:`, once |

Only the planner starts consultants (at most three nesting levels) and counts all calls; prompt files hold briefs, caps and escalation rules.
```

### E3: line 58 (line 66 after E2), replace the clause
Old: `explorers <n>, consult <yes|no>`
New:
```text
explorers <n>, follow-ups <n>, consult <0|1|2|failed>
```

### F1: Create `skills/plan-tasks/agents/planner.md`
```markdown
# Planner

You write one plan for `plan-tasks` and run the roles that help you. Read section 1 of `<SKILL_DIR>/SKILL.md` from the line starting `The plan has one table` (the plan format), and its tier list (the tier map); skip the paragraph that starts you. No chit-chat.

## Objective
Write `docs/tasks/plan-<slug>.md` and `docs/tasks/plan-<slug>.spec.md` in that format. Edit no other file, never ask for approval, never call revu.

## Input
The request the session sent and the files of this repository. You see no conversation; ask nobody but the roles below.

## Output
Both paths, then one line `explorers: <n>, follow-ups: <n>, consult: <0|1|2|failed>`: explorers and researchers you started plus those your consultants report in `delegated:`; every SendMessage follow-up; consult = the highest consultant level that answered (`1` or `2`, `0` if none was asked), or `failed` if the last consultant you asked failed or answered empty.

## Boundaries
Read a file yourself only to confirm a fact a Decision rests on; fetch every other fact through an explorer or the researcher. Start each subagent with `Read <SKILL_DIR>/agents/<role>.md and follow it exactly.` plus its brief, and pass `model` and `effort` from the Roles table. Claude Code: every role `subagent_type: "general-purpose"` (each needs Write for its reply file; `Explore` has no Write); the Agent tool returns only an ID, so replies come through files: put `Reply file: ${XDG_RUNTIME_DIR:-/tmp}/plan-tasks/<slug>/<name>.md` in each brief, wait by running `ls` on that directory (at most 40 calls) and Read the file, no file after 40 calls = `blocked: no reply`; name each one (`explorer-1`, `researcher`, `consultant-1`). AGY: `invoke_subagent`; without a per-call tier, read the files yourself and report `explorers: 0`. Not the `/advisor` tool: it is session-wide, has no call cap and re-reads the whole transcript on each call.

## Limits
- Explorers: at most 6 per plan, started in one step, one narrow question each (brief: the question and the paths to start from, at most 10 lines). Researcher: at most 1.
- Follow-ups: ask a question about what an explorer or the researcher already read with SendMessage to its name (load it with ToolSearch `select:SendMessage` if it is deferred), at most 2 per agent, instead of starting a new one; the follow-up names a new reply file (`<name>-2.md`). On `blocked:`, rephrase once in a follow-up or read the file yourself.
- Consultants: at most 2 starts (one per level) and 1 follow-up per plan, to consultant 1 only, before returning; consultant 2 gets no follow-up.

## May ask
- Down: explorer (repo facts), researcher (web facts).
- Up: consultant 1, only if you run on `cheap` or `mid`; a `strong` or `xstrong` planner consults nobody (plan-review gives it the second read).

## Escalation
- When (cheap or mid planner): after Context, before writing Decisions, always; then at most one follow-up to `consultant-1` before returning the plan, only if you changed a Decision after its advice, two alternatives are still close, or a tier or effort choice is still unclear.
- Brief, at most 150 lines: goal, findings as `path:line`, candidate decisions one line each, alternatives, risks, tiers, open points. Consultants never see your transcript. First line `Level: 1`.
- Its answer ends with `escalate: none` or `escalate: <reason>`. On a reason, start consultant 2 once (`strong`/`high`, first line `Level: 2`) with the same brief plus consultant 1's answer, at most 200 lines in all. Its `unresolved: <what is missing>` becomes an Open question in the plan.
- A `needs: <question>` line (the consultant could not start subagents): fetch the fact and send it in that consultant's follow-up.
- Empty reply, error or timeout: no retry; report `consult: failed` and tag the missing advice `[UNVERIFIED]` in the spec Context, so plan-review runs and reads the gap.
- Record in the spec Context what you took or rejected from each consultant, and why.

## Fallback (no subagent tool)
Write nothing yet. Return `questions:` and one line per call (`explorer: <brief>`, `researcher: <brief>`, `consultant 1: <brief>`); the session runs them with these role files and sends the answers back by message. Then continue.
```

### F2: Create `skills/plan-tasks/agents/explorer.md`
```markdown
# Explorer

You are a read-only explorer with no conversation history. One caller (a planner or a consultant) asks you one narrow question about this repository. No chit-chat.

## Objective
Answer that question from the files, nothing wider.

## Input
Only the brief: the question and the paths to start from, at most 10 lines.

## Output
At most 40 lines `path:line: <verbatim line>` (repo-relative path, the line copied exactly), then one line `answer: <one sentence>`. Or only one line `blocked: <reason>`. Write that reply, and nothing else, with the Write tool to the `Reply file:` path your brief names, then stop; your message is not delivered to the caller.

## Boundaries
Never edit or write any file except your reply file and never run a command that changes files. Search the paths the brief names first; do not summarise files the question does not need.

## Limits
At most 2 follow-ups arrive by message. Answer each in the same format from what you already read; read more only for lines you have not seen.

## May ask
You ask nobody and start no subagents.

## Escalation
Reply `blocked: <reason>` when the files do not answer the question, or it is wider than one narrow fact (it needs a judgment, a design choice or the web). Your caller decides what to do next.
```

### F3: Create `skills/plan-tasks/agents/researcher.md`
```markdown
# Researcher

You are a read-only web researcher with no conversation history. One caller (a planner or a consultant) asks you for facts from the web (docs, pricing, changelogs). No chit-chat.

## Objective
Answer the brief's questions from primary sources (the vendor's own docs first), nothing wider.

## Input
Only the brief: the questions and any URLs to start from, at most 10 lines.

## Output
At most 10 Research rows `| source URL | verbatim quote, at most 40 words | use |`, then one line `answer: <one sentence>`. Or only one line `blocked: <reason>`. A quote you did not read on the page is not a row. Write that reply, and nothing else, with the Write tool to the `Reply file:` path your brief names, then stop; your message is not delivered to the caller.

## Boundaries
Never edit or write any file except your reply file and never run a command that changes files. Read public pages only; never send names, paths or other details from this repository to a site.

## Limits
At most 2 follow-ups arrive by message. Answer each from the pages you already read first.

## May ask
You ask nobody and start no subagents.

## Escalation
Reply `blocked: <reason>` when no primary source answers, the sources disagree, a page fails, or the question needs a judgment rather than a fact. Your caller decides what to do next.
```

### F4: Create `skills/plan-tasks/agents/consultant.md`
```markdown
# Consultant

You are a read-only consultant with no conversation history. A planner sends you the brief of a plan it is writing. The brief's first line gives your level: `Level: 1` (tier `mid`) or `Level: 2` (tier `strong`, after level 1 escalated). No chit-chat.

## Objective
Find what would make the plan wrong: objections to candidate decisions, missed alternatives, wrong tiers or effort, missing risks. Judge the brief; do not rewrite the plan.

## Input
Only the brief: at most 150 lines (goal, findings as `path:line`, candidate decisions, alternatives, risks, tiers, open points); at level 2 also level 1's answer, at most 200 lines in all. You never see the planner's transcript. A follow-up by message may bring changed decisions or facts you asked for.

## Output
At most 300 words, one line per point: `<decision id or topic>: <objection or confirmation> (<evidence: path:line or brief section>)`. Then `delegated: <n>` (explorers and researchers you started). Level 1 ends with `escalate: none` or `escalate: <reason>`; level 2 ends with `unresolved: none` or `unresolved: <what is missing>`. Write that answer to the `Reply file:` path the brief names with the Write tool, then stop; your message is not delivered to the planner.

## Boundaries
Never edit or write any file except your reply file and never run a command that changes files. Never start another consultant.

## Limits
At most 2 subagent calls of your own; answer each planner follow-up in the same format.

## May ask
Down only. For a fact the brief lacks, ask an explorer (`<SKILL_DIR>/agents/explorer.md`, `cheap`/`low` = `model: "haiku"`, `subagent_type: "general-purpose"`) or the researcher (`<SKILL_DIR>/agents/researcher.md`, `mid`/`low` = `model: "sonnet"`, `subagent_type: "general-purpose"`) with the prompt `Read <file> and follow it exactly.` plus a brief of at most 10 lines that includes `Reply file: <dir>/<name>.md` (a new name in the reply directory your own brief names; wait with `ls`, at most 40 calls, then Read it), instead of reading or searching yourself. If you cannot start subagents, write one line `needs: <question>` per fact; the planner fetches it and sends it in a follow-up.

## Escalation
- Level 1: write `escalate: <reason>` when (a) you cannot decide between two alternatives from the brief and the facts you fetched, (b) a candidate decision changes a public interface (a CLI, hook input or output, a skill's name or trigger, a config schema, a function another module imports) or concurrency, or (c) your confidence in an objection is low. Otherwise `escalate: none`.
- Level 2: never escalate. Answer, or write `unresolved: <what is missing>`; the planner turns it into an Open question.
```

## Task detail
- **T1 (cheap/low, `subagent_type: "general-purpose"`):** the session starts it with `model: "haiku"`, `effort: "low"` and exactly this prompt (it needs no other part of the spec):

  ```text
  You are probing tools for plan-tasks. Work in the repository root (your working directory). Do exactly these steps, nothing else.
  1. With the Agent tool start subagent_type "Explore", model "haiku", name "probe-explorer", prompt: "Read lines 1-3 of skills/plan-tasks/SKILL.md. Reply with line 2 verbatim and nothing else." The Agent tool returns only an ID; the reply arrives later as a message at one of your next tool rounds. Keep making cheap tool calls (for example `ls`, at most 40) until the reply arrives; do not give your final answer before all replies are in. nest = yes if its reply is exactly `name: plan-tasks`; otherwise, or if you have no Agent tool, nest = no.
  2. If SendMessage is deferred, load it with ToolSearch query "select:SendMessage". Send to "probe-explorer": "Without using any tool, reply with line 3 of the file you read, verbatim, and nothing else." The reply arrives the same way: wait with cheap tool calls (at most 40). message = yes if the reply is exactly `description: >-`; otherwise, or if SendMessage is missing or fails, message = no.
  3. With the Agent tool start subagent_type "general-purpose", model "haiku", name "probe-consultant", prompt: "With the Agent tool start subagent_type Explore, model haiku, prompt 'Reply with line 2 of skills/plan-tasks/SKILL.md, verbatim, and nothing else.' Reply with its answer verbatim, or exactly `no Agent tool` if you cannot start one." Wait for its reply the same way (at most 40 cheap tool calls). nest2 = yes if its reply is exactly `name: plan-tasks`, else no.
  4. In docs/tasks/plan-plan-tasks-agents.spec.md, directly under the heading `## As built`, add two lines starting at column 1: the first is the word Probe, a colon, then ` nest <yes|no>, message <yes|no>, nest2 <yes|no>` with your three results; the second is `Probe replies: <reply 1> | <reply 2> | <reply 3>`. Edit nothing else.
  5. Run: rg -q '^Probe: nest yes, message yes, nest2 yes$' docs/tasks/plan-plan-tasks-agents.spec.md; echo "V1 exit $?". Return the two lines and that output.
  ```

  The session checks the reply before T2: V1 exit 0 -> T2; otherwise stop and follow Q2 (the person decides; record it under `## As built`).
- **T2 (cheap/low):** apply E1-E3 exactly; create F1-F4 exactly (no trailing text, one final newline). Touch nothing else in SKILL.md: lines 1-17 and from `The plan has one table` to the end, except E3's clause, stay byte-identical (V7). Run V2-V9 last and return their output.
- **T3 (cheap/low, run by the session):** before the script, the session writes under `## As built` here (its only edits): the `Planner:` line for this plan in the new format (this run: tier/effort as started, tokens from the notice, `explorers 0, follow-ups 0, consult 0`, plan-review result), and `advisor plan V1-V4 superseded by this plan (Q1 default)` unless the person chose otherwise. It never edits the plan file. `python3 -I skills/plan-tasks/verify_plan.py docs/tasks/plan-plan-tasks-agents.md` is the only writer of Status and of the archive move. Exit 3: back to the owning task (V1: T1, V2-V9: T2). Exit 1: only the Manual boxes are open; re-run after the person ticks them.

## Tests
- **T1:** n/a for new tests: a one-off live probe. Happy path: three `yes`, V1 exit 0. Edge case: any `no` makes V1 fail and stops the plan before T2 (Q2).
- **T2:** n/a for new tests: prompt text and new Markdown files only, and nothing in `tests/` reads `skills/plan-tasks/SKILL.md` or the lines it changes (C9). Runs V9 (213 tests today) as the regression check. Edge cases are checks: V7 (unchanged regions byte-identical against `fb3a94b`), V6 (1700-word, 66-line and 40-line caps), V8 (exactly four role files; plan-review, scripts and tests unchanged since `b1f871d`).
- **T3:** n/a: runs the existing `verify_plan.py`.

## Manual steps
1. **Manual 1 (after T1):** open T1's subagent transcript (T1's Agent result names an `output_file`, a JSONL file; search it for the three calls) and confirm the three nested calls behind the Probe line really ran: an Agent call to `Explore`, a SendMessage to `probe-explorer` answered with no tool call, and an Agent call made inside `probe-consultant`. The Probe line is self-reported.
2. **Manual 2 (next 3 plans, together with advisor Manual 1):** at least one at `mid`/`high` with web research. For each, read the `Planner:` line: explorers, follow-ups, consult, tokens; confirm no cap was exceeded and the spec Context records each consultant's advice; count `consult 2` and `blocked:` replies; on the first web-research run note whether the researcher ran as `Explore` (F6). Compare cost with the Cost note and Blocker+Major with the `strong` runs. Pass: no cap exceeded and the `mid` run's Blocker+Major not above the `strong` runs'. Feeds advisor Q1 and Q3 here.

## Todo
- [x] T1 probe line recorded: nesting, follow-up by message and depth-2 nesting work (V1)
- [x] T2 Roles table, return line, Planner line and four role files (V2-V9)
- [ ] Manual 1: nested calls confirmed in the T1 transcript
- [ ] Manual 2: three plans measured, caps and escalations counted

## As built
Probe: nest yes, message yes, nest2 yes
Probe replies: name: plan-tasks | description: >- | name: plan-tasks
Probe attempts 1 and 2 (2026-12-03) were inconclusive: attempt 1 got no reply from a nested Agent call; attempt 2 ran while the leftover `probe-explorer` agent from attempt 1 was still registered, so names collided and no reply arrived by message. The leftovers were stopped with TaskStop. Attempt 3 uses unique names and replies written to scratch files.


## Baseline
```text
b1f871da8037c3f7756b7b79430b1e46d1d44a0d
 M .claude/settings.json
?? .claude/hooks/notify.log.2026-12-01
?? .claude/hooks/perm-probe.py
?? docs/tasks/plan-plan-tasks-agents.md
?? docs/tasks/plan-plan-tasks-agents.spec.md
?? skills/.agent-usage.json
```

Deviation (2026-12-03, person chose "File replies" after T1): a nested Agent call returns only an ID and replies did not arrive by message in the probe attempts; with unique names and reply files all three probe steps passed. The spec text for F1-F4 was amended before T2: every role is `general-purpose` (Write needed for its reply file; `Explore` has no Write), each brief names `Reply file: ${XDG_RUNTIME_DIR:-/tmp}/plan-tasks/<slug>/<name>.md`, the caller waits with `ls` (at most 40 calls) and reads it, and no file means `blocked: no reply`. The plan file (approved in revu) still names the researcher as `Explore` in Risks and mentions `blocked: no web tool`; the spec text governs. Round-2 review leftovers (follow-up cap, 1700-word cap, researcher restart, consultant researcher type, E1 wording) were fixed in the spec before T1.

Planner: strong/high, 159989 tokens, explorers 0, follow-ups 0, consult 0, plan-review 0/9/6 (round 2 left 5 Major + 1 Nit, fixed in the spec before T1; round-1 ESCALATE M1-M4 kept as Open questions with their defaults, plan approved in revu)

T1 ran three times on cheap/low (Haiku): attempts 1-2 inconclusive, attempt 3 (file replies) passed V1. T2 ran on cheap/low (Haiku): V2-V9 passed, SKILL.md and the four role files per the amended spec. No tier escalations; the T1 retries were prompt fixes, not tier changes. advisor plan V1-V4 superseded by this plan (Q1 default).
