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

    def test_legacy_plan_without_verify_block(self):
        self.write_plan()
        self.plan.write_text(self.plan.read_text().replace("```verify", "```text"))
        self.baseline()
        proc = self.run_script()
        self.assertEqual(proc.returncode, 2, proc.stdout)
        self.assertIn("legacy plan", proc.stdout)


if __name__ == "__main__":
    unittest.main()
