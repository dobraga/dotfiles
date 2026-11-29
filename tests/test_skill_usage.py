import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[1] / ".claude" / "hooks" / "skill_usage.py"
sys.path.insert(0, str(SCRIPT.parent))
import skill_usage as su


def ago(days: float) -> str:
    return su.iso(datetime.now(UTC) - timedelta(days=days))


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.sdir = Path(self.tmp.name)
        for n in ("alpha", "beta", "gamma", "revu"):
            (self.sdir / n).mkdir()
            (self.sdir / n / "SKILL.md").write_text("x")
        (self.sdir / ".hidden").mkdir()
        (self.sdir / ".hidden" / "SKILL.md").write_text("x")
        (self.sdir / "synced" / "s1").mkdir(parents=True)
        (self.sdir / "synced" / "SKILL.md").write_text("x")
        (self.sdir / "nodoc").mkdir()
        p = mock.patch.dict(os.environ, {"SKILLS_DIR": str(self.sdir)})
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(self.tmp.cleanup)
        for k in ("SKILL_STALE_DAYS", "SKILL_ARCHIVE_DAYS"):
            os.environ.pop(k, None)

    def usage(self):
        return json.loads((self.sdir / ".usage.json").read_text())

    def write_usage(self, data):
        (self.sdir / ".usage.json").write_text(json.dumps(data))

    def record(self, payload):
        with mock.patch("sys.stdin", io.StringIO(json.dumps(payload))):
            return su.main(["record"])

    def run_cmd(self, *argv):
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = su.main(list(argv))
        return rc, buf.getvalue()


class RecordTests(Base):
    def test_posttooluse_payload(self):
        self.record({"tool_name": "Skill", "tool_input": {"skill": "alpha"}})
        self.record({"tool_name": "Skill", "tool_input": {"skill": "alpha"}})
        e = self.usage()["alpha"]
        self.assertEqual(e["uses"], 2)
        self.assertTrue(e["last_used"] and e["first_seen"])

    def test_prompt_payload(self):
        self.record({"prompt": "/beta do things now"})
        self.record({"prompt": "  /beta"})
        self.assertEqual(self.usage()["beta"]["uses"], 2)

    def test_unknown_plugin_builtin_ignored(self):
        for p in (
            {"tool_name": "Skill", "tool_input": {"skill": "claude-mem:do"}},
            {"tool_name": "Skill", "tool_input": {"skill": "nope"}},
            {"prompt": "/clear"},
            {"prompt": "/model opus"},
            {"prompt": "hello /alpha"},
            {"prompt": "/nodoc"},
            {"prompt": "/../alpha"},
            {"prompt": "/"},
        ):
            self.assertEqual(self.record(p), 0)
        self.assertFalse((self.sdir / ".usage.json").exists())

    def test_fail_open(self):
        with mock.patch("sys.stdin", io.StringIO("not json")):
            self.assertEqual(su.main(["record"]), 0)
        with mock.patch("sys.stdin", io.StringIO("[]")):
            self.assertEqual(su.main(["record"]), 0)
        with mock.patch.dict(os.environ, {"SKILLS_DIR": "/nonexistent/x"}):
            self.assertEqual(
                self.record({"tool_name": "Skill", "tool_input": {"skill": "alpha"}}), 0
            )

    def test_corrupt_usage_file_recovers(self):
        (self.sdir / ".usage.json").write_text("{broken")
        self.record({"prompt": "/alpha"})
        self.assertEqual(self.usage()["alpha"]["uses"], 1)

    def test_subprocess_exit_zero_on_garbage(self):
        r = subprocess.run(
            [sys.executable, str(SCRIPT), "record"],
            input="garbage",
            capture_output=True,
            text=True,
            check=False,
            env={**os.environ},
        )
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout + r.stderr, "")

    def test_script_executable(self):
        self.assertTrue(os.access(SCRIPT, os.X_OK))


class LifecycleTests(Base):
    def states(self):
        return {r["name"]: r["state"] for r in su.classify(self.sdir)}

    def test_skips_dot_dirs_synced_and_no_skill_md(self):
        self.assertEqual(su.installed(self.sdir), ["alpha", "beta", "gamma", "revu"])

    def test_never_used_grace_and_first_seen(self):
        s = self.states()
        self.assertEqual(s["alpha"], "active")
        self.assertIn("first_seen", self.usage()["alpha"])
        self.assertEqual(self.usage()["alpha"]["uses"], 0)

    def test_stale_and_archive_math(self):
        self.write_usage(
            {
                "alpha": {"uses": 1, "last_used": ago(13), "first_seen": ago(90)},
                "beta": {"uses": 1, "last_used": ago(15), "first_seen": ago(90)},
                "gamma": {"uses": 1, "last_used": ago(31), "first_seen": ago(90)},
            }
        )
        s = self.states()
        self.assertEqual(
            (s["alpha"], s["beta"], s["gamma"]), ("active", "stale", "archive")
        )

    def test_never_used_ages_from_first_seen(self):
        self.write_usage({"alpha": {"uses": 0, "first_seen": ago(31)}})
        self.assertEqual(self.states()["alpha"], "archive")

    def test_env_thresholds(self):
        self.write_usage(
            {"alpha": {"uses": 1, "last_used": ago(3), "first_seen": ago(3)}}
        )
        with mock.patch.dict(
            os.environ, {"SKILL_STALE_DAYS": "1", "SKILL_ARCHIVE_DAYS": "2"}
        ):
            self.assertEqual(self.states()["alpha"], "archive")

    def test_pins_file_and_defaults(self):
        self.write_usage({"revu": {"uses": 0, "first_seen": ago(99)}})
        self.assertEqual(self.states()["revu"], "pinned")  # default list
        (self.sdir / ".pinned").write_text("# c\nalpha\n")
        self.write_usage(
            {
                "alpha": {"uses": 0, "first_seen": ago(99)},
                "revu": {"uses": 0, "first_seen": ago(99)},
            }
        )
        s = self.states()
        self.assertEqual((s["alpha"], s["revu"]), ("pinned", "archive"))

    def test_repo_pinned_file(self):
        pinned = (SCRIPT.parents[2] / "skills" / ".pinned").read_text().split()
        for n in su.DEFAULT_PINS:
            self.assertIn(n, pinned)


class PruneTests(Base):
    def setUp(self):
        super().setUp()
        self.write_usage(
            {
                "alpha": {"uses": 1, "last_used": ago(40), "first_seen": ago(90)},
                "beta": {"uses": 1, "last_used": ago(40), "first_seen": ago(90)},
                "gamma": {"uses": 1, "last_used": ago(1), "first_seen": ago(90)},
                "revu": {"uses": 0, "first_seen": ago(99)},
            }
        )

    def test_dry_run_moves_nothing(self):
        rc, out = self.run_cmd("prune")
        self.assertEqual(rc, 0)
        self.assertIn("alpha", out)
        self.assertIn("beta", out)
        self.assertNotIn("gamma", out)
        self.assertNotIn("revu", out)
        self.assertTrue((self.sdir / "alpha" / "SKILL.md").exists())
        self.assertFalse((self.sdir / ".trash").exists())

    def test_apply_named_moves_to_trash_with_restore(self):
        _rc, out = self.run_cmd("prune", "--apply", "alpha")
        self.assertFalse((self.sdir / "alpha").exists())
        self.assertTrue((self.sdir / "beta" / "SKILL.md").exists())
        moved = list((self.sdir / ".trash").glob("*/alpha/SKILL.md"))
        self.assertEqual(len(moved), 1)
        ts = moved[0].parents[1].name
        self.assertRegex(ts, r"^\d{8}T\d{6}Z$")
        self.assertIn(f"mv {self.sdir}/.trash/{ts}/alpha {self.sdir}/alpha", out)
        self.assertNotIn("alpha", self.usage())

    def test_apply_all_candidates(self):
        self.run_cmd("prune", "--apply")
        self.assertFalse((self.sdir / "alpha").exists())
        self.assertFalse((self.sdir / "beta").exists())
        self.assertTrue((self.sdir / "gamma").exists())
        self.assertTrue((self.sdir / "revu").exists())

    def test_apply_refuses_pinned_and_active(self):
        _, out = self.run_cmd("prune", "--apply", "revu", "gamma", "ghost")
        self.assertEqual(out.count("skip"), 3)
        self.assertTrue((self.sdir / "revu").exists())
        self.assertTrue((self.sdir / "gamma").exists())
        self.assertFalse((self.sdir / ".trash").exists())


class ReportTests(Base):
    def test_report_output(self):
        self.write_usage(
            {"alpha": {"uses": 3, "last_used": ago(20), "first_seen": ago(50)}}
        )
        rc, out = self.run_cmd("report")
        self.assertEqual(rc, 0)
        self.assertIn("alpha", out)
        self.assertIn("stale: alpha", out)
        self.assertIn("archive-due: -", out)


if __name__ == "__main__":
    unittest.main()
