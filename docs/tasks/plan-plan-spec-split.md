# Plan: split plans into a reviewable plan and an agent spec; verify task closes the plan

Status: implemented on branch feat/plan-spec-split, uncommitted. Verified: C1-C7, V1-V3 (V3 dry run exit 1, blocked by the open boxes); L1-L4 pass for both splits; L5 output in the T8 report; revu suite 21 pass 0 fail; archive_plan.py fixture C5 (blocked, dry run, real move, existing target). NOT tested live: the Markdown skill/AGENTS.md edits and the hooks are only string/unit tested; Manual 1 and 2 are open.

## Scope
- **Goal:** plans sent to revu are too long to review (`docs/tasks/plan-gpui-kit-hcl.md` 680 lines, `~/src/herdr-mods/docs/tasks/plan-unify-files-changes.md` 332 lines; median plan about 50). Scope items:
  - (a) Convention in `plan-tasks`, `plan-review` and `AGENTS.md`: two files per slug, `docs/tasks/plan-<slug>.md` (reviewable plan, the only file sent to revu, at most 120 lines) and `docs/tasks/plan-<slug>.spec.md` (agent-facing detail, never sent to revu).
  - (b) Split `docs/tasks/plan-gpui-kit-hcl.md` (dotfiles).
  - (c) Split `docs/tasks/plan-unify-files-changes.md` (herdr-mods).
  - (d) The final verify task also closes the plan: ticks confirmed Todo boxes, sets the Status line, and archives plan + spec when every Todo item is checked. Step 5 of `plan-tasks` is merged into it.
- **Repo dotfiles** (`~/src/dotfiles`): the orchestrating session runs `git switch -c feat/plan-spec-split master` before T1. Touched: `skills/plan-tasks/SKILL.md`, new `skills/plan-tasks/archive_plan.py`, `skills/plan-review/SKILL.md`, `AGENTS.md`, `.claude/hooks/revu-plan.sh`, `tools/revu/src/hooks/agy.ts`, `tools/revu/test/hooks.test.ts`, `docs/tasks/plan-gpui-kit-hcl.md` (+ new `.spec.md`; untracked, not committed), this plan. `~/.claude/skills/*` and `~/.claude/AGENTS.md` are symlinks into this repo (`readlink -f` checked), so owns use repo paths. Skill scripts sit at the skill root by precedent (`skills/bitbucket/bb.py`, `skills/md-to-pdf/md_to_pdf.py`).
- **Repo herdr-mods** (`~/src/herdr-mods`, separate repo, currently on `main`, tree clean (plan-unify landed in commit `f03de19`); T7 first runs `git -C ~/src/herdr-mods switch -c docs/split-unify-plan main`): touched only `docs/tasks/plan-unify-files-changes.md` (+ new `.spec.md`). Its other dirty files (in-progress work of that plan) are never touched or staged.
- **Not touched:** `.claude/settings.json`, `herdr-app/data/files-tabs/settings.json`, `skills/.agent-usage.json`, `.claude/hooks/notify.log.*` (already dirty, not ours); `skills/plan-review/agents/*.md`; every other plan in `docs/tasks/`.
- **Commits** (orchestrating session, after T8 passes, staging by explicit path, never `git add -A`): dotfiles on `feat/plan-spec-split` (the 7 skill/doc/hook files + this plan, or its archive path if T8 moved it); herdr-mods on `docs/split-unify-plan` (its 2 plan files), one commit each.
- **Terms.** revu: the browser review tool; `revu_review` opens a plan in it. AGY: the Gemini-based agent runtime that uses the same skills; `tools/revu/src/hooks/agy.ts` is its revu matcher, and `RequestFeedback` is the other branch in that matcher (not touched). Rule of Three and Registry: bullets in `AGENTS.md` section 1. dg-files, dg-changes: two herdr-mods panels; plan-unify merged the Files tree into dg-changes as a third mode next to Changes and History. Tiers: cheap = Haiku, mid = Sonnet, strong = Opus. Orchestrating session: the Claude session that launches workers and commits; main session: the same session when it must not edit `docs/tasks/plan-*.md`. `[ACK]`: a claim accepted without evidence (a tag, not a checkbox). live-check box: a Todo or Manual box only the person can tick; the archive gate counts every `- [ ]` box, whatever its tag.
- **Shell note:** all checks use `python3 -I`, `wc`, `test` and `git`, not `grep`/`rg`/`cat`/`sed`: in this environment those are rewritten by a wrapper (`grep -nE '^#{1,3} '` on the gpui plan printed `0 matches`, `/usr/bin/grep` found 20 headings; `cat` failed with `[rtk: No such file or directory]`).

## Convention (the rule T1-T3 write and T6-T7 apply)
- **Plan file**, sections in order: H1; `Status:` line; Scope; Diagrams; Decisions (one line each: the choice, plus the why only where the source text gives one, ending `(spec: <spec heading>)`); Alternatives considered, Non-goals, Risks (architectural changes); Task Table (compact: task cell is a title of at most 12 words); Rollback; Open questions (if any); last line `Spec: [plan-<slug>.spec.md](plan-<slug>.spec.md)`. `wc -l` at most 120.
- **Diagrams:** 0 to 3 ` ```mermaid ` blocks, only where they show a flow or a dependency (before/after architecture, sequence of one key flow, task dependency graph); never for a list.
- **Spec file**, sections in order: H1 `# Spec: <title>`; line `Plan: [plan-<slug>.md](plan-<slug>.md)`; Context (facts with `path:line`); Interfaces and contracts; Task detail (`### T<n>` per task); Tests; Verification; Manual steps; Todo; Findings (research); Assumptions; As built (deviations), added at close; anything else.
- **Over the cap:** a section's full text moves to the spec as `## <Section> (full)` and the plan keeps one line per item. Never drop a fact.
- **Always both files for a new plan** (see Alternatives); a legacy single-file plan (including this one) stays valid and `archive_plan.py` handles a missing spec. `revu_review` gets the plan only; plan-review reads both.
- **Hooks:** `revu-plan.sh` and the AGY matcher both match `docs/tasks/plan-*.md`, which also matches `plan-<slug>.spec.md`. Probe: piping `{"tool_input":{"file_path":"/r/docs/tasks/plan-x.spec.md"}}` into `.claude/hooks/revu-plan.sh` with `HOME=/nonexistent` printed `revu returned an unparseable result for plan /r/docs/tasks/plan-x.spec.md`, so it would open revu on the spec. T4 excludes `*.spec.md` (planner addition, required for "spec never sent to revu").

## Close rule (d): the verify task closes the plan
- The last row stays `cheap`/`low`; it is read-only except the plan, its spec and their archive paths. Its owns in every plan: Modify `docs/tasks/plan-<slug>.md`; Modify `docs/tasks/plan-<slug>.spec.md`; Create `docs/tasks/archive/<YYYY-MM>-<slug>.md`; Create `docs/tasks/archive/<YYYY-MM>-<slug>.spec.md`; Delete both originals (`<YYYY-MM>` = month of the run, a generated name).
- Order: (1) run every task's check and every Verification command, report pass/fail with evidence per line, send failures to the owning task; (2) tick only the Todo boxes (spec) it confirmed with evidence; (3) set the plan's Status line (implemented, commit range if known, what is verified, what is NOT tested live); (4) add `## As built (deviations)` to the spec when the build differs from the plan (added exports or fields, changed contracts, follow-ups, tags still `[UNVERIFIED]`); (5) only if every check passed (none failed or `not run`), run `python3 -I skills/plan-tasks/archive_plan.py <plan path>`: exit 0 = archived, report the moves; exit 1 = report its `blocked:` lines verbatim, files stay in place. It changes nothing else.
- The main session still never edits `docs/tasks/plan-*.md`; the orchestrating session commits (the renames go in the same PR); merging the PR is the person's step. After the person ticks the live-check boxes, the person (or any session) runs `python3 -I skills/plan-tasks/archive_plan.py <plan path>` again; the script is the gate and needs no agent.
- **`skills/plan-tasks/archive_plan.py`** (stdlib only) `archive_plan.py <plan path> [--dry-run] [--month YYYY-MM]`:
  - The path must be `.../docs/tasks/plan-<slug>.md` and not end in `.spec.md`, else exit 2. Spec = `plan-<slug>.spec.md` beside it, optional (legacy single-file plans).
  - Blockers, outside ``` fences: every line matching `^\s*[-*] \[ \]` in plan or spec; every list item (`^\s*([-*]|\d+\.)\s+`) under the plan's `## Open questions` (up to the next `## `) whose text does not start with `Decided:`. Each printed as `blocked: <file>:<line>: <text>`; then exit 1, nothing moved.
  - Otherwise targets `<plan dir>/archive/<month>-<slug>.md` and `.spec.md` (`month` defaults to today, local time). An existing target: exit 2, nothing moved. Move each file with `git -C <plan dir> mv` when `git -C <plan dir> ls-files --error-unmatch <file>` succeeds, else create `archive/` and `os.rename`. Print `archived: <src> -> <dst>` per file, exit 0. `--dry-run` prints `would archive: <src> -> <dst>` and moves nothing.

## Split rules (T6, T7; zero judgement where possible)
1. First action: `mkdir -p "${XDG_RUNTIME_DIR:?unset}/plan-split"` and `cp` the original to `${XDG_RUNTIME_DIR:?unset}/plan-split/<slug>.orig.md`; report its `sha256sum`. Planning-time sha256: gpui `e7070c9d17adc0783bf5802fd9c27f5db4ef8f8d53d35689a429a8b8ba4626d4`, unify `3ad3b5443168af6d6e87ec46e3daecf533b923a8364e74cc2c146f8127f8da9d (332 lines, 2026-12-02)`. A different sha means the file changed since planning: STOP and report the new sha; do not split it.
2. Every non-blank original line is moved **verbatim** (same leading whitespace) to the plan or the spec. Table rows are never rewritten (no column added; the 12-word title rule is for new plans).
3. New lines are allowed only in the plan's Diagrams, Decisions, condensed one-liners and the spec link, and the spec's H1, back link and new `## Task detail` heading. A new line states nothing that is not in the original: no new decision, no changed number, owner or check. A Decisions line may reuse a reason the original states; where it states none, the line holds the choice only.
4. **gpui-kit-hcl** (no `Status:` line, do not add one). Plan: H1, Scope, Diagrams, Decisions, Task Table (heading + table rows only), Alternatives considered, Non-goals, Risks, Rollback, spec link. Spec: Findings; `## Task detail` holding the 3 bullets under the table, then `### T0` to `### T4` verbatim; Tests; Verification; Assumptions; Pivot rules; Probe results; STOP: gated steps; Todo; Follow-ups. Diagram: exactly one, the task dependency graph (T0 -> T1 -> T2, T3 -> T4 -> T5, from the table's `depends on`).
5. **unify-files-changes**. Plan: H1, `Status:` line, Scope, Diagrams, Decisions (from `## Design`, one line per design point, at most 12), Alternatives considered, Non-goals, Risks, Task Table (heading, `Tiers:` line, table), Rollback, Open questions, spec link. Spec: Context; Design; `## Task detail` holding `Effort notes:` and its bullets; Tests; Verification; Todo. Diagrams: exactly two, the task dependency graph (T1 -> T2a -> T2b -> T3, T4, T5, T6 -> T7) and before/after (dg-files panel + dg-changes panel -> dg-changes with Files / Changes / History modes).
6. If the plan is over 120 lines, condense in this order until it fits: Risks, Scope, Alternatives considered, Rollback (`## <Section> (full)` in the spec; the plan keeps, per item, the item's first original line unchanged, no new words).
7. An H2 of the original not named in rule 4 or 5 goes to the spec, after the sections that rule lists, in original order. The plan's sections follow the Convention order; rules 4 and 5 say which sections go to the plan, not their order.

## Task Table

| task | effort | model | owns | depends on | group | check |
|---|---|---|---|---|---|---|
| T1 plan-tasks: two-file convention, verify task closes the plan | med: steps 1-5 of a load-bearing skill, wording matters, check is string-level | mid | Modify `skills/plan-tasks/SKILL.md` | – | A | C1 |
| T2 plan-review: review plan and spec together | low: 3 exact edits | cheap | Modify `skills/plan-review/SKILL.md` | – | A | C2 |
| T3 AGENTS.md: Rule of Three and Registry name both files | low: 2 exact sentences | cheap | Modify `AGENTS.md` | – | A | C3 |
| T4 revu hooks skip `*.spec.md` | low: one case line, one condition, one test expectation | cheap | Modify `.claude/hooks/revu-plan.sh`; Modify `tools/revu/src/hooks/agy.ts`; Modify `tools/revu/test/hooks.test.ts` | – | A | C4 |
| T5 `archive_plan.py`: archive gate and move | low: small stdlib script, contract fully given, fixture check | mid | Create `skills/plan-tasks/archive_plan.py` | – | A | C5 |
| T6 Split gpui-kit-hcl plan (dotfiles) | med: 680 lines, faithful summary lines; lossless is machine-checked, fidelity of summaries is not | mid | Modify `docs/tasks/plan-gpui-kit-hcl.md`; Create `docs/tasks/plan-gpui-kit-hcl.spec.md`; Create `${XDG_RUNTIME_DIR:?unset}/plan-split/gpui-kit-hcl.orig.md` | T1, Open question 1 marked `Decided:` | B | C6 |
| T7 Split unify-files-changes plan (herdr-mods) | med: as T6, plus a tight line budget that forces condensing | mid | (repo `~/src/herdr-mods`) Modify `docs/tasks/plan-unify-files-changes.md`; Create `docs/tasks/plan-unify-files-changes.spec.md`; Create `${XDG_RUNTIME_DIR:?unset}/plan-split/unify-files-changes.orig.md`; Create `${XDG_RUNTIME_DIR:?unset}/plan-split/herdr-mods.status.before` | T1 | B | C7 |
| T8 Verify and close: run C1-C7 and V1-V3, then the Close rule on this plan | low | cheap | Modify `docs/tasks/plan-plan-spec-split.md`; Create `docs/tasks/archive/<YYYY-MM>-plan-spec-split.md` and Delete `docs/tasks/plan-plan-spec-split.md` (only when `archive_plan.py` exits 0); otherwise read-only | T1-T7 | C | every C and V line passes; `archive_plan.py` exit code and output reported |

Task detail:
- **T1** edits in `skills/plan-tasks/SKILL.md`: description trigger `when writing docs/tasks/plan-<slug>.md` -> `when writing docs/tasks/plan-<slug>.md or its .spec.md`; step 1: the planner writes both files and returns both paths; replace the bullet that starts `- **Plan template:**` with the Convention section above (plan sections, spec sections, `at most 120 lines`, the diagram rule containing the exact phrase `Never a diagram for a list`, over-the-cap rule, always both files); `Tests:` bullet says the section lives in the spec; replace the bullet that starts `- **Last row is always a verify task**` with the Close rule above (owns, order 1-5, `archive_plan.py` and its exit codes, the phrase `every Todo item`, Verification read from the spec); step 2 adds `plan-review reads the spec too`; step 3: `calls revu_review on the plan file once (never on the spec)`; step 4: each worker reads its row in the plan plus its Task detail, Tests and cited Context in the spec; the section `## 5. Close the plan` becomes one line: closing is done by the verify task (step 4 / the last row), the main session never edits `docs/tasks/plan-*.md`, and the orchestrating session commits the result including the archive renames. The sentence `does not move the file to archive/` is removed. Nothing else changes.
- **T2** edits in `skills/plan-review/SKILL.md`: the `## Inputs` list gets `- Spec path: the plan path with .md replaced by .spec.md; when it exists it is part of the plan.`; the verbatim prompt in `## 1. Reviewers` becomes `... Plan: <ABS_PLAN_PATH> (read all of it). Spec: <ABS_SPEC_PATH or none> (read all of it; it is part of the plan; prefix each Scope with plan: or spec:). ...`; the `## 5. Apply` subagent gets the plan path, the spec path and the report path, applies each edit in the file its Scope names, and appends Open questions to the plan file.
- **T3** `AGENTS.md` line 2: `committed to docs/tasks/plan-<slug>.md` -> `committed to docs/tasks/plan-<slug>.md (reviewable plan, at most 120 lines) and docs/tasks/plan-<slug>.spec.md (agent detail)`. Line 9 Registry becomes: `One plan and one spec per slug: docs/tasks/plan-<slug>.md (sent to revu) and docs/tasks/plan-<slug>.spec.md (detail and the todo checklist). The plan's verify task moves both to docs/tasks/archive/YYYY-MM-<slug>.md and YYYY-MM-<slug>.spec.md once every todo item is checked (live checks included), in the same PR as the work; merging the PR is the person's step. The top level of docs/tasks/ holds only open plans.` (paths in backticks as today).
- **T4** `revu-plan.sh`: add `  */docs/tasks/plan-*.spec.md) exit 0 ;;` as the first branch of the `case`. `agy.ts` `isPlanFileCandidate`: the docs/tasks regex branch also requires `!/\.spec\.md$/i.test(path)` (the `RequestFeedback` branch is unchanged). `hooks.test.ts`, test `detects RequestFeedback artifacts and docs/tasks/plan-*.md files`: add an expectation that `/repo/docs/tasks/plan-auth.spec.md` returns `null`. `bun install` creates `tools/revu/node_modules` (generated; `[UNVERIFIED]` that it is git-ignored: `git check-ignore tools/revu/node_modules` prints the path, else T4 reports it and does not stage it).
- **T5** implements exactly the `archive_plan.py` contract in the Close rule; no other flags, no config.
- **T7** first action (before split rule 1): `git -C ~/src/herdr-mods status --porcelain --untracked-files=all > "${XDG_RUNTIME_DIR:?unset}/plan-split/herdr-mods.status.before"`.
- **T8** applies the Close rule to this plan (single file, no spec; `archive_plan.py` handles that). This plan's Todo keeps the Manual boxes open, so the expected result is exit 1 with `blocked:` lines and no move; report them.

## Tests
- T1-T3: n/a: Markdown instructions, no executable code; covered by C1-C3 string checks and by the first real use of the skill (Manual 1).
- T4: happy path, the existing `bun test` expectation that `plan-auth.md` still matches; edge case, `plan-auth.spec.md` -> `null`; shell hook: spec path -> no output, plan path -> JSON (C4).
- T5 (C5, fixture in a temp git repo): blocked by an open box and an undecided open question (exit 1, 2 `blocked:` lines, nothing moved); `--dry-run` with all boxes checked moves nothing; real run moves a tracked plan (`git mv`, staged rename) and an untracked spec (`os.rename`); edge case, an existing target -> exit 2.
- T6, T7: happy path, lossless and cap checks (C6, C7); edge case, a nested bullet moved with changed indentation fails L3 (it compares `rstrip()`ed lines, leading whitespace kept).

## Verification
`D=${XDG_RUNTIME_DIR:?unset}/plan-split`, `G=docs/tasks/plan-gpui-kit-hcl`, `U=~/src/herdr-mods/docs/tasks/plan-unify-files-changes`, `A=skills/plan-tasks/archive_plan.py`. Run from `~/src/dotfiles`.
- **C1 (T1):** `python3 -I -c 'import sys; t=open("skills/plan-tasks/SKILL.md").read(); r=[s for s in (".spec.md","at most 120 lines","mermaid","Never a diagram for a list","never on the spec","As built","archive_plan.py","every Todo item") if s not in t]; r+=["old step 5 text"]*("does not move the file" in t); print(r); sys.exit(bool(r))'` prints `[]`.
- **C2 (T2):** `python3 -I -c 'import sys; t=open("skills/plan-review/SKILL.md").read(); r=[s for s in ("Spec path:","Spec: <ABS_SPEC_PATH","the spec path") if s not in t]; print(r); sys.exit(bool(r))'` prints `[]`, and `git diff --quiet -- skills/plan-review/agents` exits 0.
- **C3 (T3):** `python3 -I -c 'import sys; t=open("AGENTS.md").read(); sys.exit(t.count(".spec.md")<2 or "One plan and one spec per slug" not in t or "verify task moves both" not in t)'` exits 0.
- **C4 (T4):** `(cd tools/revu && ~/.bun/bin/bun install && ~/.bun/bin/bun test test/hooks.test.ts)` reports `0 fail`; `printf '{"tool_input":{"file_path":"/r/docs/tasks/plan-x.spec.md"}}' | HOME=/nonexistent bash .claude/hooks/revu-plan.sh` prints nothing and exits 0; the same with `plan-x.md` prints JSON containing `unparseable result for plan` (control: the hook still fires on plans).
- **C5 (T5)**, every line must behave as commented:
  ```bash
  T=$(mktemp -d) && git -C "$T" init -q && mkdir -p "$T/docs/tasks"
  printf '# P\n\n## Open questions\n1. Decided: yes\n2. Which one?\n' > "$T/docs/tasks/plan-x.md"
  printf '# S\n\n## Todo\n- [x] T1\n- [ ] Manual 1\n```\n- [ ] inside a fence, ignored\n```\n' > "$T/docs/tasks/plan-x.spec.md"
  git -C "$T" add docs/tasks/plan-x.md && git -C "$T" -c user.name=t -c user.email=t@t commit -qm fixture   # spec stays untracked
  python3 -I $A "$T/docs/tasks/plan-x.md" --month 2026-12; echo "rc=$?"          # exactly 2 blocked: lines (Manual 1, Which one?), rc=1
  test -e "$T/docs/tasks/plan-x.md" && test -e "$T/docs/tasks/plan-x.spec.md"     # nothing moved
  python3 -I -c 'import sys; p,s=sys.argv[1:3]; open(p,"w").write(open(p).read().replace("2. Which one?","2. Decided: this one")); open(s,"w").write(open(s).read().replace("- [ ] Manual 1","- [x] Manual 1"))' "$T/docs/tasks/plan-x.md" "$T/docs/tasks/plan-x.spec.md"
  python3 -I $A "$T/docs/tasks/plan-x.md" --month 2026-12 --dry-run; echo "rc=$?"  # 2 would archive: lines, rc=0
  test -e "$T/docs/tasks/plan-x.md"                                                 # dry run moved nothing
  python3 -I $A "$T/docs/tasks/plan-x.md" --month 2026-12; echo "rc=$?"             # 2 archived: lines, rc=0
  test -e "$T/docs/tasks/archive/2026-12-x.md" && test -e "$T/docs/tasks/archive/2026-12-x.spec.md" && test ! -e "$T/docs/tasks/plan-x.md" && test ! -e "$T/docs/tasks/plan-x.spec.md"
  git -C "$T" status --porcelain                                                    # shows R docs/tasks/plan-x.md -> docs/tasks/archive/2026-12-x.md
  printf '# P\n' > "$T/docs/tasks/plan-x.md"; python3 -I $A "$T/docs/tasks/plan-x.md" --month 2026-12; echo "rc=$?"   # target exists: rc=2
  ```
- **C6 (T6):** with `P=$G.md S=$G.spec.md O=$D/gpui-kit-hcl.orig.md`, L1-L4 pass and the L5 output is captured.
- **C7 (T7):** with `P=$U.md S=$U.spec.md O=$D/unify-files-changes.orig.md`, L1-L4 pass and the L5 output is captured, and `python3 -I -c 'import subprocess,sys; b=set(open(sys.argv[1]).read().splitlines()); a=set(subprocess.run(["git","-C",sys.argv[2],"status","--porcelain","--untracked-files=all"],capture_output=True,text=True).stdout.splitlines()); d=a^b; print(sorted(d)); sys.exit(d!={" M docs/tasks/plan-unify-files-changes.md","?? docs/tasks/plan-unify-files-changes.spec.md"})' "$D/herdr-mods.status.before" ~/src/herdr-mods` exits 0 (only the plan is modified and the spec is new; nothing else in herdr-mods changed).
- **L1 cap:** `test "$(wc -l < "$P")" -le 120`.
- **L2 mermaid 1-3:** `python3 -I -c 'import sys; n=sum(l.startswith("```mermaid") for l in open(sys.argv[1])); print(n); sys.exit(not 1<=n<=3)' "$P"`.
- **L3 lossless (every non-blank original line, H2s included, is in plan or spec):** `python3 -I -c 'import sys; o,p,s=sys.argv[1:4]; L=lambda f:{l.rstrip() for l in open(f) if l.strip()}; m=[l for l in (x.rstrip() for x in open(o)) if l.strip() and l not in L(p)|L(s)]; print("missing",len(m)); [print(l) for l in m[:20]]; sys.exit(bool(m))' "$O" "$P" "$S"` prints `missing 0` (tested at planning time: plan vs itself 0, plan vs AGENTS.md 610).
- **L4 anchors and links:** `python3 -I -c 'import re,sys,os; p=open(sys.argv[1]).read(); s=open(sys.argv[2]).read(); h={l.lstrip("#").strip() for l in s.splitlines() if l.startswith("#")}; a=set(re.findall(r"\(spec: ([^)]+)\)",p)); m=a-h; b=os.path.basename; ok=p.rstrip().splitlines()[-1]=="Spec: [%s](%s)"%(b(sys.argv[2]),b(sys.argv[2])) and "Plan: [%s](%s)"%(b(sys.argv[1]),b(sys.argv[1])) in s; print(len(a),"anchors, missing",sorted(m),"links ok",ok); sys.exit(bool(m) or not a or not ok)' "$P" "$S"`.
- **L5 report new lines (not pass/fail, for the person):** `python3 -I -c 'import sys; o={l.rstrip() for l in open(sys.argv[1])}; [print(l.rstrip()) for l in open(sys.argv[2]) if l.strip() and l.rstrip() not in o]' "$O" "$P"`; T8 pastes this output in its report so the person can confirm no decision changed.
- **V1:** `(cd tools/revu && ~/.bun/bin/bun test)` reports `0 fail` (whole revu suite, owner T4).
- **V2:** `git status --porcelain` in dotfiles lists, besides the 4 pre-existing dirty paths and the untracked gpui pair `docs/tasks/plan-gpui-kit-hcl.md` / `.spec.md` (never committed), only the paths owned by T1-T6 and this plan (owner: the task owning any extra path).
- **V3:** `python3 -I skills/plan-tasks/archive_plan.py docs/tasks/plan-plan-spec-split.md --dry-run` exits 1 and lists the open Manual boxes (owner T5 if it exits otherwise while Manual boxes are open).

Manual steps (person, after merge):
1. Next `/plan-tasks` run: confirm the planner returns two paths, revu opens only the plan, plan-review's report has `spec:` scopes, and the verify task ticks boxes, sets Status and reports `blocked:` lines or the archive moves.
2. Read the L5 output of both splits and confirm no decision changed.

## Alternatives considered
- **Optional spec (only when the plan exceeds 120 lines):** rejected; two layouts mean plan-review, the verify task and the close step each handle both cases, and the median plan would need a judgement call every time.
- **Spec named `docs/tasks/spec-<slug>.md`:** rejected; the requested name `plan-<slug>.spec.md` sorts next to its plan, and the hook needs one exclusion line either way.
- **One file with a `<!-- revu:cut -->` marker and revu showing only the top:** rejected; needs a revu feature, and plan-review/workers would still load 680 lines as one document.
- **Shorten plans by writing rules only (no split):** rejected; the long parts (per-task detail, Verification commands, research) are needed by workers, so they must live somewhere.
- **Rewrite the two big plans freely instead of moving lines verbatim:** rejected; it cannot be checked mechanically and risks changing decisions of plans already in execution.
- **Close rule as prose only (the verify agent counts boxes and runs `git mv` itself):** rejected; the archive gate could not be exercised by a check, and a cheap model may archive with a box or question still open. The script makes the gate deterministic and testable (C5).
- **Keep a separate close subagent (today's step 5):** rejected by the user; one cheap agent already holds the evidence needed to tick boxes.

## Non-goals
- Migrating any other open plan in `docs/tasks/` or `docs/tasks/archive/`.
- Changing reviewer lenses in `skills/plan-review/agents/*.md`, revu itself, or `.claude/settings.json` (its autoMode text says `docs/tasks/plan-*.md`, still true for the plan file).
- Adding a `check` column or other fixes to the two split plans' tables, or closing/archiving those two plans.
- Committing `docs/tasks/plan-gpui-kit-hcl*.md`: the original is untracked today and both files stay untracked.
- Writing this plan in the new two-file form.

## Risks
- **Skill change is architectural** (every future plan, plan-review, the revu gate and archiving depend on it): a wrong rule spreads. Mitigation: plan-review on this plan, C1-C5, Manual 1 on the next real plan; rollback is one revert.
- **Archiving by an agent:** a wrong move hides an open plan. Mitigation: the script refuses on any open box, undecided question or existing target (C5); the verify task runs it only after every check passed; the moves are staged renames the person sees in the PR.
- **Most plans will not archive at verify time,** because live-check boxes stay open until the person ticks them `[ACK]`: accepted by the user's rule; the empirical test is V3 (blocked by Manual boxes) and Manual 1.
- **The gpui plan may be in execution** (`~/src/gpui-kit` and `~/.cache/gpui-kit-hcl` exist): a worker could read or edit a half-split file. Mitigation: Open question 1; T6 starts only when none runs. herdr-mods is clean on `main` (plan-unify landed in `f03de19`), so T7 has no such risk.
- **Summary lines may misstate a decision** (L3 proves nothing is lost, not that new lines are faithful). Mitigation: split rule 3, L4 anchors, L5 output read by the person.
- **unify may not fit 120 lines** even after split rule 6 `[UNVERIFIED]`: estimate about 115 after condensing; checked by L1 in C7. If it still fails, T7 stops and reports (no cutting of the table).
- **AGY:** `~/.gemini/skills/plan-tasks` and `plan-review` resolve to the same repo folders, so AGY gets the new rule at once; the AGY matcher is fixed by T4.

## Todo
- [x] Branch `feat/plan-spec-split` created (orchestrating session, before T1)
- [x] T1 plan-tasks convention and close rule
- [x] T2 plan-review reads plan and spec
- [x] T3 AGENTS.md Rule of Three and Registry
- [x] T4 hooks skip `*.spec.md`
- [x] T5 `archive_plan.py`
- [x] Open question 1 answered by the person and marked `Decided: none running`
- [x] T6 gpui-kit-hcl split
- [x] T7 unify-files-changes split
- [x] T8 verify and close (C1-C7, V1-V3, L5 output relayed, `archive_plan.py` result)
- [ ] Commits: dotfiles `feat/plan-spec-split`; herdr-mods `docs/split-unify-plan` (2 paths)
- [ ] Manual 1 and 2 by the person

## Rollback
- dotfiles: do not merge `feat/plan-spec-split`, or `git revert` its commit.
- gpui plan: `cp "$D/gpui-kit-hcl.orig.md" docs/tasks/plan-gpui-kit-hcl.md && rm docs/tasks/plan-gpui-kit-hcl.spec.md`.
- unify plan: same with `$D/unify-files-changes.orig.md` in `~/src/herdr-mods`; after its commit, `git -C ~/src/herdr-mods revert <sha>`.
- A wrong archive: `git mv docs/tasks/archive/<YYYY-MM>-<slug>.md docs/tasks/plan-<slug>.md` (and the `.spec.md`).
- Backups in `$D` live in `/run/user/1000` and vanish on reboot: roll back before rebooting or copy them elsewhere.

## Open questions
1. Decided: none running (person, 2026-12-02). Is a worker of plan-gpui-kit-hcl running now (`~/src/gpui-kit`, `~/.cache/gpui-kit-hcl` exist)? T6 waits until the answer is recorded here as `Decided: none running`. T7 has no gate (herdr-mods is clean, plan-unify landed in `f03de19`).
2. herdr-mods commit goes on a new docs-only branch `docs/split-unify-plan` from `main` (assumed here): confirm or name another branch.
3. M17: Always two files per plan, or a spec only when the plan exceeds 120 lines (mechanical rule)?
4. M18: Keep the two splits (gpui in dotfiles, unify in herdr-mods) in this plan, or ship the convention first and split them separately?
5. M20: Spec named `plan-<slug>.spec.md` (needs the T4 hook exclusions in `revu-plan.sh` and `agy.ts`) or `spec-<slug>.md` (no hook change; the rejection reason in Alternatives is wrong for this name)?

## As built (deviations)
- C5 fixture bug fixed in the check: the plan's flip line called `open(p,"w")` before `open(p).read()`, which truncated both files; the corrected line reads first, then writes. Also the rename shows as `RM` (not `R`) in `git status`, because the fixture edits the file after its commit and before the move.
- `archive_plan.py` creates `archive/` before `git mv`, and exits 2 on a `git mv` failure.
- The script was refactored for repo lint (ruff, complexipy): chmod +x, f-strings, `check=False`. Two `# noqa: S603` comments: plain `ruff check` flags them as RUF100; the person resolves this.
- `bun install` was not run: `tools/revu` has no package.json, and the revu suite runs without it (`bun test` 21 pass, 0 fail).
- C7 artifact: the `herdr-mods.status.before` file has a stray `ok` line from the shell wrapper; it was stripped from both sets before comparing (difference is exactly the plan pair).
- Unify split: on branch `docs/split-unify-plan` in `~/src/herdr-mods`; plan 116 lines, 2 diagrams, Risks condensed; uncommitted.
- gpui split: 73 lines, 1 diagram; anchors limited to H2s without parentheses because of the L4 regex; the gated-steps decision points are at `Todo`.
- Follow-up: the AGY artifact-directory branch of `isPlanFileCandidate` in `tools/revu/src/hooks/agy.ts` would still match a `plan-x.spec.md`.
- Follow-up: `.claude/settings.json` autoMode text names `docs/tasks/plan-*.md` and may need `.spec.md`.
- Follow-up: plan-review round 2 findings were not resolved (see `/run/user/1000/plan-review/plan-spec-split/round-2.md`).
- Open questions 3-5 (always two files, splits in this plan, spec name) were taken as written by approval and remain undecided.
