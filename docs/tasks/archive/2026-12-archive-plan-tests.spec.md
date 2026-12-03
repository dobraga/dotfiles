# Spec: tests for skills/plan-tasks/archive_plan.py

Plan: [plan-archive-plan-tests.md](plan-archive-plan-tests.md)

## Context
- `skills/plan-tasks/archive_plan.py:16`: `OPEN_BOX = ^\s*[-*] \[ \]`, so an open box may be indented and use `-` or `*`; `[x]` never matches.
- `archive_plan.py:28`: `logging.basicConfig(..., stream=sys.stdout)`: every message, errors included, goes to **stdout**; stderr stays empty.
- `archive_plan.py:29-31`: `len(argv) != 2` -> stdout `usage: archive_plan.py docs/tasks/plan-<slug>.md`, exit 2.
- `archive_plan.py:32-39`: path is `.resolve()`d; name must start `plan-`, not end `.spec.md`, suffix `.md`, else stdout
  `error: pass docs/tasks/plan-<slug>.md`, exit 2. Existence is NOT checked here.
- `archive_plan.py:40`: `files` = whichever of the plan and `plan.with_suffix(".spec.md")` exist (0, 1 or 2 files).
- `archive_plan.py:41-44`: any open box in those files -> one stdout line each, exit 1, nothing moved, no `archive/` created.
- `archive_plan.py:45-47`: target = `<plan dir>/archive/<YYYY-MM>-<name minus "plan-">` from `date.today()`.
- `archive_plan.py:48-50`: if any target exists -> stdout `error: target exists: <abs path>`, exit 2, checked before any move (no partial move).
- `archive_plan.py:51-55`: `archive.mkdir(exist_ok=True)`, then rename each file and log `archived: <abs src> -> <abs dst>`, exit 0.
- `archive_plan.py:58-65`: `_open_boxes` toggles `fenced` on any line whose `lstrip()` starts with three backticks; yields
  `blocked: <abs path>:<1-based line>: <line.strip()>`.
- Observed at planning time (scratch dir, `python3 -I`, Python 3.14.3): a missing plan with no spec exits 0, prints nothing
  and creates an empty `archive/`; a spec with no plan is archived alone, exit 0 (plan Open question 1).
- `skills/plan-tasks/SKILL.md` (verify row, step 3): the real call is `python3 -I skills/plan-tasks/archive_plan.py <plan path>` from the repo root.
- `tests/test_context_hooks.py:13-24`: style to copy: module-level `run` helper calling `subprocess.run([sys.executable, "-I", str(script)], capture_output=True, text=True, check=False)`.
- `tests/test_context_hooks.py:28-30`: `setUp` with `tempfile.TemporaryDirectory()` + `self.addCleanup(self.tmp.cleanup)`.
- Baseline: `python3 -m unittest discover -s tests` -> `Ran 196 tests`, `OK`.

## Task detail
### T1 Core tests (Create `tests/test_archive_plan.py`)
Skeleton (fill in, keep names):
```python
SCRIPT = Path(__file__).resolve().parents[1] / "skills" / "plan-tasks" / "archive_plan.py"

class ArchivePlan(unittest.TestCase):
    def setUp(self):  # tmp dir, self.root = Path(tmp).resolve(), self.tasks = root/docs/tasks (mkdir parents)
    def write(self, name: str, text: str) -> Path:  # writes self.tasks / name
    def run_script(self, *args: str) -> subprocess.CompletedProcess:
        # default args = ("docs/tasks/plan-foo.md",); cwd=self.root; [sys.executable, "-I", str(SCRIPT), *args]
        # records self.months = {date.today().strftime("%Y-%m") before and after the run}
    def archived(self) -> list[str]:  # sorted names in self.tasks/"archive", [] if the dir is missing
```
- Use `self.root = Path(...).resolve()` so the absolute paths the script prints compare equal.
- Expected archive names: the test accepts `f"{m}-foo.md"` for `m` in `self.months` (month-end safe, no mocking).
- Only 3.9-safe syntax (no `match`, no `X | Y` annotations). No `print`. Repo files are never written: every path is under `self.root`.

### T2 Edge tests (Modify `tests/test_archive_plan.py`)
Add the six T2 tests below to the same class, reusing the T1 helpers. Do not change T1 tests.
The two "current behaviour" tests get a one-line docstring naming plan Open question 1.

### T3 Verify, set Status, archive (`cheap`, `low`)
Run V3 first, then V1, V2, V4, V5. Tick every Todo box it proved with evidence (all five when V1-V5 pass), set the plan's Status line, then run `python3 -I skills/plan-tasks/archive_plan.py docs/tasks/plan-archive-plan-tests.md`; exit 0 needs no open box left.

## Tests
Default fixtures: plan text `# Plan\n`, spec text `# Spec\n`, files `plan-foo.md` and `plan-foo.spec.md`.

T1 (4 tests):
1. `test_archives_plan_and_spec`: plan has a checked `[x]` box (plan text `# Plan\n- [x] done\n`), spec has text only -> rc 0; `archived()` == month-prefixed
   `foo.md` and `foo.spec.md`; both `plan-foo*` sources gone; stdout has 2 lines starting `archived: `.
2. `test_open_box_in_plan_blocks`: plan line 3 is the text `- [ ] todo` (plan text `# Plan\n\n- [ ] todo\n`, the box is line 3) -> rc 1; stdout == `blocked: <abs plan>:3: - [ ] todo`;
   both sources still exist; `archive/` does not exist.
3. `test_open_box_in_spec_blocks`: spec line 2 is the text `  * [ ] later` (indented, star; spec text `# Spec\n  * [ ] later\n`) -> rc 1; stdout line names the spec
   path and `:2: * [ ] later`; files stay.
4. `test_plan_without_spec`: only the plan exists -> rc 0; `archived()` == [month-prefixed `foo.md`].

T2 (6 tests):
5. `test_box_inside_fence_ignored`: plan has a three-backtick fence holding an open-box line (plan text `# Plan\n```\n- [ ] in fence\n```\n`) -> rc 0, archived.
6. `test_box_after_fence_blocks`: same fence, then an open-box line after the closing fence -> rc 1, the blocked line number is the one after the fence (plan text `# Plan\n```\n- [ ] in fence\n```\n- [ ] after\n`; the blocked line is `:5`).
7. `test_target_exists_moves_nothing`: pre-create `archive/<m>-foo.spec.md` for the current month and for the next month (both computed before the run, so a month-end rollover still collides), plan + spec present
   -> rc 2; stdout starts `error: target exists: `; both sources still exist (no partial move).
8. `test_bad_input` (one `subTest` each): no argument -> rc 2 and `usage:` in stdout; `docs/tasks/plan-foo.spec.md`,
   `docs/tasks/notes.md`, `docs/tasks/plan-foo.txt` -> rc 2 and `error: pass` in stdout. Write the three input files first (empty); afterwards the set of names under `self.tasks` is unchanged.
9. `test_missing_plan_current_behaviour`: no files -> rc 0, empty stdout, `archive/` exists and is empty.
10. `test_orphan_spec_current_behaviour`: only `plan-foo.spec.md` -> rc 0; `archived()` == [month-prefixed `foo.spec.md`].

## Verification
- V1: `python3 -m unittest discover -s tests -p test_archive_plan.py` -> `Ran 10 tests`, `OK`.
- V2: `python3 -m unittest discover -s tests` -> `Ran 206 tests`, `OK` (196 + 10).
- V3: the tests do not write to the real archive: `m=$(mktemp); python3 -m unittest discover -s tests >/dev/null 2>&1; find docs/tasks/archive -newer "$m"; rm -f "$m"` prints nothing. Run V3 before T3 edits or archives any plan file.
- V4: no production change: `git diff --quiet HEAD -- skills/plan-tasks/archive_plan.py` exits 0 (the baseline already has
  unrelated uncommitted edits under `skills/`, e.g. `skills/plan-tasks/SKILL.md`, so do not diff all of `skills/`).

- V5: 3.9-safe syntax: `python3 -I -c "import ast;ast.parse(open('tests/test_archive_plan.py').read(), feature_version=(3, 9))"` exits 0.

## Assumptions
- [ACK] A month-end rollover during a run is the only date flake; accepting the before and after month covers it. Empirical test: V1 and V2 pass.
- [UNVERIFIED] `tempfile` paths contain no symlink that `.resolve()` in the test and the script would resolve differently. Check: V1 (tests 2 and 3 compare exact absolute paths).

## Manual steps
None.

## Todo
- [x] T1 core tests pass (T1 check in the plan: the test file alone, `Ran 4 tests`, `OK`) - evidence: the file alone now runs 10 tests (V1); the four T1 tests selected by name (`-k` x4) print `Ran 4 tests`, `OK` (2026-12-03)
- [x] T2 edge tests pass (V1) - `Ran 10 tests`, `OK` (2026-12-03)
- [x] Full suite passes (V2) - `Ran 206 tests`, `OK` (2026-12-03)
- [x] Real docs/tasks untouched (V3) - test run, then `find docs/tasks/archive -newer <marker>` printed nothing (2026-12-03)
- [x] No production change (V4) - `git diff --quiet HEAD -- skills/plan-tasks/archive_plan.py` exit 0 (2026-12-03)
- [x] Test file parses as Python 3.9 (V5) - `ast.parse(..., feature_version=(3, 9))` exit 0 (2026-12-03)

## As built at close
Checks run 2026-12-03 at HEAD 200d0a18247bec3903e4ddd88c27d9296f398f84, in the order V3, V1, V2, V4, V5. All five passed. Not tested live: this plan has no live checks.

Deviations and inconsistencies found in the plan text (none changed the outcome):
- The Todo has six boxes, not the "all five" the T3 text says; all six were ticked because all six were proved.
- The plan's T3 check says "spec V1-V4 pass"; the spec defines V1-V5. V1-V5 were all run and passed.
- The spec heading is `## As built at close`, not `## As built`; this section is that heading.
- The plan's T1 check ("test file alone prints `Ran 4 tests`") no longer holds at close: T2 added six tests to the same file, so the file alone runs 10. The T1 tests were verified by name instead (`Ran 4 tests`, `OK`).
- The plan's `Status:` line was `planned, not started.`; it is now set to implemented and validated by checks only.
- Open question 1 is pinned by `test_missing_plan_current_behaviour` and `test_orphan_spec_current_behaviour` (docstrings name it). No production change was made, so the current behaviour stays a known bug to fix in a separate plan.
- The month-end flake assumption ([ACK]) is covered by V1 and V2 passing; no month rollover happened during the run.
