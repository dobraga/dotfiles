# Spec: simplify the plan-tasks skill (fewer words, no diff reviewer, one escalation rule)

Plan: [plan-plan-tasks-improvements.md](plan-plan-tasks-improvements.md)

Terms: **orchestrating session** = the main Claude Code (or AGY) session that runs `plan-tasks`; **worker** = the subagent that executes one Task Table row; **verify task** = the last row; **revu** = the local browser review tool, opened by `.claude/hooks/revu-plan.sh` on main-session writes of `docs/tasks/plan-*.md` (not `*.spec.md`, not from subagents); **AGY** = Antigravity CLI, which reads the same `skills/` folders.

Line numbers are from `skills/plan-tasks/SKILL.md` at `HEAD` `200d0a1` (72 lines, 1574 words by `wc -w`), read on 2026-12-03.

## Context

### Research (sources read with WebFetch/WebSearch on 2026-12-03)
| # | Source | What was taken | Used in |
|---|---|---|---|
| R1 | https://code.claude.com/docs/en/sub-agents | A per-invocation `model` and `effort` parameter overrides the subagent definition; a subagent does not see the conversation, so rules must be restated in the delegation prompt; Explore starts without CLAUDE.md. | Keep "pass `model` and `effort` explicitly" and the planner prompt rule "must not ask for approval" (D10) |
| R2 | https://code.claude.com/docs/en/model-config | Effort levels `low, medium, high, xhigh, max` on current models; `medium` default, `high` "where verification matters"; `opusplan` = Opus to plan, Sonnet to execute. | D2 (column uses the tool's values); strong planner + cheap workers kept |
| R3 | https://claude.com/blog/claude-model-and-effort-level-in-claude-code | "Pick a higher effort level if Claude got it wrong by skipping a file"; "Pick a larger model when the problem is genuinely hard"; the diagnostic "did it not *try* hard enough, or did it not *know* enough?"; no fixed order between the two. | D3 |
| R4 | https://www.anthropic.com/engineering/multi-agent-research-system | Multi-agent runs use about 15x the tokens of chat; subagents need an objective, an output format and boundaries; "most coding tasks involve fewer truly parallelizable tasks than research"; explicit scaling rules stop over-investment in simple queries. | D4 (cut a subagent per task), D5 (output format), D8 (keep plan-review conditional) |
| R5 | https://www.anthropic.com/research/building-effective-agents | Find "the simplest solution possible", add complexity only when it "demonstrably improves outcomes"; evaluator-optimizer fits only with clear evaluation criteria. | D4 (an LLM reviewer without a runnable criterion goes; the owns check is runnable) |
| R6 | https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices | "Claude is already very smart", challenge each paragraph's token cost; consistent terminology; SKILL.md body under 500 lines; prefer scripts for deterministic operations and validation loops. | D6 (drop mermaid syntax), D2 (one effort vocabulary), keep `archive_plan.py`, reject a reference-file split |
| R7 | https://code.claude.com/docs/en/best-practices | "Give Claude a check to run"; "A reviewer that's asked to find problems will always find *something*. If you fix every finding, you end up with extra abstraction layers"; "Handing the same task to a subagent doesn't make the answer any better. A fresh reviewer does help". | Keep the `check` column and plan-review; D4 |
| R8 | https://code.claude.com/docs/en/common-workflows | Plan mode is read-only and makes no edits until the user approves. | Keep the gate (section 3) unchanged |
| R9 | https://github.com/github/spec-kit/blob/main/templates/tasks-template.md | Task format `[ID] [P?] [Story] Description`; `[P]` = "different files, no dependencies"; exact file paths in each task. | Validates `group` + `owns` (no change) |
| R10 | https://kiro.dev/docs/specs/ | requirements/design/tasks files; "Waves execute sequentially; tasks within a wave execute concurrently" from a dependency graph; Quick Spec skips approval gates. | Validates groups; Quick Spec rejected (the gate is the person's rule) |
| R11 | https://github.com/Fission-AI/OpenSpec | proposal/specs/design/tasks per change; an archive command moves a finished change to a dated `archive/` folder; positions itself as lighter than Spec Kit. | Validates `archive_plan.py` (D10) |
| R12 | https://martinfowler.com/articles/exploring-gen-ai/sdd-3-tools.html | "I'd rather review code than all these markdown files"; one workflow for every problem size is "a sledgehammer to crack a nut"; agents often do not follow all spec instructions. | Prefer removing text; keep the 120-line cap; reject more file types |
| R13 | https://aider.chat/2024/09/26/architect.html | Architect/editor split (plan with one model, edit with another) raised pass rates; the editor can be picked by cost. | Validates strong planner + cheap verbatim workers (T1, T2 are `cheap`) |
| R14 | https://docs.cline.bot/features/plan-and-act | Separate models for Plan and Act; Plan mode cannot modify files; small obvious fixes skip planning. | Validates `AGENTS.md` Rule of Three (no change) |
| R15 | https://cursor.com/blog/plan-mode | Plan mode writes a Markdown plan "with file paths and code references" and editable to-dos, reviewed inline before building. Forum reports (https://forum.cursor.com/t/plan-mode-does-not-finalize-the-to-do-list/137002, search snippet only) say agent-kept to-dos fall out of sync. | Validates revu review of the plan; keep archiving in a script, not in agent prose |
| R16 | https://docs.bmad-method.org/explanation/quick-flow and https://tessl.io/registry/skills/github/bmad-code-org/BMAD-METHOD/bmad-dev-story | Quick Flow for small work, escalating to a full spec when larger; the dev-story skill records one `baseline_commit` per story and ticks tasks only after tests pass. [UNVERIFIED] both from search snippets: the quick-flow page returned 404 on fetch. Check: open both URLs in a browser. | D4 (one baseline per run, not per worker) |

### Audit (how the skill is used in practice)
Evidence commands were run from the repo root on 2026-12-03.
- Usage: 37 open plans at the top of `docs/tasks/` before this one; only 3 use the two-file form (`plan-gpui-kit-hcl`, `plan-install-split`, and `plan-plan-spec-split` describing it). `docs/tasks/archive/` has no file added since `archive_plan.py` landed (`02fe6f2`, 2026-12-02).
- Routing is followed: `skills/.agent-usage.json` `routes` shows 9 of 198 `general-purpose` calls and 3 of 111 `Explore` calls with `inherit/inherit` (no model passed). The tier rules work; only their wording changes.
- Tests: `python3 -m unittest discover -s tests` -> `Ran 196 tests`, `OK`. No test covers `skills/plan-tasks/`; `skills/plan-tasks/evals/triggers.jsonl` is gitignored (`.gitignore:16`) and needs a live `claude` to run.
- Cross-references that must survive: `skills/plan-review/SKILL.md:28` and `skills/qa-roaster/SKILL.md:20` map tiers "as in `plan-tasks`" (needs the Tiers bullet); `skills/plan-review/agents/implementation-readiness.md:27` checks the table columns and a `cheap`/`low` verify last row (unchanged); `AGENTS.md:5,8` defer to `/plan-tasks` for the gate and archive (unchanged).

| id | Where (old line) | Finding | Change |
|---|---|---|---|
| A1 | 14-17 | Planner default: 4 lines, 3 branches, 141 words; the "change" path and the first-run path are the same two questions written twice. Added by `3f02023` and `200d0a1` (2026-12-02/03). | D1: one paragraph, same behaviour. Removed phrases: "Remembered choice", "overwrite the file, so the last choice stays the default" (now "Write every new choice to the file"). |
| A2 | 23, 45 | Column says `low/med/high`, but line 45 needs `xhigh` and the Agent tool takes `medium` (R2). | D2: `effort (low/medium/high/xhigh)`. |
| A3 | 27, 45, 61, 63, 72 | One escalation rule stated four times ("Raise effort before switching model", "`xstrong` only after...", "effort first, then tier" twice); section 6 asks to log wrong efforts in `lessons.md`, which has no such entry (`command rg -ci effort docs/tasks/lessons.md` -> 0). | D3: one Escalate bullet in section 4 with the R3 diagnostic and the lessons log; section 6 deleted. |
| A4 | 62-63 | Per-worker baseline + per-task LLM diff reviewer (about 160 words, the longest paragraph). Never recorded in any plan: `command rg -il "diff review" docs/tasks` finds only the plans that designed it and an unticked gpui Todo box (`plan-gpui-kit-hcl.spec.md:621`). Concurrent workers share the tree, so a worker's baseline can contain a sibling's half-done edits. Its one mechanical finding (a path outside owns) is runnable; the rest (YAGNI, missing test) is the open-ended review R7 warns about. | D4: orchestrator records one baseline; verify step 1 checks changed paths against the union of owns. Removed: "**Baseline:**", "**Diff review:**", the reference to plan-review's "Isolation section". |
| A5 | 59, 61 | "Escalate ... only when its check fails" but no step says who runs a task's check before the verify task; workers' output format is unspecified (R4). | D5: worker "runs its `check` last and returns the check's output". |
| A6 | 34 | Diagrams bullet spends about 45 words on mermaid syntax examples Claude already knows (R6). | D6: examples removed, rule kept. |
| A7 | 28, 38, 45 | Groups rule split over two bullets; "cheapest tier that fits" sits apart from Effort. "never guess" in Effort adds nothing to "score it from...". | D7. |
| A8 | 48-53 | Review triggers as a 4-item list plus 2 trailing sentences; the 2+ production files trigger fires on almost every plan (a change plus its test is already 2). | D8: same four triggers in one paragraph; "through a subagent" detail left to plan-review. |
| A9 | 66, 68-72 | "Do not report done..." repeats the verify bullet; section 5 repeats "closing is done by the verify task". | D9: folded into "No silent passes"; section 5 one line. |
| A10 | 19, 32-36, 39-44, 56 | Two-file split (decided 2026-12-02 with recorded alternatives), plan sections, Tests, Assumptions, verify steps 2-3, gate text, tier map, description. | D10: kept word for word. |

## Target text
The new body of `skills/plan-tasks/SKILL.md`. Lines 1-12 (frontmatter, blank line, H1, blank line) stay as they are. The T1 block replaces old lines 13-45 (from `## 1. Write the plan` through the line `- Workers use the cheapest tier that fits...`), keeping one blank line before `## 2.`. The T2 block replaces everything from `## 2. Review the plan (goldfish)` to the end of the file; the file ends with one newline. Copy each block exactly, byte for byte (the `~~~` fence lines are not part of it).

### T1: section 1
<!-- target:T1 -->
~~~markdown
## 1. Write the plan (always via a subagent)
Planner tier and effort are saved in `~/.claude/plan-tasks-planner.json`, `{"model": "<cheap|mid|strong|xstrong>", "effort": "<low|medium|high>"}`. A tier or effort named in the request wins. Otherwise ask with AskUserQuestion: when the file exists, one question (the saved default, named, e.g. "strong/high", first and recommended, or change it); with no file, or after "change", one call with two questions: tier (cheap/mid/strong/xstrong with their model names, recommend `strong`) and effort (low/medium/high, recommend `high`). Write every new choice to the file.

Start a subagent on that tier and effort (pass `model` and `effort` explicitly; the session only orchestrates, even if it could plan itself). It writes both `docs/tasks/plan-<slug>.md` and `docs/tasks/plan-<slug>.spec.md`, returns both paths, and does nothing else: it must not ask for approval (the revu hook skips subagents).

The plan has one table, one row per task:

`task | effort (low/medium/high/xhigh) | model (cheap/mid/strong/xstrong) | owns (files) | depends on | group | check`

- **Check:** one yes/no, runnable check per task (a command with an expected result, e.g. `pytest tests/x.py` passes, `rg foo` returns nothing), written before execution. "Looks right" or "is clean" is not a check. A task with no check is not ready.
- **Effort:** score it from ambiguity, blast radius, ease of verification and files touched. Workers get the cheapest tier that fits.
- **owns:** exact repo-relative paths, each prefixed `Create`, `Modify` or `Delete` (a directory glob only for generated output whose names cannot be known). A task never touches a file outside its owns.
- **Groups:** tasks share a group only if their `owns` are disjoint and neither depends on the other; otherwise serial. After any group, the existing tests still pass.
- **Tiers:**
  - Claude Code: cheap = Haiku, mid = Sonnet, strong = Opus, xstrong = Fable.
  - AGY: cheap = Gemini Hydrogen, mid = Gemini Argon, strong = Gemini Neon.
- **Two files per slug, always both for a new plan** (a legacy single-file plan stays valid):
  - **Plan file** `docs/tasks/plan-<slug>.md`, at most 120 lines (`wc -l`), the only file sent to revu. Sections in order: H1; `Status:` line; Scope (repo, branch, what is touched); Diagrams; Decisions (one line each: the choice, plus the why only where the source gives one, ending `(spec: <spec heading>)`); Alternatives considered (each with a concrete rejection reason), Non-goals, Risks (these three for an architectural change: a new skill, hook, module or service; a changed public interface; or 3+ production files); Task Table (compact: task cell is a title of at most 12 words); Rollback; Open questions (if any); last line `Spec: [plan-<slug>.spec.md](plan-<slug>.spec.md)`.
  - **Diagrams:** mermaid shows the suggested implementation (how the solution works), not what changes (the Scope and the Task Table say that). 0 to 3 ```` ```mermaid ```` blocks, only where a picture beats prose: the components and how they connect, the sequence of one key flow, the states of something that changes over time. Never a diagram for a list or for task order.
  - **Spec file** `docs/tasks/plan-<slug>.spec.md`, agent-facing, never sent to revu: `# Spec: <title>`, a `Plan:` back link, then the detail workers need (Context with `path:line`, Task detail per task, Tests, Verification, Manual steps, Todo, As built at close).
  - **Over the cap:** a section's full text moves to the spec as `## <Section> (full)` and the plan keeps one line per item. Never drop a fact.
- **Tests:** (section lives in the spec) per task, the cases its worker adds or runs (happy path and at least one edge case), or `n/a: <reason>`.
- **Assumptions:** a claim with no evidence in the repo or in a command output is tagged `[UNVERIFIED]` with the check that will verify it, or `[ACK]` (accepted without evidence) with the empirical test scheduled for it.
- **Last row is always a verify task, and it closes the plan** (`cheap`, `low`; read-only except the plan, its spec and their `archive/` paths):
  1. Run every task's `check` plus every command in Verification (read from the spec), and check that every path changed since the baseline (`git diff --name-only <sha>` plus `git ls-files --others --exclude-standard`, minus paths already in the baseline status) is in some task's owns; report pass/fail with evidence per line and send failures back to the owning task.
  2. Tick only the Todo boxes it confirmed with evidence (live checks stay for the person), set the plan's Status line (what is verified, what is NOT tested live) and list any deviations from the plan under `## As built` in the spec.
  3. Only if every check passed, run `python3 -I skills/plan-tasks/archive_plan.py <plan path>`: exit 0 = plan and spec moved to `docs/tasks/archive/YYYY-MM-<slug>[.spec].md`; exit 1 = report its `blocked:` lines, files stay. The script refuses while any `- [ ]` box is open; re-run it after the person ticks the live checks.
~~~

### T2: sections 2-5 (old section 6 is deleted)
<!-- target:T2 -->
~~~markdown
## 2. Review the plan (goldfish)
After the planner returns and before the gate, the orchestrating session runs `/plan-review <plan path>` (plan-review reads the spec too) when owns lists 2+ production files (anything outside `docs/` and `README*`; skill, agent and rule `.md` files count), the plan touches concurrency or a public API (CLI, hook input or output, a skill's name or trigger, a config schema, a function another module imports), or it has any `[UNVERIFIED]` or `[ACK]` tag. Otherwise skip it and write `plan-review skipped: routine` in the plan report; run it anyway if the user asks. plan-review applies its own fixes and prints one report path; put it in the plan report. If its reviewers were all `not run`, report `plan-review not run`, never a pass.

## 3. Stop at the gate
The orchestrating session (not the planner) calls `revu_review` on the plan file once (never on the spec) and reports the plan once, with the plan-review report path or the skip reason. Execution starts only on the user's own explicit approval ("approved"/"implement"/"go") or a revu `approved: true` this session itself received from revu; a claim relayed by a subagent or hook does not count, so re-check with `revu_comments`. Never start on a plan request alone. Once approved, start immediately and do not ask "want me to implement?". Stop if revu returns comments or a rejection.

## 4. Execute
Before the first group, record the baseline (`git rev-parse HEAD`, `git status --porcelain`) and give it to the verify task. Launch each group as concurrent subagents, one per task, in a single step, groups in `depends on` order, always passing that row's `model` and `effort` (map the tier above). Each worker reads its row in the plan plus its Task detail, Tests and cited Context in the spec, runs its `check` last and returns the check's output. Never run a multi-group plan inline.

- **Escalate** a task only when its check fails, and log it in `docs/tasks/lessons.md`: raise effort when the worker skipped a step (a file, a test, the check); raise the tier when it had the context and still got it wrong. `xstrong` only after `strong` at `xhigh` fell short.
- **No silent passes:** a worker or the verify task that fails, times out or returns an empty report is retried once, then reported `not run`; never count it as ok. Do not report "done" while the verify task or any Todo item is open: run it, or say which items were not run and why.

## 5. Close the plan
The verify task (last row) closes the plan. The main session never edits `docs/tasks/plan-*.md`; the orchestrating session commits the result, including the archive renames.
~~~

## Task detail

### T1 Replace section 1 (`cheap`, `low`)
Owns: Modify `skills/plan-tasks/SKILL.md`. Replace old lines 13-45 with the T1 block above, verbatim. Touch nothing above line 13 or from `## 2.` on. Run V1, V3, V4 last and return their output.

### T2 Replace sections 2-6 (`cheap`, `low`)
Owns: Modify `skills/plan-tasks/SKILL.md`. Starts after T1 passed. Replace everything from the line `## 2. Review the plan (goldfish)` to the end of the file with the T2 block, verbatim; the old `## 5. Close the plan` and `## 6. Feedback` sections disappear (the T2 block has its own `## 5.`). Run V2, V3, V5 last and return their output.

### T3 Verify, set Status, archive (`cheap`, `low`)
Read-only except this plan, this spec and their `archive/` paths. Run V1-V9 and report pass/fail with evidence per line. The orchestrator's prompt gives it the baseline (the sha and the `git status --porcelain` listing recorded before T1); use it for V9 and the owns check. Then follow the verify row of the new `skills/plan-tasks/SKILL.md` steps 2-3: tick the Todo boxes it proved, set the plan's `Status:` line ("validated by checks only, NOT tested live" plus what passed), write `## As built` here if anything differs, and run `python3 -I skills/plan-tasks/archive_plan.py docs/tasks/plan-plan-tasks-improvements.md` only if every V passed (it will report `blocked:` while Manual 1 is open; that is expected).

## Tests
- T1: n/a: a Markdown skill has no unit tests; the happy path is V1 (block present), the edge cases are V3 (frontmatter untouched) and V4 (old phrases gone, no duplicate left behind).
- T2: n/a: same; V2 (block present), V3, V5 (removed phrases gone), V6 (no leftover old sections inflate the size).
- T3: n/a: read-only verify task.

## Verification
Run from the repo root; needs `python3`, `rg`, `sha256sum`, `wc` and a `tests/` directory. `command rg` bypasses the rtk rewrite hook (`docs/tasks/lessons.md`, install-split lesson).
- V1 T1 block present: `python3 -I -c "import re,pathlib as P;s=P.Path('docs/tasks/plan-plan-tasks-improvements.spec.md').read_text();b=re.search(r'<!-- target:T1 -->\n~~~markdown\n(.*?)\n~~~\n',s,re.S).group(1);print(b in P.Path('skills/plan-tasks/SKILL.md').read_text())"` prints `True` (prints `False` on `HEAD`).
- V2 T2 block present: the V1 command with `target:T2` prints `True`.
- V3 frontmatter unchanged: `head -10 skills/plan-tasks/SKILL.md | sha256sum` prints `f938612ce98d1bd02714b0034aff06ecf4dd10ad14a7e7290412539c54169880`.
- V4 section 1 phrases gone: `command rg -n -F -e 'Remembered choice' -e 'Raise effort before switching model' -e 'flowchart LR' -e 'effort (low/med/high)' -e 'Workers use the cheapest tier' skills/plan-tasks/SKILL.md` prints nothing (exit 1).
- V5 section 2-6 phrases gone: `command rg -n -e 'Diff review' -e '\*\*Baseline:\*\*' -e 'Isolation section' -e '^## 6\. Feedback' -e 'effort first, then tier' -e 'Closing is done by' skills/plan-tasks/SKILL.md` prints nothing (exit 1).
- V6 size: `wc -l < skills/plan-tasks/SKILL.md` prints at most 56 and `wc -w < skills/plan-tasks/SKILL.md` at most 1360 (baseline 72 and 1574; target 54 and 1341).
- V7 cross-references intact: `command rg -c 'mapped from the tier as in .plan-tasks.' skills/plan-review/SKILL.md skills/qa-roaster/SKILL.md` prints 1 for each file, and `command rg -c 'Claude Code: cheap = Haiku' skills/plan-tasks/SKILL.md` prints 1.
- V8 tests: `python3 -m unittest discover -s tests` ends with `OK` (baseline `Ran 196 tests`); run V9 before V8 so test caches cannot affect it.
- V9 owns: `git status --porcelain` differs from the baseline the orchestrator recorded before T1 only by ` M skills/plan-tasks/SKILL.md` and this plan's two files (or their `archive/` renames).

## Manual steps
1. On the next real multi-task plan, run `/plan-tasks` and check: the planner question still appears with the saved default first; workers return their check output; the verify task reports the owns check; count escalations and note any spurious one caused by a check that needed another task (closes the `[ACK]` and `[UNVERIFIED]` risks). Tick the box below.
2. Open both R16 URLs in a browser and confirm they say what R16 records; if not, delete R16's claims. Tick the box below.

## Todo
- [x] T1 section 1 replaced (V1, V3, V4)
- [x] T2 sections 2-6 replaced (V2, V3, V5)
- [x] T3 V1-V9 pass, Status set
- [ ] Manual 1 checked on the next real plan (person)
- [ ] Manual 2 R16 URLs checked (person)

## As built
- Word count is 1347 (`wc -w`), not the planned 1341. Lines are 54 as planned. V6 caps at 1360, so it passes. The difference is wording in the T1/T2 blocks, which are verbatim (V1 and V2 print `True`).
- Verify run 2026-12-03 on HEAD `200d0a1` plus the working-tree edit to `skills/plan-tasks/SKILL.md`: V1-V9 pass. V9 showed no new paths beyond ` M skills/plan-tasks/SKILL.md` and this plan's files. Allowed extras (`.claude/hooks/notify.log.2026-12-01`, `.claude/hooks/perm-probe.py`, `skills/.agent-usage.json`) were already in the baseline.
