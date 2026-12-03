from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

SCRIPT = (
    Path(__file__).resolve().parents[1] / "skills" / "plan-tasks" / "archive_plan.py"
)


class ArchivePlan(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.tasks = self.root / "docs" / "tasks"
        self.tasks.mkdir(parents=True)
        self.months = set()

    def write(self, name: str, text: str) -> Path:
        path = self.tasks / name
        path.write_text(text)
        return path

    def run_script(
        self, args: tuple[str, ...] | None = None
    ) -> subprocess.CompletedProcess[str]:
        # args=None runs with the default plan path; an empty tuple runs with no path argument.
        if args is None:
            args = ("docs/tasks/plan-foo.md",)
        self.months = {date.today().strftime("%Y-%m")}
        proc = subprocess.run(  # noqa: S603 - fixed local script
            [sys.executable, "-I", str(SCRIPT), *args],
            cwd=self.root,
            capture_output=True,
            text=True,
            check=False,
        )
        self.months.add(date.today().strftime("%Y-%m"))
        return proc

    def archived(self) -> list[str]:
        archive = self.tasks / "archive"
        if not archive.is_dir():
            return []
        return sorted(p.name for p in archive.iterdir())

    def test_archives_plan_and_spec(self) -> None:
        self.write("plan-foo.md", "# Plan\n- [x] done\n")
        self.write("plan-foo.spec.md", "# Spec\n")
        proc = self.run_script()
        self.assertEqual(proc.returncode, 0)
        self.assertIn(
            self.archived(),
            [sorted([f"{m}-foo.md", f"{m}-foo.spec.md"]) for m in self.months],
        )
        self.assertFalse((self.tasks / "plan-foo.md").exists())
        self.assertFalse((self.tasks / "plan-foo.spec.md").exists())
        lines = proc.stdout.splitlines()
        self.assertEqual(len(lines), 2)
        for line in lines:
            self.assertTrue(line.startswith("archived: "), line)

    def test_open_box_in_plan_blocks(self) -> None:
        plan = self.write("plan-foo.md", "# Plan\n\n- [ ] todo\n")
        spec = self.write("plan-foo.spec.md", "# Spec\n")
        proc = self.run_script()
        self.assertEqual(proc.returncode, 1)
        self.assertEqual(
            proc.stdout.splitlines(),
            [f"blocked: {plan.resolve()}:3: - [ ] todo"],
        )
        self.assertTrue(plan.exists())
        self.assertTrue(spec.exists())
        self.assertFalse((self.tasks / "archive").exists())

    def test_open_box_in_spec_blocks(self) -> None:
        plan = self.write("plan-foo.md", "# Plan\n")
        spec = self.write("plan-foo.spec.md", "# Spec\n  * [ ] later\n")
        proc = self.run_script()
        self.assertEqual(proc.returncode, 1)
        lines = proc.stdout.splitlines()
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].startswith(f"blocked: {spec.resolve()}:2: "), lines[0])
        self.assertTrue(lines[0].endswith(":2: * [ ] later"), lines[0])
        self.assertTrue(plan.exists())
        self.assertTrue(spec.exists())

    def test_plan_without_spec(self) -> None:
        self.write("plan-foo.md", "# Plan\n")
        proc = self.run_script()
        self.assertEqual(proc.returncode, 0)
        self.assertIn(
            self.archived(),
            [[f"{m}-foo.md"] for m in self.months],
        )

    def test_box_inside_fence_ignored(self) -> None:
        self.write("plan-foo.md", "# Plan\n```\n- [ ] in fence\n```\n")
        self.write("plan-foo.spec.md", "# Spec\n")
        proc = self.run_script()
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(len(self.archived()), 2)

    def test_box_after_fence_blocks(self) -> None:
        plan = self.write(
            "plan-foo.md", "# Plan\n```\n- [ ] in fence\n```\n- [ ] after\n"
        )
        spec = self.write("plan-foo.spec.md", "# Spec\n")
        proc = self.run_script()
        self.assertEqual(proc.returncode, 1)
        self.assertEqual(
            proc.stdout.splitlines(),
            [f"blocked: {plan.resolve()}:5: - [ ] after"],
        )
        self.assertTrue(plan.exists())
        self.assertTrue(spec.exists())

    def test_target_exists_moves_nothing(self) -> None:
        plan = self.write("plan-foo.md", "# Plan\n")
        spec = self.write("plan-foo.spec.md", "# Spec\n")
        this_month = date.today()
        next_month = (this_month.replace(day=1) + timedelta(days=32)).strftime("%Y-%m")
        archive = self.tasks / "archive"
        archive.mkdir()
        for m in {this_month.strftime("%Y-%m"), next_month}:
            (archive / f"{m}-foo.spec.md").write_text("old\n")
        proc = self.run_script()
        self.assertEqual(proc.returncode, 2)
        self.assertTrue(proc.stdout.startswith("error: target exists: "), proc.stdout)
        self.assertTrue(plan.exists())
        self.assertTrue(spec.exists())

    def test_bad_input(self) -> None:
        cases = [
            ((), "usage:"),
            (("docs/tasks/plan-foo.spec.md",), "error: pass"),
            (("docs/tasks/notes.md",), "error: pass"),
            (("docs/tasks/plan-foo.txt",), "error: pass"),
        ]
        for name in ("plan-foo.spec.md", "notes.md", "plan-foo.txt"):
            self.write(name, "")
        before = sorted(p.name for p in self.tasks.iterdir())
        for args, expected in cases:
            with self.subTest(args=args):
                proc = self.run_script(args)
                self.assertEqual(proc.returncode, 2)
                self.assertIn(expected, proc.stdout)
                self.assertEqual(sorted(p.name for p in self.tasks.iterdir()), before)

    def test_missing_plan_current_behaviour(self) -> None:
        """Pins plan Open question 1: a missing plan exits 0 with no output."""
        proc = self.run_script()
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(proc.stdout, "")
        archive = self.tasks / "archive"
        self.assertTrue(archive.is_dir())
        self.assertEqual(list(archive.iterdir()), [])

    def test_orphan_spec_current_behaviour(self) -> None:
        """Pins plan Open question 1: a spec whose plan is gone is archived alone."""
        self.write("plan-foo.spec.md", "# Spec\n")
        proc = self.run_script()
        self.assertEqual(proc.returncode, 0)
        self.assertIn(
            self.archived(),
            [[f"{m}-foo.spec.md"] for m in self.months],
        )


if __name__ == "__main__":
    unittest.main()
