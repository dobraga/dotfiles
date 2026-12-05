# Plan: plan-tasks and plan-review rules from past plan-review runs, plus a plan lint

Status: checks pass (V1, V2, V3, V4, V5, V6, V7, V8, V9, owns) on 2026-12-05; validated by checks only, NOT tested live.

## Scope
- **Repo / branch:** dotfiles, `master` (HEAD `b1f871d`). Workers commit nothing; the session commits at close (SKILL.md section 5).
- **Touched (behaviour change: yes):** `skills/plan-tasks/SKILL.md:45,47,51,57`; `skills/plan-tasks/agents/planner.md:35` (new `## Plan rules` before `## Fallback`); `skills/plan-tasks/verify_plan.py` (new `--lint` mode, docstring); `tests/test_verify_plan.py` (new `Lint` class); `skills/plan-review/SKILL.md:16,39,42,48,54,57,60`; `skills/plan-review/agents/comprehension.md:23,29,32,33`; `skills/plan-review/agents/implementation-readiness.md:26,27,33,34`; `skills/plan-review/agents/zoom-out.md:31`; `docs/tasks/lessons.md:31` (two bullets appended); new `docs/tasks/archive/2026-12-plan-review-feedback.evidence.md`.
- **Not touched:** the default and `--baseline` modes of `verify_plan.py`, `archive_plan.py`, the Roles table, the other role files, `evals/`, the other open plans.
- **Result:** the requested rules (items 1-10, spec Evidence) land where they act: format slots in plan-tasks `SKILL.md`, writing rules in `planner.md`, mechanical rules in `verify_plan.py --lint` (L1-L12), reviewer scope in the lens files, round 2 and the `## Escalated` list in plan-review `SKILL.md`. Review reports move off tmpfs; the existing ones are kept.
- **Prerequisites:** HEAD `b1f871d`; `skills/plan-tasks/SKILL.md` and `agents/*.md` hold staged, uncommitted edits of `plan-plan-tasks-agents` plus unstaged edits of `plan-plan-tasks-analyst` (`git status --short` of those paths: `M ` for `skills/plan-tasks/SKILL.md`, `A ` for `skills/plan-tasks/agents/planner.md`, nothing unstaged at review time), every other owned path is clean; tools `rg`, `git`, `python3` 3.9+ (`archive_plan.py:47` uses `removeprefix`); the 16 dotfiles round files under `/run/user/1000/plan-review/` (tmpfs, lost on reboot until T1 copies them); open plans that own or pin owned paths (Manual boxes open unless noted): `plan-goldfish-review` and `plan-plan-spec-split` (legacy), `plan-plan-review-lens-tier`, `plan-plan-review-slim`, `plan-plan-tasks-advisor`, `plan-plan-tasks-improvements`, `plan-plan-tasks-slim`, `plan-plan-tasks-agents`, `plan-planner-benchmark` (hashes SKILL.md, `planner.md` and the lens files), `plan-plan-tasks-analyst` (checks pass, applied unstaged; pins SKILL.md from `The plan has one table` on), `plan-planner-benchmark-hard` (draft, inputs pin, Gate Q1).

## Diagrams
```mermaid
flowchart TD
  P["Planner writes plan + spec: Terms, Prerequisites, Gate questions, verify row template"] --> L{"verify_plan.py --lint"}
  L -- "lint L1-L12 lines" --> P
  L -- "exit 0" --> R1["plan-review round 1: glossary grep, changed lines only, verify row exempt"]
  R1 --> S["Session resolves; ESCALATE -> ## Escalated with Default or Gate"]
  S --> A["Apply subagent: PROPOSE FIX edits, copy Escalated to Open questions, --lint and fix"]
  A --> Q{"Blocker or Major applied?"}
  Q -- yes --> R2["Round 2: comprehension; readiness too if Task Table, checks or Target text changed"]
  Q -- no --> O
  R2 --> O["Chat line with escalated ids; each id is under Open questions"]
  O --> G["revu gate; execution waits for every Gate answer"]
```

## Decisions
- D1 The spec gets a `Terms:` line for project terms SKILL.md and `AGENTS.md` do not define; the comprehension lens greps a glossary (plan-tasks SKILL.md, `AGENTS.md`, `docs/tasks/lessons.md`) and caps a term defined there at Nit (spec: Evidence, per requested item, 1)
- D2 The last row is a fixed template, copied verbatim; every lens treats that row as defined by plan-tasks, never a finding (spec: Evidence, per requested item, 2)
- D3 `verify_plan.py --lint <plan>` runs rules L1-L12, prints `lint L<n>: <message>` lines, exits 0 clean, 3 on problems, 2 on a legacy plan; the default mode is unchanged (spec: Lint rules)
- D4 The planner runs `--lint` before returning; the plan-review apply subagent runs it after its edits and fixes counts, ids, ranges, Scope, Prerequisites and question order (spec: Target text R5, P1)
- D5 Checks assert behaviour: exact test ids, no `Ran N tests`, no `-k`, pinned `uvx`; a check reading a file another task creates needs that task in depends on (L8, L9) (spec: Evidence, per requested item, 4)
- D6 Scope carries a mandatory `Prerequisites:` line; L7 lists every open plan whose owns or checks name an owned path and requires it there (spec: Evidence, per requested item, 5)
- D7 No choice is left to a worker; a blocking question goes first as `Gate:`, every other one ends `Default:` (L10); SKILL.md section 3 waits for Gate answers (spec: Evidence, per requested item, 6)
- D8 Every number names its source or carries `[UNVERIFIED]`: a planner rule plus readiness check 8; not linted (judgment) (spec: Evidence, per requested item, 7)
- D9 For edits to existing text, Scope names changed ranges and `behaviour change: yes|no`; lenses review only those ranges and new text (spec: Evidence, per requested item, 8)
- D10 The resolving session writes ESCALATE findings under `## Escalated` (top of the report, with `Default:` or `Gate`); the chat line adds `escalated: <ids>`; a missing id reruns the apply step (spec: Evidence, per requested item, 9)
- D11 Round 2 runs comprehension always, readiness only when an applied edit changed the Task Table, a verify line or Target text, zoom-out never (spec: Evidence, per requested item, 10)
- D12 Reports move to `$HOME/.cache/plan-review/`; T1 copies every current round dir there and the 16 dotfiles-plan round files into one archive file; two lessons bullets (spec: Round files)
- D13 Writing rules go to `planner.md` (only the planner reads it), SKILL.md gains format slots only (1697 -> 1790 words, dry run; cap 1800) (spec: Word budget)
- D14 Edits quote their old text (each Old block occurs once, dry run on the worktree with the analyst edits); workers back up their owned files to `~/.cache/plan-review-feedback/backup/` first (spec: Task detail)

## Alternatives considered
- **A separate `lint_plan.py`:** rejected; `python3 -I` drops the script directory from `sys.path`, so it could not import `_owns` and `_checks`, and a copy duplicates the parsers (`plan-tasks-slim` R1 M8 already flagged duplicated parsing).
- **Lint inside the default verify mode:** rejected; the open plans written before these rules (Prerequisites) would fail at close.
- **The lens reads the glossary files whole:** rejected; a grep per term costs less and the term is still reported, as a Nit.
- **Every round dir in `docs/tasks/archive/`:** rejected; the repo is public (`gh repo view`: PUBLIC) and three dirs review plans about work repos; those stay in the cache copy only.
- **The session appends reports to the spec at close:** rejected; a reboot between review and close still loses them.
- **Count lint on any `<n> <noun>` in prose:** rejected; false positives (`two tasks`); L4 matches only `all <n> <noun>` and `<n> Todo boxes|V checks`.
- **Round 2 runs every lens:** rejected; zoom-out in round 2 repeated round-1 contests (`plan-tasks-improvements` R2 M7).

## Non-goals
- Closing or archiving the other open plans; changing tiers, the Roles table, explorer, researcher or consultant files, `archive_plan.py` or the default verify mode; linting number sources or term definitions (lens judgment).

## Risks
- Pins: the hard benchmark's inputs pin and the pin checks of `plan-planner-benchmark`, `plan-plan-tasks-agents`, `plan-plan-tasks-analyst` fail after T1 or T2. Gate Q1; Q2 (defaulted, does not block).
- SKILL.md is loaded by every plan-tasks session: 93 more words (spec Word budget); V7 caps it at 1800.
- L5 and L7 false positives push planners to pad Scope. [ACK] Manual 1 records each false positive.
- A cheap comprehension lens skips the glossary grep and still reports a Major. [UNVERIFIED] check: Manual 1.
- V5 lints this plan: a plan-review edit made under the old rules can break it; the session then fixes the plan through revu.
- `~/.cache` can be cleaned by tools; the repo archive keeps the cited dotfiles evidence. [ACK] Manual 1 checks that the cache dir holds the next review's report.

## Task Table
| task | effort | model | owns | depends on | group | check |
|---|---|---|---|---|---|---|
| T1 Archive review rounds, apply Target text to skill and lens files | low | cheap | Create `docs/tasks/archive/2026-12-plan-review-feedback.evidence.md`; Modify `docs/tasks/lessons.md`; Modify `skills/plan-tasks/SKILL.md`; Modify `skills/plan-tasks/agents/planner.md`; Modify `skills/plan-review/SKILL.md`; Modify `skills/plan-review/agents/comprehension.md`; Modify `skills/plan-review/agents/implementation-readiness.md`; Modify `skills/plan-review/agents/zoom-out.md` | - | A | V1, V2, V7-V9 |
| T2 Add verify_plan.py --lint mode (L1-L12) with one test per rule | high | mid | Modify `skills/plan-tasks/verify_plan.py`; Modify `tests/test_verify_plan.py` | - | A | V3-V6 |
| T3 Verify and close: run verify_plan.py | low | cheap | Modify `docs/tasks/plan-plan-review-feedback.md`; Modify `docs/tasks/plan-plan-review-feedback.spec.md` | T1, T2 | B | `python3 -I skills/plan-tasks/verify_plan.py docs/tasks/plan-plan-review-feedback.md` exits 0 or 1 (run by the session; read-only except the plan, its spec and their archive/ paths) |

## Checks
Needs `rg`, `git`, `python3`; V2 reads the cache dir. Dry run (2026-12-05, scratch copy, T1 steps 1, 4 and 5 as written): V1 and V7-V9 pass (evidence file 1409 lines); V7-V9 fail on the worktree. V2 not dry-run (it needs the cache copy); V3-V6 not dry-run (lint does not exist yet).
```verify
V1: f=docs/tasks/archive/2026-12-plan-review-feedback.evidence.md; test "$(rg -c '^##### [a-z-]+/round-[12]\.md$' $f)" -eq 16 && test "$(wc -l < $f)" -ge 1389 && ! rg -q -i -e theft -e gemini-backend -e ml-tagging -e ml-pipelines -e grievance $f
V2: rg -qF 'docs/tasks/archive/2026-12-plan-review-feedback.evidence.md' docs/tasks/lessons.md && rg -qF '$HOME/.cache/plan-review' docs/tasks/lessons.md && test "$(ls "$HOME/.cache"/plan-review/*/round-*.md | wc -l)" -ge 22
V3: python3 -m unittest tests.test_verify_plan.VerifyPlan tests.test_verify_plan.Lint tests.test_archive_plan
V4: for n in $(seq 1 12); do rg -q "def test_l${n}_" tests/test_verify_plan.py || exit 1; done && rg -q 'def test_clean_plan_passes' tests/test_verify_plan.py && rg -q 'def test_lint_legacy_plan_exits_2' tests/test_verify_plan.py && test "$(wc -l < skills/plan-tasks/verify_plan.py)" -le 460
V5: python3 -I skills/plan-tasks/verify_plan.py --lint docs/tasks/plan-plan-review-feedback.md
V6: python3 -m unittest discover -s tests
V7: S=skills/plan-tasks/SKILL.md; P=skills/plan-tasks/agents/planner.md; rg -qF 'what is touched, a `Prerequisites:` line)' $S && rg -qF 'a `Plan:` back link, a `Terms:` line, then' $S && rg -qF '| T<n> Verify and close: run verify_plan.py | low | cheap |' $S && rg -qF 'every `Gate:` Open question' $S && test "$(wc -w < $S)" -le 1800 && rg -q '^## Plan rules$' $P && rg -qF -- '--lint docs/tasks/plan-<slug>.md' $P && rg -qF 'never a suite count' $P && test "$(wc -l < $P)" -le 50
V8: R=skills/plan-review/SKILL.md; rg -qF '$HOME/.cache/plan-review/<slug>/round-<n>.md' $R && ! rg -qF 'XDG_RUNTIME_DIR' $R && rg -qF '`## Escalated`' $R && rg -qF '`## Lint`' $R && rg -qF 'escalated: <ids or none>' $R && rg -qF 'zoom-out never runs in round 2' $R && rg -qF -- '--lint <plan path>' $R
V9: A=skills/plan-review/agents; for f in comprehension implementation-readiness zoom-out; do rg -qF 'Verify and close: run verify_plan.py' $A/$f.md && rg -qF 'behaviour change: yes' $A/$f.md || exit 1; done && rg -qF 'docs/tasks/lessons.md' $A/comprehension.md && rg -qF 'a Nit at most' $A/comprehension.md && rg -qF 'no source' $A/implementation-readiness.md && rg -q '^11\. Round 2' $A/implementation-readiness.md && ! rg -qF 'read-only `cheap`/`low` verify task' $A/implementation-readiness.md
```

## Rollback
Before commit: copy each file back from `~/.cache/plan-review-feedback/backup/<repo path>` (T1, T2 take the backups; this keeps the staged agents-plan text) and `rm docs/tasks/archive/2026-12-plan-review-feedback.evidence.md`; the cache copy of the round files stays. After commit: `git revert <sha>`. If verify_plan.py archived this plan, `mv` `docs/tasks/archive/YYYY-MM-plan-review-feedback.md` and its `.spec.md` back to `docs/tasks/plan-plan-review-feedback[.spec].md`.

## Open questions
- **Gate Q1:** The hard planner benchmark pins sha256 of plan-tasks `SKILL.md`, its `agents/*.md`, plan-review `SKILL.md` and its `agents/*.md` (`~/.cache/planner-bench-hard/inputs.sha256`), and the `theft-data` plan (another repo) runs on these skills now. Start only after the hard planner benchmark run and the theft-data plan's run (both named above) have each reached their verify task, or accept that the benchmark pin is rebuilt and its rounds rerun?
- **Q2:** The pin checks of the other open plans in Prerequisites fail after T1 or T2. Default: superseded; whoever closes one ticks its Manual boxes and runs `archive_plan.py` on it directly, noting this plan in its As built.
- **M1:** The plan commits ~1400 lines of verbatim review reports to a public repo (Scope; Task Table T1 owns; D12): keep the evidence file in the repo archive, or keep only the cache copy? Default: keep the repo archive.
- **M2:** The plan is not sequenced after the ~9 open plans that own or pin the same files; Q2 leaves those pins to a default, and the session commit would mix in the staged agents-plan edits (Risks; Open questions Q2; Prerequisites): sequence this plan after them, or proceed as Q2 says? Default: proceed as Q2 says.
- **M3:** Twelve lint rules at once, several speculative (L5, L7, L9, L4, L8, L12) (D3; spec Lint rules): trim the rules, or keep all 12? Default: keep all 12 rules.

Spec: [plan-plan-review-feedback.spec.md](plan-plan-review-feedback.spec.md)
