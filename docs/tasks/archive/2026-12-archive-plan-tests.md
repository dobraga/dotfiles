# Plan: tests for skills/plan-tasks/archive_plan.py

Status: implemented, validated by checks only (2026-12-03). V1-V5 pass; not tested live (no live checks in this plan).

## Scope
- **Repo / branch:** dotfiles, `master`.
- **Goal:** `skills/plan-tasks/archive_plan.py` (69 lines, the script that archives a closed plan) has no tests; add them.
- **Touched:** one new file, `tests/test_archive_plan.py`; T3 also updates this plan and its spec and archives them. No production file changes.
- **Runner:** `python3 -m unittest discover -s tests` (196 tests, OK, at planning time).
- Every test builds its own `docs/tasks/` inside a `tempfile.TemporaryDirectory()` and runs the script there; the real
  `docs/tasks/` is never read or written.

## Diagrams
```mermaid
flowchart TD
  T[test case] -->|"writes fixtures in tmp/docs/tasks"| R["subprocess: python -I archive_plan.py docs/tasks/plan-foo.md<br/>cwd = tmp"]
  R --> A{argv and name ok?}
  A -->|no| E2[exit 2: usage / pass plan-slug.md]
  A -->|yes| B{"open box outside a code fence<br/>in plan or spec?"}
  B -->|yes| E1["exit 1: blocked: path:line: text<br/>files stay"]
  B -->|no| C{archive target exists?}
  C -->|yes| E2b["exit 2: error: target exists<br/>nothing moved"]
  C -->|no| E0["exit 0: archived: src -> archive/YYYY-MM-foo[.spec].md"]
  E0 & E1 & E2 & E2b --> X[test asserts exit code, stdout, files on disk]
```

## Decisions
- Run the script as a subprocess (`sys.executable -I`, `cwd` = temp dir), exactly as `skills/plan-tasks/SKILL.md` (verify row, step 3) calls it: exit code and stdout are the contract, and `main()` calls `logging.basicConfig` to stdout, which an in-process call cannot capture cleanly (spec: Context)
- One file, `tests/test_archive_plan.py`, in the style of `tests/test_context_hooks.py` (unittest, `setUp` temp dir, a `run` helper) (spec: Task detail)
- The month is not mocked: the test reads `date.today()` before and after the run and accepts either month, so a run across midnight at month end cannot flake (spec: Task detail)
- Current behaviour for a missing plan is pinned as-is (exit 0, no output, empty `archive/` created; an orphan spec is archived alone); whether that is a bug is Open question 1 (spec: Context)
- Tests use only Python 3.9-safe syntax, like the rest of `tests/` (spec: Task detail)

## Task Table
| task | effort | model | owns | depends on | group | check |
|---|---|---|---|---|---|---|
| T1 Core tests: happy path, open box blocks, plan without spec | low | cheap | Create `tests/test_archive_plan.py` | - | A | `python3 -m unittest discover -s tests -p test_archive_plan.py` prints `Ran 4 tests` and `OK` |
| T2 Edge tests: fences, collision, bad input, missing plan | low | cheap | Modify `tests/test_archive_plan.py` | T1 | B | `python3 -m unittest discover -s tests -p test_archive_plan.py` prints `Ran 10 tests` and `OK` |
| T3 Verify, set Status, archive | low | cheap | Modify `docs/tasks/plan-archive-plan-tests.md`; Modify `docs/tasks/plan-archive-plan-tests.spec.md`; Create `docs/tasks/archive/2026-12-archive-plan-tests.md`; Create `docs/tasks/archive/2026-12-archive-plan-tests.spec.md` (the archive step renames the first two there; the month is the run's month) | T1, T2 | C | spec V1-V4 pass; `python3 -I skills/plan-tasks/archive_plan.py docs/tasks/plan-archive-plan-tests.md` exits 0 |

## Rollback
- Delete `tests/test_archive_plan.py`; move the archived plan and spec back from `docs/tasks/archive/` if they were archived.

## Open questions
1. A missing plan path exits 0 with no output and creates an empty `docs/tasks/archive/`; a spec whose plan is gone is
   archived alone. The docstring says `2 = bad input`. Default: pin today's behaviour in T2 (test names say "current
   behaviour") and fix it in a separate plan (a production change: `return 2` when the plan does not exist). If the
   person wants the fix now, add a task that owns `skills/plan-tasks/archive_plan.py` and flip those two tests.

Spec: [plan-archive-plan-tests.spec.md](plan-archive-plan-tests.spec.md)
