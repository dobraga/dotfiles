# Plan: a plan file the person can judge (Goal, Approach, Steps, Tests)

Status: checks pass (V1, V2, V3, V4, V5, V6, V7, V8, owns) on 2026-12-06; validated by checks only, NOT tested live.

## Scope
- **Goal:** the plan file revu shows at the gate holds only what you judge: Goal, Approach (idea + decisions), Steps, Tests in plain words, Risks you accept, Open questions; at most 500 words. Everything a worker, reviewer or script needs (Scope ranges, Prerequisites, Task Table, verify commands, Rollback) moves to the spec. The gate message also shows the plan's absolute path so you can open it by hand.
- **Why:** in the 14 two-file plans open today, 40% of the words are execution detail (Scope, Checks, Task Table, Rollback) and no plan has a Goal section (spec: Evidence). `plan-consultant-effort-ladder.md:10` is one 199-word Prerequisites line; its checks are shell regexes you cannot judge.
- **Repo / branch:** dotfiles, `master`; no commit (the person commits).
- **Touched (5 production files):** `skills/plan-tasks/agents/planner.md:44-66` (Plan rules: new plan and spec layout), behaviour change: yes; `skills/plan-tasks/SKILL.md:30` (gate report: absolute path via `realpath`, Gate questions), behaviour change: yes; `skills/plan-tasks/SKILL.md:33` (worker reads its row and checks in the spec), behaviour change: yes; `skills/plan-review/agents/implementation-readiness.md:32` (rule 7: each Tests line matches its command), behaviour change: yes; `skills/plan-tasks/verify_plan.py` (reads table and checks from plan or spec; L5, L7 in both files; L12 = 500 words; new L13 plan shape) and `tests/test_verify_plan.py` (new-format fixtures, L12/L13 tests, spec-read test), behaviour change: yes.
- **Not touched:** plan-review `SKILL.md`, comprehension and zoom-out lenses, `archive_plan.py`, `.claude/hooks/revu-plan.sh`, planner-bench, open old-format plans (they keep working).
- **Prerequisites:** HEAD `7bd4721`; `git status --short` (2026-12-05): all five owned paths clean; this plan and its spec untracked. Tools: `python3`, `git`, `rg`, `bash`, `wc`. Open plans whose checks or owns name an owned path, each check run on 2026-12-05 (their ids in backticks; spec: Risks (full)): `plan-skills-slim-tokens` `V1` (word caps 1000/1700), `V2`, `V3` (pinned `planner.md` phrases), `V5` pass and stay passing (dry run; V7 re-runs them); `plan-plan-tasks-advisor` `V4`, `V5`, `plan-plan-tasks-agents` `V5`, `plan-plan-tasks-analyst` `V8`, `plan-consultant-effort-ladder` `V1`, `V3`, `plan-plan-review-feedback` `V3`, `V9` pass and stay passing; `plan-consultant-effort-ladder` `V4` (numstat of `planner.md`) and `plan-plan-review-feedback` `V4` (`verify_plan.py` <= 460 lines) will fail (accepted, Q5); `plan-planner-benchmark` `V2`, `V4`, `plan-plan-tasks-advisor` `V1-V3`, `V6`, `plan-plan-tasks-agents` `V2-V4`, `V6-V8`, `plan-plan-tasks-analyst` `V3-V5`, `plan-plan-review-feedback` `V5`, `V7` already fail. The hard pin already fails; Manual 2. `plan-plan-review-slim` (legacy, no verify block; its T3 owned the readiness lens, done 2026-12-03), `plan-plan-tasks-improvements`, `plan-plan-spec-split`, `plan-plan-tasks-slim`, `plan-goldfish-review`, `plan-plan-review-lens-tier`, `plan-planner-benchmark-hard`: no check of theirs names an owned file.

## Diagrams
```mermaid
flowchart LR
  P["plan-slug.md<br/>Goal, Approach, Steps,<br/>Tests, Risks, Open questions"] -->|revu at the gate| H[person]
  S["plan-slug.spec.md<br/>Scope + Prerequisites, Task Table,<br/>Checks, Rollback, detail"] --> W[workers]
  S --> V[verify_plan.py]
  P --> V
  P --> R[plan-review lenses]
  S --> R
  V -->|lint L13: one Steps line per task,<br/>one Tests line per check| P
```

## Decisions
- D1 The plan file keeps Goal, Approach, Steps, Tests, Risks (optional), Open questions; the rest moves to the spec, which starts with Scope, Task Table and Checks (spec: Decisions (full))
- D2 Steps = one line per task (`- T<n> <what it delivers>`), no tiers or files; Tests = one plain line per check (`- V<n> <what passing proves>`) plus `- Manual:` lines for what you check live (spec: Example)
- D3 `verify_plan.py` reads the Task Table and verify block from plan text followed by spec text, so old plans (table in the plan) and new plans (table in the spec) close the same way (spec: Decisions (full))
- D4 Lint: L12 becomes "at most 500 words outside mermaid" (a line cap let a 199-word line through); new L13 checks the plan's sections, no table or commands in it, and one Steps/Tests line per task/check; both skip a legacy plan, one with its table in the plan and no `## Goal` (spec: Task detail)
- D5 You stop reading shell commands at the gate; instead the readiness lens checks that each Tests line says what its command really asserts (spec: Risks (full))
- D6 The gate report shows the plan's absolute path, resolved at run time with `realpath`, never a fixed path in the skill (spec: Target text)
- D7 This plan is in the old format on purpose: the lint that runs before T2 needs it, and closing it with the new script proves old plans still work (spec: Decisions (full))
- D8 Rule text is trimmed to fit the word caps: `SKILL.md` 999/1000, `planner.md` about 1699/1700 (dry run 1694 plus 5 words, [UNVERIFIED], V3 checks it), every pinned phrase kept (spec: Context)

A plan in the new format, `plan-consultant-effort-ladder` rewritten: 281 words, 33 lines instead of 1181 words, 71 lines (spec: Example).

## Alternatives considered
- Generate a short "gate view" from the full plan: rejected, two documents to keep in sync and revu comments on a file nobody edits.
- Keep the sections but cap each: rejected, you would still read ranges, regexes and owns cells.
- Keep a slim Task Table in the plan: rejected, the table would live in two places; Steps gives you the task list.
- Raise the `planner.md` word cap: rejected, the trimmed text fits and keeps every pinned phrase.

## Non-goals
- Converting open old-format plans; changing planner-bench, the revu hook, `archive_plan.py`, plan-review `SKILL.md` or the other two lenses.

## Risks
- Commands that run at close leave the reviewed file; mitigated by L13 (one Tests line per check) and readiness rule 7. [ACK] by approval; Q1.
- planner-bench scores a new plan as "no Task Table" until it is updated (Q4); `SKILL.md` is 1 word under its cap.

## Task Table
| task | effort | model | owns | depends on | group | check |
|---|---|---|---|---|---|---|
| T1 Apply the new plan rules, gate path and lens text | low | cheap | Modify `skills/plan-tasks/agents/planner.md`; Modify `skills/plan-tasks/SKILL.md`; Modify `skills/plan-review/agents/implementation-readiness.md` | - | A | V1, V2, V3, V4, V7 |
| T2 Teach verify_plan.py the new layout, with tests | medium | mid | Modify `skills/plan-tasks/verify_plan.py`; Modify `tests/test_verify_plan.py` | T1 | B | V5, V6, V7, V8 |
| T3 Verify and close: run verify_plan.py | low | cheap | Modify `docs/tasks/plan-gate-plan-format.md`; Modify `docs/tasks/plan-gate-plan-format.spec.md` | T1, T2 | C | `python3 -I skills/plan-tasks/verify_plan.py docs/tasks/plan-gate-plan-format.md` exits 0 or 1 (run by the session; read-only except the plan, its spec and their archive/ paths) |

## Checks
```verify
V1: p=skills/plan-tasks/agents/planner.md; rg -qF "ids of lines in the spec's \`## Checks\` block" $p && rg -qF '`## Goal` (what is true when done, at most 3 lines)' $p && rg -qF '`## Tests` (`- V<n> <what passing proves>` per check' $p && rg -qF 'at most 500 words outside mermaid' $p && rg -qF '`## Task Table`, `## Checks`, then Decisions (full)' $p && ! rg -qF 'at most 120 lines' $p && ! rg -qF '(spec: <spec heading>)' $p
V2: s=skills/plan-tasks/SKILL.md; rg -qF 'its absolute path from `realpath docs/tasks/plan-<slug>.md` at run time (never a fixed path here), each `Gate:` question' $s && rg -qF 'Each worker reads in the spec (legacy: the plan) only its row' $s && ! rg -q '/home/' $s && test "$(git diff --numstat 7bd4721 -- $s | cut -f1-2)" = "$(printf '2\t2')"
V3: test "$(wc -w < skills/plan-tasks/SKILL.md)" -le 1000 && test "$(wc -w < skills/plan-tasks/agents/planner.md)" -le 1700
V4: l=skills/plan-review/agents/implementation-readiness.md; rg -qF '7. Verification: every command concrete, runnable as written and with an owner, and each plan `Tests` line says what its V command asserts; otherwise Major.' $l && rg -q '^11\. Round 2' $l && test "$(git diff --numstat 7bd4721 -- $l | cut -f1-2)" = "$(printf '1\t1')"
V5: python3 -m unittest tests.test_verify_plan tests.test_archive_plan tests.test_verify_plan.Lint.test_l13_plan_shape tests.test_verify_plan.Lint.test_l12_plan_over_500_words tests.test_verify_plan.VerifyPlan.test_reads_table_and_checks_from_spec
V6: v=skills/plan-tasks/verify_plan.py; test "$(wc -l < $v)" -le 500 && rg -qF 'lint L13:' $v && rg -qF '(max 500)' $v && ! rg -qF '(max 120)' $v
V7: for pv in plan-skills-slim-tokens:V1,V2,V3,V5 plan-plan-tasks-advisor:V4,V5 plan-plan-tasks-agents:V5 plan-plan-tasks-analyst:V8 plan-consultant-effort-ladder:V1,V3 plan-plan-review-feedback:V3,V9; do f=docs/tasks/${pv%%:*}.md; test -f $f || continue; for v in $(echo ${pv#*:} | tr , ' '); do bash -c "$(sed -n "s/^$v: //p" $f)" >/dev/null 2>&1 || { echo "FAIL $pv $v"; exit 1; }; done; done
V8: python3 -m unittest discover -s tests
```

## Rollback
- `git checkout 7bd4721 --` the five owned files (all clean at `7bd4721`); a plan written in the new format meanwhile then needs the old format again (spec: Rollback).

## Open questions
- Q1 OK that the exact check commands leave the file you approve (plain Tests lines instead; commands stay in the spec, and the readiness lens compares the two)? Default: yes.
- Q2 Show model/effort per step in Steps (cost is visible at the gate, but it is a tier you rarely change)? Default: no, it stays in the spec's Task Table.
- Q3 Plan cap 500 words outside mermaid? Default: 500; Manual 1 checks it on the next real plan.
- Q4 Update planner-bench's checks for the new format? Default: no, a separate change (that directory is never committed).
- Q5 Accept that `plan-consultant-effort-ladder` V4 and `plan-plan-review-feedback` V4 (size snapshots) fail after this change? Default: yes; both plans cannot close today anyway (open boxes or other failing checks).

Spec: [plan-gate-plan-format.spec.md](plan-gate-plan-format.spec.md)
