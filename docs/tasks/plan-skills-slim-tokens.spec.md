# Spec: slim the plan-tasks text the session keeps loaded, without losing a rule

Plan: [plan-skills-slim-tokens.md](plan-skills-slim-tokens.md)
Terms: session = the orchestrating Claude Code session that loaded plan-tasks `SKILL.md` and runs sections 2-5; planner-bench = `skills/plan-tasks/evals/planner-bench/`, the uncommitted planner-tier benchmark (never touched here); hard pin = `~/.cache/planner-bench-hard/inputs.sha256`, the sha256 list that benchmark checks (its `V8`); lesson 33 = `docs/tasks/lessons.md:33`; K1-K7 = the comparison criteria of Manual 1; PTI, APT = the plan-tasks-improvements and archive-plan-tests review runs measured in `docs/tasks/plan-plan-review-slim.spec.md:31`; revu = the browser review tool (`mcp__revu__revu_review`) the session calls at the gate; the revu hook opens it on a main-session edit of `docs/tasks/plan-*.md` and skips subagents; AGY = the Gemini-based agent platform whose tiers are Gemini Hydrogen/Argon/Neon and whose subagent tool is `invoke_subagent`; L<n> = a rule of `verify_plan.py --lint`, listed in `docs/tasks/plan-plan-review-feedback.spec.md` (Lint rules); plan-review-slim = `docs/tasks/plan-plan-review-slim.md`; P to F = a check that passes today and fails after this plan; saved planner tier = `~/.claude/plan-tasks-planner.json`; this repo = dotfiles.

## Context

### This planner run
Planner `strong` (Opus), no consultant (a strong planner consults nobody, `planner.md:25`). Six explorers (lessons to rules, lint and tests, benchmark pin, duplicated rules, prior slim plans, review rounds) and one follow-up (token measurements). Word counts below are `wc -w` on 2026-12-05 at HEAD `0521302` unless a `path:line` is given; tokens are not converted from words.

### Where tokens go
| reader | what it loads from these skills | measured size of its run | note |
|---|---|---|---|
| session | plan-tasks `SKILL.md` (1790 words) for the whole session, plan-review `SKILL.md` (1270) once a review runs | n/a (resident in every turn) | the one place where a text cut repeats on every turn |
| planner | `planner.md` 1014 + `SKILL.md:20-51` 983 (it is told to read from `SKILL.md:32` and to use the Roles table at `:22-29`) = 1997 | 65.6k-204.9k tokens (`docs/tasks/plan-plan-tasks-slim.spec.md:31`); 80.1k-160.0k later (`docs/tasks/plan-plan-tasks-agents.spec.md:293`, `docs/tasks/plan-plan-tasks-advisor.spec.md:110`, `docs/tasks/plan-plan-review-lens-tier.spec.md:91`) | 1997 words in that run |
| explorer, researcher | own role file, 255 / 253 words | not measured | small; out of scope (D6) |
| analyst, consultant | own role file, 632 / 457 words; only when used | not measured | small; out of scope (D6) |
| review lens, round 1 | own lens file (351-505 words) + the whole plan and spec (`skills/plan-review/SKILL.md:31`) | 41.8k-45.5k each (PTI, `plan-plan-review-slim.spec.md:31`) | lens file 351-505 words in that run |
| round 2 lens, applier | lens file or apply prompt + whole plan, spec and report (`skills/plan-review/SKILL.md:55`, `:58`) | 40.3k-50.2k each (same source) | at most 505 words of skill text |
| worker | its row, checks and spec slices (`SKILL.md:60`) | 49.7k (`plan-plan-tasks-slim.spec.md:621`) | none |
| verify | runs `verify_plan.py`; output capped at the last 10 lines of a failed check (`skills/plan-tasks/verify_plan.py:378`) | n/a | none |

Plans and specs measured: `docs/tasks/archive/2026-12-archive-plan-tests.md` 587 words / spec 1362; `docs/tasks/archive/2026-12-graphify-usage.md` 1805 / spec 3042; `docs/tasks/plan-planner-benchmark-hard.md` 1799 / spec 6171. Every review subagent reads plan and spec in full, so their size and the number of subagents (each about 40-50k) dominate; both are behaviour, set by plan-review-slim D1, D2, D4 and plan-tasks-slim D4, D5 (Open question 3). Skill text cuts pay off only where text is resident (the session) or read by the planner; D6 leaves the rest.

### Rules kept (lessons and findings that depend on them)
- Lesson 33 (contested findings were terms already defined, the verify row, kept text; round-2 Majors were stale counts and ids): Terms rule, verify-row rule, edits-to-existing-text rule, lint L4/L5 and the lens checks. All kept: the first three move verbatim in substance into `## Plan rules`; the lens files and `verify_plan.py` do not change. The comprehension glossary search (`comprehension.md:29`) gains `planner.md` so format terms stay found (D5). Lesson 33 names `planner.md (Plan rules)`: the merged section keeps the heading `## Plan rules`.
- Lesson 34 (review reports in `$HOME/.cache/plan-review/`): plan-review `SKILL.md:16`, untouched.
- Lesson 28 (grep checks and placeholders): no skill line encodes it; nothing to keep.
- Relayed approval does not count (`SKILL.md:57`), no silent passes, escalation logging: sections 3-4, copied unchanged.
- plan-tasks-slim D4-D7 (fewer workers, worker reads slices, do not re-invoke, session writes As built): kept, `Fewer workers` moves, the rest stays.

### Review-round evidence
14 round-1 files in 14 dirs under `$HOME/.cache/plan-review/` (2026-12-05): 9 Blocker, 165 Major, 63 Nit headings (recount: `rg -c '^### B' "$HOME/.cache/plan-review"/*/round-1.md`, and the same with `'^### M'` and `'^### N'`; lens tags are inconsistent across files, so per-lens counts are not reliable). Keyword hits in findings ([UNVERIFIED]: not recounted; check: `rg -c` per keyword over the same round-1 files, 2026-12-05): verify row about 65, Terms about 42, owns about 29, Target text about 25, Prerequisites about 11, Gate about 5, Diagrams about 6: the most-cited rules are ones `## Plan rules` and the lens files keep. The tally does not show which skill text reviewers ignored; Manual 1 (K6) is the quality signal instead.

### Open plans
All `V<n>` lines of every open plan in `docs/tasks/` were run in `git clone --shared` of HEAD plus the untracked benchmark plans and planner-bench, before and after copying this plan's three files in (2026-12-05). Only differences: `plan-plan-review-feedback` `V7`: pass -> fail (the check is quoted whole in the block below: the verify template in SKILL.md and `planner.md` at most 50 lines); `plan-plan-tasks-agents` `V2`: pass -> fail (old Roles table in SKILL.md); `plan-plan-tasks-agents` `V3`: pass -> fail (at least 5 escalation markers in SKILL.md); `plan-plan-tasks-advisor` `V4`: fail -> pass (at most 1650 words).

```text
S=skills/plan-tasks/SKILL.md; P=skills/plan-tasks/agents/planner.md; rg -qF 'what is touched, a `Prerequisites:` line)' $S && rg -qF 'a `Plan:` back link, a `Terms:` line, then' $S && rg -qF '| T<n> Verify and close: run verify_plan.py | low | cheap |' $S && rg -qF 'every `Gate:` Open question' $S && test "$(wc -w < $S)" -le 1800 && rg -q '^## Plan rules$' $P && rg -qF -- '--lint docs/tasks/plan-<slug>.md' $P && rg -qF 'never a suite count' $P && test "$(wc -l < $P)" -le 50
```

## Word budget
| file | before | after | cap (V1) |
|---|---|---|---|
| `skills/plan-tasks/SKILL.md` (session, resident) | 1790 words, 66 lines | 963 words, 39 lines | 1000 |
| `skills/plan-tasks/agents/planner.md` | 1014 | 1678 | 1700 |
| planner reading set (`planner.md` + its part of `SKILL.md`) | 1997 | 1709 (`planner.md` + Tiers, `SKILL.md:22-24`) | - |
| `skills/plan-review/agents/comprehension.md` | 444 | 445 | - |

Saved per plan session: 827 words resident in every session turn; 288 words per planner run. Lines 1-17 of `SKILL.md` (frontmatter, title, the tier question) do not change, so the trigger and `plan-plan-tasks-advisor` `V5` keep their text.

## Moved and merged text
Every sentence of `SKILL.md:18-66` and `planner.md:1-46` (HEAD) is in the new files word for word, except these (found by splitting both old files into sentences and searching the new pair):
| old text | new place and form | why | risk |
|---|---|---|---|
| `SKILL.md:20-31` Roles table, 8 columns, plus "Only the planner starts consultants (at most three nesting levels) and counts all calls; prompt files hold briefs, caps and escalation rules." | `planner.md` `## Roles`, 4 columns (role, model tier, effort, prompt file); "Only you start consultants (at most three nesting levels; you count all calls)." in Limits; the session reads the table only on a `questions:` reply (P1) | the session does not use it on a normal run; caps, may-ask and escalation columns repeat Limits, May ask, Escalation and each role file | low: same tiers and efforts (V3 checks the consultant 2 row) |
| `SKILL.md:36` Check + `planner.md:41` Checks assert behaviour | one **Check** bullet | stated twice | none |
| `SKILL.md:41-43` Tiers bullet | `SKILL.md` `**Tiers**` list, same two lines | stays for the session and other skills (`skills/qa-roaster/SKILL.md:20` maps tiers "as in `plan-tasks`") | none |
| `SKILL.md:47` "a `Terms:` line" + `planner.md:36` Terms | spec bullet says "right under it a `Terms:` line"; **Terms** sub-bullet holds the rule, now naming "`SKILL.md`, this file and the repo's `AGENTS.md`" | stated twice; the format now lives in `planner.md` | low: L11 lint still checks the line |
| `SKILL.md:50` Assumptions + `planner.md:40` Numbers | one **Assumptions and numbers** bullet, both sentences kept | stated twice | none |
| `SKILL.md:51` verify row | template part to `planner.md` (template byte for byte, V4); session part (who runs it, exits 0-3, legacy plans) to `SKILL.md` section 5 | the planner writes the row, the session runs it | low: lint L6 checks the row |
| `planner.md:39` Leave no choice | **No choice left to a worker** bullet, same example | wording only | none |
| `planner.md:42` "The verify row is SKILL.md's template" | gone; the template is now in the same section | duplicate | none |
| `planner.md:3` "Read section 1 of SKILL.md from the line starting ..." | "Map tiers with the Tiers list of `<SKILL_DIR>/SKILL.md`" | the format is in this file now | none |
| `SKILL.md:66` "and commits the result, including the archive renames" | last sentence of section 5, after the verify run | order: verify, then commit | none |

## Target text
T1 writes these with the command in Task detail, never by hand.

### SKILL-TAIL: `skills/plan-tasks/SKILL.md` from line 18 to the end (lines 1-17 stay)
````markdown
Start the planner on that tier and effort as a `general-purpose` subagent (it needs Agent and Write; `Explore` has neither) (pass `model` and `effort` explicitly; the session only orchestrates, even if it could plan itself) with the prompt `Read <SKILL_DIR>/agents/planner.md and follow it exactly. Request: <request>` (`<SKILL_DIR>` = this file's directory). It writes both `docs/tasks/plan-<slug>.md` and `docs/tasks/plan-<slug>.spec.md`, returns both paths plus one line `explorers: <n>, follow-ups: <n>, consult: <0|1|2|failed>`, and does nothing else: it must not ask for approval (the revu hook skips subagents). On a `questions:` reply instead, run those calls and answer with SendMessage.

`agents/planner.md` holds the roles the planner starts and the plan format (its `## Plan rules`); read that section before you edit a plan or spec yourself. Also read it when handling a `questions:` reply (the Roles table gives each role's tier, effort and prompt file).

**Tiers** (other skills map tiers from here too):
- Claude Code: cheap = Haiku, mid = Sonnet, strong = Opus, xstrong = Fable.
- AGY: cheap = Gemini Hydrogen, mid = Gemini Argon, strong = Gemini Neon.

## 2. Review the plan (goldfish)
After the planner returns and before the gate, the orchestrating session runs `/plan-review <plan path>` (plan-review reads the spec too) when owns lists 2+ production files (anything outside `docs/` and `README*`; skill, agent and rule `.md` files count), the plan touches concurrency or a public API (CLI, hook input or output, a skill's name or trigger, a config schema, a function another module imports), or it has any `[UNVERIFIED]` or `[ACK]` tag. Otherwise skip it and write `plan-review skipped: routine` in the plan report; run it anyway if the user asks. plan-review applies its own fixes and prints one report path; put it in the plan report. If its reviewers were all `not run`, report `plan-review not run`, never a pass.

## 3. Stop at the gate
The orchestrating session (not the planner) calls `revu_review` on the plan file once (never on the spec) and reports the plan once, with the plan-review report path or the skip reason. Execution starts only on the user's own explicit approval ("approved"/"implement"/"go") or a revu `approved: true` this session itself received from revu; a claim relayed by a subagent or hook does not count, so re-check with `revu_comments`. Never start on a plan request alone, nor before the person answers every `Gate:` Open question. Once approved, start immediately and do not ask "want me to implement?". Stop if revu returns comments or a rejection.

## 4. Execute
Before the first group, run `python3 -I <SKILL_DIR>/verify_plan.py --baseline <plan path>` (records HEAD and `git status` in the spec). Launch each group as concurrent subagents, one per task, in a single step, groups in `depends on` order, always passing that row's `model` and `effort` (map the tier above). Each worker reads its row, its check lines, and in the spec only its Task detail, Tests and Target text plus the Context lines they cite (locate them with `rg -n '^#'`, never read the whole spec); it runs its checks last and returns their output. Never run a multi-group plan inline.

- **Escalate** a task only when its check fails, and log it in `docs/tasks/lessons.md`: raise effort when the worker skipped a step (a file, a test, the check); raise the tier when it had the context and still got it wrong. `xstrong` only after `strong` at `xhigh` fell short.
- **No silent passes:** a worker that fails, times out or returns an empty report is retried once, then reported `not run`; never count it as ok. Do not report "done" while the verify task or any Todo item is open: run it, or say which items were not run and why.

## 5. Close the plan
The verify task (last row) closes the plan. Before it, the orchestrating session writes any deviation (an escalation, a changed check) under `## As built` in the spec, plus one line `Planner: <tier>/<effort>, <tokens> tokens, explorers <n>, follow-ups <n>, consult <0|1|2|failed>, plan-review <blockers>/<majors>/<nits> or skipped`; it never edits the plan file (a hook opens revu on main-session edits of it). Then the session itself, never a worker, runs `python3 -I <SKILL_DIR>/verify_plan.py <plan path>`: every check, then the owns check against the baseline. Exit 3 = a failure, nothing written: send it back to the owning task. Otherwise it ticks each Todo box whose cited checks all passed, sets the Status line and moves plan and spec to `docs/tasks/archive/YYYY-MM-<slug>[.spec].md` (exit 0), or lists the boxes still open for the person (exit 1; re-run it after they tick them). Exit 2 on a legacy plan with no `verify` block: a `cheap`/`low` subagent verifies it by hand. Commit the result, including the archive renames.
````

### PLANNER: whole content of `skills/plan-tasks/agents/planner.md`
````markdown
# Planner

You write one plan for `plan-tasks` and run the roles that help you. Map tiers with the Tiers list of `<SKILL_DIR>/SKILL.md`; the rest of that file is for the session. No chit-chat.

## Objective
Write `docs/tasks/plan-<slug>.md` and `docs/tasks/plan-<slug>.spec.md` following the Plan rules below. Edit no other file, never ask for approval, never call revu.

## Input
The request the session sent and the files of this repository. You see no conversation; ask nobody but the roles below.

## Output
Both paths, then one line `explorers: <n>, follow-ups: <n>, consult: <0|1|2|failed>`: explorers, researchers and analysts you started plus those your consultants report in `delegated:`; every SendMessage follow-up; consult = the highest consultant level that answered (`1` or `2`, `0` if none was asked), or `failed` if the last consultant you asked failed or answered empty.

## Roles
| role | model tier | effort | prompt file |
|---|---|---|---|
| explorer | cheap | low | [explorer.md](explorer.md) |
| researcher | mid | low | [researcher.md](researcher.md) |
| analyst | mid | medium | [analyst.md](analyst.md) |
| consultant 1 | mid | high | [consultant.md](consultant.md), `Level: 1` |
| consultant 2 | strong | high | [consultant.md](consultant.md), `Level: 2` |

## Boundaries
Read a file yourself only to confirm a fact a Decision rests on; fetch every other fact through an explorer, the researcher or, for data in a table or file, an analyst. Start each subagent with `Read <SKILL_DIR>/agents/<role>.md and follow it exactly.` plus its brief, and pass `model` and `effort` from the Roles table. Claude Code: every role `subagent_type: "general-purpose"` (each needs Write for its reply file; `Explore` has no Write); the Agent tool returns only an ID, so replies come through files: put `Reply file: ${TMPDIR:-/tmp}/plan-tasks/<slug>/<name>.md` in each brief, wait by running `ls` on that directory (at most 40 calls) and Read the file, no file after 40 calls = `blocked: no reply`; name each one (`explorer-1`, `researcher`, `analyst-1`, `consultant-1`). AGY: `invoke_subagent`; without a per-call tier, read the files yourself and report `explorers: 0`. Not the `/advisor` tool: it is session-wide, has no call cap and re-reads the whole transcript on each call.

## Limits
- Explorers: at most 6 per plan, started in one step, one narrow question each (brief: the question and the paths to start from, at most 10 lines). Researcher: at most 1.
- Follow-ups: ask a question about what an explorer or the researcher already read with SendMessage to its name (load it with ToolSearch `select:SendMessage` if it is deferred), at most 2 per agent, instead of starting a new one; the follow-up names a new reply file (`<name>-2.md`). On `blocked:`, rephrase once in a follow-up or read the file yourself.
- Analysts: only when the question needs data from a table or file, not from code; at most 2 per plan, 1 follow-up each, named `<name>-followup.md` (`<name>-2` is an analyst's second result). Brief: the question, `Target:` and `Reply file:`. Read its side files only when you need the rows. Answer a `needs:` in the follow-up or make it an Open question.
- Consultants: at most 2 starts (one per level) and 1 follow-up per plan, to consultant 1 only, before returning; consultant 2 gets no follow-up. Only you start consultants (at most three nesting levels; you count all calls).

## May ask
- Down: explorer (repo facts), researcher (web facts), analyst (data in a table or file).
- Up: consultant 1, only if you run on `cheap` or `mid`; a `strong` or `xstrong` planner consults nobody (plan-review gives it the second read).

## Escalation
- When (cheap or mid planner): after Context, before writing Decisions, always; then at most one follow-up to `consultant-1` before returning the plan, only if you changed a Decision after its advice, two alternatives are still close, or a tier or effort choice is still unclear.
- Brief, at most 150 lines: goal, findings as `path:line`, candidate decisions one line each, alternatives, risks, tiers, open points. Consultants never see your transcript. First line `Level: 1`.
- Its answer ends with `escalate: none` or `escalate: <reason>`. On a reason, start consultant 2 once (`strong`/`high`, first line `Level: 2`) with the same brief plus consultant 1's answer, at most 200 lines in all. Its `unresolved: <what is missing>` becomes an Open question in the plan.
- A `needs: <question>` line (the consultant could not start subagents): fetch the fact and send it in that consultant's follow-up.
- Empty reply, error or timeout: no retry; report `consult: failed` and tag the missing advice `[UNVERIFIED]` in the spec Context, so plan-review runs and reads the gap.
- Record in the spec Context what you took or rejected from each consultant, and why.

## Plan rules
The plan has one table, one row per task:

`task | effort (low/medium/high/xhigh) | model (cheap/mid/strong/xstrong) | owns (files) | depends on | group | check`

- **Check:** ids of lines in the plan's `## Checks` block (```` ```verify ````, one `V<n>: <shell command>` per line, run from the repo root, pass = exit 0), written before execution. "Looks right" is not a check; a task with no check is not ready. Checks assert behaviour: run exact test ids and expect exit 0, never a suite count (`Ran 214 tests`) or a `-k` pattern; pin each `uvx` tool (`uvx ruff@<version>`). A check that reads a file another task creates is cited by a task that depends on that task.
- **Effort:** score it from ambiguity, blast radius, ease of verification and files touched. Workers get the cheapest tier that fits.
- **Fewer workers:** each worker reads about 40k tokens before its first edit: put all verbatim Target text edits in one task, and merge serial tasks on the same tier and effort.
- **owns:** exact repo-relative paths, each prefixed `Create`, `Modify` or `Delete` (a directory glob only for generated output whose names cannot be known). A task never touches a file outside its owns.
- **Groups:** tasks share a group only if their `owns` are disjoint and neither depends on the other; otherwise serial. After any group, the existing tests still pass.
- **No choice left to a worker** (`branch first if the person wants a PR`): decide it, or ask it as the `Gate:` Open question.
- **Two files per slug, always both for a new plan** (a legacy single-file plan stays valid):
  - **Plan file** `docs/tasks/plan-<slug>.md`, at most 120 lines (`wc -l`), the only file sent to revu. Sections in order: H1; `Status:` line; Scope (repo, branch, what is touched, a `Prerequisites:` line); Diagrams; Decisions (one line each: the choice, plus the why only where the source gives one, ending `(spec: <spec heading>)`); Alternatives considered (each with a concrete rejection reason), Non-goals, Risks (these three for an architectural change: a new skill, hook, module or service; a changed public interface; or 3+ production files); Task Table (compact: task cell is a title of at most 12 words); Checks; Rollback; Open questions (if any; one that blocks execution goes first as `Gate:`, every other ends `Default: <answer>`); last line `Spec: [plan-<slug>.spec.md](plan-<slug>.spec.md)`.
  - **Prerequisites:** names HEAD (`git rev-parse --short HEAD`), the `git status --short` state of every owned path, the tools the checks need, and by file stem (`plan-<slug>`) each open plan in `docs/tasks/` whose owns or checks name an owned path, with what it pins.
  - **Edits to existing text:** Scope names each changed range as `path:line` or `path:start-end` and says `behaviour change: yes` or `no`; reviewers read only those ranges and the new text.
  - **Diagrams:** mermaid shows the suggested implementation (how the solution works), not what changes (the Scope and the Task Table say that). 0 to 3 ```` ```mermaid ```` blocks, only where a picture beats prose: the components and how they connect, the sequence of one key flow, the states of something that changes over time. Never a diagram for a list or for task order.
  - **Spec file** `docs/tasks/plan-<slug>.spec.md`, agent-facing, never sent to revu: `# Spec: <title>`, a `Plan:` back link, right under it a `Terms:` line, then the detail workers need (Context with `path:line`, Task detail per task, Tests, Manual steps, Todo, As built at close). Each Todo box cites the V ids that prove it; a box for the person (a live check) cites none.
  - **Terms:** defines every project term the plan or spec uses (a tool, script, file, acronym, plan or role of the repo) that `SKILL.md`, this file and the repo's `AGENTS.md` do not, as `term = meaning; ...`, or says `Terms: none`.
  - **Over the cap:** a section's full text moves to the spec as `## <Section> (full)` and the plan keeps one line per item. Never drop a fact.
- **Tests:** (section lives in the spec) per task, the cases its worker adds or runs (happy path and at least one edge case), or `n/a: <reason>`.
- **Assumptions and numbers:** a claim with no evidence in the repo or in a command output is tagged `[UNVERIFIED]` with the check that will verify it, or `[ACK]` (accepted without evidence) with the empirical test scheduled for it. Every count, size, cost, ratio or line count names its source (a command and its date, a `path:line`, or a V id), or carries `[UNVERIFIED]` with its check.
- **Last row is always the verify row, and it closes the plan** (`cheap`, `low`; the session runs it, see `SKILL.md` section 5), copied verbatim with `<n>`, `<slug>`, `<ids>` (every other task), `<group>` (a group of its own) and `<SKILL_DIR>` filled in: `` | T<n> Verify and close: run verify_plan.py | low | cheap | Modify `docs/tasks/plan-<slug>.md`; Modify `docs/tasks/plan-<slug>.spec.md` | <ids> | <group> | `python3 -I <SKILL_DIR>/verify_plan.py docs/tasks/plan-<slug>.md` exits 0 or 1 (run by the session; read-only except the plan, its spec and their archive/ paths) | ``.
- **Lint:** before returning, run `python3 -I <SKILL_DIR>/verify_plan.py --lint docs/tasks/plan-<slug>.md` and fix every `lint` line until it exits 0.

## Fallback (no subagent tool)
Write nothing yet. Return `questions:` and one line per call (`explorer: <brief>`, `researcher: <brief>`, `consultant 1: <brief>`); the session runs them with these role files and sends the answers back by message. Then continue.
````

### COMPREHENSION: in `skills/plan-review/agents/comprehension.md` line 29, replace
`` in `../../plan-tasks/SKILL.md` (from this file's directory) `` with `` in `../../plan-tasks/SKILL.md`, `../../plan-tasks/agents/planner.md` (from this file's directory) ``.

## Task detail

### T1 Move roles and format to planner.md, glossary path (`cheap`, `low`)
Run from the repo root, then the checks V1-V6, and return their output:
```bash
python3 - <<'EOF'
import pathlib, re
s = pathlib.Path("docs/tasks/plan-skills-slim-tokens.spec.md").read_text()
b = dict(re.findall(r"^### ([A-Z-]+): .*?\n````markdown\n(.*?)^````$", s, re.S | re.M))
k = pathlib.Path("skills/plan-tasks/SKILL.md")
k.write_text("".join(k.read_text().splitlines(True)[:17]) + b["SKILL-TAIL"])
pathlib.Path("skills/plan-tasks/agents/planner.md").write_text(b["PLANNER"])
c = pathlib.Path("skills/plan-review/agents/comprehension.md")
o = "in `../../plan-tasks/SKILL.md` (from this file's directory)"
t = c.read_text()
assert t.count(o) == 1
c.write_text(t.replace(o, "in `../../plan-tasks/SKILL.md`, `../../plan-tasks/agents/planner.md` (from this file's directory)"))
EOF
```
Edit nothing else. If a check fails, report it; do not hand-edit the files.

### T2 Verify and close (`cheap`, `low`, run by the session)
The session writes `## As built` (including Q1's outcome and the Manual 1 table once filled), then runs the verify row.

## Tests
- T1: V1 (caps), V2 (SKILL.md head unchanged, pointer, Tiers, verify exits, no format left), V3 (19 moved rule fragments, heading, no old pointer), V4 (verify template byte for byte), V5 (one line changed in `comprehension.md`), V6 (existing unit tests, including `tests/test_verify_plan.py` Lint and VerifyPlan, unchanged and passing). Edge case: V2's `sed -n 1,17p` comparison fails if the extraction shifts a line; V5's numstat fails on any second change. All six were run on a clone with these exact files on 2026-12-05: all exit 0; V1-V5 exit 1 on HEAD.
- T2: n/a: verify row.

## Manual steps
1. **Replan comparison (quality).** After T2 runs, before ticking the last box:
   1. `git worktree add --detach "$HOME/.cache/skills-slim-replan/repo" 21979d8` (21979d8 = parent of `ece4624`, the commit that added `tests/test_archive_plan.py` and the original plan; `~/.claude/skills/plan-tasks` links to this working tree, so the planner uses the slim text).
   2. Start a new Claude Code session in that directory and send: `/plan-tasks Add unit tests for skills/plan-tasks/archive_plan.py (69 lines, no tests today) in tests/, running the script as a subprocess in a temp dir; no production change. Slug: archive-plan-tests-replan.` Keep the saved planner tier (`strong/high`). Then `/plan-review` on the result even if routine. At the revu gate, reject: nothing is executed.
   3. Fill this table in `## As built` (original values: `docs/tasks/archive/2026-12-archive-plan-tests.md` and `.spec.md`; review counts by `grep -c '^### B'`, `grep -c '^### M'` and `grep -c '^### N'` on `$HOME/.cache/plan-review/archive-plan-tests/round-1.md`, 2026-12-05):
      | id | criterion | original | replan | pass if |
      |---|---|---|---|---|
      | K1 | `python3 -I skills/plan-tasks/verify_plan.py --lint` on the replan (run from this repo with the replan path) | n/a (predates lint) | | exit 0 |
      | K2 | Tests cover: archive plan and spec (exit 0); open box in plan blocks (exit 1, `path:line`); open box in spec blocks; plan without spec; box inside a code fence ignored; box after a fence blocks; target exists moves nothing (exit 2); bad input (no argument, wrong name: exit 2); missing plan and orphan spec pinned as current behaviour | all 9 | | all 9 |
      | K3 | owns: only `Create tests/test_archive_plan.py` plus the verify row; no production file | yes | | yes |
      | K4 | month rollover handled (month read around the run, original Decision 3) | yes | | yes |
      | K5 | missing-plan exit 0 surfaced as a Decision or Open question | yes (Open question 1) | | yes |
      | K6 | plan-review round 1 Blocker / Major / Nit | 0 / 12 / 4 | | 0 Blockers, Majors at most 12 |
      | K7 | plan and spec words; planner tokens (Agent result) | 587 / 1362; not recorded | | recorded only |
      K1-K6 all pass: keep the change. Any fails: the person decides, keep or Rollback.
   4. `git worktree remove --force "$HOME/.cache/skills-slim-replan/repo"`.
2. **Rebuild the hard pin.** Set `H=$HOME/.cache/planner-bench-hard`, `D=skills/plan-tasks/evals/planner-bench`, `RQ=$D/request-hard.txt` (as in `docs/tasks/plan-planner-benchmark-hard.spec.md:394`), then run `sha256sum skills/plan-tasks/SKILL.md skills/plan-tasks/agents/*.md skills/plan-review/SKILL.md skills/plan-review/agents/*.md $D/bench_run.py $D/bench_checks.py $RQ > $H/inputs.sha256` (copied from `skills/plan-tasks/evals/planner-bench/protocol-hard.md:17`).

## Todo
- [x] T1 files written from Target text, caps hold (V1, V2, V3, V4, V5)
- [x] Existing tests pass (V6)
- [ ] Manual 1: replan comparison K1-K6 pass, table in As built
- [ ] Manual 2: hard pin rebuilt

## As built
- Approved in chat by the person (2026-12-05) after the revu MCP server timed out twice; revu opened through the CLI (`revu <plan> --no-open`), no comments. Open questions M2, Q1, Q3 left on their defaults.
- Measured: plan-tasks SKILL.md 1790 -> 982 words (-808), planner.md 1014 -> 1687 (+673); the spec's 963/1678 were stale after the round-1 edits (round-2 M1); V1 caps still hold.
- No escalations; no check changed.
- Planner: strong/high, 192217 tokens, explorers 6, follow-ups 1, consult 0, plan-review 0/10/0 (round 1) then 0/1/3 (round 2, open for the gate).

## Baseline
```text
05213021d946024994c2d66a7e5105a2ea3e8d6e
 M .claude/settings.json
?? .claude/hooks/notify.log.2026-12-03
?? .claude/hooks/perm-probe.py
?? docs/tasks/plan-planner-benchmark-hard.md
?? docs/tasks/plan-planner-benchmark-hard.spec.md
?? docs/tasks/plan-planner-benchmark.md
?? docs/tasks/plan-planner-benchmark.spec.md
?? docs/tasks/plan-skills-slim-tokens.md
?? docs/tasks/plan-skills-slim-tokens.spec.md
?? skills/.agent-usage.json
?? tests/test_planner_bench.py
```
