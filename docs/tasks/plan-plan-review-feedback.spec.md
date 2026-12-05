# Spec: plan-tasks and plan-review rules from past plan-review runs, plus a plan lint

Plan: [plan-plan-review-feedback.md](plan-plan-review-feedback.md)
Terms: round file = one plan-review report, `<report dir>/<slug>/round-<n>.md`, with findings B1, M1, N1 (Blocker, Major, Nit) and a category each; `<dir> R<n> <id>` = finding `<id>` in round `<n>` of review dir `<dir>`; PROPOSE FIX, CONTEST, ESCALATE, DECLINE = the categories of plan-review `SKILL.md` section 4; lens = one plan-review reviewer (comprehension, implementation readiness, zoom-out), one file each in `skills/plan-review/agents/`; glossary = the files the comprehension lens greps before it calls a term undefined; lint = `skills/plan-tasks/verify_plan.py --lint <plan>`, rules L1-L12 below; evidence file = `docs/tasks/archive/2026-12-plan-review-feedback.evidence.md`; hard benchmark = `docs/tasks/plan-planner-benchmark-hard.md`, whose run pins the skill files in `~/.cache/planner-bench-hard/inputs.sha256`; `theft-data` = a plan in another (work) repo being executed with these skills; agents plan = `docs/tasks/plan-plan-tasks-agents.md` (its SKILL.md and role-file edits are staged, not committed); analyst plan = `docs/tasks/plan-plan-tasks-analyst.md` (applied to the worktree on 2026-12-05, unstaged); revu = the browser review tool; the gate = plan-tasks `SKILL.md` section 3; Gate question = an Open question whose text starts `Gate`, answered by the person before execution; `<PLAN_TASKS_DIR>` = `<SKILL_DIR>/../plan-tasks` as seen from plan-review. `<SKILL_DIR>` = the directory holding the SKILL.md being read (`skills/plan-tasks` or `skills/plan-review`); `<repo root>` = `git rev-parse --show-toplevel`. pin = a sha256 or text check of a skill file recorded by another plan, which fails when the file changes; pin check = that check; Manual box = a Todo box for the person (no V cited).

## Context
Read on 2026-12-05, worktree on HEAD `b1f871d`. Planner: strong; no consultant (a strong planner consults nobody, `agents/planner.md` May ask); 5 explorers, 0 follow-ups; their replies are in `/run/user/1000/plan-tasks/plan-review-feedback/`. During planning another session applied the analyst plan (analyst plan Status `checks pass` on 2026-12-05, Manual boxes open): `skills/plan-tasks/SKILL.md` went from 1661 to 1697 words and `agents/planner.md` from 675 to 754 words (`wc -w`, before and after), with no line-number shift at the anchors below (`rg -n`).

### Round files
- `/run/user/1000/plan-review/` held 12 dirs and 24 round files on 2026-12-05 (`ls */round-*.md`); 11 are the request's evidence; `plan-tasks-analyst` appeared during planning.
- 8 dirs review dotfiles skill plans: archive-plan-tests, graphify-usage, plan-review-lens-tier, plan-review-slim, plan-tasks-advisor, plan-tasks-agents, plan-tasks-improvements, plan-tasks-slim; 16 files, 1373 lines (`wc -l`, 2026-12-05). None contains `theft`, a `#####` line, an open box, or a work repo name (`rg -i 'snowflake|gemini-backend|ml-tagging|ml-pipelines|grievance'`: no match).
- planner-benchmark, planner-benchmark-hard and theft-data review plans about work repos; this repo is public (`gh repo view --json visibility`: `PUBLIC`), so those three go to the cache copy only.
- ESCALATE today: all 26 ESCALATE ids of 6 round-1 reports are under their plan's `## Open questions` (explorer-4), so the copy works; what is missing is a list at the top of the report and a check before revu.
- Round 2 today: 8 of 11 dirs ran comprehension only; archive-plan-tests and plan-tasks-improvements ran all three lenses, plan-review-slim ran comprehension and zoom-out (explorer-4, Reviewer Status rows). plan-review `SKILL.md:57` names one comprehension reviewer.

### Evidence, per requested item
1. **Terms:** plan-review-slim R1 B1 ("the implementer cannot finish T4 without reading another skill"; ESCALATE: "defined in `skills/plan-tasks/SKILL.md` (verify row)"), B2 (tiers; "defined in ... (Tiers bullet)"), M7 (goldfish, defined in plan-review `SKILL.md`), M9 (rtk, explained in `docs/tasks/lessons.md`); plan-tasks-slim R1 B1 (`archive_plan.py` exit codes, "defined in ... verify row step 3"), M6; graphify-usage R1 M3 (AGY, the ty hook: "project conventions (`AGENTS.md`, `docs/tasks/lessons.md`, ...)"); archive-plan-tests R1 M8, M12 contested and R2 M9 raised them again. Blockers and Majors for terms the glossary already defines.
2. **Verify row:** archive-plan-tests R1 M3 ("`(+ their archive/ paths)` gives no exact paths or Create marks"), M7, R2 M3 (not read-only); plan-review-lens-tier R1 M6; plan-tasks-advisor R1 B1 ("exits 0, or 1 with only Manual boxes open is not defined"), M1 (archive Creates unreachable, Status writer ambiguous); plan-tasks-improvements R1 M3, M4, R2 M1 (archive paths marked Create while the check expects exit 1), R2 M6; theft-data R1 M18 (Modify on plan and spec, not depending on every task; contested from SKILL.md); declined again in planner-benchmark R1 N5, plan-tasks-agents R1 N4, plan-review-slim R1 N1. Every plan writes the row its own way and every review argues about it.
3. **Consistency after edits:** archive-plan-tests R2 M1 (the last row says `V1-V4` while the spec has a fifth check), R2 M2 ("all five" boxes, the Todo has six); plan-tasks-advisor R2 M1 (Scope "Touched" says SKILL.md only, T2 owns plan and spec); planner-benchmark-hard R1 M1, M9. Stale counts, ids and Scope that a script can find.
4. **Checks:** plan-tasks-slim R1 N2 (`Ran 214 tests` and unpinned `uvx ruff` are fragile; declined as the convention); archive-plan-tests R1 M4, M5 (`-k` by name); graphify-usage R1 M8 (an exact output line), M9 (whole suite with uncommitted edits); theft-data R1 M7 (a check of one task reads a file another task creates, and the two run in parallel).
5. **Prerequisites:** plan-review-lens-tier R1 M1 (depends on uncommitted advisor-plan edits); graphify-usage R1 M5 (tools, no baseline step); plan-tasks-agents R1 M4 (breaks the open advisor plan's checks); theft-data R1 M10 (cloud access and review files in a session scratchpad); also plan-tasks-advisor R1 M6, plan-tasks-improvements R1 M15, planner-benchmark R1 M5.
6. **Conditional decisions:** archive-plan-tests R1 M11 and plan-tasks-improvements R1 M12 ("branch first ... if the person wants a PR"); theft-data R1 N2 (Open question 1 is a gate before T1 but sits at the end).
7. **Numbers:** theft-data R1 M1 (plan and spec give different character counts), M11 (a remainder stated as a result, not derived), M12 (a ratio stated for the whole dataset, true for two splits only); plan-review-lens-tier R1 M7 and R2 M1 (cost arithmetic not reproducible, a cache price that contradicts its source).
8. **Unchanged text:** plan-tasks-improvements R1 M5-M11 (M6-M11 contested as "existing sentence ... kept word for word"), R2 M7 ("same points as round 1 M7, M9, M10, M11, M14").
9. **ESCALATE:** copied today (above), but buried among findings, and the chat line shows counts only.
10. **Round 2:** lens sets differ by run (above); in plan-tasks-improvements R2 the zoom-out lens repeated round-1 contests (M7) and re-proposed merging tasks (M8).

### Repo facts
- `skills/plan-tasks/SKILL.md`: 66 lines, 1697 words (`wc -l -w`, 2026-12-05, worktree). Anchors: line 45 (plan file sections), 47 (spec file), 51 (verify row), 57 (the gate).
- `skills/plan-tasks/agents/planner.md`: 36 lines, 754 words; `## Fallback (no subagent tool)` at line 35.
- `skills/plan-tasks/verify_plan.py`: 249 lines; `CHECK` :26, `_tick` :215, `VERIFY_BLOCK` :29, `TABLE_HEADER` :35, `main` :39 (`--baseline` parsed at :50), `_checks` :126, `_owns` :193, `_ids` :229; exit codes in the docstring :11-12.
- `tests/test_verify_plan.py`: class `VerifyPlan` :43 builds a temp git repo in `setUp`; `run_script` :62 runs `sys.executable -I` on the script; fixtures `PLAN` :11, `SPEC` :31.
- `python3 -I` implies `-P`, so the script directory is not on `sys.path`: a sibling `lint_plan.py` could not import from `verify_plan.py` (why lint is a mode).
- `python3 -m unittest tests.test_verify_plan.VerifyPlan.test_bad_input` runs one test by id (no `tests/__init__.py`), checked 2026-12-05.
- `skills/plan-review/SKILL.md`: 1097 words; anchors at lines 16 (report path), 39 (Reviewer Status), 42 (Applied), 48 (ESCALATE), 54 (apply), 57 (round 2), 60 (output).
- Lens files: comprehension 33 lines (:23 Lens, :29 check 1, :32 check 4, :33 check 5); implementation readiness 34 lines (:26 check 1, :27 check 2, :33 check 8, :34 check 9); zoom-out 31 lines (:31 check 6).
- `docs/tasks/lessons.md`: 31 lines of bullets, no headings, ends with a newline. `AGENTS.md` at the repo root; no `CLAUDE.md`.
- Hard benchmark: `~/.cache/planner-bench-hard/inputs.sha256` exists; its plan is `Status: draft` with an empty `## As built` (2026-12-05), so the run has not finished.
- Open plans that own or pin owned paths: an `_owns` and verify-block scan of `docs/tasks/plan-*.md` (2026-12-05) found the ones listed under Prerequisites in the plan.
- GNU coreutils 9.4 (`cp --version`): `cp -rn` copies without overwriting.

### Word budget
Dry run (2026-12-05, every Old block replaced by its New block in memory on the worktree files, K1 appended; each Old block occurred once): `skills/plan-tasks/SKILL.md` 1697 -> 1790 words, 66 lines; `agents/planner.md` 754 -> 1014 words, 36 -> 46 lines; plan-review `SKILL.md` 1097 -> 1272 words, 60 -> 61 lines; comprehension 327 -> 444 words, readiness 359 -> 505, zoom-out 264 -> 351; `docs/tasks/lessons.md` 31 -> 34 lines. V7 caps SKILL.md at 1800 words and `planner.md` at 50 lines.

## Lint rules (T2)
`--lint` reads the plan and its spec and writes nothing. Definitions:
- Prose: text outside lines fenced by ```` ``` ```` (a line whose stripped form starts with three backticks toggles the fence, as in `_tick`), with inline code spans removed.
- Task Table: the first table whose header matches `TABLE_HEADER`; cells split on `|` and stripped; columns found by header name (`task`, `effort`, `model`, `owns`, `depends on`, `group`, `check`); task id = the leading `T<n>` of the task cell. Verify row = its last row.
- Owns entries: each `Create`, `Modify` or `Delete` word applies to every backticked path after it until the next such word.
- Depends-on closure of a row: the `T<n>` ids in its depends-on cell, followed transitively.

Rules; each problem prints one line `lint L<n>: <message naming the item>`:
- **L1:** every non-blank line of the ```` ```verify ```` block matches `CHECK`, and the ids are `V1` to `Vn` in order, without gap or repeat.
- **L2:** every V id (ranges such as `V2-V4` expanded, as `_ids` does) in the prose of the plan and the spec exists in the verify block.
- **L3:** every verify id is cited by the check cell of a row other than the verify row.
- **L4:** in the prose of the plan and the spec, `all <N> <noun>` with noun `Todo boxes`, `boxes`, `V checks`, `checks` or `tasks`, and `<N> Todo boxes` or `<N> V checks` (case-insensitive; N = digits or `one` to `twelve`), equals the actual count: boxes = lines matching `^\s*[-*] \[[ x]\]` in the spec prose; checks = verify lines; tasks = Task Table rows.
- **L5:** the plan's `## Scope` section (up to the next `## ` heading) names every owns path of the rows other than the verify row: the full path or its file name occurs in it, after each backticked token holding one `{a,b,...}` group is expanded; a path holding `*` is skipped.
- **L6:** the verify row equals the template, cell by cell: task `T<n> Verify and close: run verify_plan.py`; effort `low`; model `cheap`; owns ``Modify `<plan>`; Modify `<spec>` `` with the repo-relative paths of this plan and spec; depends on = every other task id, joined by `, `; a group used by no other row; check ``  `python3 -I <dir>/verify_plan.py <plan>` exits 0 or 1 (run by the session; read-only except the plan, its spec and their archive/ paths) `` where `<dir>` has no spaces.
- **L7:** the plan has a line containing `Prerequisites:`; each other `plan-*.md` (not `*.spec.md`) in the plan's directory whose owns or verify block contains an owns path of a non-verify row of this plan is named on that line by its file stem (`plan-<slug>`), with no letter, digit, `_` or `-` right before or after it. A path matches by equality with an owns entry (prefix Create/Modify/Delete stripped), or as a whole token in the other plan's verify block; no glob or directory matching.
- **L8:** no verify command contains `Ran <digits> test`; a command containing `unittest` or `pytest` has no `-k` option (`-k` as a word or `-k=`); every command containing `uvx` also contains `@` or `==`.
- **L9:** for each non-verify row X and each V id in its check cell: when that V command contains a path another row Y owns as `Create`, Y is in X's depends-on closure.
- **L10:** in the plan's `## Open questions` section, list items (lines starting `- `): an item whose text after `- ` and an optional `**` starts with `Gate` never follows another item; every other item contains `Default:`.
- **L11:** the spec has a line starting `Terms: ` at column 1.
- **L12:** the plan has at most 120 lines (newline count, as `wc -l`).

Exit 0 and one line `lint: clean` when nothing is found; exit 3 after the lines otherwise; exit 2 (and no lint lines) for bad usage, a missing plan or spec, no verify block or no Task Table, as the other modes do.

## Target text
T1 applies each edit with the Edit tool: `old_string` = the Old block, `new_string` = the New block, each block's text exactly as between its fence lines (fence lines excluded). Every Old block occurs once in its file (dry run, 2026-12-05).

### E1 `skills/plan-tasks/SKILL.md` (line 45, Scope)
Old:
```text
Scope (repo, branch, what is touched); Diagrams;
```
New:
```text
Scope (repo, branch, what is touched, a `Prerequisites:` line); Diagrams;
```

### E2 `skills/plan-tasks/SKILL.md` (line 45, Open questions)
Old:
```text
Open questions (if any); last line
```
New:
```text
Open questions (if any; one that blocks execution goes first as `Gate:`, every other ends `Default: <answer>`); last line
```

### E3 `skills/plan-tasks/SKILL.md` (line 47, Terms)
Old:
```text
a `Plan:` back link, then the detail
```
New:
```text
a `Plan:` back link, a `Terms:` line, then the detail
```

### E4 `skills/plan-tasks/SKILL.md` (line 51, verify row template)
Old:
```text
their `archive/` paths). The orchestrating session runs it
```
New:
```text
their `archive/` paths), copied verbatim with `<n>`, `<slug>`, `<ids>` (every other task), `<group>` (a group of its own) and `<SKILL_DIR>` filled in: `` | T<n> Verify and close: run verify_plan.py | low | cheap | Modify `docs/tasks/plan-<slug>.md`; Modify `docs/tasks/plan-<slug>.spec.md` | <ids> | <group> | `python3 -I <SKILL_DIR>/verify_plan.py docs/tasks/plan-<slug>.md` exits 0 or 1 (run by the session; read-only except the plan, its spec and their archive/ paths) | ``. The orchestrating session runs it
```

### E5 `skills/plan-tasks/SKILL.md` (line 57, Gate questions)
Old:
```text
Never start on a plan request alone.
```
New:
```text
Never start on a plan request alone, nor before the person answers every `Gate:` Open question.
```

### P1 `skills/plan-tasks/agents/planner.md` (new section before line 35)
Old:
```text
## Fallback (no subagent tool)
```
New:
```text
## Plan rules
- Terms: the spec's `Terms:` line, right under `Plan:`, defines every project term the plan or spec uses (a tool, script, file, acronym, plan or role of the repo) that SKILL.md and the repo's `AGENTS.md` do not, as `term = meaning; ...`, or says `Terms: none`.
- Prerequisites: the Scope line names HEAD (`git rev-parse --short HEAD`), the `git status --short` state of every owned path, the tools the checks need, and by file stem (`plan-<slug>`) each open plan in `docs/tasks/` whose owns or checks name an owned path, with what it pins.
- Edits to existing text: Scope names each changed range as `path:line` or `path:start-end` and says `behaviour change: yes` or `no`; reviewers read only those ranges and the new text.
- Leave no choice to a worker (`branch first if the person wants a PR`): decide it, or ask it as a `Gate:` Open question placed before the others.
- Numbers: every count, size, cost, ratio or line count names its source (a command and its date, a `path:line`, or a V id), or carries `[UNVERIFIED]` with its check.
- Checks assert behaviour: run exact test ids and expect exit 0, never a suite count (`Ran 214 tests`) or a `-k` pattern; pin each `uvx` tool (`uvx ruff@<version>`). A check that reads a file another task creates is cited by a task that depends on that task.
- The verify row is SKILL.md's template, copied verbatim.
- Before returning, run `python3 -I <SKILL_DIR>/verify_plan.py --lint docs/tasks/plan-<slug>.md` and fix every `lint` line until it exits 0.

## Fallback (no subagent tool)
```

### R1 `skills/plan-review/SKILL.md` (line 16, report path)
Old:
```text
- Report path: `${XDG_RUNTIME_DIR:-/tmp}/plan-review/<slug>/round-<n>.md`,
```
New:
```text
- Report path: `$HOME/.cache/plan-review/<slug>/round-<n>.md` (kept across reboots),
```

### R2 `skills/plan-review/SKILL.md` (line 39, Escalated section)
Old:
```text
- `## Reviewer Status`: `| Lens | Status | Tier |`, status `completed`, `skipped` or `not run`.
```
New:
```text
- `## Reviewer Status`: `| Lens | Status | Tier |`, status `completed`, `skipped` or `not run`.
- `## Escalated`: filled in section 4.
```

### R3 `skills/plan-review/SKILL.md` (line 42, Lint section)
Old:
```text
- `## Applied`: finding ids, or `none`.
```
New:
```text
- `## Applied`: finding ids, or `none`; then `## Lint`: filled in section 5.
```

### R4 `skills/plan-review/SKILL.md` (line 48, ESCALATE)
Old:
```text
or it is context only a zero-context reviewer needs; goes to the user.
```
New:
```text
or it is context only a zero-context reviewer needs; goes to the user: add `- <id>: <question> Default: <your recommendation>` under `## Escalated`, or `- Gate <id>: <question>` when no default is safe.
```

### R5 `skills/plan-review/SKILL.md` (line 54, apply)
Old:
```text
Append every ESCALATE finding as a question under `## Open questions` in the plan file (create it at the end if missing), prefixed with its id. Change nothing else. Return the ids you applied." Write the ids under `## Applied`.
```
New:
```text
Copy every line under the report's `## Escalated` to `## Open questions` in the plan file (create it just before the last line `Spec:` if missing), `Gate` lines before every other question. Then run `python3 -I <PLAN_TASKS_DIR>/verify_plan.py --lint <plan path>` and fix only the count, id, range, Scope or Prerequisites entry, or question order each `lint` line names; run it once more. Change nothing else. Return the ids you applied and the last lint output." Write the ids under `## Applied` and that output under `## Lint` (`skipped` on exit 2, a legacy plan; `<PLAN_TASKS_DIR>` = `<SKILL_DIR>/../plan-tasks`).
```

### R6 `skills/plan-review/SKILL.md` (line 57, round 2)
Old:
```text
If any Blocker or Major was applied, run one comprehension reviewer (`cheap`, low) on the edited plan with the section 1 prompt plus: `Round 2: skip the prelude; report only defects in these applied edits or caused by them (a count, range, id, name or rule elsewhere in the plan or spec that no longer matches): <the Proposed edit text of every applied id>.` Write `round-2.md` (sections 2-3, no paraphrase, no resolve or apply).
```
New:
```text
If any Blocker or Major was applied, run round 2 on the edited plan: comprehension (`cheap`, low) always, plus implementation readiness (its section 1 tier, effort medium) when an applied edit changed the Task Table, a `verify` line or Target text; zoom-out never runs in round 2. Each gets the section 1 prompt plus: `Round 2: skip the prelude; report only defects in these applied edits or caused by them (a count, range, id, name or rule elsewhere in the plan or spec that no longer matches): <the Proposed edit text of every applied id>.` Write `round-2.md` (sections 2-3, a lens that did not run is `skipped (round 2)`; no paraphrase, no resolve or apply).
```

### R7 `skills/plan-review/SKILL.md` (line 60, chat line)
Old:
```text
(open: <n> Blocker, <n> Major)` (open = the last round's Blocker and Major findings that no applied edit fixed and that were not contested; ESCALATEd findings, findings whose edit is `not run`, and every round-2 finding count as open), plus a second line `not run: <lens>, ...` when any reviewer did not run.
```
New:
```text
(open: <n> Blocker, <n> Major; escalated: <ids or none>)` (open = the last round's Blocker and Major findings that no applied edit fixed and that were not contested; ESCALATEd findings, findings whose edit is `not run`, every round-2 finding and each line left under round 1's `## Lint` count as open), plus a second line `not run: <lens>, ...` when any reviewer did not run. Before printing, check that every escalated id is under the plan's `## Open questions`; if one is missing, run the section 5 subagent once more for those lines only.
```

### C1 `skills/plan-review/agents/comprehension.md` (line 23)
Old:
```text
Never search the code to fill a gap: a gap you had to fill is a finding.
```
New:
```text
Never search the code to fill a gap: a gap you had to fill is a finding (the glossary search in check 1 is the one exception).
```

### C2 `skills/plan-review/agents/comprehension.md` (line 29, check 1)
Old:
```text
1. Project-specific terms, tools, files or acronyms with no definition or link anywhere in the plan: Major (Blocker if a task depends on it).
```
New:
```text
1. Project-specific terms, tools, files or acronyms with no definition or link anywhere in the plan or the spec's `Terms:` line: Major (Blocker if a task depends on it). Before reporting one, search the glossary with `rg -n -i -F '<term>'` in `../../plan-tasks/SKILL.md` (from this file's directory), `<repo root>/AGENTS.md` and `<repo root>/docs/tasks/lessons.md`: a term defined there is a Nit at most, with that `path:line` as Evidence.
```

### C3 `skills/plan-review/agents/comprehension.md` (line 32, check 4)
Old:
```text
4. Text the plan says it keeps unchanged (existing wording carried over word for word) is out of scope: never a finding.
```
New:
```text
4. Edits to existing text: review only the lines the plan adds or changes (its Target text and the ranges its Scope names) and the plan's own sections; text it keeps word for word is never a finding, unless its Scope says `behaviour change: yes` for it or a changed line contradicts it.
```

### C4 `skills/plan-review/agents/comprehension.md` (after line 33, check 6)
Old:
```text
searching the plan and spec for these is allowed.
```
New:
```text
searching the plan and spec for these is allowed.
6. The last Task Table row, `Verify and close: run verify_plan.py`, is the plan-tasks verify row: its owns, depends on, check and the writes it allows are defined there and are never a finding.
```

### I1 `skills/plan-review/agents/implementation-readiness.md` (line 26, check 1)
Old:
```text
is a Blocker if it changes behaviour or an interface, else Major.
```
New:
```text
is a Blocker if it changes behaviour or an interface, else Major. A choice left for run time (`branch first if the person wants a PR`) counts, unless a `Gate:` Open question decides it first.
```

### I2 `skills/plan-review/agents/implementation-readiness.md` (line 27, check 2)
Old:
```text
the last row is a read-only `cheap`/`low` verify task. Missing: Major.
```
New:
```text
the last row is the plan-tasks verify row, `Verify and close: run verify_plan.py`, whose owns, depends on, check and the writes it allows are defined there and are never a finding. Missing: Major.
```

### I3 `skills/plan-review/agents/implementation-readiness.md` (line 33, check 8)
Old:
```text
a claim about external behaviour with neither evidence nor tag: Major.
```
New:
```text
a claim about external behaviour with neither evidence nor tag: Major. A number (count, size, cost, ratio, line count) with no source (a command, `path:line` or V id) and no tag: Major.
```

### I4 `skills/plan-review/agents/implementation-readiness.md` (after line 34, checks 10-11)
Old:
```text
without `Alternatives considered` (concrete rejection reasons), `Non-goals` and `Risks`: Major.
```
New:
```text
without `Alternatives considered` (concrete rejection reasons), `Non-goals` and `Risks`: Major.
10. Edits to existing text: review only the lines the plan adds or changes (its Target text and the ranges its Scope names) and the plan's own sections; text it keeps word for word is never a finding, unless its Scope says `behaviour change: yes` for it or a changed line contradicts it.
11. Round 2 (the prompt says `Round 2`): check only the listed edits and what they change (a row, a check, a count, an id); nothing else.
```

### Z1 `skills/plan-review/agents/zoom-out.md` (after line 31, checks 7-8)
Old:
```text
6. Altitude: code-level detail where an interface decision is missing: Nit.
```
New:
```text
6. Altitude: code-level detail where an interface decision is missing: Nit.
7. Edits to existing text: review only the lines the plan adds or changes (its Target text and the ranges its Scope names) and the plan's own sections; text it keeps word for word is never a finding, unless its Scope says `behaviour change: yes` for it or a changed line contradicts it.
8. The last Task Table row, `Verify and close: run verify_plan.py`, is the plan-tasks verify row: its owns, depends on, check and the writes it allows are defined there and are never a finding.
```

### K1 `docs/tasks/lessons.md` (append at the end of the file)
```text

- Plan reviews (16 round files of dotfiles plans, 2026-12-03..05, kept in `docs/tasks/archive/2026-12-plan-review-feedback.evidence.md`): most contested or escalated findings were terms that plan-tasks `SKILL.md`, `AGENTS.md` or this file already define, the verify row's owns and check, and old text a plan keeps; the round-2 Majors were counts, ids and Scope left stale by round-1 edits. The rules now live in `skills/plan-tasks/agents/planner.md` (Plan rules), `verify_plan.py --lint` and the plan-review lens files: when a review repeats one of these, fix the rule there, not only the plan.
- plan-review reports live in `$HOME/.cache/plan-review/<slug>/`; the old `${XDG_RUNTIME_DIR}` path is tmpfs and is lost on reboot. This repo is public: reviews of plans about work repos stay in that cache and are never copied into `docs/tasks/`.
```

## Task detail
- **T1 (cheap/low):** from the repo root, in this order.
  1. `R=/run/user/1000/plan-review; test "$(ls $R/{archive-plan-tests,graphify-usage,plan-review-lens-tier,plan-review-slim,plan-tasks-advisor,plan-tasks-agents,plan-tasks-improvements,plan-tasks-slim}/round-[12].md | wc -l)" -eq 16`. Fails: stop and report `round files lost`; edit nothing.
  2. Backups (outside the repo, never overwritten): `B=$HOME/.cache/plan-review-feedback/backup; for f in docs/tasks/lessons.md skills/plan-tasks/SKILL.md skills/plan-tasks/agents/planner.md skills/plan-review/SKILL.md skills/plan-review/agents/comprehension.md skills/plan-review/agents/implementation-readiness.md skills/plan-review/agents/zoom-out.md; do mkdir -p "$B/$(dirname "$f")" && cp -n "$f" "$B/$f"; done`.
  3. Cache copy of every round dir: `C=$HOME/.cache/plan-review; mkdir -p "$C" && cp -rn "$R"/. "$C"/`.
  4. Evidence file: `out=docs/tasks/archive/2026-12-plan-review-feedback.evidence.md; { printf '# Plan-review round files of dotfiles plans (2026-12-03..05)\n\nCopied verbatim from %s by plan-review-feedback T1; cited by that plan'"'"'s spec and by docs/tasks/lessons.md.\n\n' "$R"; for d in archive-plan-tests graphify-usage plan-review-lens-tier plan-review-slim plan-tasks-advisor plan-tasks-agents plan-tasks-improvements plan-tasks-slim; do for n in 1 2; do printf '##### %s/round-%s.md\n' "$d" "$n"; cat "$R/$d/round-$n.md"; printf '\n'; done; done; } > "$out"`.
  5. Edits E1-E5, P1, R1-R7, C1-C4, I1-I4, Z1 with the Edit tool (Target text); K1 appended to `docs/tasks/lessons.md` as written, starting with its blank line.
  6. Run V1, V2, V7, V8, V9 and return their output.
- **T2 (mid/high):** first `B=$HOME/.cache/plan-review-feedback/backup; for f in skills/plan-tasks/verify_plan.py tests/test_verify_plan.py; do mkdir -p "$B/$(dirname "$f")" && cp -n "$f" "$B/$f"; done`. Add `--lint` to `main` beside `--baseline` (one mode per call; usage line `verify_plan.py [--baseline|--lint] docs/tasks/plan-<slug>.md`) and a `_lint(root, plan, spec) -> int` with one small helper per rule as in Lint rules; reuse `_checks`, `_owns`, `_ids`, `VERIFY_BLOCK`, `CHECK`, `TABLE_HEADER`. The docstring gets the `--lint` usage line and one line per rule. The default and `--baseline` modes do not change (V3 runs their tests). Add the class `Lint` to `tests/test_verify_plan.py` as in Tests; keep `VerifyPlan` as is. Run V3-V6 last. If V5 (this plan) fails, compare each `lint` line with Lint rules: a wrong line is a lint bug to fix; a right one is reported in the return message (the plan is not in T2's owns).
- **T3 (session):** before it, the session writes under `## As built`: the answer to Gate Q1, any deviation, and the `Planner:` line (SKILL.md section 5 format); V ids of other plans go in backticks (L2 reads As built). Then `python3 -I skills/plan-tasks/verify_plan.py docs/tasks/plan-plan-review-feedback.md`. Exit 3: V1, V2, V7-V9 go back to T1, V3-V6 to T2. Exit 1: only Manual 1 is open; re-run after the person ticks it.

## Tests
- **T1:** n/a for new tests: Markdown text and file copies; V1 and V2 check the copies and the lessons bullets, V7-V9 the new text and the removed old text.
- **T2:** class `Lint` in `tests/test_verify_plan.py`, same temp-git-repo `setUp` as `VerifyPlan`, writing `docs/tasks/plan-foo.md` and its spec from the clean fixtures below; each test runs `--lint docs/tasks/plan-foo.md`.
  - `test_clean_plan_passes`: exit 0, stdout `lint: clean`.
  - `test_lint_legacy_plan_exits_2`: no verify block: exit 2, no `lint L` line.
  - One test per rule, named `test_l<n>_<what>`, each with one change to the clean fixture, expecting exit 3 and a line starting `lint L<n>:`; L1: a gap (`V1`, then `V3`); L2: T1's check cell cites `V1, V4`; L3: a third verify line cited by no row; L4: Scope says `all 4 tasks`; L5: T2 also owns `src/c.txt`, absent from Scope; L6: the verify row's effort is `medium`, and a second case with depends on `T1` only; L7: another plan `docs/tasks/plan-bar.md` whose Task Table owns `src/a.txt`; L8: three cases, a `Ran 3 tests` grep, a `python3 -m unittest -k foo`, a bare `uvx ruff check`; L9: T2 depends on `-`; L10: a `Gate` item after `Q2`, and a non-Gate item with no `Default:`; L11: spec without its `Terms:` line; L12: the plan padded past 120 lines.
  - Edge cases inside these: L4 does not fire on `all 3 tasks` (true count) and `two tasks` (no `all`); L7 does not fire when `plan-bar` is named on the Prerequisites line, nor when `plan-bar` owns only a glob such as `src/*.txt` (no match by equality); L8 does not fire on `uvx ruff@0.8.4 check`.
- Clean plan fixture (`docs/tasks/plan-foo.md`; written by the test, here inside a four-backtick fence):

````text
# Plan: foo

Status: draft

## Scope
- **Touched:** `src/a.txt`, `src/b.txt`
- **Prerequisites:** HEAD `abc1234`, clean; tools: none; open plans: none

## Task Table
| task | effort | model | owns | depends on | group | check |
|---|---|---|---|---|---|---|
| T1 Write a | low | cheap | Create `src/a.txt` | - | A | V1 |
| T2 Write b from a | low | cheap | Create `src/b.txt` | T1 | B | V2 |
| T3 Verify and close: run verify_plan.py | low | cheap | Modify `docs/tasks/plan-foo.md`; Modify `docs/tasks/plan-foo.spec.md` | T1, T2 | C | `python3 -I skills/plan-tasks/verify_plan.py docs/tasks/plan-foo.md` exits 0 or 1 (run by the session; read-only except the plan, its spec and their archive/ paths) |

## Checks
```verify
V1: test -f src/a.txt
V2: test -f src/b.txt && test -f src/a.txt
```

## Open questions
- **Gate Q1:** Is a needed?
- **Q2:** Name of b? Default: b.

Spec: [plan-foo.spec.md](plan-foo.spec.md)
````

- Clean spec fixture (`docs/tasks/plan-foo.spec.md`):

```text
# Spec: foo

Plan: [plan-foo.md](plan-foo.md)
Terms: none

## Todo
- [ ] T1 a written (V1)
- [ ] T2 b written (V2)
```

## Manual steps
- **Manual 1 (the person, live):** on the next skill plan written and reviewed after this plan: the planner's lint exits 0 before it returns; the plan-review report has `## Escalated` and `## Lint` and lives under `~/.cache/plan-review/`; no Blocker or Major for a term the glossary defines; no finding on the verify row. Write each lint false positive (L5, L7 most likely) under `## As built`.

## Todo
- [x] T1 round files in the evidence file and the cache, lessons bullets appended (V1, V2)
- [x] T1 Target text applied to the plan-tasks and plan-review files (V7, V8, V9)
- [x] T2 lint mode with a test per rule, suite passes, this plan lint-clean (V3, V4, V5, V6)
- [ ] Manual 1: the next skill plan, planned and reviewed under these rules, checked as in Manual steps

## As built
- Gate Q1 answered by the person (2026-12-05): run now, rebuild the benchmark pin afterwards (`~/.cache/planner-bench-hard/inputs.sha256`) and rerun its rounds.
- T2 deviations to fit the 460-line cap: module docstring covers L1-L12 in 5 lines; `_l1`-`_l12` have no docstrings; L5 with no `## Scope` flags every owned path; L9 names the task pair, not the V id; `E501` remains on the long verify-row line in the `LINT_PLAN` test fixture.
- No escalations; no check changed.
- Planner: strong/high, 238530 tokens, explorers 5, follow-ups 0, consult 0, plan-review 0/9/0 (round 1) then 0/2/2 (round 2, open for the gate).

## Baseline
```text
b1f871da8037c3f7756b7b79430b1e46d1d44a0d
 M .claude/settings.json
M  .gitignore
M  skills/plan-tasks/SKILL.md
A  skills/plan-tasks/agents/analyst.md
A  skills/plan-tasks/agents/consultant.md
A  skills/plan-tasks/agents/explorer.md
A  skills/plan-tasks/agents/planner.md
A  skills/plan-tasks/agents/researcher.md
?? .claude/hooks/notify.log.2026-12-03
?? .claude/hooks/perm-probe.py
?? docs/tasks/plan-plan-review-feedback.md
?? docs/tasks/plan-plan-review-feedback.spec.md
?? docs/tasks/plan-plan-tasks-agents.md
?? docs/tasks/plan-plan-tasks-agents.spec.md
?? docs/tasks/plan-plan-tasks-analyst.md
?? docs/tasks/plan-plan-tasks-analyst.spec.md
?? docs/tasks/plan-planner-benchmark-hard.md
?? docs/tasks/plan-planner-benchmark-hard.spec.md
?? docs/tasks/plan-planner-benchmark.md
?? docs/tasks/plan-planner-benchmark.spec.md
?? skills/.agent-usage.json
?? tests/test_planner_bench.py
```
