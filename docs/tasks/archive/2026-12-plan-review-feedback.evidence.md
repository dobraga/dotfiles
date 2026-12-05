# Plan-review round files of dotfiles plans (2026-12-03..05)

Copied verbatim from /run/user/1000/plan-review by plan-review-feedback T1; cited by that plan's spec and by docs/tasks/lessons.md.

##### archive-plan-tests/round-1.md
# Plan review: docs/tasks/plan-archive-plan-tests.md

Round: 1 | Previous: none | Date: 2026-12-03

## Reviewer Status
| Lens | Status | Tier |
|---|---|---|
| comprehension | completed | cheap |
| implementation readiness | completed | mid |
| zoom-out | completed | mid |

## Paraphrase (comprehension)
Add a new unittest file, `tests/test_archive_plan.py`, for the existing script `skills/plan-tasks/archive_plan.py`, which has no tests today. Each test runs the script as a subprocess in a temp directory and checks the exit code, stdout and files on disk. Ten tests are planned in three tasks (T1, T2, T3), and the plan ends by archiving its own plan and spec files. No production code changes. The script takes one argument, a `docs/tasks/plan-<slug>.md` path; it refuses bad input with exit 2, blocks with exit 1 on an open checkbox outside a code fence, exits 2 if the archive target exists, and otherwise moves plan and spec into `docs/tasks/archive/` under a `YYYY-MM-` prefix. The plan says a missing plan currently exits 0 and creates an empty archive directory, and leaves that as an open question.

## Blocker
None.

## Major

### M1 Month of the collision target in test 7 is not available before the run
- **Lens:** implementation readiness, zoom-out (Nit)
- **Scope:** spec: Task detail (T1 skeleton), Tests item 7
- **Finding:** `self.months` is set inside `run_script`, but test 7 pre-creates the target before the run; a month-end rollover also breaks the "no partial move" assertion.
- **Category:** PROPOSE FIX
- **Justification:** valid.
- **Proposed edit:** P1.

### M2 Fixtures underspecified where line numbers are asserted
- **Lens:** implementation readiness
- **Scope:** spec: Tests items 1, 2, 3, 5, 6, 8
- **Finding:** asserted line numbers depend on lines the spec does not give.
- **Category:** PROPOSE FIX
- **Justification:** valid.
- **Proposed edit:** P2.

### M3 T3 owns is not exact
- **Lens:** implementation readiness, comprehension
- **Scope:** plan: Task Table T3
- **Finding:** "(+ their `archive/` paths)" gives no exact paths or Create marks.
- **Category:** PROPOSE FIX
- **Justification:** valid.
- **Proposed edit:** P3.

### M4 V3 is fragile
- **Lens:** implementation readiness, zoom-out (Nit)
- **Scope:** spec: Verification V3
- **Finding:** `find docs/tasks -newer` flags files other work or T3 itself touches.
- **Category:** PROPOSE FIX
- **Justification:** valid.
- **Proposed edit:** P4.

### M5 T1 check relies on `-k` by name
- **Lens:** implementation readiness
- **Scope:** plan: Task Table T1 check
- **Finding:** a renamed test makes `-k` silently run fewer tests; no precedent for `-k` in the repo.
- **Category:** PROPOSE FIX
- **Justification:** valid; T1 creates exactly four tests, so running the file prints `Ran 4 tests`.
- **Proposed edit:** P5.

### M6 Scope says one file touched, T3 modifies and archives two more
- **Lens:** comprehension
- **Scope:** plan: Scope (Touched), Rollback
- **Finding:** Scope and Rollback ignore T3's edits and archive move.
- **Category:** PROPOSE FIX
- **Justification:** valid.
- **Proposed edit:** P6.

### M7 T3 requires exit 0 while Todo boxes are open
- **Lens:** comprehension
- **Scope:** spec: Todo, Task detail; plan: Task Table T3 check
- **Finding:** nothing says T3 ticks the boxes before running the archive script.
- **Category:** PROPOSE FIX
- **Justification:** valid.
- **Proposed edit:** P7.

### M8 "cheap" and the group labels are not defined
- **Lens:** comprehension
- **Scope:** plan: Task Table
- **Finding:** tier and group meaning not stated.
- **Category:** CONTEST
- **Justification:** defined in `skills/plan-tasks/SKILL.md` section 1 (Tiers bullet: cheap = Haiku; Groups bullet: same group only if owns disjoint, otherwise serial), which the planner and orchestrator read.
- **Proposed edit:** none.

### M9 SKILL.md reference not linked or explained
- **Lens:** comprehension
- **Scope:** plan: Decisions (subprocess bullet); spec: Context
- **Finding:** "SKILL.md step 3" is not checkable; the spec's `SKILL.md:39` is also stale after the skill was shortened.
- **Category:** PROPOSE FIX
- **Justification:** valid.
- **Proposed edit:** P8.

### M10 "3.9-safe syntax" has no check
- **Lens:** comprehension
- **Scope:** plan: Decisions; spec: Task detail
- **Finding:** only 3.14 is available and no step verifies the claim.
- **Category:** PROPOSE FIX
- **Justification:** valid; `ast.parse(..., feature_version=(3, 9))` is a runnable check.
- **Proposed edit:** P9.

### M11 Branch decision left conditional
- **Lens:** comprehension
- **Scope:** plan: Scope
- **Finding:** "branch first if the person wants a PR".
- **Category:** PROPOSE FIX
- **Justification:** valid.
- **Proposed edit:** P10.

### M12 [ACK] and [UNVERIFIED] notation undefined
- **Lens:** comprehension
- **Scope:** spec: Assumptions
- **Finding:** notation not defined in the plan or spec.
- **Category:** CONTEST
- **Justification:** defined in `skills/plan-tasks/SKILL.md` section 1, Assumptions bullet; each tag already carries its check.
- **Proposed edit:** none.

## Nit

### N1 Test 8 fixtures ambiguous
- **Lens:** implementation readiness
- **Scope:** spec: Tests item 8
- **Category:** PROPOSE FIX
- **Proposed edit:** P11.

### N2 T3 order (tick, then archive) and As built
- **Lens:** implementation readiness
- **Scope:** plan: Task Table T3
- **Category:** DECLINE (covered by P7)

### N3 Diagram shows the script under test, not the test build
- **Lens:** zoom-out
- **Scope:** plan: Diagrams
- **Category:** DECLINE
- **Justification:** the diagram is the test map (which branch each of the 10 tests covers).

### N4 "open box" undefined in the plan; "the person" in Open question 1
- **Lens:** comprehension
- **Scope:** plan: Diagrams, Open questions
- **Category:** DECLINE
- **Justification:** the spec's Context defines the open-box regex; wording only.

## Proposed edits (exact)
P1. spec, Tests item 7: replace `pre-create `archive/<month>-foo.spec.md` (for the current month), plan + spec present` with `pre-create `archive/<m>-foo.spec.md` for the current month and for the next month (both computed before the run, so a month-end rollover still collides), plan + spec present`.
P2. spec, Tests: add a line before item 1: `Default fixtures: plan text `# Plan\n`, spec text `# Spec\n`, files `plan-foo.md` and `plan-foo.spec.md`.` Then: item 1 plan text `# Plan\n- [x] done\n`; item 2 plan text `# Plan\n\n- [ ] todo\n` (the box is line 3); item 3 spec text `# Spec\n  * [ ] later\n` (line 2); item 5 plan text `# Plan\n```\n- [ ] in fence\n```\n`; item 6 plan text `# Plan\n```\n- [ ] in fence\n```\n- [ ] after\n` (the blocked line is `:5`).
P3. plan, Task Table T3 owns: replace `Modify `docs/tasks/plan-archive-plan-tests.md`; Modify `docs/tasks/plan-archive-plan-tests.spec.md` (+ their `archive/` paths)` with `Modify `docs/tasks/plan-archive-plan-tests.md`; Modify `docs/tasks/plan-archive-plan-tests.spec.md`; Create `docs/tasks/archive/2026-12-archive-plan-tests.md`; Create `docs/tasks/archive/2026-12-archive-plan-tests.spec.md` (the archive step renames the first two there; the month is the run's month)`.
P4. spec, V3: replace the whole V3 line with `- V3: the tests do not write to the real archive: `m=$(mktemp); python3 -m unittest discover -s tests >/dev/null 2>&1; find docs/tasks/archive -newer "$m"; rm -f "$m"` prints nothing. Run V3 before T3 edits or archives any plan file.`
P5. plan, Task Table T1 check: replace the `-k` command with `` `python3 -m unittest discover -s tests -p test_archive_plan.py` prints `Ran 4 tests` and `OK` ``.
P6. plan, Scope Touched: replace `one new file, `tests/test_archive_plan.py`. No production file changes.` with `one new file, `tests/test_archive_plan.py`; T3 also updates this plan and its spec and archives them. No production file changes.` plan, Rollback: replace `Delete `tests/test_archive_plan.py`. Nothing else changes.` with `Delete `tests/test_archive_plan.py`; move the archived plan and spec back from `docs/tasks/archive/` if they were archived.`
P7. spec, after `## Tests` section's T-detail (before `## Tests`), add `### T3 Verify, set Status, archive (`cheap`, `low`)` with: `Run V3 first, then V1, V2, V4, V5. Tick every Todo box it proved with evidence (all five when V1-V5 pass), set the plan's Status line, then run `python3 -I skills/plan-tasks/archive_plan.py docs/tasks/plan-archive-plan-tests.md`; exit 0 needs no open box left.`
P8. plan, Decisions first bullet: replace `exactly as SKILL.md step 3 calls it` with `exactly as `skills/plan-tasks/SKILL.md` (verify row, step 3) calls it`. spec, Context: replace `` `skills/plan-tasks/SKILL.md:39`: the real call `` with `` `skills/plan-tasks/SKILL.md` (verify row, step 3): the real call ``.
P9. spec, Verification: add `- V5: 3.9-safe syntax: `python3 -I -c "import ast;ast.parse(open('tests/test_archive_plan.py').read(), feature_version=(3, 9))"` exits 0.` spec, Todo: add `- [ ] Test file parses as Python 3.9 (V5)`.
P10. plan, Scope: replace `dotfiles, `master` (branch first if the person wants a PR).` with `dotfiles, `master`.`
P11. spec, Tests item 8: replace `Nothing created under `self.tasks`.` with `Write the three input files first (empty); afterwards the set of names under `self.tasks` is unchanged.`

## Zoom-out searches
- `archive_plan` across the repo (excluding .git) -> only `skills/plan-tasks/archive_plan.py` and `skills/plan-tasks/SKILL.md`; no existing test.
- `ls tests` -> no archive test.
- `git ls-files skills/plan-tasks/archive_plan.py` -> tracked, unmodified (V4 valid).
- `tests/test_context_hooks.py:1-30` -> the `run` and `setUp` style the plan reuses exists.
- Read `archive_plan.py:1-69` -> every `path:line` claim in the spec matches the code.

## Applied
M1 (P1), M2 (P2), M3 (P3), M4 (P4), M5 (P5), M6 (P6), M7 (P7), M9 (P8), M10 (P9), M11 (P10), N1 (P11)

##### archive-plan-tests/round-2.md
# Plan review: docs/tasks/plan-archive-plan-tests.md

Round: 2 | Previous: /run/user/1000/plan-review/archive-plan-tests/round-1.md | Date: 2026-12-03

Re-audit only (no resolve, no apply). Everything below goes to the person at the gate.

## Reviewer Status
| Lens | Status | Tier |
|---|---|---|
| comprehension | completed | cheap |
| implementation readiness | completed | mid |
| zoom-out | completed | mid |

## Blocker
None.

## Major

### M1 Plan T3 check says V1-V4; the spec now has V5 (stale after round-1 edit P9)
- **Lens:** comprehension, zoom-out (Nit)
- **Scope:** plan: Task Table T3 check
- **Finding:** the check lists "spec V1-V4 pass"; the spec's T3 detail and Todo also require V5.

### M2 "all five" Todo boxes, but the Todo has six
- **Lens:** comprehension
- **Scope:** spec: Task detail T3, Todo
- **Finding:** P7 wrote "all five when V1-V5 pass"; P9 added a sixth box.

### M3 T3 is not read-only
- **Lens:** implementation readiness
- **Scope:** plan: Task Table T3
- **Finding:** the verify row must be read-only except the plan, its spec and `archive/`; T3 edits and moves those, which the skill allows, so this is a wording point on "read-only".

### M4 `run_script` cannot express "no argument"
- **Lens:** implementation readiness, comprehension
- **Scope:** spec: Task detail T1 skeleton (`run_script` default args), Tests item 8
- **Finding:** the default args are the plan path, so a zero-argument call is not expressible. Suggested fix: `args=None` means the default, an empty tuple means no argv path.

### M5 "Next month" is not defined (breaks in December)
- **Lens:** implementation readiness (Major), comprehension (Nit)
- **Scope:** spec: Tests item 7
- **Finding:** `month + 1` fails in December and today is 2026-12. Suggested fix: `(d.replace(day=1) + timedelta(days=32)).strftime("%Y-%m")`.

### M6 T3 values unspecified
- **Lens:** implementation readiness, comprehension
- **Scope:** spec: Task detail T3, As built at close
- **Finding:** text of the Status line, what counts as evidence for a ticked box, and who fills "As built at close" are not stated.

### M7 V3 is weak
- **Lens:** implementation readiness, comprehension, zoom-out (Nit)
- **Scope:** spec: Verification V3, Todo
- **Finding:** it only checks for files newer than a marker in `docs/tasks/archive`; it passes if that directory does not exist, misses a delete or move-back, and does not check the real `docs/tasks/*.md`. Zoom-out adds that every test runs in a temp dir, so V3 adds little signal.

### M8 Rollback does not say how to undo the archive rename
- **Lens:** comprehension
- **Scope:** plan: Rollback
- **Finding:** the archived names (`2026-12-archive-plan-tests*.md`) differ from the originals and must be renamed back.

### M9 Prerequisites not stated; project terms not defined
- **Lens:** comprehension
- **Scope:** plan: Scope, Task Table; spec: Verification
- **Finding:** cwd = repo root, `python3` on PATH, a git repo with HEAD; terms "plan-tasks verify row", `cheap`, groups A/B/C, "open box". Contested in round 1 for tiers, groups and notation (defined in `skills/plan-tasks/SKILL.md`).

## Nit
- N1 (zoom-out) T1 and T2 could be one task; T1's "Ran 4 tests" is a transient state.
- N2 (zoom-out) uncovered branches: more than one argument, `..` in the path, `~~~` fences, `[X]`, a `+` bullet.
- N3 (comprehension) fixture texts put triple backticks inside single-backtick inline code, which breaks Markdown rendering.
- N4 (comprehension) T3 "Create" for the archive files conflicts with the archive step renaming them; `skills/plan-tasks/archive_plan.py` not stated as repo-relative.
- N5 (implementation readiness) V2's `Ran 206 tests` can drift if the baseline changes; test 8 should say whether `archive/` is in the unchanged set.

## Zoom-out searches
- `ls tests` -> 8 files, no archive_plan test.
- `grep -rln archive_plan` (excluding .git, graphify-out) -> only the script, SKILL.md and plan docs; `docs/tasks/plan-plan-tasks-improvements.md:53` defers tests for it.
- `grep -rn "OPEN_BOX|open box|\[ \]" tests skills/plan-tasks/*.py` -> only the script itself.
- `python3 -m unittest discover -s tests` -> `Ran 196 tests`, OK (baseline matches).
- Read `archive_plan.py` in full: spec line citations, exit codes, stdout-only logging and fence behaviour match.

##### graphify-usage/round-1.md
# Plan review: docs/tasks/plan-graphify-usage.md

Round: 1 | Previous: none | Date: 2026-12-03

## Reviewer Status
| Lens | Status | Tier |
|---|---|---|
| comprehension | completed | cheap |
| implementation readiness | completed | mid |
| zoom-out | completed | mid |

## Paraphrase (comprehension)
The plan replaces graphify's incremental git hooks with a from-scratch rebuild script run detached under a flock, adds a post-merge hook, ignores `.claude/worktrees/`, removes the Claude Code PreToolUse Bash hint, and records one lesson. T1 writes everything; T2 verifies and archives.

## Blocker
None.

## Major

### M1 The plan never states the problem it fixes
- **Lens:** comprehension
- **Scope:** plan: Scope
- **Finding:** "the symptom report" is not defined anywhere.
- **Category:** PROPOSE FIX
- **Proposed edit:** P1.

### M2 "graphify" not defined
- **Lens:** comprehension
- **Scope:** plan: Scope, Task Table T1
- **Finding:** the CLI and its subcommands are not described.
- **Category:** ESCALATE
- **Justification:** the spec names the package and `skills/graphify/SKILL.md` documents it; only a zero-context reader lacks it.

### M3 "AGY" and "the ty hook" not defined
- **Lens:** comprehension
- **Scope:** plan: Scope, Non-goals, Alternatives
- **Finding:** project terms used without definition.
- **Category:** ESCALATE
- **Justification:** project conventions (`AGENTS.md`, `docs/tasks/lessons.md`, `.gemini/hooks.json`); zero-context only.

### M4 D2 says "an empty graph.json" but the script deletes it
- **Lens:** comprehension
- **Scope:** plan: D2
- **Finding:** contradicts the script and the diagram.
- **Category:** PROPOSE FIX
- **Proposed edit:** P2.

### M5 Unstated prerequisites and no baseline step
- **Lens:** comprehension, implementation readiness
- **Scope:** plan: Scope, Task Table
- **Finding:** V5, V7 and V8 need `graphify`, `flock`, `uvx` and an existing `graphify-out/`; nothing runs `verify_plan.py --baseline` before T1.
- **Category:** PROPOSE FIX
- **Proposed edit:** P3.

### M6 V9 relies on the rtk-rewrite hook, which is not mentioned
- **Lens:** comprehension
- **Scope:** plan: Checks V9
- **Finding:** a reader cannot tell what V9 protects.
- **Category:** ESCALATE
- **Justification:** `.claude/hooks/rtk-rewrite.sh` and `docs/tasks/lessons.md`; zero-context only.

### M7 T2 vs the person's Manual boxes
- **Lens:** implementation readiness
- **Scope:** plan: Task Table T2
- **Finding:** the order of T2 and the Manual ticks is not stated.
- **Category:** PROPOSE FIX
- **Proposed edit:** P4.

### M8 V11 asserts the exact `Start:` line of `graphify query`
- **Lens:** implementation readiness
- **Scope:** plan: Checks V11
- **Finding:** brittle, depends on query output format.
- **Category:** PROPOSE FIX
- **Proposed edit:** P5.

### M9 V4 runs the whole suite with uncommitted test edits in the tree
- **Lens:** implementation readiness
- **Scope:** plan: Checks V4
- **Finding:** a failure unrelated to this change could block T1.
- **Category:** ESCALATE
- **Justification:** the full suite ran `Ran 214 tests ... OK` in this session after that edit (a command output the reviewer could not see); the session commits those edits before T1.

### M10 The git hooks are untracked, so a new clone gets no wiring
- **Lens:** zoom-out
- **Scope:** plan: Scope, D3, Rollback
- **Finding:** the plan does not say the hooks are not reproduced.
- **Category:** PROPOSE FIX
- **Proposed edit:** P6.

### M11 The plan builds a script, test, lock and three hooks while its evidence points to removing graphify
- **Lens:** zoom-out
- **Scope:** plan: Open questions Q1, Alternatives "Do nothing"
- **Finding:** Q1 defaults to "keep"; answer it before T1 or shrink the work.
- **Category:** ESCALATE
- **Justification:** a decision for the user at the gate (Q1 already asks it).

### M12 Lock plus detach is more machinery than the cause needs
- **Lens:** zoom-out
- **Scope:** spec: SCRIPT; plan: Risks
- **Finding:** a foreground build would be simpler; `flock` is also missing on macOS.
- **Category:** PROPOSE FIX
- **Proposed edit:** P6 (the detach reason and macOS).

## Nit

### N1 T1 row has no pointer to the Target text; SETTINGS line range is 10 vs 11 lines; V3 matches `Ran 2 tests` exactly
- **Lens:** comprehension, implementation readiness, zoom-out
- **Scope:** plan: Task Table, Checks V3; spec: SETTINGS
- **Category:** DECLINE
- **Justification:** the spec link is the plan's last line and the extraction matches text, not line numbers; the exact count is the usual convention.

### N2 T2 owns say Modify for files that are renamed; Manual 1 string not cited; old rebase and merge guard dropped
- **Lens:** implementation readiness
- **Scope:** plan: T2 owns; spec: Manual 1, HOOK
- **Category:** DECLINE
- **Justification:** the T2 wording is the one `archive_plan.py` expects; the rebuild is AST only and harmless on a conflicted tree.

## Proposed edits (exact)
P1 (M1). plan, Scope: replace `contrary to the symptom report` with `although it was suspected missing`. Add after the `**Dry run**` bullet: `- **Problem:** `graphify query "o que faz o verify_plan.py"` returned unrelated nodes (`skills/obsidian-cli`, `skills/kb-ask`), and the graph lacked `verify_plan.py` after its commit.`
P2 (M4). plan, D2: replace `with an empty `graph.json`` with `after deleting any old `.build/graph.json``.
P3 (M5). plan, Scope: add after the Problem bullet: `- **Before T1:** the session runs `python3 -I skills/plan-tasks/verify_plan.py --baseline docs/tasks/plan-graphify-usage.md`. V5, V7 and V8 need `graphify`, `flock` and `uvx` on PATH and an existing `graphify-out/` (all present at planning time).`
P4 (M7). plan, Task Table T2 task cell: replace `(session runs verify_plan.py)` with `(session runs verify_plan.py; exit 1 while the person's Manual boxes are open is expected)`.
P5 (M8). plan, Checks V11: replace `| head -1 | grep -qF "Start: ['verify_plan.py']"` with `| grep -qF verify_plan.py`.
P6 (M10, M12). plan, Risks: replace `Windows Git Bash has no `flock`, so concurrent builds there are not serialised.` with `macOS and Windows Git Bash have no `flock`, so concurrent builds there are not serialised.`; replace `in the background. Accepted.` with `in the background. Accepted: a foreground build would add 1.6 s to every commit, and the blocking lock is what stops a commit from being dropped.`; add after the `Rerunning `graphify hook install`` bullet: `- The git hooks are local and untracked: a new clone gets `tools/graphify-rebuild.sh` but no hook, and no install script wires it (`install_packages.sh` only installs the CLI). Accepted, as with today's hooks.`

## Applied
M1 (P1), M4 (P2), M5 (P3), M7 (P4), M8 (P5), M10 and M12 (P6). Appended to Open questions: M2, M3, M6, M9, M11.

##### graphify-usage/round-2.md
# Plan review: docs/tasks/plan-graphify-usage.md

Round: 2 | Previous: /run/user/1000/plan-review/graphify-usage/round-1.md | Date: 2026-12-03

Re-audit only (no resolve, no apply). Everything below goes to the person at the gate.

## Reviewer Status
| Lens | Status | Tier |
|---|---|---|
| comprehension | completed | cheap |
| implementation readiness | skipped (round 2) | mid |
| zoom-out | skipped (round 2) | mid |

## Blocker
None.

## Major
- M1 plan Scope "Before T1" bullet (P3): names the wrong tools per check; V5 needs only `uvx`, V7 and V8 need `graphify` and `graphify-out/`, `flock` is optional in the script. (Fixed after this round by one more cheap applier run.)

## Nit
- N1 spec E1 still said "contrary to the symptom report" (fixed directly in the spec).

##### plan-review-lens-tier/round-1.md
# Plan review: /home/dobraga/src/dotfiles/docs/tasks/plan-plan-review-lens-tier.md
Round: 1 | Previous: none | Date: 2026-12-03

## Reviewer Status
| Lens | Status | Tier |
|---|---|---|
| comprehension | completed | cheap |
| implementation readiness | completed | mid |
| zoom-out | skipped (1 production file) | - |

## Paraphrase (comprehension)
One input line and one table cell in skills/plan-review/SKILL.md: the readiness lens runs on strong when the planner tier was cheap or mid, else mid; tier comes from the session, unknown falls back to mid.

## Blocker
None.

## Major
### M1 Depends on uncommitted advisor-plan edits (comprehension)
- **Scope:** plan: Scope
- **Category:** PROPOSE FIX
- **Proposed edit:** plan Scope, append to the "- **Basis:**" line: " This plan reads, but does not edit, `skills/plan-tasks/SKILL.md` as changed by the advisor plan (uncommitted at review time): commit or land that first so the cited lines exist."

### M2 V4 does not enforce "every other line byte-identical" (comprehension)
- **Scope:** plan: Scope, Checks; spec: Tests
- **Category:** PROPOSE FIX
- **Proposed edit:**
  - plan Checks: after the V7 line add `V8: test "$(git diff -U0 ec5f040 -- skills/plan-review/SKILL.md | rg '^-[^-]')" = "-| implementation readiness | [agents/implementation-readiness.md](agents/implementation-readiness.md) | mid | medium | always |"`
  - plan Scope: replace "(V4)" with "(V4, V8)"
  - plan T1 row: replace "V1-V7" with "V1-V8"
  - spec Todo T1 box: replace "(V1, V2, V3, V4, V5, V6, V7)" with "(V1, V2, V3, V4, V5, V6, V7, V8)"
  - spec T1 task detail: replace "Run V1-V7 last" with "Run V1-V8 last"
  - spec Tests: replace "V3 (other rows unchanged), V4 (exactly 2 lines added, 1 removed against `ec5f040`)" with "V3 (other rows unchanged), V4 + V8 (exactly 2 lines added and 1 removed against `ec5f040`, the removed one being the readiness row)"
  - plan D5: replace "V1-V6 pin the text and V7 runs the suite" with "V1-V6 and V8 pin the text and V7 runs the suite"

### M3 How the session knows the planner tier (comprehension)
- **Scope:** spec: Target text E1; plan: Checks V5, Checks prerequisite line; spec: Target text intro
- **Category:** PROPOSE FIX
- **Proposed edit:**
  - spec E1 text: replace "(`plan-tasks` section 1); otherwise unknown (never read from `~/.claude/plan-tasks-planner.json`)." with "(`plan-tasks` section 1: the `model` passed to the planner's Agent call, if that call is still in this conversation); otherwise unknown (never read from `~/.claude/plan-tasks-planner.json`)."
  - plan V5: replace "-le 1090" with "-le 1110"
  - spec Target text intro: replace "60 lines, 1081 words" with "60 lines, about 1100 words"
  - plan Risks: replace "(60 lines, 1081 words in a dry run)" with "(60 lines, about 1100 words in a dry run)"
  - plan Checks prerequisite line: append " V5's word cap is the dry-run count plus about 10 words."

### M4 Unlinked references: advisor plan, plan-review-slim (comprehension)
- **Scope:** plan: Terms
- **Category:** PROPOSE FIX
- **Proposed edit:** plan Terms line, append: "; advisor plan = `docs/tasks/plan-plan-tasks-advisor.md` (its D3 is the consult, D5 the `Planner:` line, Q1 the default-tier question); `plan-plan-review-slim` = the open legacy plan `docs/tasks/plan-plan-review-slim.md`, whose spec checks V1 and V3 are at `docs/tasks/plan-plan-review-slim.spec.md:169,171`."

### M5 Rollback archive step not executable (comprehension)
- **Scope:** plan: Rollback
- **Category:** PROPOSE FIX
- **Proposed edit:** replace "If T2 archived the plan, `mv` the two archive files back to `docs/tasks/`." with "If verify_plan.py archived the plan (only after Manual 1-2 are ticked), `mv docs/tasks/archive/2026-12-plan-review-lens-tier.md docs/tasks/plan-plan-review-lens-tier.md` and the same for `.spec.md`."

### M6 T2 owns "Modify plan" vs "session never edits the plan" (comprehension; readiness Nit)
- **Scope:** plan: Task Table T2
- **Category:** PROPOSE FIX
- **Proposed edit:** replace "T2 Verify and set Status" with "T2 Run verify_plan.py (the script, not a hand edit, sets Status)"

### M7 Cost arithmetic not reproducible (comprehension)
- **Scope:** spec: Cost note
- **Category:** PROPOSE FIX
- **Proposed edit:** replace "Assumption (not measured): a readiness run ends near 60k context over about 20 turns with 5k output; on Sonnet about 60k x $2.50 + 0.6M x $0.10 + 5k x $10 = $0.26, on Opus $0.52: about +$0.26 per review." with "Assumption (not measured): a readiness run has about 60k fresh input tokens, about 0.6M cached input tokens (about 20 turns averaging 30k) and 5k output tokens. Priced at Sonnet 5.5 (C12) with cached input at 10% of the input price [UNVERIFIED]: 60k x $2/MTok = $0.12, 0.6M x $0.20/MTok = $0.12, 5k x $10/MTok = $0.05, about $0.29; on Opus about $0.58: about +$0.29 per review."

### M8 `subagent_tokens` undefined (comprehension)
- **Scope:** spec: Manual 1
- **Category:** PROPOSE FIX
- **Proposed edit:** replace "the readiness `subagent_tokens` from its completion notice" with "the readiness reviewer's `subagent_tokens` (the usage block of its completion notice, shown when the Agent call finishes)"

## Nit
### N1 T2 archive paths not in owns (readiness) - DECLINE
- **Justification:** `skills/plan-tasks/SKILL.md` section 1 allows the verify task writes to archive paths; owns lists the plan and spec only.
### N2 "tier the user names" not a canonical tier (readiness) - DECLINE
- **Justification:** the spec already routes any tier that is not cheap/mid falls to the else branch; effect is nil.
### N3 V5 cap basis (comprehension) - PROPOSE FIX (merged into M3)
### N4 "Gemini Neon (AGY)" undefined (comprehension)
- **Scope:** spec: Context C3
- **Category:** PROPOSE FIX
- **Proposed edit:** replace "Gemini Neon (AGY)" with "Gemini Neon (AGY's `strong` tier, `plan-tasks` section 1)"

## Applied
M1-M8, N3 (merged into M3), N4 (N1, N2 declined)

##### plan-review-lens-tier/round-2.md
# Plan review: /home/dobraga/src/dotfiles/docs/tasks/plan-plan-review-lens-tier.md
Round: 2 | Previous: /run/user/1000/plan-review/plan-review-lens-tier/round-1.md | Date: 2026-12-03

## Reviewer Status
| Lens | Status | Tier |
|---|---|---|
| comprehension | completed | cheap |

## Blocker
None.

## Major
### M1 Cost note uses a cache price (10% of input, $0.20/MTok) that contradicts the cited source (Sonnet 5.5 cache hit $0.10/MTok, advisor spec R5)
- **Scope:** spec: Cost note. With $0.10: Sonnet about $0.23, Opus about $0.46, delta about +$0.23 (plan "+$0.2-0.3" still covers it). Introduced by round-1 edit M7.

## Nit
- N1 Rollback hard-codes the archive prefix 2026-12; archive_plan.py uses the month of the move.

## Applied
none (round 2 is report-only; open items go to the user at the gate)

##### plan-review-slim/round-1.md
# Plan review: docs/tasks/plan-plan-review-slim.md

Round: 1 | Previous: none | Date: 2026-12-03

## Reviewer Status
| Lens | Status | Tier |
|---|---|---|
| comprehension | completed | cheap |
| implementation readiness | completed | mid |
| zoom-out | completed | mid |

## Paraphrase (comprehension)
The plan slims the plan-review skill from three reviewers to two or three: the zoom-out lens runs only when a plan creates a file outside docs/ and tests/, and implementation readiness always runs. It adds one cheap round-2 comprehension re-check that covers only the applied edits, moves the architectural-sections check from zoom-out to implementation readiness, and narrows comprehension with two new exclusions. It also has the applier run on cheap, and it rewrites the SKILL.md report layout. The target is about 40% fewer subagent tokens per run, which the plan marks as unverified.

## Blocker

### B1 T4 follows "plan-tasks steps 2-3", which the plan does not describe
- **Lens:** comprehension
- **Scope:** plan: Task Table T4; spec: Task detail T4
- **Finding:** the implementer cannot finish T4 without reading another skill.
- **Category:** ESCALATE
- **Justification:** the steps are defined in `skills/plan-tasks/SKILL.md` (verify row), which any executing worker reads; only a zero-context reader lacks them (rule: context only a zero-context reviewer needs).

### B2 Tier and effort mapping not stated
- **Lens:** comprehension
- **Scope:** plan: Task Table; spec: Target text T1 section 1
- **Finding:** `cheap`, `mid`, `low` and `medium` are not mapped to a model or effort in the plan.
- **Category:** ESCALATE
- **Justification:** the tiers are defined in `skills/plan-tasks/SKILL.md` (Tiers bullet); only a zero-context reader lacks them.

## Major

### M1 Zoom-out trigger looks only at `Create`
- **Lens:** zoom-out
- **Scope:** plan: Decisions D1, Risks, Diagrams; spec: Target text T1 section 1
- **Finding:** a Modify-only plan that changes a public interface or 3+ production files never gets the YAGNI, root-cause and premature-optimization checks; the evidence behind the ACK rests on two single-file plans.
- **Category:** PROPOSE FIX
- **Justification:** valid.
- **Proposed edit:** P1.

### M2 Round-2 prompt conflicts with the comprehension lens file
- **Lens:** zoom-out
- **Scope:** spec: Target text T1 section 6; agents/comprehension.md
- **Finding:** the lens file requires a paraphrase prelude and forbids searching the repo; round 2 says to skip the prelude and to check counts and ids elsewhere in the plan.
- **Category:** PROPOSE FIX
- **Justification:** valid; two conflicting instructions.
- **Proposed edit:** P2.

### M3 `open:` count is ambiguous
- **Lens:** zoom-out
- **Scope:** spec: Target text T1 sections 4, 6, 7
- **Finding:** unclear for ESCALATEd and DECLINEd findings, for `Applied: not run`, and for round 2, which has no categories.
- **Category:** PROPOSE FIX
- **Justification:** valid; it is the gate's only leftover signal.
- **Proposed edit:** P3.

### M4 Who records the baseline
- **Lens:** comprehension
- **Scope:** spec: Task detail T4, V8
- **Finding:** the plan does not say who records it or when.
- **Category:** ESCALATE
- **Justification:** defined in `skills/plan-tasks/SKILL.md` section 4 (orchestrator records it before the first group); only a zero-context reader lacks it.

### M5 T4 complete when the archive files are missing?
- **Lens:** comprehension
- **Scope:** plan: Task Table T4
- **Finding:** the Create entries exist only on exit 0 while the check expects exit 1.
- **Category:** PROPOSE FIX
- **Justification:** valid.
- **Proposed edit:** P4.

### M6 `archive_plan.py` not described
- **Lens:** comprehension
- **Scope:** plan: Task Table T4; spec: Verification
- **Finding:** exit codes and `blocked:` meaning not stated.
- **Category:** ESCALATE
- **Justification:** documented in `skills/plan-tasks/SKILL.md` (verify row step 3); only a zero-context reader lacks it.

### M7 "goldfish" undefined
- **Lens:** comprehension
- **Scope:** plan: Alternatives considered
- **Finding:** the term is not defined in the plan or the spec.
- **Category:** ESCALATE
- **Justification:** defined in `skills/plan-review/SKILL.md` (title, intro); only a zero-context reader lacks it.

### M8 `[ACK]` and `[UNVERIFIED]` undefined
- **Lens:** comprehension
- **Scope:** plan: Risks, Decisions
- **Finding:** the tags are used without a definition.
- **Category:** ESCALATE
- **Justification:** defined in `skills/plan-tasks/SKILL.md` (Assumptions bullet); only a zero-context reader lacks them.

### M9 rtk undefined
- **Lens:** comprehension
- **Scope:** spec: Verification
- **Finding:** `command rg` is required to bypass the rtk hook, and rtk is not defined.
- **Category:** ESCALATE
- **Justification:** explained in `docs/tasks/lessons.md` (install-split lesson), cited next to the command; a project convention.

### M10 Dry run has no procedure
- **Lens:** comprehension
- **Scope:** plan: Scope, Dry run bullet
- **Finding:** "on a scratch copy" gives no command, location or owner.
- **Category:** PROPOSE FIX
- **Justification:** valid.
- **Proposed edit:** P5.

### M11 The plan does not describe what each lens checks
- **Lens:** comprehension
- **Scope:** plan: Risks, Decisions D1, D8
- **Finding:** a reader cannot tell what a skipped lens would lose.
- **Category:** ESCALATE
- **Justification:** the checks are in `skills/plan-review/agents/*.md` (read-only repo files cited in the Scope); only a zero-context reader lacks them.

### M12 Manual 1 token sources not located
- **Lens:** comprehension
- **Scope:** spec: Manual steps item 1
- **Finding:** "Agent result line" and "session JSONL" are not located.
- **Category:** PROPOSE FIX
- **Justification:** valid.
- **Proposed edit:** P6.

## Nit

### N1 T4 labelled read-only but edits and creates files
- **Lens:** implementation readiness
- **Scope:** plan: Task Table T4
- **Category:** DECLINE
- **Justification:** the spec says "read-only except this plan, this spec and their archive paths", which the skill allows.

### N2 V8 does not say how to read untracked plan files
- **Lens:** implementation readiness
- **Scope:** spec: Verification V8
- **Category:** PROPOSE FIX
- **Proposed edit:** P7.

### N3 Dropping the Isolation section drops the reason for `Explore`; AGY tag has no scheduled check
- **Lens:** zoom-out
- **Scope:** spec: Target text T1 section 1; plan: Non-goals
- **Category:** DECLINE
- **Justification:** R1 documents the fact; an AGY probe is a stated Non-goal.

### N4 The 59-line block is byte for byte where about 6 spots change
- **Lens:** zoom-out
- **Scope:** plan: Task Table T1
- **Category:** DECLINE
- **Justification:** V1 is an exact compare, which is what lets a `cheap` worker apply it safely.

### N5 R13 provenance wording inconsistent
- **Lens:** comprehension
- **Scope:** spec: Context, Research
- **Category:** DECLINE

### N6 "Isolation probe" undefined in Non-goals
- **Lens:** comprehension
- **Scope:** plan: Non-goals
- **Category:** DECLINE

## Proposed edits (exact)
P1 (M1). spec, Target text T1 section 1, zoom-out `Runs` cell: replace `if the plan creates a file outside `docs/` and `tests/` (an owns `Create`), or the user asks` with `if owns has a `Create` outside `docs/` and `tests/`, or a `Modify` on 3+ production files (outside `docs/`, `tests/` and `README*`), or the user asks`. plan, D1: replace `runs only when the plan creates a file outside `docs/` and `tests/`, or the user asks` with `runs only when the plan creates a file outside `docs/` and `tests/`, or modifies 3+ production files, or the user asks`. plan, Diagrams: replace `creates a file outside<br/>docs/ and tests/` with `creates a file outside docs/ and tests/<br/>or modifies 3+ production files`. plan, Risks first bullet: replace `a Modify-only plan loses its YAGNI and root-cause checks` with `a plan that modifies 1-2 production files loses its YAGNI and root-cause checks`. spec, V3: replace `at most 1010 (baseline 72 and 1005; target 59 and 1006)` with `at most 1040 (baseline 72 and 1005; target about 59 and about 1025)`. plan, Scope Result bullet: replace `72 lines / 1005 words -> 59 / 1006` with `72 lines / 1005 words -> 59 / about 1025`.
P2 (M2). spec, T2: after Edit 2 add `Edit 3, after the line appended by Edit 2 add one line:` followed by the fenced line `5. Round 2 (the prompt says `Round 2`): skip the paraphrase prelude; read the listed edits and check every count, range, id, name or rule they name in the plan and spec; searching the plan and spec for these is allowed.` spec, Task detail T2: replace `Apply T2 edits 1 and 2 exactly.` with `Apply T2 edits 1, 2 and 3 exactly.` spec, V4: replace `-e '4. Text the plan says it keeps unchanged' skills/plan-review/agents/comprehension.md` prints `2`.` with `-e '4. Text the plan says it keeps unchanged' -e '5. Round 2 (the prompt says' skills/plan-review/agents/comprehension.md` prints `3`.` spec, Tests T2: replace `V4 (both new lines present once)` with `V4 (all three new phrases present once)`. plan, Task Table T2 task cell: replace `Narrow comprehension check 1, add the kept-text rule` with `Narrow comprehension check 1, add the kept-text and round-2 rules`. plan, Scope Result bullet: replace `286 / 359 / 264` with `about 320 / 359 / 264`.
P3 (M3). spec, Target text T1 section 7: replace `(the last round's findings neither applied nor contested)` with `(open = the last round's Blocker and Major findings that no applied edit fixed and that were not contested; ESCALATEd findings, findings whose edit is `not run`, and every round-2 finding count as open)`.
P4 (M5). plan, Task Table T4 check cell: append ` ; T4 is complete when this check holds; the archive files appear only after the person ticks the Manual boxes and the script is re-run`.
P5 (M10). plan, Scope Dry run bullet: replace `**Dry run** on a scratch copy:` with `**Dry run** (done by the planner: the four target texts applied to a temp copy of the four skill files, the V checks run against the copy):`.
P6 (M12). spec, Manual steps item 1: replace `each subagent's tokens from its Agent result line (and, if available, `cache_read_input_tokens` from the session JSONL)` with `each subagent's `subagent_tokens` from its completion notice in the chat`.
P7 (N2). spec, V8: append `; the plan and spec are untracked (`??`) in the baseline, so their edits are not a difference`.

## Applied
M1 (P1), M2 (P2), M3 (P3), M5 (P4), M10 (P5), M12 (P6), N2 (P7). Appended to Open questions: B1, B2, M4, M6, M7, M8, M9, M11.

##### plan-review-slim/round-2.md
# Plan review: docs/tasks/plan-plan-review-slim.md

Round: 2 | Previous: /run/user/1000/plan-review/plan-review-slim/round-1.md | Date: 2026-12-03

Re-audit only (no resolve, no apply). Lenses rerun: comprehension, zoom-out (the lenses that raised applied Majors).

## Reviewer Status
| Lens | Status | Tier |
|---|---|---|
| comprehension | completed | cheap |
| implementation readiness | skipped (round 1 had only a Nit) | mid |
| zoom-out | completed | mid |

## Blocker
- B1-B3 (comprehension): tier/effort mapping, "plan-tasks steps 2-3" and `archive_plan.py` are not described in the plan. Re-raise of round-1 B1, B2, M6, already ESCALATEd: defined in `skills/plan-tasks/SKILL.md` (Tiers bullet, verify row steps 2-3, `archive_plan.py` exit codes).

## Major
- M1 (zoom-out) plan: Open questions mixes the 8 escalated items with the one real question Q1; B1, B2 and M6 are already answered by `skills/plan-tasks/SKILL.md:26-28` and the verify row. Suggested handling: delete the answered entries or mark them answered.
- M2 (zoom-out) plan: Risks and D1: a plan that modifies 1-2 production files and creates none loses the YAGNI, root-cause and premature-optimization checks with no fallback; the Risks bullet says "4 runs" while the rest says two real runs. Suggested handling: fix the run count; move a one-line YAGNI/root-cause check to implementation readiness or state the loss is accepted.
- M3 (zoom-out) plan: D2, D5; spec: T1 sections 6-7: round 2 has no resolve or apply, so a round-2 Blocker reaches the gate unfixed; the `open:` count is its only signal. Suggested handling: say so in Non-goals or Risks.
- M4 (comprehension) plan: T4 is "complete when this check holds" with exit 1 while the Create entries exist only on exit 0.
- M5 (comprehension) re-raise of round-1 escalations: baseline recorder, "goldfish", `[ACK]`/`[UNVERIFIED]`, rtk, the tier mapping again (spec T1 launch sentence).
- M6 (comprehension) spec: Manual 1 `subagent_tokens` and "completion notice" are not defined.
- M7 (comprehension) spec: T4 gives no output format and no stop rule when a check fails.

## Nit
- N1 (zoom-out) D5-D7 extras (open count, report layout, Isolation removal) are not part of the token-saving claim; Manual 1 should attribute the saving to D1, D2 and D4 only.
- N2 (zoom-out) the title says "slim" but SKILL.md grows from 1005 to about 1025 words (the saving is in subagent tokens).
- N3 (zoom-out) the T4 check cell is one long sentence.
- N4 (comprehension) Open question ids skip M5 and M10 with no explanation.

## Zoom-out searches
- `wc -lw skills/plan-review/SKILL.md skills/plan-review/agents/*.md` -> 72/1005, 31/242, 33/334, 32/289 (matches the spec baseline).
- `rg 'mapped from the tier as in .plan-tasks.'` on `skills/plan-review/SKILL.md` and `skills/qa-roaster/SKILL.md` -> 1 each (V6 holds at HEAD).
- `rg -F 'Alternatives considered' skills/plan-review/agents/` -> only `zoom-out.md:31` (V5 fails on HEAD, can pass after T3).
- `rg -i 'three reviewers|all three|three fresh|zoom' skills/plan-tasks docs/tasks/lessons.md AGENTS.md CLAUDE.md` -> no hit; no dependent wording goes stale.
- `sed -n 38,50p skills/plan-tasks/SKILL.md` -> verify row, tier map and `archive_plan.py` exit codes are defined there.

##### plan-tasks-advisor/round-1.md
# Plan review: /home/dobraga/src/dotfiles/docs/tasks/plan-plan-tasks-advisor.md
Round: 1 | Previous: none | Date: 2026-12-03

## Reviewer Status
| Lens | Status | Tier |
|---|---|---|
| comprehension | completed | cheap |
| implementation readiness | completed | mid |
| zoom-out | skipped (1 production file) | - |

## Paraphrase (comprehension)
The planner stops reading files itself; cheap read-only explorers return path:line findings, one mid web researcher returns Research rows, a cheap/mid planner gets one bounded strong consult, native /advisor is rejected, and each plan records a `Planner:` cost line. Applied as four text edits to skills/plan-tasks/SKILL.md.

## Blocker
### B1 Manual box and exit codes of T2 undefined
- **Lens:** comprehension
- **Scope:** plan: Task Table T2 check
- **Finding:** "exits 0, or 1 with only Manual boxes open" is not defined.
- **Category:** PROPOSE FIX (merged into M1; same row)
- **Proposed edit:** see M1.

## Major
### M1 T2 archive/ownership/Status contradictions (impl x3, comprehension)
- **Lens:** implementation readiness, comprehension
- **Scope:** plan: Task Table T2, Rollback; spec: Task detail T2
- **Finding:** archive Creates unreachable while Manual boxes are open (archive_plan.py returns 1); Status writer ambiguous (verify_plan.py writes it, session must not edit plan); "Manual box" undefined. (The "verify row not read-only" point is contested in part: SKILL.md allows plan/spec edits by the verify task; only the archive Creates are dropped.)
- **Category:** PROPOSE FIX
- **Proposed edit:**
  - plan T2 row -> `| T2 Verify and set Status | low | cheap | Modify `docs/tasks/plan-plan-tasks-advisor.md`; Modify `docs/tasks/plan-plan-tasks-advisor.spec.md` | T1 | B | `python3 -I skills/plan-tasks/verify_plan.py docs/tasks/plan-plan-tasks-advisor.md` exits 0, or exits 1 listing only Todo boxes that cite no V id (Manual 1-3, for the person) |`
  - plan Rollback: replace "If archived, `mv` the two `docs/tasks/archive/2026-12-plan-tasks-advisor*.md` back to `docs/tasks/`." with "T2 archives nothing while Manual 1-3 are open; verify_plan.py moves plan and spec after the person ticks them (rollback then: `mv` the two archive files back to `docs/tasks/`)."
  - spec Task detail T2: replace the whole T2 bullet with "- **T2 (cheap/low, run by the session):** before the script, the session writes the `Planner:` line for this plan under `## As built` in the spec (its only edit; this run: `strong/high`, tokens from the notice, explorers 0, consult no; plan-review result). It never edits the plan file. `python3 -I skills/plan-tasks/verify_plan.py docs/tasks/plan-plan-tasks-advisor.md` is the only writer of Status and of the archive move. Exit 3: back to T1. Exit 1: only the Manual boxes (Todo boxes that cite no V id) are open; re-run after the person ticks them."

### M2 No fallback when explorers cannot start
- **Lens:** implementation readiness
- **Scope:** spec: Target text E2; plan: Risks, Checks V4
- **Finding:** E2 has no behaviour when a subagent cannot be started.
- **Category:** PROPOSE FIX
- **Proposed edit:**
  - spec E2: replace "The planner reads a file itself only to confirm a fact a Decision rests on." with "The planner reads a file itself only to confirm a fact a Decision rests on. If a subagent cannot be started (AGY without a per-call tier, or a planner that cannot nest subagents), read the files yourself and report `explorers: 0`."
  - plan V4: replace "-le 1600" with "-le 1650"
  - spec Result line: replace "58 lines, 1569 words" with "58 lines, about 1600 words"
  - plan Risks: replace "1400 -> 1569 words" with "1400 -> about 1600 words"

### M3 Consult order contradiction ("draft Decisions" before Decisions)
- **Lens:** comprehension
- **Scope:** spec: E3; plan: Diagrams
- **Finding:** brief contains "draft Decisions" but the consult precedes writing Decisions.
- **Category:** PROPOSE FIX
- **Proposed edit:**
  - spec E3: replace "(goal, findings, draft Decisions, Alternatives, Risks, Task Table tiers)" with "(goal, findings, candidate decisions as one line each, alternatives, risks, tiers)"
  - plan diagram: replace "findings + draft Decisions/Alternatives/Risks/tiers" with "findings + candidate decisions/alternatives/risks/tiers"

### M4 Undefined terms: AGY, revu, gate, plan-review lenses, opusplan
- **Lens:** comprehension
- **Scope:** plan: Scope
- **Finding:** project terms used without definition.
- **Category:** PROPOSE FIX
- **Proposed edit:** plan Scope, add after the "- **Basis:**" line: "- **Terms:** AGY = the Gemini-based agent with its own tiers (Gemini Hydrogen/Argon/Neon, `skills/plan-tasks/SKILL.md` section 1); revu = the browser review tool; the gate = the revu approval step before execution (SKILL.md section 3); plan-review lenses = the reviewers in `skills/plan-review/agents/`; `opusplan` = the Claude Code model alias that plans on Opus and executes on Sonnet."

### M5 How planner cost is recorded
- **Lens:** comprehension
- **Scope:** plan: D5; spec: Manual 2
- **Finding:** timing and token source vague.
- **Category:** PROPOSE FIX
- **Proposed edit:**
  - plan D5: replace "in As built at close" with "in the spec's As built before the verify task runs; tokens = `subagent_tokens` in the planner's Agent completion notice"
  - spec Manual 2: replace "(as seen by the planner)" with "(the explorers' own completion notices)"

### M6 Check prerequisites unstated (rg, commit 31a2e1e)
- **Lens:** comprehension
- **Scope:** plan: Checks
- **Finding:** V1-V3 need rg; V5/V6 need commit 31a2e1e.
- **Category:** PROPOSE FIX
- **Proposed edit:** plan: replace "## Checks\n```verify" with "## Checks\nNeeds `rg` on PATH and commit `31a2e1e` in local history (V5, V6 compare against it).\n```verify"

## Nit
### N1 Insertion placement ambiguous
- **Lens:** implementation readiness
- **Scope:** spec: E2/E3 heading
- **Finding:** blank-line handling unclear.
- **Category:** PROPOSE FIX
- **Proposed edit:** replace "insert after line 18 (each paragraph preceded by one blank line, before the blank line that precedes `The plan has one table`)" with "insert after line 18, in this order: a blank line, E2, a blank line, E3, then the existing blank line 19 and `The plan has one table`"

### N2 "one clause added" vs replace
- **Lens:** comprehension
- **Scope:** plan: Scope
- **Finding:** E4 replaces a clause.
- **Category:** PROPOSE FIX
- **Proposed edit:** replace "section 5 (one clause added)" with "section 5 (one clause extended)"

### N3 Portuguese quotes untranslated
- **Lens:** comprehension
- **Scope:** spec: Context R1, R2
- **Finding:** quotes from the /pt/ page.
- **Category:** DECLINE
- **Justification:** verbatim source quotes; the "What was taken" column carries the English meaning.

## Applied
B1 (merged into M1), M1, M2, M3, M4, M5, M6, N1, N2 (N3 declined)

##### plan-tasks-advisor/round-2.md
# Plan review: /home/dobraga/src/dotfiles/docs/tasks/plan-plan-tasks-advisor.md
Round: 2 | Previous: /run/user/1000/plan-review/plan-tasks-advisor/round-1.md | Date: 2026-12-03

## Reviewer Status
| Lens | Status | Tier |
|---|---|---|
| comprehension | completed | cheap |

## Blocker
None.

## Major
### M1 Scope "Touched" says SKILL.md only, but T2 owns plan and spec
- **Lens:** comprehension | **Scope:** plan: Scope Touched vs Task Table T2
- **Finding:** Scope understates what changes (plan, spec Status/As built via T2).

## Nit
- N1 Diagram note says Planner: line "at close"; D5 says before the verify task. (plan: Diagrams)
- N2 Plan T2 check does not name exit 3 (spec routes it back to T1).
- N3 `subagent_tokens` named only in D5; spec Measurement says "Agent completion notice".

## Applied
none (round 2 is report-only; open items go to the user at the gate)

##### plan-tasks-agents/round-1.md
# Plan review: /home/dobraga/src/dotfiles/docs/tasks/plan-plan-tasks-agents.md
Round: 1 | Previous: none | Date: 2026-12-03

## Reviewer Status
| Lens | Status | Tier |
|---|---|---|
| comprehension | completed | cheap |
| implementation readiness | completed | mid |
| zoom-out | completed | mid |

## Paraphrase (comprehension)
Replaces the two prose paragraphs in plan-tasks section 1 with a Roles table and four prompt files under skills/plan-tasks/agents/; explorers take up to 2 SendMessage follow-ups; a cheap/mid planner asks consultant 1 (mid/high), which may escalate once to consultant 2 (strong/high); T1 probes nesting/SendMessage, T2 applies edits, T3 runs verify_plan.py.

## Blocker
None.

## Major
### M1 Two-level consult not justified by the plan's own cost numbers (zoom-out)
- **Scope:** plan: Decisions D5; spec: Cost note, Escalation
- **Finding:** consultant 1 alone saves 5% (research-heavy) or costs 15% more; adding consultant 2 costs 14-57% more than the single Opus consult; condition (b) fires on most skill plans.
- **Category:** ESCALATE
- **Justification:** the two-consultant design is the user's explicit request this session (mid/high consultant, escalating to high/high); the cost evidence is already in the plan. Needs the user's decision, not a worker's.
- **Question text:** "Keep the two-level consult as requested, or ship consultant 1 + a single strong consult first? Default: keep (user's design); Manual 2 compares cost and Blocker+Major."

### M2 Consultants starting their own explorers is extra machinery (zoom-out)
- **Scope:** plan: D6; spec: Delegation, F4, Fallback
- **Finding:** forces depth 3, `delegated:` counting, a `needs:` protocol and the nest2 probe.
- **Category:** ESCALATE
- **Justification:** the user asked that expensive agents may ask cheap agents to fetch information; a decision for the user whether consultants delegate or the planner fetches for them.
- **Question text:** "Should consultants start explorers themselves (as requested), or only list `needs:` for the planner to fetch? Default: as requested; fall back to `needs:` if the T1 nest2 probe fails."

### M3 Too much new machinery with no measured need (zoom-out)
- **Scope:** plan: D1-D2, D5; spec: F1-F4, Escalation
- **Finding:** 4 role files, follow-ups worth cents, 3 escalation conditions, all resting on [UNVERIFIED] SendMessage/nesting. Suggests shipping the Roles table and prompt files first and follow-ups/escalation later.
- **Category:** ESCALATE
- **Justification:** a scope decision on the user's requested design (agents split, follow-ups, two consultants); the T1 probe already gates the rest.
- **Question text:** "Ship everything in one plan (T1 probe gates it) or split: Roles table + prompt files now, follow-ups/escalation after the advisor Manual 1 data? Default: one plan."

### M4 Breaks the advisor plan's V1-V4 while that plan is open (zoom-out)
- **Scope:** plan: Risks, T3, Q1; spec: C11
- **Finding:** two live plans disagree about the same SKILL.md lines; a later verify_plan.py run on the advisor plan fails.
- **Category:** ESCALATE
- **Justification:** the fix (fold into the advisor plan, or close it first) is the user's call; Q1 only records "superseded".
- **Question text:** "Close the advisor plan before T2 (tick its Manual 1-3 or mark them superseded), or fold this plan into it? Default: superseded (Q1), recorded in As built."

### M5 Word cap leaves almost no slack (zoom-out)
- **Scope:** plan: Risks, Checks V6
- **Category:** PROPOSE FIX
- **Proposed edit:**
  - plan V6: replace `test "$(wc -w < skills/plan-tasks/SKILL.md)" -le 1650` with `test "$(wc -w < skills/plan-tasks/SKILL.md)" -le 1700`
  - plan Risks: replace "SKILL.md ends at 1649 words: any later edit must remove as many words as it adds." with "SKILL.md ends at 1649 words against a 1700-word cap (V6): later edits have about 50 words of room."

### M6 Planner subagent type not named (readiness)
- **Scope:** spec: E1
- **Category:** PROPOSE FIX
- **Proposed edit:** spec E1: replace "Start the planner on that tier and effort (pass `model` and `effort` explicitly;" with "Start the planner on that tier and effort as a `general-purpose` subagent (it needs Agent, SendMessage and Write; `Explore` has none of them) (pass `model` and `effort` explicitly;"

### M7 Q2 contradicts the T1 gate; V1 cannot be edited by the session (readiness, comprehension)
- **Scope:** plan: Q2; spec: Task detail T1 gate
- **Category:** PROPOSE FIX
- **Proposed edit:**
  - plan Q2: replace "If T1 records a `no`: default: `nest2 no` only, proceed (consultants use `needs:`) and edit V1 as a recorded deviation; `nest no` or `message no`, stop and re-plan." with "If T1 records any `no` (nest, message or nest2): stop; the person decides (re-plan, or accept `nest2 no` with consultants using `needs:`, which changes V1 through a new revu round). Default: stop."
  - spec gate: replace "otherwise stop and follow Q2 (record the decision under `## As built`; an edited V1 is a recorded deviation)." with "otherwise stop and follow Q2 (the person decides; record it under `## As built`)."

### M8 Consultant lacks the tier-to-model mapping (readiness)
- **Scope:** spec: Delegation (consultant.md May ask text)
- **Category:** PROPOSE FIX
- **Proposed edit:** spec: replace "`cheap`/`low`, `subagent_type: \"Explore\"`)" with "`cheap`/`low` = `model: \"haiku\"`, `subagent_type: \"Explore\"`)" ; replace "(`<SKILL_DIR>/agents/researcher.md`, `mid`/`low`)" with "(`<SKILL_DIR>/agents/researcher.md`, `mid`/`low` = `model: \"sonnet\"`)"

### M9 Follow-up cap stated inconsistently (readiness)
- **Scope:** spec: F1 planner.md Limits
- **Category:** PROPOSE FIX
- **Proposed edit:** replace "- Consultants: at most 2 starts (one per level) and 2 follow-ups per plan." with "- Consultants: at most 2 starts (one per level) and 1 follow-up per plan, to consultant 1 only, before returning; consultant 2 gets no follow-up."

### M10 Researcher web-tool fallback missing from planner.md (readiness)
- **Scope:** spec: F1 planner.md Boundaries; plan: Risks
- **Category:** PROPOSE FIX
- **Proposed edit:**
  - spec: replace "explorer and researcher `subagent_type: \"Explore\"`, consultants `general-purpose`" with "explorer and researcher `subagent_type: \"Explore\"` (if the researcher replies `blocked: no web tool`, start it again as `general-purpose`), consultants `general-purpose`"
  - plan Risks: after the line "- Advisor plan V1-V4 fail after T2 (Q1)." add the line "- The researcher as `Explore` may lack web tools; it then replies `blocked: no web tool` and the planner restarts it as `general-purpose`. [UNVERIFIED] check: Manual 2."

### M11 Undefined harness terms: SendMessage, subagent_tokens, verify_plan.py, plan-review (comprehension)
- **Scope:** plan: Terms
- **Category:** PROPOSE FIX
- **Proposed edit:** plan Terms line: replace "depth = subagent layers below the session (limit 3, advisor R4)." with "depth = subagent layers below the session (limit 3, advisor R4); SendMessage = the harness tool that sends a message to a started agent by name and keeps its context (deferred: load it with ToolSearch `select:SendMessage` before calling); `subagent_tokens` = the field in the usage block of an Agent completion notice (the notice the session receives when an Agent call finishes); verify_plan.py = `skills/plan-tasks/verify_plan.py <plan>`: runs every V check, ticks the Todo boxes whose cited checks passed, sets Status and archives plan and spec (exit 0 = archived, 1 = only boxes for the person still open, 2 = legacy plan, 3 = a check failed and nothing was written); plan-review = `skills/plan-review/SKILL.md`: fresh read-only reviewers that read the plan after the planner and report Blocker/Major/Nit findings."

### M12 Manual 1: where is T1's transcript (comprehension)
- **Scope:** spec: Manual steps, Manual 1
- **Category:** PROPOSE FIX
- **Proposed edit:** replace "open T1's subagent transcript and confirm" with "open T1's subagent transcript (T1's Agent result names an `output_file`, a JSONL file; search it for the three calls) and confirm"

## Nit
### N1 `explorers:` count and `consult:` semantics ambiguous (readiness, comprehension, zoom-out)
- **Scope:** spec: F1 planner.md Output
- **Category:** PROPOSE FIX
- **Proposed edit:** replace "explorers you started plus those your consultants report in `delegated:`; every SendMessage follow-up; consult = the consultant levels that answered, or `failed`." with "explorers and researchers you started plus those your consultants report in `delegated:`; every SendMessage follow-up; consult = the highest consultant level that answered (`1` or `2`, `0` if none was asked), or `failed` if the last consultant you asked failed or answered empty."
### N2 planner.md tells the planner to read section 1, which begins with "start the planner" (readiness)
- **Scope:** spec: F1 planner.md Input
- **Category:** PROPOSE FIX
- **Proposed edit:** replace "Read section 1 of `<SKILL_DIR>/SKILL.md` (the plan format and the tier map) before you start." with "Read section 1 of `<SKILL_DIR>/SKILL.md` from the line starting `The plan has one table` (the plan format), and its tier list (the tier map); skip the paragraph that starts you."
### N3 `<SKILL_DIR>` placeholder (readiness) - DECLINE
- **Justification:** same convention as plan-review (`skills/plan-review/SKILL.md` Inputs); resolved by the prompt E1 passes.
### N4 T3 check cell is a command, row not read-only (readiness, comprehension) - DECLINE
- **Justification:** `skills/plan-tasks/SKILL.md` section 1 allows the verify task to write the plan, spec and archive paths; the row title states the script is the only writer.
### N5 T1 gate rests on a self-reported Probe line (zoom-out) - DECLINE
- **Justification:** T2 edits only SKILL.md and new files (rolled back by the plan's Rollback); Manual 1 confirms the calls afterwards.
### N6 Role names `explorer-1`/`consultant-1` unverified by a check (zoom-out) - DECLINE
- **Justification:** a failed follow-up shows as `blocked`/error in Manual 2; a grep of prompt wording would only pin text.

## Applied
M5-M12, N1, N2; ESCALATE M1-M4 appended as Open questions (N3-N6 declined)

##### plan-tasks-agents/round-2.md
# Plan review: /home/dobraga/src/dotfiles/docs/tasks/plan-plan-tasks-agents.md
Round: 2 | Previous: /run/user/1000/plan-review/plan-tasks-agents/round-1.md | Date: 2026-12-03

## Reviewer Status
| Lens | Status | Tier |
|---|---|---|
| comprehension | completed | cheap |

## Blocker
None.

## Major
- M1 spec Rationale (line 46) still says "2 consultant follow-ups"; applied cap is 1, to consultant 1 only.
- M2 spec Rationale (line 45) and plan Alternatives (line 55) still quote the 1650-word cap; V6 now uses 1700 (1803 dry-run figure stays valid).
- M3 spec Tests T2 (line 261) says V6 is a 1650-word cap; should be 1700.
- M4 planner.md: Boundaries says restart the researcher as general-purpose on `blocked: no web tool`, but Limits caps the researcher at 1 and says to rephrase once in a follow-up; restart not covered by the cap.
- M5 spec F4 consultant.md: consultant's researcher call names no `subagent_type`, no restart rule.

## Nit
- N1 E1 says `Explore` has no Agent, SendMessage, Write; the F2 quoted tool list excludes Agent and Write but not SendMessage.

## Applied
none (round 2 is report-only; open items go to the user at the gate)

##### plan-tasks-improvements/round-1.md
# Plan review: docs/tasks/plan-plan-tasks-improvements.md

Round: 1 | Previous: none | Date: 2026-12-03

## Reviewer Status
| Lens | Status | Tier |
|---|---|---|
| comprehension | completed | cheap |
| implementation readiness | completed | mid |
| zoom-out | completed | mid |

## Paraphrase (comprehension)
The plan simplifies the body of the plan-tasks skill (skills/plan-tasks/SKILL.md, lines 13-72) from 72 lines and 1574 words to about 54 lines and 1341 words. It removes the per-task LLM diff reviewer and per-worker baseline, replacing them with one orchestrator baseline and a verify-task check that every changed path is in some task's owns. It collapses the four escalation restatements into one rule logged to docs/tasks/lessons.md, and folds the planner-default questions into one paragraph. The full new text is in the spec's Target text, copied verbatim by T1 and T2, then verified (V1-V9) and archived by T3.

## Blocker
None.

## Major

### M1 `med` effort mapping is claimed but not written
- **Lens:** comprehension, implementation readiness, zoom-out
- **Scope:** plan: Decisions D2 and Risks; spec: Target text T2 section 4
- **Finding:** D2 says `med` needs no mapping; Risks says the orchestrator still maps it to `medium`; the target text has no such instruction ("map the tier above" covers tiers only).
- **Category:** PROPOSE FIX
- **Justification:** valid, three lenses agree.
- **Proposed edit:** P1 below.

### M2 Baseline: who records it, and T3 never receives it
- **Lens:** implementation readiness, zoom-out
- **Scope:** spec: Task detail T1 and T3, Verification V9; plan: Risks
- **Finding:** Target text says the orchestrator records the baseline; Task detail T1 and V9 say T1's worker does. T3 gets no baseline. The owns check also ignores paths already dirty in the baseline.
- **Category:** PROPOSE FIX
- **Justification:** valid contradiction.
- **Proposed edit:** P2 below.

### M3 T3 owns is vague
- **Lens:** implementation readiness
- **Scope:** plan: Task Table, T3 owns
- **Finding:** "(+ their archive/ paths)" gives no exact paths or Create marks.
- **Category:** PROPOSE FIX
- **Justification:** valid; owns must be exact paths.
- **Proposed edit:** P3 below.

### M4 T3 check is contradictory
- **Lens:** implementation readiness, zoom-out (Nit)
- **Scope:** plan: Task Table, T3 check
- **Finding:** `archive_plan.py` exits 1 while a Manual box is open, so "exits 0" is unreachable.
- **Category:** PROPOSE FIX
- **Justification:** valid; `archive_plan.py` refuses while any `- [ ]` is open.
- **Proposed edit:** P4 below.

### M5 Plan adds behaviour while sold as compression
- **Lens:** zoom-out
- **Scope:** plan: Decisions D3-D5, Alternatives; spec: Audit A3-A5
- **Finding:** the lessons log per escalation, the owns check and worker check output are new rules.
- **Category:** CONTEST
- **Justification:** spec Audit A3 records that old section 6 already asked for a lessons.md log (moved, not added); A4 and A5 give the evidence for the owns check and for worker check output, and the Risks section names the cost and the Manual 1 measurement.
- **Proposed edit:** none.

### M6 No scale or threshold for effort and tier
- **Lens:** comprehension
- **Scope:** spec: Target text T1, Effort bullet
- **Finding:** "score it from ambiguity..." and "cheapest tier that fits" have no scale.
- **Category:** CONTEST
- **Justification:** spec Audit A10 and A7: this is existing text kept on purpose; the plan's Non-goals exclude rewriting the routing rules.
- **Proposed edit:** none.

### M7 "existing tests still pass" names no command
- **Lens:** comprehension
- **Scope:** spec: Target text T1, Groups bullet
- **Finding:** no command or test set named.
- **Category:** CONTEST
- **Justification:** existing sentence (old SKILL.md line 38), kept per spec Audit A7; each repo defines its own tests.
- **Proposed edit:** none.

### M8 "send failures back to the owning task" is undefined
- **Lens:** comprehension
- **Scope:** spec: Target text T1, verify step 1
- **Finding:** who re-runs, order, second failure.
- **Category:** CONTEST
- **Justification:** existing sentence (old line 64); "No silent passes" in section 4 already covers retry once then `not run`.
- **Proposed edit:** none.

### M9 "goldfish" and plan-review not defined
- **Lens:** comprehension
- **Scope:** spec: Target text T2, section 2
- **Finding:** term undefined in the plan.
- **Category:** CONTEST
- **Justification:** the heading is unchanged old text (old line 47); skills/plan-review/SKILL.md defines it and is cited in Context.
- **Proposed edit:** none.

### M10 "the plan report" undescribed
- **Lens:** comprehension
- **Scope:** spec: Target text T2, sections 2-3
- **Finding:** contents and location not described.
- **Category:** CONTEST
- **Justification:** existing phrase in old lines 52 and 54; it is the orchestrator's chat report; the plan changes no wording here.
- **Proposed edit:** none.

### M11 "these three for an architectural change" ambiguous
- **Lens:** comprehension
- **Scope:** spec: Target text T1, Plan file bullet
- **Finding:** unclear whether the three sections or only Risks.
- **Category:** CONTEST
- **Justification:** kept word for word per spec Audit A10; the parenthetical lists the three sections ("these three" refers to Alternatives, Non-goals, Risks).
- **Proposed edit:** none.

### M12 Branch left conditional
- **Lens:** comprehension
- **Scope:** plan: Scope
- **Finding:** "master (branch first ... if the person wants a PR)".
- **Category:** PROPOSE FIX
- **Justification:** valid; an implementer must not decide.
- **Proposed edit:** P5 below.

### M13 R16 [UNVERIFIED] check is not scheduled
- **Lens:** comprehension
- **Scope:** spec: Context R16, Manual steps, Todo
- **Finding:** the stated check (open both URLs) is in no task or manual step.
- **Category:** PROPOSE FIX
- **Justification:** valid; every [UNVERIFIED] needs a scheduled check.
- **Proposed edit:** P6 below.

### M14 Undefined project terms (rtk, gpui, AGY, Fowler review)
- **Lens:** comprehension
- **Scope:** spec: Verification, plan: Alternatives
- **Finding:** terms used without definition.
- **Category:** CONTEST
- **Justification:** they appear in citations and notes, not in anything a worker acts on; the spec Terms paragraph defines AGY and revu, and V-preamble explains why `command rg` is used.
- **Proposed edit:** none.

### M15 Verification prerequisites not stated
- **Lens:** comprehension
- **Scope:** spec: Verification
- **Finding:** python3, rg, sha256sum, wc, tests/ at repo root.
- **Category:** PROPOSE FIX
- **Justification:** valid, one line.
- **Proposed edit:** P7 below.

## Nit

### N1 D9 says "one line", target has two sentences
- **Lens:** comprehension
- **Scope:** plan: D9
- **Category:** PROPOSE FIX
- **Proposed edit:** P8 below.

### N2 Dry-run list omits V6
- **Lens:** implementation readiness
- **Scope:** plan: Scope
- **Category:** PROPOSE FIX
- **Proposed edit:** P9 below.

### N3 T2 section range inconsistent (2-5 vs 2-6)
- **Lens:** implementation readiness
- **Scope:** spec: heading "T2: sections 2-5"
- **Category:** PROPOSE FIX
- **Proposed edit:** P10 below.

### N4 V8 may create caches before V9
- **Lens:** implementation readiness
- **Scope:** spec: V8, V9
- **Category:** PROPOSE FIX
- **Proposed edit:** P11 below.

### N5 "map the tier above" refers to model tiers only
- **Lens:** comprehension
- **Scope:** spec: Target text T2 section 4
- **Category:** PROPOSE FIX (covered by P1)
- **Proposed edit:** P1.

### N6 T1 and T2 are two serial tasks on one file
- **Lens:** zoom-out
- **Scope:** plan: Task Table
- **Category:** DECLINE
- **Justification:** two small blocks keep each check and each review diff small; cost is two cheap/low workers.

### N7 Q1 wording
- **Lens:** zoom-out
- **Scope:** plan: Decisions D1, Open questions Q1
- **Category:** DECLINE
- **Justification:** D1 already says "same behaviour".

### N8 Partial choice (only a tier, or only an effort) undefined
- **Lens:** implementation readiness
- **Scope:** spec: Target text T1, planner paragraph
- **Category:** DECLINE
- **Justification:** same gap in the old text; out of scope.

## Proposed edits (exact)
P1. spec, Target text T2 section 4: replace `(map the tier above).` with `(map the tier above; read a legacy `med` as `medium`).`. plan, D2: replace `so `med` needs no mapping and the `xhigh` rule has a column value` with `so new plans need no mapping (a legacy `med` is read as `medium`) and the `xhigh` rule has a column value`.
P2. spec, Task detail T1: delete the sentence ` First action: `git rev-parse HEAD` and `git status --porcelain`; report both.`. spec, Task detail T3: after `Run V1-V9 and report pass/fail with evidence per line.` insert ` The orchestrator's prompt gives it the baseline (the sha and the `git status --porcelain` listing recorded before T1); use it for V9 and the owns check.`. spec, V9: replace `the baseline taken by T1` with `the baseline the orchestrator recorded before T1`. plan, Risks, bullet "The owns check flags paths...": append ` Paths already dirty in the baseline are excluded, so an edit to one of them goes unnoticed.`
P3. plan, Task Table T3 owns cell: replace `Modify `docs/tasks/plan-plan-tasks-improvements.md`; Modify `docs/tasks/plan-plan-tasks-improvements.spec.md` (+ their `archive/` paths)` with `Modify `docs/tasks/plan-plan-tasks-improvements.md`; Modify `docs/tasks/plan-plan-tasks-improvements.spec.md`; Create `docs/tasks/archive/2026-12-plan-tasks-improvements.md`; Create `docs/tasks/archive/2026-12-plan-tasks-improvements.spec.md` (the archive step renames the first two there; the month is the run's month)`.
P4. plan, Task Table T3 check cell: replace `V1-V9 pass; `python3 -I skills/plan-tasks/archive_plan.py docs/tasks/plan-plan-tasks-improvements.md` exits 0, or Status says "awaiting manual steps" while Manual 1 is open` with `V1-V9 pass; `python3 -I skills/plan-tasks/archive_plan.py docs/tasks/plan-plan-tasks-improvements.md` exits 1 and its only `blocked:` lines are the open Manual boxes (exit 0 once the person ticks them)`.
P5. plan, Scope, Repo / branch bullet: replace `dotfiles, `master` (branch first, e.g. `feat/plan-tasks-simplify`, if the person wants a PR).` with `dotfiles, `master`.`
P6. spec, Manual steps: append `2. Open both R16 URLs in a browser and confirm they say what R16 records; if not, delete R16's claims. Tick the box below.` spec, Todo: append the line `- [ ] Manual 2 R16 URLs checked (person)`.
P7. spec, Verification first line: replace `Run from the repo root.` with `Run from the repo root; needs `python3`, `rg`, `sha256sum`, `wc` and a `tests/` directory.`
P8. plan, D9: replace `Section 5 shrinks to one line` with `Section 5 shrinks to two sentences`.
P9. plan, Scope: replace `V1, V2, V4, V5 fail` with `V1, V2, V4, V5, V6 fail`.
P10. spec: replace the heading `### T2: sections 2-5` with `### T2: sections 2-5 (old section 6 is deleted)`.
P11. spec, V8: append `; run V9 before V8 so test caches cannot affect it`.

## Zoom-out searches
- `wc -l -w skills/plan-tasks/SKILL.md` -> 72 1574 (matches the plan)
- extract of the T1/T2 blocks assembled with lines 1-12 -> 54 lines, 1341 words (matches the plan)
- `head -10 skills/plan-tasks/SKILL.md | sha256sum` -> f938612c... (matches V3)
- `rg "Isolation|Baseline|Diff review|Feedback|effort first" skills AGENTS.md` -> SKILL.md lines 14, 61-63, 71 plus plan-review and qa-roaster `## Isolation` headings
- `grep "mapped from the tier" skills/plan-review skills/qa-roaster` -> 1 hit each (V7 holds)
- `ls skills/plan-tasks` -> archive_plan.py, evals, SKILL.md
- `rg "lessons.md" skills AGENTS.md` -> AGENTS.md:9 already requires lessons.md for every correction
- `grep "med\b|map" skills/plan-tasks/SKILL.md` -> only line 23 and line 59; no `med` -> `medium` mapping text exists
- `rg "xhigh|med" skills/plan-review skills/qa-roaster hooks` -> no hits

## Applied
M1 (P1), M2 (P2), M3 (P3), M4 (P4), M12 (P5), M13 (P6), M15 (P7), N1 (P8), N2 (P9), N3 (P10), N4 (P11), N5 (P1)

##### plan-tasks-improvements/round-2.md
# Plan review: docs/tasks/plan-plan-tasks-improvements.md

Round: 2 | Previous: /run/user/1000/plan-review/plan-tasks-improvements/round-1.md | Date: 2026-12-03

Re-audit only (no resolve, no apply). Everything below goes to the person at the gate.

## Reviewer Status
| Lens | Status | Tier |
|---|---|---|
| comprehension | completed | cheap |
| implementation readiness | completed | mid |
| zoom-out | completed | mid |

## Blocker
None.

## Major

### M1 T3 owns says Create archive files, its check expects exit 1 (files stay)
- **Lens:** comprehension
- **Scope:** plan: Task Table, T3
- **Finding:** the two archive paths are marked Create, but with Manual boxes open the archive step exits 1 and the files do not exist. Suggested fix: mark them "(only if the archive step exits 0)".

### M2 Owns check has no rule for extras and for paths with no owner
- **Lens:** implementation readiness, zoom-out
- **Scope:** plan: Task Table T3, Risks; spec: V9, T1 verify step 1, T2 section 4
- **Finding:** the run itself writes `docs/tasks/lessons.md` (escalation log) and hooks write `.claude/hooks/*.log*` and `skills/.agent-usage.json`; none is in any owns. A path outside every owns has no "owning task" to send back to. An edit to a path already dirty in the baseline is invisible. Suggested fix: state that `lessons.md` and hook log paths are allowed, and that any other unowned path is reported to the person, not sent back.

### M3 Escalation has no stopping rule
- **Lens:** zoom-out
- **Scope:** spec: T2 section 4 (Escalate, No silent passes)
- **Finding:** the removed diff-review paragraph held the only bound. Missing: how many escalations, what happens when `xstrong`/`xhigh` also fails, and how it relates to "retried once, then `not run`". Suggested fix: one sentence, e.g. at most one escalation per task, then report `not run`.

### M4 "Skipped a step" cannot be told from "wrong answer"
- **Lens:** comprehension
- **Scope:** spec: T2 section 4 (Escalate)
- **Finding:** workers return only their check's output, so the orchestrator cannot tell the two cases apart. Suggested fix: the worker also returns one line on what it skipped, if anything.

### M5 Mandatory lessons.md log on every escalation
- **Lens:** zoom-out, comprehension (Nit)
- **Scope:** plan: D3, D5; spec: T2 section 4
- **Finding:** a new write with no format, no owner and no check; the audit shows the old equivalent was never used. Suggested fix: drop the mandatory log, or make it "may log".

### M6 Verify task cannot send failures back; nobody re-runs the archive after the person ticks
- **Lens:** comprehension
- **Scope:** spec: T1 verify steps 1 and 3
- **Finding:** the verify task is a read-only subagent with no stated path to relaunch a worker, and the re-run of `archive_plan.py` after the person ticks the boxes has no owner. These are existing sentences (old lines 64 and 67-68) that the plan keeps word for word.

### M7 Pre-existing wording left unchanged (repeat of round 1 contests)
- **Lens:** comprehension
- **Scope:** spec: T1 Groups bullet ("existing tests"), Plan file bullet ("these three"), T2 section 2 ("goldfish", "applies its own fixes"), Verification preamble (rtk), plan Alternatives (gpui)
- **Finding:** same points as round 1 M7, M9, M10, M11, M14, contested there with evidence that the text is unchanged old wording.

### M8 T1 and T2 could be one task
- **Lens:** zoom-out
- **Scope:** plan: Task Table
- **Finding:** two serial cheap/low verbatim replacements of one file. Already declined in round 1 (N6).

## Nit
- N1 (implementation readiness) spec: V9 versus T3's own writes and the archive rename shape; V1/V2 read the spec at its `docs/tasks/` path, so they fail after a later archive. Nothing runs them then.
- N2 (zoom-out) planner JSON allows `low|medium|high` while the table column allows `xhigh`; the asymmetry is not stated.
- N3 (comprehension) lessons.md entry has no format; model names are not described as the `model` values; `revu_review` is not named as the source of `approved: true`; Manual 1 does not say where the escalation count is recorded.

## Zoom-out searches
- `wc -l -w skills/plan-tasks/SKILL.md` -> 72 1574 (matches the plan); `head -10 ... | sha256sum` -> f938612c... (matches V3).
- `rg -i escalat skills docs/tasks/lessons.md AGENTS.md` -> old rule at plan-tasks:61/63; `lessons.md` has no effort entry.
- `rg "med\b" skills/plan-review skills/plan-tasks` -> the legacy-`med` rule exists only in the new T2 text.
- `rg "plan-tasks-planner|xhigh" skills hooks .claude` -> only the lines being replaced.
- `rg` on `archive_plan.py` -> prints `blocked: <path>:<line>: ...` per open box and exits non-zero (matches T3's expected result).
- Extraction of the T1 and T2 blocks -> within V6's limits; V7 cross-references exist in plan-review and qa-roaster.

##### plan-tasks-slim/round-1.md
# Plan review: docs/tasks/plan-plan-tasks-slim.md

Round: 1 | Previous: none | Date: 2026-12-03

## Reviewer Status
| Lens | Status | Tier |
|---|---|---|
| comprehension | completed | cheap |
| implementation readiness | completed | mid |
| zoom-out | completed | mid |

## Blocker

### B1 `archive_plan.py` behaviour not described
- **Lens:** comprehension
- **Scope:** plan: Task Table T2
- **Finding:** exit codes and `blocked:` meaning are not stated.
- **Category:** ESCALATE
- **Justification:** defined in `skills/plan-tasks/SKILL.md` (verify row step 3); only a zero-context reader lacks it.

## Major

### M1 This plan has no `verify` block although D2 requires one
- **Lens:** comprehension, implementation readiness, zoom-out
- **Scope:** plan: D2, Task Table; spec: Verification
- **Finding:** the plan keeps V1-V11 in the spec; the approval-mitigation of Risks bullet 1 does not apply to this plan.
- **Category:** PROPOSE FIX
- **Proposed edit:** P1.

### M2 Audit A2 count wording conflicts with D4
- **Lens:** comprehension
- **Scope:** spec: Audit A2
- **Finding:** "4 workers ... saved" vs "7 -> 3".
- **Category:** PROPOSE FIX
- **Proposed edit:** P2.

### M3 V11 is prose and the baseline has no stated source
- **Lens:** implementation readiness
- **Scope:** spec: Verification V11
- **Finding:** no command; baseline is only in the orchestrator prompt.
- **Category:** PROPOSE FIX
- **Proposed edit:** P3.

### M4 "steps 2-3 of the old verify row" not listed
- **Lens:** comprehension
- **Scope:** spec: Task detail T2
- **Finding:** the steps are not in the plan or spec.
- **Category:** ESCALATE
- **Justification:** the spec names the source (`git show HEAD:skills/plan-tasks/SKILL.md`); only a zero-context reader lacks it.

### M5 Rollback does not cover T2's edits and the archive
- **Lens:** implementation readiness
- **Scope:** plan: Rollback
- **Finding:** T2 edits the plan and spec and may archive them.
- **Category:** PROPOSE FIX
- **Proposed edit:** P4.

### M6 plan-review "readiness check 7" and rtk undefined
- **Lens:** comprehension
- **Scope:** plan: Risks; spec: Verification
- **Finding:** terms used without definition.
- **Category:** ESCALATE
- **Justification:** check 7 is in `skills/plan-review/agents/implementation-readiness.md`; rtk is explained in `docs/tasks/lessons.md` (cited next to the command); zero-context only.

### M7 Exit 2 has two meanings
- **Lens:** implementation readiness
- **Scope:** plan: D1
- **Finding:** a legacy plan and bad input both exit 2, but D1 sends only the legacy case to a subagent.
- **Category:** PROPOSE FIX
- **Proposed edit:** P5.

### M8 `verify_plan.py` duplicates the open-box scan of `archive_plan.py`
- **Lens:** zoom-out
- **Scope:** spec: Target text SCRIPT
- **Finding:** two slightly different regexes for open boxes.
- **Category:** ESCALATE
- **Justification:** sharing would import from `archive_plan.py`, which this plan keeps unchanged (D8); an author/user design choice for the gate.

### M9 A merged verbatim worker contradicts the plan's own evidence
- **Lens:** zoom-out
- **Scope:** plan: D4, Q1
- **Finding:** T1 is only an extraction command, so a session could run it.
- **Category:** ESCALATE
- **Justification:** the plan already defers this as Q1 pending Manual 1 tokens; a decision for the user.

## Nit

### N1 D1 contains a sentence fragment
- **Lens:** comprehension
- **Scope:** plan: D1
- **Category:** PROPOSE FIX
- **Proposed edit:** P5.

### N2 `Ran 214 tests` and unpinned `uvx ruff` are fragile
- **Lens:** implementation readiness
- **Scope:** spec: V5, V10
- **Category:** DECLINE
- **Justification:** same convention as the archived plans (V2 `Ran 206 tests`); a drift shows up as a visible V failure.

### N3 `--baseline` insertion point vs `## As built` order; archive Create paths conditional; estimate ignores session context cost
- **Lens:** implementation readiness, zoom-out
- **Scope:** spec: D3, D7; plan: Task Table, Scope
- **Category:** DECLINE
- **Justification:** the conditional Create is stated in the T2 cell; the other two do not change what a worker does.

## Proposed edits (exact)
P1 (M1). plan, Scope: after the `**Dry run**` bullet add the line `- **Format of this plan:** it uses the old verify row (checks V1-V11 in the spec's Verification section, no `verify` block), because `verify_plan.py` does not exist until T1 runs; D2 applies from the next plan.`
P2 (M2). spec, Audit A2: replace `One worker per plan would have done the same edits: 4 workers, about 170k, saved.` with `Merged as in D4, the 7 workers would have been 3: 4 workers, about 168k (4 x 42k), saved.`
P3 (M3). spec, Verification V11: replace `(verify task, by hand):` with `(verify task, by hand; run `git status --porcelain` and compare it with the baseline sha and status in the orchestrator's prompt, since this plan uses the old row and has no `## Baseline` block):`
P4 (M5). plan, Rollback: append ` T2's edits to the plan and spec stay in the working tree; if they were archived, `git mv` the two `docs/tasks/archive/2026-12-plan-tasks-slim*.md` files back to `docs/tasks/plan-plan-tasks-slim.md` and `.spec.md`.`
P5 (M7, N1). plan, D1: replace `a legacy plan without a `verify` block (exit 2) falls back to a `cheap`/`low` subagent. code graders are "Fast", "Cheap", "Objective", "Reproducible" (N1) (spec: Audit A1)` with `a legacy plan without a `verify` block (exit 2 with that message) falls back to a `cheap`/`low` subagent; any other exit 2 is bad input: fix it and re-run. Deterministic code graders are fast, cheap and reproducible (spec: Audit A1)`

## Applied
M1 (P1), M2 (P2), M3 (P3), M5 (P4), M7 and N1 (P5). Appended to Open questions: B1, M4, M6, M8, M9.

##### plan-tasks-slim/round-2.md
# Plan review: docs/tasks/plan-plan-tasks-slim.md

Round: 2 | Previous: /run/user/1000/plan-review/plan-tasks-slim/round-1.md | Date: 2026-12-03

Re-audit only (no resolve, no apply). Everything below goes to the person at the gate.

## Reviewer Status
| Lens | Status | Tier |
|---|---|---|
| comprehension | completed | cheap |
| implementation readiness | skipped (round 2) | mid |
| zoom-out | skipped (round 2) | mid |

## Blocker
None.

## Major
- M1 plan Rollback (P4): `git mv` fails on untracked plan/spec (archive_plan.py:53 uses `rename`); use `mv`. "No other file changes" vs T2's kept edits is unclear.
- M2 plan D1 (P5): the script prints one message for no `verify` block, no Status line and no `## Baseline`; "exit 2 with that message = legacy" routes a missing baseline to the legacy subagent.
- M3 spec V11/T2 (P3): V11 is by hand but the Verification intro says every V is a command; nothing tells the session to record the baseline for this old-row plan.
- M4 plan D1 (P5): "(spec: Audit A1)" cites the wrong heading; the code-grader wording is in Research N1.

## Nit
None.

