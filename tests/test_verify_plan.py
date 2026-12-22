import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = (
    Path(__file__).resolve().parents[1] / "skills" / "plan-tasks" / "verify_plan.py"
)

PLAN = """# Plan: foo

Status: planned, not started.

## Task Table
| task | effort | model | owns | depends on | group | check |
|---|---|---|---|---|---|---|
| T1 Write a | low | cheap | Create `src/a.txt` | - | A | V1 |
| T2 Verify and close | low | cheap | Modify `docs/tasks/plan-foo.md` | T1 | B | V1-V2 |

## Checks
```verify
V1: test -f src/a.txt
V2: {v2}
```

Spec: [plan-foo.spec.md](plan-foo.spec.md)
"""

# One line: a spec that quotes this file must not get a line starting with an open box.
SPEC = "# Spec: foo\n\n## Todo\n- [ ] T1 a written (V1)\n- [ ] T2 V1-V2 pass\n{extra}"


def _git(root, *args):
    subprocess.run(  # noqa: S603 - fixed git arguments
        ["git", "-c", "commit.gpgsign=false", *args],  # noqa: S607 - git from PATH
        cwd=root,
        check=True,
        capture_output=True,
    )


class VerifyPlan(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        _git(self.root, "init", "-q")
        _git(self.root, "config", "user.email", "test@example.com")
        _git(self.root, "config", "user.name", "Tester")
        (self.root / "README.md").write_text("# test\n")
        _git(self.root, "add", "README.md")
        _git(self.root, "commit", "-q", "-m", "init")
        self.tasks = self.root / "docs" / "tasks"
        self.tasks.mkdir(parents=True)
        self.plan = self.tasks / "plan-foo.md"
        self.spec = self.tasks / "plan-foo.spec.md"

    def write_plan(self, v2="true", extra=""):
        self.plan.write_text(PLAN.format(v2=v2))
        self.spec.write_text(SPEC.format(extra=extra))

    def run_script(self, *args):
        if not args:
            args = ("docs/tasks/plan-foo.md",)
        return subprocess.run(  # noqa: S603 - fixed local script
            [sys.executable, "-I", str(SCRIPT), *args],
            cwd=self.root,
            capture_output=True,
            text=True,
            check=False,
        )

    def baseline(self):
        proc = self.run_script("--baseline", "docs/tasks/plan-foo.md")
        self.assertEqual(proc.returncode, 0, proc.stdout)

    def make_a(self):
        (self.root / "src").mkdir()
        (self.root / "src" / "a.txt").write_text("a\n")

    def archived(self):
        archive = self.tasks / "archive"
        return sorted(p.name for p in archive.iterdir()) if archive.is_dir() else []

    def test_baseline_records_head_and_status_once(self):
        self.write_plan()
        self.baseline()
        text = self.spec.read_text()
        self.assertIn("## Baseline\n```text\n", text)
        self.assertIn("?? docs/tasks/plan-foo.md\n", text)
        proc = self.run_script("--baseline", "docs/tasks/plan-foo.md")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("already has a ## Baseline", proc.stdout)

    def test_all_pass_ticks_sets_status_and_archives(self):
        self.write_plan()
        self.baseline()
        self.make_a()
        proc = self.run_script()
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertIn("pass V1", proc.stdout)
        self.assertIn("pass V2", proc.stdout)
        names = self.archived()
        self.assertEqual(len(names), 2, names)
        spec = next(n for n in names if n.endswith(".spec.md"))
        plan = next(n for n in names if not n.endswith(".spec.md"))
        spec_text = (self.tasks / "archive" / spec).read_text()
        self.assertIn("- [x] T1 a written (V1)", spec_text)
        self.assertIn("- [x] T2 V1-V2 pass", spec_text)
        plan_text = (self.tasks / "archive" / plan).read_text()
        self.assertIn("Status: checks pass (V1, V2, owns) on ", plan_text)
        self.assertFalse(self.plan.exists())

    def write_spec_plan(self):
        """New format: the table and checks live in the spec only."""
        table = PLAN[PLAN.index("## Task Table") : PLAN.index("Spec: [")]
        self.plan.write_text("# Plan: foo\n\nStatus: planned, not started.\n\n## Goal\nx\n")
        self.spec.write_text(
            SPEC.format(extra="").replace("## Todo", table.format(v2="true") + "## Todo")
        )

    def test_reads_table_and_checks_from_spec(self):
        self.write_spec_plan()
        self.baseline()
        self.make_a()
        proc = self.run_script()
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertIn("pass V1", proc.stdout)
        self.assertIn("pass V2", proc.stdout)
        names = self.archived()
        self.assertEqual(len(names), 2, names)
        spec = next(n for n in names if n.endswith(".spec.md"))
        plan = next(n for n in names if not n.endswith(".spec.md"))
        spec_text = (self.tasks / "archive" / spec).read_text()
        self.assertIn("- [x] T1 a written (V1)", spec_text)
        self.assertIn("- [x] T2 V1-V2 pass", spec_text)
        plan_text = (self.tasks / "archive" / plan).read_text()
        self.assertIn("Status: checks pass (V1, V2, owns) on ", plan_text)

    def test_owns_read_from_spec(self):
        self.write_spec_plan()
        self.baseline()
        self.make_a()
        (self.root / "src" / "b.txt").write_text("b\n")
        proc = self.run_script()
        self.assertEqual(proc.returncode, 3, proc.stdout)
        self.assertIn("outside owns: src/b.txt", proc.stdout)
        self.assertNotIn("outside owns: src/a.txt", proc.stdout)

    def test_open_person_box_blocks_archive(self):
        self.write_plan(extra="- [ ] Manual 1 checked live (person)\n- [ ] T3 (V3)\n")
        self.baseline()
        self.make_a()
        proc = self.run_script()
        self.assertEqual(proc.returncode, 1, proc.stdout)
        self.assertEqual(proc.stdout.count("blocked: "), 2, proc.stdout)
        spec_text = self.spec.read_text()
        self.assertIn("- [x] T1 a written (V1)", spec_text)
        self.assertIn("- [ ] Manual 1 checked live (person)", spec_text)
        self.assertIn("- [ ] T3 (V3)", spec_text)
        self.assertIn("Status: checks pass (V1, V2, owns)", self.plan.read_text())
        self.assertEqual(self.archived(), [])

    def test_failing_check_writes_nothing(self):
        self.write_plan(v2="echo boom; exit 4")
        self.baseline()
        self.make_a()
        before = (self.plan.read_text(), self.spec.read_text())
        proc = self.run_script()
        self.assertEqual(proc.returncode, 3, proc.stdout)
        self.assertIn("pass V1", proc.stdout)
        self.assertIn("FAIL V2 (exit 4): echo boom; exit 4", proc.stdout)
        self.assertIn("  boom", proc.stdout)
        self.assertEqual((self.plan.read_text(), self.spec.read_text()), before)
        self.assertEqual(self.archived(), [])

    def test_path_outside_owns_fails(self):
        self.write_plan()
        self.baseline()
        self.make_a()
        (self.root / "src" / "b.txt").write_text("b\n")
        (self.root / "README.md").write_text("changed\n")
        proc = self.run_script()
        self.assertEqual(proc.returncode, 3, proc.stdout)
        self.assertIn("outside owns: README.md", proc.stdout)
        self.assertIn("outside owns: src/b.txt", proc.stdout)
        self.assertNotIn("outside owns: src/a.txt", proc.stdout)
        self.assertTrue(self.plan.exists())

    def test_path_dirty_in_baseline_is_ignored(self):
        self.write_plan()
        (self.root / "notes.txt").write_text("old\n")
        self.baseline()
        (self.root / "notes.txt").write_text("new\n")
        self.make_a()
        proc = self.run_script()
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertNotIn("outside owns", proc.stdout)

    def test_bad_input(self):
        self.write_plan()
        cases = [
            ((), "usage:"),
            (("docs/tasks/plan-foo.spec.md",), "error: pass"),
            (("docs/tasks/plan-bar.md",), "must exist"),
            (("docs/tasks/plan-foo.md",), "## Baseline in the spec"),
        ]
        for args, expected in cases:
            with self.subTest(args=args):
                proc = subprocess.run(  # noqa: S603 - fixed local script
                    [sys.executable, "-I", str(SCRIPT), *args],
                    cwd=self.root,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(proc.returncode, 2, proc.stdout)
                self.assertIn(expected, proc.stdout)

    def write_one_file(self, extra=""):
        """One-file format: the spec is the part from the `# Spec` line."""
        table = PLAN[PLAN.index("## Task Table") : PLAN.index("Spec: [")]
        spec = SPEC.format(extra=extra).replace("# Spec: foo", "# Spec")
        self.plan.write_text(
            "# Plan: foo\n\nStatus: planned, not started.\n\n## Goal\nx\n\n"
            + spec.replace("## Todo", table.format(v2="true") + "## Todo")
        )

    def test_one_file_plan_closes(self):
        self.write_one_file()
        self.baseline()
        self.assertIn("## Baseline\n```text\n", self.plan.read_text())
        self.make_a()
        proc = self.run_script()
        self.assertEqual(proc.returncode, 0, proc.stdout)
        names = self.archived()
        self.assertEqual(len(names), 1, names)
        text = (self.tasks / "archive" / names[0]).read_text()
        self.assertIn("- [x] T1 a written (V1)", text)
        self.assertIn("Status: checks pass (V1, V2, owns) on ", text)
        self.assertFalse(self.spec.exists())

    def test_one_file_open_box_blocks_archive(self):
        self.write_one_file(extra="- [ ] Manual 1 checked live (person)\n")
        self.baseline()
        self.make_a()
        proc = self.run_script()
        self.assertEqual(proc.returncode, 1, proc.stdout)
        text = self.plan.read_text()
        self.assertEqual(text.count("Status: checks pass (V1, V2, owns)"), 1)
        self.assertEqual(text.count("\n# Spec\n"), 1)
        self.assertEqual(text.count("## Baseline"), 1)
        self.assertIn("- [x] T1 a written (V1)", text)
        self.assertIn("- [ ] Manual 1 checked live (person)", text)
        self.assertEqual(self.archived(), [])

    def test_legacy_plan_without_verify_block(self):
        self.write_plan()
        self.plan.write_text(self.plan.read_text().replace("```verify", "```text"))
        self.baseline()
        proc = self.run_script()
        self.assertEqual(proc.returncode, 2, proc.stdout)
        self.assertIn("legacy plan", proc.stdout)


LINT_PLAN = """# Plan: foo

Status: draft

## Goal
a and b exist.

## Approach
Write a, then b from a.

## Steps
- T1 Write a
- T2 Write b from a

## Tests
- V1 a exists
- V2 b and a exist

## Open questions
- **Gate Q1:** Is a needed?
- **Q2:** Name of b? Default: b.

Spec: [plan-foo.spec.md](plan-foo.spec.md)
"""

LINT_SPEC = """# Spec: foo

Plan: [plan-foo.md](plan-foo.md)
Terms: none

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

## Todo
- [ ] T1 a written (V1)
- [ ] T2 b written (V2)
"""


BASELINE = "\n## Baseline\n```text\n0000000\n```\n"


class Lint(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        _git(self.root, "init", "-q")
        self.tasks = self.root / "docs" / "tasks"
        self.tasks.mkdir(parents=True)
        self.plan = self.tasks / "plan-foo.md"
        self.spec = self.tasks / "plan-foo.spec.md"

    def lint(self, plan=LINT_PLAN, spec=LINT_SPEC, edit=None):
        """Write the fixtures (each (old, new) pair edits the file holding old)."""
        for old, new in edit or ():
            self.assertEqual((old in plan) + (old in spec), 1, old)
            plan, spec = (
                (plan.replace(old, new), spec)
                if old in plan
                else (plan, spec.replace(old, new))
            )
        self.plan.write_text(plan)
        self.spec.write_text(spec)
        return subprocess.run(  # noqa: S603 - fixed local script
            [sys.executable, "-I", str(SCRIPT), "--lint", "docs/tasks/plan-foo.md"],
            cwd=self.root,
            capture_output=True,
            text=True,
            check=False,
        )

    def assert_fires(self, rule, proc):
        self.assertEqual(proc.returncode, 3, proc.stdout)
        self.assertIn(f"lint {rule}:", proc.stdout)

    def assert_silent(self, rule, proc):
        self.assertNotIn(f"lint {rule}:", proc.stdout)

    def test_clean_plan_passes(self):
        proc = self.lint()
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertEqual(proc.stdout.strip(), "lint: clean")

    def test_lint_legacy_plan_exits_2(self):
        proc = self.lint(edit=[("```verify", "```text")])
        self.assertEqual(proc.returncode, 2, proc.stdout)
        self.assertNotIn("lint L", proc.stdout)

    def test_lint_writes_nothing(self):
        self.lint(edit=[("V2: test", "V4: test")])
        self.assertEqual(self.spec.read_text().count("V4: test"), 1)
        self.assertEqual(self.plan.read_text(), LINT_PLAN)

    def test_l1_gap_in_verify_ids(self):
        proc = self.lint(edit=[("V2: test", "V3: test")])
        self.assert_fires("L1", proc)
        proc = self.lint(edit=[("V2: test", "V2 test")])
        self.assert_fires("L1", proc)

    def test_l2_cited_id_not_in_verify_block(self):
        proc = self.lint(edit=[("| A | V1 |", "| A | V1, V4 |")])
        self.assert_fires("L2", proc)
        self.assertIn("V4", proc.stdout)
        proc = self.lint(spec=LINT_SPEC + "- [ ] T3 c (V1-V3)\n")
        self.assert_fires("L2", proc)
        proc = self.lint(spec=LINT_SPEC + "- [ ] T3 c (`V9`)\n")
        self.assert_silent("L2", proc)

    def test_l3_verify_id_cited_by_no_row(self):
        proc = self.lint(edit=[("```\n\n## Todo", "V3: true\n```\n\n## Todo")])
        self.assert_fires("L3", proc)
        self.assertIn("V3", proc.stdout)

    def test_l4_count_claims(self):
        proc = self.lint(edit=[("## Scope\n", "## Scope\nPlan with all 4 tasks.\n")])
        self.assert_fires("L4", proc)
        for text in ("all 3 tasks", "two tasks", "all two V checks", "all 2 boxes"):
            with self.subTest(text=text):
                proc = self.lint(edit=[("## Scope\n", f"## Scope\nSee {text}.\n")])
                self.assert_silent("L4", proc)
        proc = self.lint(edit=[("## Scope\n", "## Scope\nSee 3 Todo boxes.\n")])
        self.assert_fires("L4", proc)

    def test_l5_owned_path_missing_from_scope(self):
        proc = self.lint(
            edit=[
                ("| Create `src/b.txt` |", "| Create `src/b.txt`; Modify `src/c.txt` |")
            ]
        )
        self.assert_fires("L5", proc)
        self.assertIn("src/c.txt", proc.stdout)
        braces = [("`src/a.txt`, `src/b.txt`", "`src/{a,b}.txt`")]
        self.assert_silent("L5", self.lint(edit=braces))
        names = [("`src/a.txt`, `src/b.txt`", "a.txt and b.txt")]
        self.assert_silent("L5", self.lint(edit=names))

    def test_l6_verify_row_differs_from_template(self):
        proc = self.lint(
            edit=[
                (
                    "run verify_plan.py | low",
                    "run verify_plan.py | medium",
                )
            ]
        )
        self.assert_fires("L6", proc)
        proc = self.lint(edit=[("| T1, T2 | C |", "| T1 | C |")])
        self.assert_fires("L6", proc)
        proc = self.lint(edit=[("| T1, T2 | C |", "| T1, T2 | B |")])
        self.assert_fires("L6", proc)
        proc = self.lint(edit=[("exits 0 or 1", "exits 0")])
        self.assert_fires("L6", proc)

    def test_l7_overlapping_plan_not_in_prerequisites(self):
        bar = LINT_SPEC.replace("plan-foo", "plan-bar")
        (self.tasks / "plan-bar.md").write_text(LINT_PLAN.replace("plan-foo", "plan-bar"))
        (self.tasks / "plan-bar.spec.md").write_text(bar)
        self.assert_fires("L7", self.lint())
        named = [("open plans: none", "open plans: plan-bar")]
        self.assert_silent("L7", self.lint(edit=named))
        near = [("open plans: none", "open plans: plan-bar-2")]
        self.assert_fires("L7", self.lint(edit=near))
        glob = bar.replace("`src/a.txt`", "`src/*.txt`").replace(
            "`src/b.txt`", "`src/*.txt`"
        )
        glob = glob.replace("test -f src/a.txt", "true").replace(
            "test -f src/b.txt", "true"
        )
        (self.tasks / "plan-bar.spec.md").write_text(glob)
        self.assert_silent("L7", self.lint())

    def test_l7_ignores_completed_unarchived_plan(self):
        ticked = "- [x] T1 a written (V1)\n- [x] T2 b written (V2)\n"
        open_box = "- [ ] T1 a written (V1)\n- [x] T2 b written (V2)\n"
        manual = "- [ ] Manual: spot check (person)\n"
        other = LINT_SPEC.replace("plan-foo", "plan-bar")
        head = other[: other.index("- [ ] T1 a written")]
        (self.tasks / "plan-bar.md").write_text(
            LINT_PLAN.replace("plan-foo", "plan-bar")
        )
        for boxes, done in (
            (ticked, True),
            (ticked + manual, True),
            (manual.replace("[ ]", "[x]"), True),
            (open_box, False),
            (manual, False),
            ("", False),
        ):
            with self.subTest(boxes=boxes):
                (self.tasks / "plan-bar.spec.md").write_text(head + boxes)
                check = self.assert_silent if done else self.assert_fires
                check("L7", self.lint())

    def test_l8_fragile_verify_commands(self):
        for old, new in (
            ("test -f src/a.txt", "python3 -m unittest | grep 'Ran 3 tests'"),
            ("test -f src/a.txt", "python3 -m unittest -k foo"),
            ("test -f src/a.txt", "uvx ruff check"),
        ):
            with self.subTest(new=new):
                proc = self.lint(edit=[(f"V1: {old}", f"V1: {new}")])
                self.assert_fires("L8", proc)
        proc = self.lint(edit=[("V1: test -f src/a.txt", "V1: uvx ruff@0.8.4 check")])
        self.assert_silent("L8", proc)

    def test_l9_check_needs_path_of_task_not_depended_on(self):
        proc = self.lint(edit=[("| T1 | B |", "| - | B |")])
        self.assert_fires("L9", proc)
        self.assertIn("T2 checks a path T1 creates", proc.stdout)

    def test_l10_open_question_shapes(self):
        late = [
            (
                "- **Q2:** Name of b? Default: b.\n",
                "- **Q2:** Name of b? Default: b.\n- Gate Q3: late?\n",
            )
        ]
        self.assert_fires("L10", self.lint(edit=late))
        bare = [("Name of b? Default: b.", "Name of b?")]
        self.assert_fires("L10", self.lint(edit=bare))

    def test_l11_terms_line_is_optional(self):
        proc = self.lint(spec=LINT_SPEC.replace("Terms: none\n", ""))
        self.assert_silent("L11", proc)
        self.assertEqual(proc.returncode, 0, proc.stdout)

    def test_l12_plan_over_500_words(self):
        words = "word " * 501
        proc = self.lint(plan=LINT_PLAN + "\n" + words + "\n")
        self.assert_fires("L12", proc)
        fenced = LINT_PLAN + "\n```mermaid\n" + words + "\n```\n"
        self.assert_silent("L12", self.lint(plan=fenced))
        self.assert_silent("L12", self.lint(plan=LINT_PLAN))

    def test_l13_plan_shape(self):
        table = LINT_SPEC[LINT_SPEC.index("## Task Table") : LINT_SPEC.index("## Todo")]
        proc = self.lint(plan=LINT_PLAN + "\n" + table)
        self.assert_fires("L13", proc)
        self.assertIn("go in the spec", proc.stdout)
        proc = self.lint(edit=[("- T2 Write b from a\n", "")])
        self.assert_fires("L13", proc)
        self.assertIn("T2 has no line in the plan's Steps", proc.stdout)
        proc = self.lint(edit=[("- V2 b and a exist\n", "")])
        self.assert_fires("L13", proc)
        self.assertIn("V2 has no line in the plan's Tests", proc.stdout)
        swapped = LINT_PLAN.replace("## Approach", "## Tmp").replace(
            "## Steps", "## Approach"
        ).replace("## Tmp", "## Steps")
        self.assert_fires("L13", self.lint(plan=swapped))
        self.assert_silent("L13", self.lint(plan=LINT_PLAN))

    def test_l14_owned_path_existence(self):
        for verb in ("Modify", "Delete"):
            with self.subTest(verb=verb):
                edit = [("Create `src/b.txt`", f"{verb} `src/b.txt`")]
                proc = self.lint(edit=edit)
                self.assert_fires("L14", proc)
                self.assertIn(f"T2 {verb} path does not exist: src/b.txt", proc.stdout)
        earlier = [("Create `src/b.txt`", "Modify `src/a.txt`")]
        self.assert_silent("L14", self.lint(edit=earlier))
        same_group = [*earlier, ("| T1 | B |", "| T1 | A |")]
        self.assert_fires("L14", self.lint(edit=same_group))
        twice = [("Create `src/b.txt`", "Create `src/a.txt`")]
        self.assert_fires("L14", self.lint(edit=twice))
        (self.root / "src").mkdir()
        (self.root / "src" / "a.txt").write_text("a\n")
        proc = self.lint()
        self.assert_fires("L14", proc)
        self.assertIn("T1 Create path already exists: src/a.txt", proc.stdout)
        self.assert_silent("L14", self.lint(spec=LINT_SPEC + BASELINE))

    def test_l15_group_safety(self):
        overlap = [
            ("Create `src/b.txt`", "Modify `src/a.txt`"),
            ("| T1 | B |", "| - | A |"),
        ]
        proc = self.lint(edit=overlap)
        self.assert_fires("L15", proc)
        self.assertIn("overlapping owns on src/a.txt (T1, T2)", proc.stdout)
        intra = self.lint(edit=[("| T1 | B |", "| T1 | A |")])
        self.assert_fires("L15", intra)
        forward = self.lint(edit=[("| - | A | V1 |", "| T2 | A | V1 |")])
        self.assert_fires("L15", forward)
        self.assertIn("T1 (group A) depends on T2", forward.stdout)
        self.assert_silent("L15", self.lint())

    def test_l16_scope_line_ranges(self):
        (self.root / "lib.py").write_text("x\n" * 10)

        def scope(cite):
            return LINT_SPEC.replace("## Scope\n", f"## Scope\nSee `{cite}`.\n")

        for cite in ("lib.py:11", "lib.py:5-11", "lib.py:10-5", "lib.py:0-3"):
            with self.subTest(cite=cite):
                self.assert_fires("L16", self.lint(spec=scope(cite)))
                self.assert_silent("L16", self.lint(spec=scope(cite) + BASELINE))
        for cite in ("lib.py:10", "lib.py:1-10", "gone.py:99"):
            with self.subTest(cite=cite):
                self.assert_silent("L16", self.lint(spec=scope(cite)))

    def test_l17_rich_reference_paths(self):
        (self.root / "docs" / "ref.md").write_text("x\n")

        def spec(text):
            return LINT_SPEC.replace("## Todo", f"{text}\n\n## Todo")

        for text in (
            "Rich reference: `src/gone.py:10-20`",
            "### Rich references\n- `src/gone.py`",
        ):
            with self.subTest(text=text):
                proc = self.lint(spec=spec(text))
                self.assert_fires("L17", proc)
                self.assertIn("does not exist: src/gone.py\n", proc.stdout)
                self.assert_fires("L17", self.lint(spec=spec(text) + BASELINE))
        for text in (
            "Rich references: `docs/ref.md:1`, `src/a.txt`, `c.both`, `none`",
            "Rich references: `https://x.io/a.md`, `src/<name>.py`, `src/*.py`",
            "### Rich references\n- `docs/ref.md`\n## Next\n- `src/gone.py`",
        ):
            with self.subTest(text=text):
                self.assert_silent("L17", self.lint(spec=spec(text)))

    def test_legacy_plan_gets_no_l12_or_l13(self):
        table = LINT_SPEC[LINT_SPEC.index("## Task Table") : LINT_SPEC.index("## Todo")]
        plan = "# Plan: foo\n\nStatus: draft\n\n" + table + "word " * 600 + "\n"
        proc = self.lint(plan=plan, spec=LINT_SPEC.replace(table, ""))
        self.assertNotIn("lint L12:", proc.stdout)
        self.assertNotIn("lint L13:", proc.stdout)


ONE_FILE = (
    LINT_PLAN.replace("\nSpec: [plan-foo.spec.md](plan-foo.spec.md)\n", "\n")
    + LINT_SPEC.replace("# Spec: foo\n\nPlan: [plan-foo.md](plan-foo.md)\n", "# Spec\n\n")
    .replace("; Modify `docs/tasks/plan-foo.spec.md`", "")
)


class LintOneFile(unittest.TestCase):
    setUp = Lint.setUp
    assert_fires = Lint.assert_fires
    assert_silent = Lint.assert_silent

    def lint(self, text=ONE_FILE):
        self.plan.write_text(text)
        return subprocess.run(  # noqa: S603 - fixed local script
            [sys.executable, "-I", str(SCRIPT), "--lint", "docs/tasks/plan-foo.md"],
            cwd=self.root,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_one_file_plan_lints_clean(self):
        proc = self.lint()
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertEqual(proc.stdout.strip(), "lint: clean")
        self.assertFalse(self.spec.exists())

    def test_one_file_l12_counts_only_the_plan_part(self):
        words = "word " * 501 + "\n"
        below = ONE_FILE.replace("## Todo", words + "\n## Todo")
        self.assert_silent("L12", self.lint(below))
        above = ONE_FILE.replace("\n# Spec\n", "\n" + words + "\n# Spec\n")
        self.assert_fires("L12", self.lint(above))

    def test_one_file_l6_owns_one_path(self):
        two = ONE_FILE.replace(
            "Modify `docs/tasks/plan-foo.md` |",
            "Modify `docs/tasks/plan-foo.md`; Modify `docs/tasks/plan-foo.spec.md` |",
        )
        self.assert_fires("L6", self.lint(two))

    def test_one_file_without_spec_line(self):
        proc = self.lint(ONE_FILE.replace("\n# Spec\n", "\n"))
        self.assert_fires("L13", proc)
        self.assertIn("go in the spec", proc.stdout)


if __name__ == "__main__":
    unittest.main()
