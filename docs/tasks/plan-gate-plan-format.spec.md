# Spec: a plan file the person can judge (Goal, Approach, Steps, Tests)

Plan: [plan-gate-plan-format.md](plan-gate-plan-format.md)
Terms: revu = local browser review tool (`tools/revu`, MCP `revu_review`) that shows the plan file at the gate; the gate = plan-tasks `SKILL.md` section 3, where the person approves the plan; plan-review = the goldfish review skill in `skills/plan-review/`, whose reviewer role files are "lenses" (`agents/*.md`); readiness lens = `skills/plan-review/agents/implementation-readiness.md`; comprehension lens = `skills/plan-review/agents/comprehension.md`; zoom-out lens = `skills/plan-review/agents/zoom-out.md`; planner-bench = `skills/plan-tasks/evals/planner-bench/`, a benchmark directory that is read-only here and never committed; hard pin = `~/.cache/planner-bench-hard/inputs.sha256`, hashes of the plan-tasks role files checked before a hard benchmark run; old format = the plan layout before this change (Scope, Diagrams, Decisions, Task Table and Checks in the plan file); new format = the layout this plan introduces (Goal, Approach, Steps, Tests in the plan file; Scope, Task Table and Checks in the spec).

## Context
- The plan file is the only file revu shows (`skills/plan-tasks/SKILL.md:30`, `.claude/hooks/revu-plan.sh:6-8` skips `*.spec.md`).
- Its format is set by `skills/plan-tasks/agents/planner.md:44-66` (`## Plan rules`): sections H1, Status, Scope (with `Prerequisites:`), Diagrams, Decisions, Alternatives/Non-goals/Risks, Task Table, Checks, Rollback, Open questions, Spec link; cap 120 lines (`planner.md:56`).
- `skills/plan-tasks/verify_plan.py` reads the Task Table, the ```` ```verify ```` block and the `Status:` line from the plan only: `_lint` `verify_plan.py:102-115`, `_verify` `:311-338`, `_checks` `:351-357`, `_owns` `:418-420`; lint rules L5 Scope `:197-208`, L7 Prerequisites `:232-248`, L10 Open questions `:276-285`, L12 120 lines `:293-295`. The spec path is derived from the plan name (`:66`), not from the `Spec:` link. `archive_plan.py` reads only open `- [ ]` boxes (`_open_boxes`, `archive_plan.py:58`, used at `:41`).
- `verify_plan.py` names T2 uses: `_Ctx` = the namedtuple of parsed inputs (including `plan_text`, `spec_text`, `rows`, `checks`) built in `_lint` and `_verify`; `_section(text, name)` = the body of a `## name` section; `_table(text)` = the Task Table rows; `_outside_owns` = the changed files outside the owns (`rg -n '^def |^class |_Ctx' skills/plan-tasks/verify_plan.py` lists them).
- plan-review never names a plan section by file: reviewers read plan and spec as one plan (`skills/plan-review/SKILL.md:13`, `:31`), the apply step edits "the file its Scope names (plan or spec)" and copies Escalated items to the plan's `## Open questions` (`SKILL.md:55`). Lens rules on Task Table, owns, Alternatives, Scope ranges (`implementation-readiness.md:27-35`, `comprehension.md:29-34`, `zoom-out.md:26-33`) hold wherever those sections live, so no lens rule needs a location change. Readiness rule 7 (`implementation-readiness.md:32`) checks commands, but nothing checks that a plain-language claim matches its command.
- Hook: `.claude/hooks/revu-plan.sh` opens revu on main-session edits of `docs/tasks/plan-*.md` and skips `*.spec.md` and subagents; unchanged.
- planner-bench's scoring script `bench_checks.py:68` (120-line cap) and `:108` (`no Task Table` in the plan) score the old format; not touched (read-only, never committed).
- Word caps pinned by open plans: `SKILL.md` <= 1000 words and `planner.md` <= 1700 (`plan-skills-slim-tokens` V1, `plan-consultant-effort-ladder` V3); now 982 and 1687 (`wc -w`, 2026-12-05). Dry run of this plan's Target text (2026-12-05, applied to scratch copies): `SKILL.md` 999 words, `planner.md` 1694 words (about 1699 with the T1-a first-line clause, [UNVERIFIED], V3 checks it), and every phrase `plan-skills-slim-tokens` V3 pins is still present.
- Full suite: `python3 -m unittest discover -s tests` exit 0, 245 tests (2026-12-05).
- Consultants (planner roles that second-guess a cheap or mid planner, `planner.md:20-21`): none asked (the planner runs on `strong`, `planner.md:34`).

## Evidence: what the person reads today
Word counts per section of the 14 two-file plans in `docs/tasks/` (python word count over `## ` sections, 2026-12-05): 21874 words, about 1560 per plan. Scope 3382, Checks 2778, Task Table 1979 and Rollback 512 = 8651 words (40%) are execution detail for workers, reviewers or `verify_plan.py`; Alternatives 2656 and Non-goals 563 are another 15%. No plan has a Goal section: the goal is one bullet inside Scope.

`plan-consultant-effort-ladder.md` (71 lines, 1181 words, `wc`):
- `:10` the Prerequisites line alone is 199 words (`sed -n 10p | wc -w`): HEAD, `git status` of each path, a sha256 pin, which V ids of four other plans pass or fail. Only an agent can act on it.
- `:8-9` Scope lists `path:line` ranges and `behaviour change:` flags for reviewers.
- `:28-33` Decisions carry `planner.md:20`-style anchors and `(spec: ...)` tails; D5 is a word budget (1687, 982, 457 to 461).
- `:51` the verify row is 44 words of fixed template; `:50` owns and group columns.
- `:56-62` Checks are shell one-liners (`rg -qxF`, `git diff --numstat 0521302 ... = '34\t11'`); the person cannot tell from them what is proven.
- `:64-65` Rollback is git commands.
- The goal is `:7`, a 70-word bullet inside Scope.

`plan-install-split.md` (105 lines, 1422 words):
- `:3` a 64-word Status line; `:75` and `:87-88` prose about Step 0 and how T6 ticks boxes; `:73` a risk about a Bash hook rewriting `rg` (agent detail); `:80-85` a Task Table whose check cells say `spec V1, V2, V3, V4, V13 pass`, so the person has to open the spec to know what is tested anyway.

What the person needs to judge, per the request: the goal, the idea that reaches it, the steps and the tests. Plus, from the gate rules: the `Gate:` questions and risks they must accept.

## Example: plan-consultant-effort-ladder in the new format
281 words, 33 lines (`wc -w -l` on a scratch copy, 2026-12-05) instead of 1181 words, 71 lines. Every removed line moves to the spec (Scope, Prerequisites, Task Table, Checks, Rollback, full Decisions).

`````markdown
# Plan: consultant ladder on one model (strong/medium, then strong/high)

Status: draft

## Goal
A cheap or mid planner asks one model at two efforts (strong/medium, then strong/high) instead of two models (mid/high, then strong/high). Who consults, the caps and the `consult:` line stay as they are.

## Approach
Swap one row of the planner's Roles table and the level labels in the consultant prompt; nothing else reads the consultant tier.
- Consultant 1 becomes strong/medium, consultant 2 stays strong/high. Not a third, cheaper level: it would rarely run and nothing shows a need.
- Who consults stays: only a cheap or mid planner; a strong planner still gets plan-review instead.
- No measurement here: cost and quality per consultant run are not recorded today (Open question 1).

## Steps
- T1 Apply the effort-ladder text to the planner and consultant prompts

## Tests
- V1 the Roles table names strong/medium and strong/high; no mid consultant is left
- V2 the consultant prompt labels each level with tier and effort, one line changed
- V3 SKILL.md and planner.md stay under their word caps
- V4 planner.md changed only in the Roles row
- V5 the whole test suite passes
- Manual: rebuild the hard benchmark pin before the next hard run
- Manual: in a real plan run, consultant 1 starts on Opus at medium effort

## Risks
- Both levels run the same model, so the second read shares the first one's blind spots (your choice).

## Open questions
- Q1 Measure per-consultant cost and quality (needs a benchmark change)? Default: no, a separate plan.
- Q2 Should a strong planner below high effort consult strong/high? Default: no.

Spec: [plan-consultant-effort-ladder.spec.md](plan-consultant-effort-ladder.spec.md)
`````

## Decisions (full)
- D1 The plan file keeps only Goal, Approach, Steps, Tests, Risks (optional), Open questions; Scope, Prerequisites, Task Table, Checks, Rollback, full Decisions, Alternatives and Non-goals move to the spec. Reason: 40% of today's plan words are execution detail (Evidence).
- D2 The spec puts `## Scope`, `## Task Table`, `## Checks` first, right after `Terms:`, so the first Task Table header and the first ```` ```verify ```` line in plan-then-spec text are the real ones (verify_plan.py takes the first match).
- D3 `verify_plan.py` parses `plan_text + "\n" + spec_text` for the table and checks, so the old format (table in the plan, first in the text) and the new format (table in the spec) both work with one code path; L5 and L7 look in both files; the `Status:` line stays in the plan. `--lint` skips L12 and L13 on a legacy plan (table in the plan and no `## Goal`); on any other plan they run.
- D4 New lint L13 enforces the new plan shape; L12 becomes 500 words outside mermaid instead of 120 lines (a line cap let one 199-word line through, Evidence `:10`). The 500 comes from the example (281 words for 1 task, 5 checks, 2 questions) plus room for about 6 tasks and 10 checks `[UNVERIFIED]`, checked by Manual 1 on the next real plan.
- D5 The plan's `## Tests` line per V id is plain language; the readiness lens rule 7 gains "each plan `Tests` line says what its V command asserts". This replaces the person reading shell commands (the reason `plan-plan-tasks-slim` D2 put checks in the plan).
- D6 The gate report names the plan by its absolute path, resolved at run time with `realpath`, never stored (the user's saved rule "no full paths in skills, scripts and suggestions", file `feedback_no_full_paths.md` in their Claude memory, stays true: the path is never written into skill text).
- D7 This plan itself is written in the old format: the lint that runs now (before T2) needs the table and verify block in the plan; the verify row then runs the new `verify_plan.py` on an old-format plan, which is the legacy path working live.
- D8 plan-review files other than readiness rule 7 stay as they are (Context: their rules are location-free).

## Alternatives considered
- A generated "gate view" (a script renders a short summary of the full plan for revu): rejected; two documents to keep in sync, and revu comments would point at a file nobody edits.
- Keep the old sections but cap each one (e.g. Prerequisites at 30 words): rejected; the person still reads ranges, regexes and owns cells they cannot judge.
- Keep the Task Table in the plan with fewer columns: rejected; owns and group are what verify_plan.py and workers use, so the table would live in two places; Steps gives the person the same task list.
- Move the verify block only, keep Scope and Prerequisites in the plan: rejected; Prerequisites is the single noisiest line (199 words, Evidence).
- Raise the `planner.md` word cap instead of trimming: rejected; the cap is the person's token budget (`plan-skills-slim-tokens`), and the trimmed text keeps every pinned phrase.

## Non-goals
- No change to planner-bench (`bench_checks.py` keeps scoring the old format; Open question 4), to the revu hook, to `archive_plan.py`, to the comprehension and zoom-out lenses, to plan-review `SKILL.md`.
- No conversion of open old-format plans; they keep working (D3).
- No change to who writes, reviews or approves the plan.

## Risks (full)
- The person no longer reads the exact commands that run at close. Mitigation: plain-language Tests line per V id (lint L13), readiness rule 7 compares claim and command, the spec stays one click away. [ACK] by plan approval; Open question 1.
- Old-format plans and new-format plans coexist; a worker of an old plan reads its row in the plan (SKILL.md section 4 will say "legacy: the plan" after T1-c).
- planner-bench scores a new-format plan as `no Task Table` (`bench_checks.py:108`) until it is updated.
- `SKILL.md` lands at 999 of 1000 words: the next edit there must cut first.
- Closing plans with snapshot checks: `plan-consultant-effort-ladder` V4 (numstat of `planner.md` against `0521302`) fails after T1, `plan-plan-review-feedback` V4 (`verify_plan.py` <= 460 lines) fails after T2 (about 485-495 lines, [UNVERIFIED], V6 caps it at 500). Both plans already have open boxes (ladder Manual 1-2) or failing checks (review-feedback V5, V7), so neither can close today; accepted, Open question 5.

## Rollback
`git checkout 7bd4721 -- skills/plan-tasks/agents/planner.md skills/plan-tasks/SKILL.md skills/plan-review/agents/implementation-readiness.md skills/plan-tasks/verify_plan.py tests/test_verify_plan.py` (all five are clean at `7bd4721`, `git status --short`, 2026-12-05). A plan written in the new format between execution and rollback then fails the old lint with exit 2 (`legacy plan`); rewrite it in the old format.

## Target text

### T1-a `skills/plan-tasks/agents/planner.md:44-66`
Replace from the line `## Plan rules` through the line starting `- **Lint:**` (both included) with exactly this block (the fence lines are not part of it):

`````markdown
## Plan rules
The plan has one table, one row per task: in the spec (legacy: plan)

`task | effort (low/medium/high/xhigh) | model (cheap/mid/strong/xstrong) | owns (files) | depends on | group | check`

- **Check:** ids of lines in the spec's `## Checks` block (```` ```verify ````, one `V<n>: <shell command>` per line, run from the repo root, pass = exit 0). A task with no check is not ready. Checks assert behaviour: run exact test ids and expect exit 0, never a suite count or a `-k` pattern; pin each `uvx` tool (`uvx ruff@<version>`). A check that reads a file another task creates is cited by a task that depends on that task.
- **Effort:** score it from ambiguity, blast radius, ease of verification and files touched. Workers get the cheapest tier that fits.
- **Fewer workers:** each worker reads about 40k tokens before its first edit: put all verbatim Target text edits in one task, and merge serial tasks on the same tier and effort.
- **owns:** exact repo-relative paths, each prefixed `Create`, `Modify` or `Delete` (a glob only for generated output). A task never touches a file outside its owns.
- **Groups:** tasks share a group only if their `owns` are disjoint and neither depends on the other; otherwise serial. After any group, the existing tests still pass.
- **No choice left to a worker** (`branch first if the person wants a PR`): decide it, or ask it as the `Gate:` Open question.
- **Two files per slug, always both for a new plan** (a legacy plan keeps its format):
  - **Plan file** `docs/tasks/plan-<slug>.md`, the only file sent to revu: what the person judges, in plain words (no path, command or tier unless judged), at most 500 words outside mermaid. Sections in order: H1, `Status:`, `## Goal` (what is true when done, at most 3 lines); `## Approach` (the idea in at most 5 lines, 0 or 1 diagram, one bullet per decision to judge with its main alternative and why not); `## Steps` (`- T<n> <what it delivers>`, at most 12 words, per task but the verify row); `## Tests` (`- V<n> <what passing proves>` per check, then `- Manual: <step>` per live check); `## Risks` (only those the person accepts, if any); `## Open questions` (if any; one that blocks execution goes first as `Gate:`, every other ends `Default: <answer>`); last line `Spec: [plan-<slug>.spec.md](plan-<slug>.spec.md)`.
  - **Spec file** `docs/tasks/plan-<slug>.spec.md`, never sent to revu: `# Spec: <title>`, a `Plan:` back link, right under it a `Terms:` line, then `## Scope` (repo, branch, what is touched, a `Prerequisites:` line), `## Task Table`, `## Checks`, then Decisions (full), Alternatives considered (concrete rejection reasons), Non-goals and Risks (these three for an architectural change: a new skill, hook, module or service; a changed public interface; or 3+ production files), Rollback, Context (`path:line`), Task detail per task, Tests, Manual steps, Todo, As built at close. Each Todo box cites the V ids that prove it (none for a live check).
  - **Prerequisites:** names HEAD (`git rev-parse --short HEAD`), the `git status --short` state of every owned path, the tools the checks need, and by file stem (`plan-<slug>`) each open plan in `docs/tasks/` whose owns or checks name an owned path, with what it pins.
  - **Edits to existing text:** Scope names each changed range as `path:line` or `path:start-end` and says `behaviour change: yes` or `no`; reviewers read only those ranges and the new text.
  - **Diagrams:** mermaid shows the suggested implementation, not what changes: at most 1 in the plan and 2 in the spec, only where a picture beats prose (components and links, one key flow, states over time). Never a diagram for a list or for task order.
  - **Terms:** defines every project term the plan or spec uses (a tool, script, file, acronym, plan or role) that `SKILL.md`, this file and the repo's `AGENTS.md` do not, as `term = meaning; ...`, or says `Terms: none`.
  - **Over the cap:** a section's full text moves to the spec as `## <Section> (full)` and the plan keeps one line per item. Never drop a fact.
- **Tests** (spec): per task, the cases its worker adds or runs (happy path and at least one edge case), or `n/a: <reason>`.
- **Assumptions and numbers:** a claim with no evidence (repo or command output) is tagged `[UNVERIFIED]` with the check that will verify it, or `[ACK]` (accepted without evidence) with the empirical test scheduled for it. Every count, size, cost, ratio or line count names its source (a command and its date, a `path:line`, or a V id), or carries `[UNVERIFIED]` with its check.
- **Last row is always the verify row, and it closes the plan** (`cheap`, `low`; the session runs it, see `SKILL.md` section 5), copied verbatim with `<n>`, `<slug>`, `<ids>` (every other task), `<group>` (a group of its own) and `<SKILL_DIR>` filled in: `` | T<n> Verify and close: run verify_plan.py | low | cheap | Modify `docs/tasks/plan-<slug>.md`; Modify `docs/tasks/plan-<slug>.spec.md` | <ids> | <group> | `python3 -I <SKILL_DIR>/verify_plan.py docs/tasks/plan-<slug>.md` exits 0 or 1 (run by the session; read-only except the plan, its spec and their archive/ paths) | ``.
- **Lint:** before returning, run `python3 -I <SKILL_DIR>/verify_plan.py --lint docs/tasks/plan-<slug>.md` and fix every `lint` line until it exits 0.
`````

### T1-b `skills/plan-tasks/SKILL.md:30` (section 3, the gate)
Old: `calls `revu_review` on the plan file once (never on the spec) and reports the plan once, with the plan-review report path or the skip reason.`

New: `calls `revu_review` on the plan file once (never on the spec) and reports the plan once: its absolute path from `realpath docs/tasks/plan-<slug>.md` at run time (never a fixed path here), each `Gate:` question, and the plan-review report path or skip reason.`

### T1-c `skills/plan-tasks/SKILL.md:33` (section 4, what a worker reads)
Old: `Each worker reads its row, its check lines, and in the spec only its Task detail, Tests and Target text plus the Context lines they cite (locate them with `rg -n '^#'`, never read the whole spec);`

New: `Each worker reads in the spec (legacy: the plan) only its row, its check lines, Task detail, Tests and Target text plus the Context lines they cite (locate them with `rg -n '^#'`, never read the whole spec);`

### T1-d `skills/plan-review/agents/implementation-readiness.md:32`
Old: `7. Verification: every command concrete, runnable as written and with an owner; otherwise Major.`

New: `7. Verification: every command concrete, runnable as written and with an owner, and each plan `Tests` line says what its V command asserts; otherwise Major.`

## Task detail

### T1 Text edits (cheap/low)
Apply T1-a to T1-d exactly (Old text must match once; replace only it). Change nothing else in the three files. Then run V1, V2, V3, V4, V7 and return their output.

### T2 verify_plan.py reads the spec, lints the new plan shape (mid/medium)
`skills/plan-tasks/verify_plan.py`:
1. `_Ctx` gains a last field `both` = `plan_text + "\n" + spec_text` (update every `_Ctx(` call). In `_lint`: `rows = _table(both)`; the legacy check becomes `VERIFY_BLOCK.search(both) is None or not rows` (same exit 2 and message); `checks = _checks(both)`; add `_l13` to `rules`.
2. `_l1`: read the block from `c.both`.
3. `_l5`: `scope = (_section(c.spec_text, "Scope") or "") + (_section(c.plan_text, "Scope") or "")`, rest unchanged; message `lint L5: Scope does not name {p}`.
4. `_l7`: the `Prerequisites:` line comes from `c.both`; the missing-line message becomes `lint L7: no Prerequisites: line in the plan or spec`; for each other plan read `other.read_text()` plus, when `other.with_suffix(".spec.md")` is a file, `"\n" + ` its text, then search the verify block and owns in that combined text.
5. Add `def _legacy(c: _Ctx) -> bool: return bool(_table(c.plan_text)) and not re.search(r"^## Goal$", c.plan_text, re.MULTILINE)` (a legacy plan keeps its table in the plan and has no Goal); `_l12` and `_l13` start with `if _legacy(c): return []`. `_l12`: `MERMAID = re.compile(r"^```mermaid\n.*?^```", re.MULTILINE | re.DOTALL)`; `n = len(MERMAID.sub("", c.plan_text).split())`; fire `lint L12: the plan has {n} words outside mermaid (max 500)` when `n > 500`.
6. New `_l13` (place it after `_l12`):
```python
PLAN_SECTIONS = ("Goal", "Approach", "Steps", "Tests")


def _l13(c: _Ctx) -> list[str]:
    if _legacy(c):
        return []
    if VERIFY_BLOCK.search(c.plan_text) or _table(c.plan_text):
        return ["lint L13: the Task Table and the verify block go in the spec"]
    heads = re.findall(r"^## (\w+)", c.plan_text, re.MULTILINE)
    out = []
    if [h for h in heads if h in PLAN_SECTIONS] != list(PLAN_SECTIONS):
        out.append("lint L13: the plan needs ## Goal, ## Approach, ## Steps, ## Tests in this order")
    for name, ids in (("Steps", [r["id"] for r in c.rows[:-1]]), ("Tests", [v for v, _ in c.checks])):
        body = _section(c.plan_text, name) or ""
        out += [
            f"lint L13: {i} has no line in the plan's {name}"
            for i in ids
            if not re.search(rf"^- {i}\b", body, re.MULTILINE)
        ]
    return out
```
7. `_verify`: `both = plan_text + "\n" + spec_text`; `checks = _checks(both)`; pass `both` to `_outside_owns` (rename its `plan_text` parameter to `text`); the legacy message becomes `error: legacy plan: needs a ```verify block (spec or plan) and a Status: line in the plan (verify it by hand)`. The `Status:` line is still read and written in the plan.
8. Module docstring: `L5 Scope (spec or plan) names every owned path`, `L7 Prerequisites (spec or plan) names overlapping plans`, `L12 plan has at most 500 words outside mermaid`, add `L13 plan has Goal, Approach, Steps, Tests, no Task Table or verify block, a Steps line per task and a Tests line per check`; the default-mode text says the verify block and Task Table are read from the spec, or from the plan for a legacy plan.
9. Keep the file at most 500 lines (V6) and the existing style (`logger`, type hints, docstrings).

`tests/test_verify_plan.py`:
1. `LINT_PLAN` becomes a new-format plan: H1, `Status: draft`, `## Goal` (`a and b exist.`), `## Approach` (`Write a, then b from a.`), `## Steps` (`- T1 Write a`, `- T2 Write b from a`), `## Tests` (`- V1 a exists`, `- V2 b and a exist`), the same `## Open questions` and `Spec:` line. `LINT_SPEC` gets, after `Terms: none`, `## Scope` (the current Touched and Prerequisites bullets), `## Task Table` (the current three rows), `## Checks` (the current verify block), then the current `## Todo`.
2. `Lint.lint()` applies each `(old, new)` pair to whichever of plan and spec contains `old` (assert it is in exactly one).
3. Move the edits that targeted plan text now in the spec: `test_l3` inserts `V3: true` before the closing fence followed by `\n\n## Todo`; `test_l4` inserts into the spec's `## Scope\n`; `test_l7` writes `plan-bar.md` and `plan-bar.spec.md` from the fixtures with `plan-foo` replaced, and its glob case edits `plan-bar.spec.md`; `test_lint_writes_nothing` checks the spec holds one `V4: test` and the plan equals `LINT_PLAN`; `test_lint_legacy_plan_exits_2` edits the spec's ```` ```verify ````.
4. Rename `test_l12_plan_over_120_lines` to `test_l12_plan_over_500_words`: plan plus 501 extra words fires L12; the same words inside a ```` ```mermaid ```` block do not; `LINT_PLAN` is silent.
5. Add `test_l13_plan_shape`: fires when the Task Table and verify block are moved back into a plan that keeps its `## Goal`; fires naming `T2` when `- T2 Write b from a` is removed; fires naming `V2` when `- V2 b and a exist` is removed; fires when `## Steps` comes before `## Approach`; `LINT_PLAN` is silent; a legacy plan (table and verify block in the plan, no `## Goal`, over 500 words) gets no L12 or L13 line.
6. Add `VerifyPlan.test_reads_table_and_checks_from_spec`: like `test_all_pass_ticks_sets_status_and_archives`, but the plan has no table and no verify block and the spec holds `## Task Table` and `## Checks` before `## Todo`; expect exit 0, `pass V1` and `pass V2`, both files archived, the archived spec's boxes ticked and the archived plan's `Status: checks pass (V1, V2, owns)`. Also assert the owns check reads the spec: with a changed file outside the owns cell in the spec, exit 3 naming that file (same fixture mechanism as the existing owns test).
7. Keep every other test, the classes `VerifyPlan` and `Lint`, and the names `test_l1_` to `test_l12_`, `test_clean_plan_passes`, `test_lint_legacy_plan_exits_2` (pinned by `plan-plan-review-feedback` V3, V4). The old-format `PLAN`/`SPEC` fixtures of `VerifyPlan` stay: they are the legacy path.

Then run V5, V6, V7, V8 and return their output.

## Tests
- T1: n/a: verbatim Markdown text; V1-V4 assert the new text, the removed text and the word caps, V7 re-runs the still-passing pins of other open plans.
- T2: happy path `test_clean_plan_passes` (new format) and `test_reads_table_and_checks_from_spec`; edge cases `test_l13_plan_shape` (table back in the plan, missing step, missing test line, wrong order), `test_l12_plan_over_500_words` (mermaid excluded), every old-format `VerifyPlan` test (legacy path), `test_lint_legacy_plan_exits_2`.

## Manual steps
1. Next real plan-tasks run (the person): the plan in revu reads as Goal, Approach, Steps, Tests; it fits in 500 words; the gate message shows its absolute path and that path opens the file.
2. Before the next hard benchmark run (the person): rebuild the hard pin (`planner.md` changes again; it already fails, see `plan-consultant-effort-ladder` Manual 1).

## Todo
- [x] T1 planner.md Plan rules, SKILL.md gate and worker lines, readiness rule 7 (V1, V2, V3, V4, V7)
- [x] T2 verify_plan.py reads the spec, L12 words, L13 plan shape, tests (V5, V6, V7, V8)
- [ ] Manual 1 a real plan in the new format at the gate, absolute path shown
- [ ] Manual 2 hard pin rebuilt before the next hard benchmark run

## Baseline
```text
7bd4721c16a57b637b61d4f20f59998e9e46ea5a
 M .claude/settings.json
?? .claude/hooks/notify.log.2026-12-03
?? .claude/hooks/notify.log.2026-12-05
?? .claude/hooks/perm-probe.py
?? docs/tasks/plan-gate-plan-format.md
?? docs/tasks/plan-gate-plan-format.spec.md
?? docs/tasks/plan-planner-benchmark-hard.md
?? docs/tasks/plan-planner-benchmark-hard.spec.md
?? docs/tasks/plan-planner-benchmark.md
?? docs/tasks/plan-planner-benchmark.spec.md
?? skills/.agent-usage.json
?? tests/test_planner_bench.py
```

## As built
- T2 also changed the `_prose` regex in `verify_plan.py`: the closing-fence part `^\s*```.*$` became `^\s*```[^\n]*$`. Under `re.DOTALL` the old pattern swallowed everything after the first closing fence, so with a verify block before `## Todo` in the spec, L4 counted 0 boxes and L2 missed ids cited after the fence (V5 and the `plan-plan-review-feedback` V3 pin failed without it).
- `verify_plan.py` ended at 499 of 500 lines (V6).
- Planner: strong/high, 169334 tokens, explorers 4, follow-ups 0, consult 0, plan-review 0/9/7 (round 2: 0/0/2)
