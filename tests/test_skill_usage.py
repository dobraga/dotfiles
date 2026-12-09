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
        for n in ("alpha", "beta", "gamma", "browser-use"):
            (self.sdir / n).mkdir()
            (self.sdir / n / "SKILL.md").write_text("x")
        (self.sdir / ".hidden").mkdir()
        (self.sdir / ".hidden" / "SKILL.md").write_text("x")
        (self.sdir / "synced" / "s1").mkdir(parents=True)
        (self.sdir / "synced" / "SKILL.md").write_text("x")
        (self.sdir / "nodoc").mkdir()
        self.tasks = self.sdir.parent / (self.sdir.name + "-tasks.json")
        self.addCleanup(lambda: self.tasks.unlink(missing_ok=True))
        p = mock.patch.dict(
            os.environ,
            {"SKILLS_DIR": str(self.sdir), "SKILL_PROTECT_FILES": str(self.tasks)},
        )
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

    def run_json(self, *argv):
        rc, out = self.run_cmd(*argv, "--json")
        return rc, json.loads(out)

    def log(self):
        f = self.sdir / ".maintenance.log"
        if not f.exists():
            return []
        return [json.loads(ln) for ln in f.read_text().splitlines()]

    def write_tasks(self, *tasks, folder="@*"):
        self.tasks.write_text(json.dumps({"folders": {folder: list(tasks)}}))


class ReportTriggerTests(Base):
    def test_trigger_score_in_report_json_and_text(self):
        (self.sdir / ".evals.json").write_text(
            json.dumps({"alpha": {"precision": 1.0, "recall": 0.5, "cases": 4, "commit": "abc1234"}})
        )
        _, data = self.run_json("report", "--evals")
        rows = {r["name"]: r for r in data["skills"]}
        self.assertEqual(rows["alpha"]["trigger"]["recall"], 0.5)
        self.assertIsNone(rows["beta"]["trigger"])
        _, out = self.run_cmd("report", "--evals")
        self.assertIn("p1.00/r0.50@abc1234", out)
        _, plain = self.run_json("report")
        self.assertNotIn("trigger", plain["skills"][0])


class AgentRecordTests(Base):
    def agent_usage(self):
        return json.loads((self.sdir / ".agent-usage.json").read_text())

    def test_agent_call_counted_separately(self):
        self.record({"tool_name": "Agent", "tool_input": {"subagent_type": "qa-roaster"}})
        self.record({"tool_name": "Agent", "tool_input": {"subagent_type": "qa-roaster"}})
        self.assertEqual(self.agent_usage()["qa-roaster"]["uses"], 2)
        self.assertFalse((self.sdir / ".usage.json").exists())

    def test_agent_bad_input_ignored(self):
        self.record({"tool_name": "Agent", "tool_input": {"subagent_type": "../x"}})
        self.record({"tool_name": "Agent", "tool_input": {"prompt": "no type"}})
        self.record({"tool_name": "Agent", "tool_input": "str"})
        self.assertFalse((self.sdir / ".agent-usage.json").exists())

    def test_agent_routes_counted(self):
        self.record(
            {
                "tool_name": "Agent",
                "tool_input": {
                    "subagent_type": "Explore",
                    "model": "haiku",
                    "effort": "low",
                },
            }
        )
        self.record({"tool_name": "Agent", "tool_input": {"subagent_type": "Explore"}})
        e = self.agent_usage()["Explore"]
        self.assertEqual(e["routes"], {"haiku/low": 1, "inherit/inherit": 1})
        self.assertEqual(e["uses"], 2)

    def test_agent_routes_bad_value(self):
        self.record(
            {
                "tool_name": "Agent",
                "tool_input": {"subagent_type": "Explore", "model": "../x"},
            }
        )
        self.record(
            {
                "tool_name": "Agent",
                "tool_input": {"subagent_type": "Explore", "model": "", "effort": 5},
            }
        )
        e = self.agent_usage()["Explore"]
        self.assertEqual(e["routes"], {"other/inherit": 1, "inherit/other": 1})
        self.assertEqual(e["uses"], 2)

    def test_agent_routes_legacy_entry(self):
        (self.sdir / ".agent-usage.json").write_text(
            json.dumps(
                {"Explore": {"uses": 4, "last_used": ago(1), "first_seen": ago(9)}}
            )
        )
        self.record(
            {
                "tool_name": "Agent",
                "tool_input": {"subagent_type": "Explore", "model": "sonnet"},
            }
        )
        e = self.agent_usage()["Explore"]
        self.assertEqual(e["routes"], {"sonnet/inherit": 1})
        self.assertEqual(e["uses"], 5)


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


class AgyRecordTests(Base):
    def agy(self, payload, flag=False):
        buf = io.StringIO()
        argv = ["record", "--agy"] if flag else ["record"]
        with (
            mock.patch("sys.stdin", io.StringIO(json.dumps(payload))),
            redirect_stdout(buf),
        ):
            rc = su.main(argv)
        self.assertEqual(rc, 0)
        self.assertEqual(buf.getvalue().strip(), "{}")

    def post(self, path, key="Path", tool="read_file", **extra):
        return {
            "conversationId": "c1",
            "hookEventName": "PostToolUse",
            "cwd": str(self.sdir.parent),
            "error": "",
            "stepIdx": 2,
            "toolCall": {"name": tool, "args": {key: path}, "id": "call_1"},
            **extra,
        }

    def pre(self, text, num=0, **extra):
        return {
            "conversationId": "c1",
            "hookEventName": "PreInvocation",
            "invocationNum": num,
            "lastUserInput": text,
            **extra,
        }

    def uses(self, name):
        f = self.sdir / ".usage.json"
        return (
            json.loads(f.read_text()).get(name, {}).get("uses", 0) if f.exists() else 0
        )

    def test_read_file_plain_path(self):
        self.agy(self.post(str(self.sdir / "alpha" / "SKILL.md")))
        self.assertEqual(self.uses("alpha"), 1)

    def test_view_file_absolute_path_and_flag(self):
        p = self.post(str(self.sdir / "beta" / "SKILL.md"), "AbsolutePath", "view_file")
        self.agy(p, flag=True)
        self.assertEqual(self.uses("beta"), 1)

    def test_json_quoted_value(self):
        q = json.dumps(str(self.sdir / "gamma" / "SKILL.md"))
        self.agy(self.post(q))
        self.assertEqual(self.uses("gamma"), 1)

    def test_relative_path_resolved_against_cwd(self):
        rel = f"{self.sdir.name}/alpha/SKILL.md"
        self.agy(self.post(rel))
        self.assertEqual(self.uses("alpha"), 1)

    def test_symlinked_skills_dir(self):
        link = self.sdir.parent / (self.sdir.name + "-link")
        link.symlink_to(self.sdir)
        self.addCleanup(link.unlink)
        self.agy(self.post(str(link / "alpha" / "SKILL.md")))
        self.assertEqual(self.uses("alpha"), 1)

    def test_ignored_reads(self):
        other = self.sdir.parent / "other-skills"
        (other / "alpha").mkdir(parents=True, exist_ok=True)
        (other / "alpha" / "SKILL.md").write_text("x")
        self.addCleanup(lambda: __import__("shutil").rmtree(other))
        cases = [
            self.post(str(other / "alpha" / "SKILL.md")),  # builtin/project-local
            self.post(str(self.sdir / "alpha" / "REFERENCE.md")),
            self.post(str(self.sdir / "ghost" / "SKILL.md")),
            self.post(str(self.sdir / "alpha" / "x" / "SKILL.md")),
            self.post(str(self.sdir / "alpha" / "SKILL.md"), tool="run_command"),
            self.post(
                str(self.sdir / "alpha" / "SKILL.md"), error="file does not exist"
            ),
            self.post("skills/alpha/SKILL.md", cwd=""),
            self.post(""),
            {**self.post("x"), "toolCall": "bad"},
            {**self.post("x"), "toolCall": {"name": "read_file", "args": "bad"}},
            {
                **self.post(str(self.sdir / "alpha" / "SKILL.md")),
                "hookEventName": "PreToolUse",
            },
        ]
        for c in cases:
            self.agy(c)
        self.assertFalse((self.sdir / ".usage.json").exists())

    def test_paged_reads_deduped_per_conversation(self):
        path = str(self.sdir / "alpha" / "SKILL.md")
        self.agy(self.post(path))
        self.agy(self.post(path))
        self.assertEqual(self.uses("alpha"), 1)
        self.agy(self.post(path, conversationId="c2"))
        self.assertEqual(self.uses("alpha"), 2)

    def test_typed_name_each_turn(self):
        self.agy(self.pre("/alpha do it"))
        self.agy(self.pre("/alpha again"))
        self.assertEqual(self.uses("alpha"), 2)

    def test_typed_name_hc_wrapper(self):
        self.agy(self.pre('<hc from="t14d">/beta reply OK only</hc>'))
        self.assertEqual(self.uses("beta"), 1)

    def test_typed_name_ignored(self):
        for p in (
            self.pre("/alpha", num=1),
            self.pre("/ghost"),
            self.pre("/clear"),
            self.pre("/nodoc"),
            self.pre("/../alpha"),
            self.pre("hello /alpha"),
            self.pre('<hc from="x">hello /alpha</hc>'),
            self.pre(None),
            self.pre("/alpha", hookEventName="PostInvocation"),
            self.pre("/alpha", hookEventName="SessionStart"),
            {**self.pre("/alpha"), "invocationNum": "0"},
        ):
            self.agy(p)
        self.assertFalse((self.sdir / ".usage.json").exists())

    def test_fail_open_prints_only_empty_object(self):
        for raw in ("not json", "[]", ""):
            buf = io.StringIO()
            with mock.patch("sys.stdin", io.StringIO(raw)), redirect_stdout(buf):
                self.assertEqual(su.main(["record", "--agy"]), 0)
            self.assertEqual(buf.getvalue().strip(), "{}")
        with mock.patch.dict(os.environ, {"SKILLS_DIR": "/nonexistent/x"}):
            self.agy(self.post("/nonexistent/x/alpha/SKILL.md"))

    def test_claude_mode_prints_nothing(self):
        buf = io.StringIO()
        payload = {"tool_name": "Skill", "tool_input": {"skill": "alpha"}}
        with (
            mock.patch("sys.stdin", io.StringIO(json.dumps(payload))),
            redirect_stdout(buf),
        ):
            su.main(["record"])
        self.assertEqual(buf.getvalue(), "")
        self.assertEqual(self.uses("alpha"), 1)

    def test_subprocess_smoke(self):
        payload = self.post(
            str(self.sdir / "alpha" / "SKILL.md"), "AbsolutePath", "view_file"
        )
        r = subprocess.run(
            [sys.executable, str(SCRIPT), "record", "--agy"],
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            check=False,
            env={**os.environ},
        )
        self.assertEqual((r.returncode, r.stdout.strip(), r.stderr), (0, "{}", ""))
        self.assertEqual(self.uses("alpha"), 1)


class LifecycleTests(Base):
    def states(self):
        return {r["name"]: r["state"] for r in su.classify(self.sdir)}

    def test_skips_dot_dirs_synced_and_no_skill_md(self):
        self.assertEqual(su.installed(self.sdir), ["alpha", "beta", "browser-use", "gamma"])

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
        self.write_usage({"browser-use": {"uses": 0, "first_seen": ago(99)}})
        self.assertEqual(self.states()["browser-use"], "pinned")  # default list
        (self.sdir / ".pinned").write_text("# c\nalpha\n")
        self.write_usage(
            {
                "alpha": {"uses": 0, "first_seen": ago(99)},
                "browser-use": {"uses": 0, "first_seen": ago(99)},
            }
        )
        s = self.states()
        self.assertEqual((s["alpha"], s["browser-use"]), ("pinned", "archive"))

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
                "browser-use": {"uses": 0, "first_seen": ago(99)},
            }
        )

    def test_dry_run_moves_nothing(self):
        rc, out = self.run_cmd("prune")
        self.assertEqual(rc, 0)
        self.assertIn("alpha", out)
        self.assertIn("beta", out)
        self.assertNotIn("gamma", out)
        self.assertNotIn("browser-use", out)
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
        self.assertTrue((self.sdir / "browser-use").exists())

    def test_apply_refuses_pinned_and_unknown_but_moves_active(self):
        _, out = self.run_cmd("prune", "--apply", "browser-use", "gamma", "ghost")
        self.assertEqual(out.count("skip"), 2)
        self.assertIn("skip browser-use: pinned (unpin first)", out)
        self.assertIn("skip ghost: not installed", out)
        self.assertTrue((self.sdir / "browser-use").exists())
        self.assertFalse((self.sdir / "gamma").exists())  # explicit: active is fine
        self.assertTrue(list((self.sdir / ".trash").glob("*/gamma/SKILL.md")))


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


class ReportJsonTests(Base):
    def test_shape_and_states(self):
        self.write_usage(
            {
                "alpha": {"uses": 3, "last_used": ago(20), "first_seen": ago(50)},
                "beta": {"uses": 1, "last_used": ago(40), "first_seen": ago(50)},
                "browser-use": {"uses": 0, "first_seen": ago(99)},
            }
        )
        rc, d = self.run_json("report")
        self.assertEqual(rc, 0)
        self.assertEqual(d["v"], 1)
        self.assertEqual(d["skills_dir"], str(self.sdir))
        self.assertEqual((d["stale_days"], d["archive_days"]), (14, 30))
        self.assertIs(d["auto_archive"], False)
        self.assertRegex(d["generated_at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        by = {s["name"]: s for s in d["skills"]}
        self.assertEqual(
            [by[n]["state"] for n in ("alpha", "beta", "gamma", "browser-use")],
            ["stale", "archive", "active", "pinned"],
        )
        self.assertEqual(
            set(by["alpha"]),
            {"name", "uses", "last_used", "first_seen", "age_days", "state"},
        )
        self.assertEqual(by["alpha"]["uses"], 3)
        self.assertAlmostEqual(by["alpha"]["age_days"], 20, delta=0.1)
        self.assertIsNone(by["gamma"]["last_used"])
        self.assertTrue(by["gamma"]["first_seen"])
        self.assertEqual(d["trash"], [])

    def test_env_days_and_auto_archive_reflected(self):
        self.run_cmd("config", "auto_archive", "on")
        with mock.patch.dict(
            os.environ, {"SKILL_STALE_DAYS": "3", "SKILL_ARCHIVE_DAYS": "9"}
        ):
            _, d = self.run_json("report")
        self.assertEqual((d["stale_days"], d["archive_days"]), (3, 9))
        self.assertIs(d["auto_archive"], True)

    def test_plain_report_never_logs(self):
        self.run_json("report")
        self.run_cmd("report")
        self.assertEqual(self.log(), [])
        self.assertFalse((self.sdir / ".maintenance.log").exists())

    def test_text_output_unchanged_without_json(self):
        self.write_usage(
            {"alpha": {"uses": 3, "last_used": ago(20), "first_seen": ago(50)}}
        )
        _, out = self.run_cmd("report")
        lines = out.splitlines()
        self.assertEqual(
            lines[0].split(), ["skill", "uses", "last_used", "age_d", "state"]
        )
        self.assertEqual(
            lines[0],
            f"{'skill':<24} {'uses':>5}  {'last_used':<21} {'age_d':>6}  state",
        )
        self.assertTrue(lines[1].startswith("alpha"))
        self.assertEqual(lines[-2], "stale: alpha")
        self.assertEqual(lines[-1], "archive-due: -")
        self.assertNotIn("{", out)
        # never-used skills print "-" as last_used in text
        self.assertRegex(out, r"beta\s+0\s+-\s")

    def test_prune_dry_run_text_unchanged(self):
        self.write_usage(
            {"alpha": {"uses": 1, "last_used": ago(40), "first_seen": ago(90)}}
        )
        _, out = self.run_cmd("prune")
        self.assertEqual(out, "dry-run: archive candidates (nothing moved)\n  alpha\n")
        self.assertEqual(self.log(), [])

    def test_trash_listing_ignores_odd_entries(self):
        t = self.sdir / ".trash"

        def mk(path, with_skill=True):
            (t / path).mkdir(parents=True)
            if with_skill:
                (t / path / "SKILL.md").write_text("x")

        mk("20260101T120000Z/old-one")
        mk("20260102T000000Z/second")
        mk("20260101T120000Z/no-skill-md", with_skill=False)
        mk("2026-01-01/bad-ts")
        mk("20260101T120000/missing-z")
        mk("20260101T120000Z/.hidden")
        mk("20260101T120000Z/bad name")
        mk("not-a-ts/x")
        (t / "20260101T120000Z" / "afile").write_text("x")  # file, not dir
        (t / "20260103T000000Z").write_text("x")  # ts-named file
        (t / "stray.txt").write_text("x")
        mk("20260104T000000Z/nested/deeper")  # SKILL.md only deeper: ignored
        _, d = self.run_json("report")
        self.assertEqual(
            d["trash"],
            [
                {
                    "id": "20260101T120000Z/old-one",
                    "name": "old-one",
                    "archived_at": "2026-01-01T12:00:00Z",
                },
                {
                    "id": "20260102T000000Z/second",
                    "name": "second",
                    "archived_at": "2026-01-02T00:00:00Z",
                },
            ],
        )

    def test_trash_absent_is_empty(self):
        _, d = self.run_json("report")
        self.assertEqual(d["trash"], [])


class PruneJsonTests(Base):
    def setUp(self):
        super().setUp()
        self.write_usage(
            {
                "alpha": {"uses": 1, "last_used": ago(40), "first_seen": ago(90)},
                "beta": {"uses": 1, "last_used": ago(20), "first_seen": ago(90)},
                "gamma": {"uses": 1, "last_used": ago(1), "first_seen": ago(90)},
                "browser-use": {"uses": 0, "first_seen": ago(99)},
            }
        )

    def test_dry_run_json(self):
        rc, d = self.run_json("prune")
        self.assertEqual(rc, 0)
        self.assertEqual(d, {"candidates": ["alpha"], "moved": [], "skipped": []})
        self.assertTrue((self.sdir / "alpha").exists())
        self.assertEqual(self.log(), [])

    def test_apply_without_names_moves_only_archive_due(self):
        _, d = self.run_json("prune", "--apply")
        self.assertEqual([m["name"] for m in d["moved"]], ["alpha"])
        self.assertRegex(d["moved"][0]["id"], r"^\d{8}T\d{6}Z/alpha$")
        self.assertTrue(
            (self.sdir / ".trash" / d["moved"][0]["id"] / "SKILL.md").exists()
        )
        for n in ("beta", "gamma", "browser-use"):
            self.assertTrue((self.sdir / n).exists())

    def test_apply_named_moves_active_and_stale(self):
        _, d = self.run_json(
            "prune", "--apply", "gamma", "beta", "--reason", "dup of x"
        )
        self.assertEqual([m["name"] for m in d["moved"]], ["gamma", "beta"])
        self.assertEqual(d["skipped"], [])
        self.assertFalse((self.sdir / "gamma").exists())
        self.assertFalse((self.sdir / "beta").exists())
        self.assertTrue((self.sdir / "alpha").exists())
        self.assertNotIn("gamma", self.usage())
        (ev,) = self.log()
        self.assertEqual(ev["event"], "archive")
        self.assertIs(ev["auto"], False)
        self.assertEqual(ev["reason"], "dup of x")
        self.assertEqual(ev["moved"], d["moved"])
        self.assertTrue(ev["at"])

    def test_apply_pinned_refused(self):
        _, d = self.run_json("prune", "--apply", "browser-use")
        self.assertEqual(d["moved"], [])
        self.assertEqual(d["skipped"][0]["name"], "browser-use")
        self.assertIn("unpin", d["skipped"][0]["why"])
        self.assertTrue((self.sdir / "browser-use").exists())
        self.assertEqual(self.log(), [])  # nothing moved, nothing logged

    def test_apply_scheduled_refused(self):
        self.write_tasks(
            {"id": "t", "prompt": "run /gamma", "schedule": {"cron": "0 9 * * 1"}}
        )
        _, d = self.run_json("prune", "--apply", "gamma")
        self.assertEqual(d["moved"], [])
        self.assertIn("scheduled task", d["skipped"][0]["why"])
        self.assertTrue((self.sdir / "gamma").exists())
        _, out = self.run_cmd("prune", "--apply", "gamma")
        self.assertIn("skip gamma: referenced by a scheduled task", out)

    def test_apply_unknown_and_traversal_names(self):
        _, d = self.run_json("prune", "--apply", "ghost", "../x", "nodoc", ".trash")
        self.assertEqual(d["moved"], [])
        self.assertEqual(len(d["skipped"]), 4)
        self.assertTrue(all(s["why"] == "not installed" for s in d["skipped"]))

    def test_apply_duplicate_names_once(self):
        _, d = self.run_json("prune", "--apply", "gamma", "gamma")
        self.assertEqual(len(d["moved"]), 1)
        self.assertEqual(d["skipped"], [])

    def test_apply_all_candidates_skips_scheduled_and_pinned(self):
        self.write_usage(
            {
                "alpha": {"uses": 1, "last_used": ago(40), "first_seen": ago(90)},
                "beta": {"uses": 1, "last_used": ago(40), "first_seen": ago(90)},
                "browser-use": {"uses": 0, "first_seen": ago(99)},
            }
        )
        self.write_tasks(
            {
                "id": "t",
                "command": "x skills/beta/run.sh",
                "schedule": {"cron": "* * * * *"},
            }
        )
        _, d = self.run_json("prune", "--apply")
        self.assertEqual([m["name"] for m in d["moved"]], ["alpha"])
        self.assertEqual(d["candidates"], ["alpha"])  # beta scheduled, browser-use pinned

    def test_same_second_rearchive_gets_distinct_id(self):
        frozen = datetime(2030, 1, 1, tzinfo=UTC)
        with mock.patch.object(su, "now", return_value=frozen):
            _, a = self.run_json("prune", "--apply", "gamma")
            (self.sdir / "gamma").mkdir()  # user reinstalls a fresh gamma
            (self.sdir / "gamma" / "SKILL.md").write_text("new")
            _, b = self.run_json("prune", "--apply", "gamma")
        self.assertEqual(a["moved"][0]["id"], "20300101T000000Z/gamma")
        self.assertEqual(b["moved"][0]["id"], "20300101T000001Z/gamma")
        self.assertTrue(
            (self.sdir / ".trash" / b["moved"][0]["id"] / "SKILL.md").exists()
        )


class AutoPruneTests(Base):
    def setUp(self):
        super().setUp()
        self.write_usage(
            {
                "alpha": {"uses": 1, "last_used": ago(40), "first_seen": ago(90)},
                "beta": {"uses": 1, "last_used": ago(20), "first_seen": ago(90)},
                "gamma": {"uses": 1, "last_used": ago(1), "first_seen": ago(90)},
                "browser-use": {"uses": 0, "first_seen": ago(99)},
            }
        )
        p = mock.patch.object(su, "doctor_fail_count", return_value=2)
        p.start()
        self.addCleanup(p.stop)

    def test_off_by_default_logs_check_only(self):
        rc, d = self.run_json("prune", "--auto")
        self.assertEqual(rc, 0)
        self.assertEqual(d["moved"], [])
        self.assertEqual(d["candidates"], ["alpha"])
        self.assertTrue((self.sdir / "alpha").exists())
        (ev,) = self.log()
        self.assertEqual(ev["event"], "check")
        self.assertEqual(ev["stale"], ["beta"])
        self.assertEqual(ev["archive_due"], ["alpha"])
        self.assertEqual(ev["doctor_fail"], 2)

    def test_on_archives_due_and_logs_two_lines(self):
        self.run_cmd("config", "auto_archive", "on")
        _, d = self.run_json("prune", "--auto")
        self.assertEqual([m["name"] for m in d["moved"]], ["alpha"])
        self.assertFalse((self.sdir / "alpha").exists())
        self.assertTrue((self.sdir / "beta").exists())  # stale is not archived
        self.assertTrue((self.sdir / "browser-use").exists())  # pinned
        ev = self.log()
        self.assertEqual([e["event"] for e in ev], ["config", "check", "archive"])
        self.assertIs(ev[-1]["auto"], True)
        self.assertEqual(ev[-1]["moved"], d["moved"])
        self.assertEqual(ev[1]["archive_due"], ["alpha"])  # logged before moving

    def test_on_never_touches_scheduled(self):
        self.run_cmd("config", "auto_archive", "on")
        self.write_tasks(
            {
                "id": "t",
                "prompt": "/alpha",
                "schedule": {"cron": "0 9 * * 1"},
                "paused": True,
            }
        )
        _, d = self.run_json("prune", "--auto")
        self.assertEqual(d["moved"], [])
        self.assertTrue((self.sdir / "alpha").exists())
        self.assertEqual(self.log()[-1]["event"], "check")
        self.assertEqual(self.log()[-1]["archive_due"], [])

    def test_on_with_nothing_due_logs_check_only(self):
        self.run_cmd("config", "auto_archive", "on")
        self.run_cmd("prune", "--apply")  # alpha gone
        n = len(self.log())
        self.run_json("prune", "--auto")
        new = self.log()[n:]
        self.assertEqual([e["event"] for e in new], ["check"])

    def test_text_output(self):
        _, out = self.run_cmd("prune", "--auto")
        self.assertEqual(out, "check: stale 1, archive-due 1\n")
        self.run_cmd("config", "auto_archive", "on")
        _, out = self.run_cmd("prune", "--auto")
        self.assertIn("check: stale 1, archive-due 1", out)
        self.assertRegex(out, r"auto-archived alpha -> \.trash/\d{8}T\d{6}Z/alpha")

    def test_reason_copied_to_auto_archive_line(self):
        self.run_cmd("config", "auto_archive", "on")
        self.run_json("prune", "--auto", "--reason", "weekly")
        self.assertEqual(self.log()[-1]["reason"], "weekly")

    def test_auto_and_apply_are_exclusive(self):
        with mock.patch("sys.stderr", io.StringIO()):
            rc, _ = self.run_cmd("prune", "--auto", "--apply")
        self.assertEqual(rc, 2)


class DoctorFailCountTests(unittest.TestCase):
    def test_missing_doctor_counts_zero(self):
        with mock.patch.dict(sys.modules, {"skill_doctor": None}):
            self.assertEqual(su.doctor_fail_count(), 0)

    def test_counts_fail_checks(self):
        fake = mock.Mock()
        fake.run.return_value = [
            {"status": "pass"},
            {"status": "fail"},
            {"status": "warn"},
            {"status": "fail"},
        ]
        with mock.patch.dict(sys.modules, {"skill_doctor": fake}):
            self.assertEqual(su.doctor_fail_count(), 2)

    def test_broken_doctor_counts_zero(self):
        fake = mock.Mock()
        fake.run.side_effect = RuntimeError("boom")
        with mock.patch.dict(sys.modules, {"skill_doctor": fake}):
            self.assertEqual(su.doctor_fail_count(), 0)


class ConfigTests(Base):
    def test_default_off_then_toggle(self):
        _, out = self.run_cmd("config", "auto_archive")
        self.assertEqual(out, "auto_archive off\n")
        self.assertFalse((self.sdir / ".maintenance.json").exists())
        _, out = self.run_cmd("config", "auto_archive", "on")
        self.assertEqual(out, "auto_archive on\n")
        cfg = json.loads((self.sdir / ".maintenance.json").read_text())
        self.assertIs(cfg["auto_archive"], True)
        _, d = self.run_json("config", "auto_archive", "off")
        self.assertEqual(d, {"auto_archive": False})
        self.assertIs(
            json.loads((self.sdir / ".maintenance.json").read_text())["auto_archive"],
            False,
        )
        self.assertEqual(
            [(e["event"], e["value"]) for e in self.log()],
            [("config", True), ("config", False)],
        )

    def test_other_keys_preserved_and_garbage_tolerated(self):
        (self.sdir / ".maintenance.json").write_text('{"x": 1}')
        self.run_cmd("config", "auto_archive", "on")
        cfg = json.loads((self.sdir / ".maintenance.json").read_text())
        self.assertEqual(cfg, {"x": 1, "auto_archive": True})
        (self.sdir / ".maintenance.json").write_text("{broken")
        _, d = self.run_json("config", "auto_archive")
        self.assertEqual(d, {"auto_archive": False})
        (self.sdir / ".maintenance.json").write_text("[]")
        _, d = self.run_json("config", "auto_archive")
        self.assertEqual(d, {"auto_archive": False})
        self.run_cmd("config", "auto_archive", "on")
        self.assertIs(su.auto_archive_on(self.sdir), True)

    def test_non_true_values_mean_off(self):
        (self.sdir / ".maintenance.json").write_text('{"auto_archive": "on"}')
        self.assertIs(su.auto_archive_on(self.sdir), False)

    def test_bad_value_rejected(self):
        with mock.patch("sys.stderr", io.StringIO()):
            self.assertEqual(su.main(["config", "auto_archive", "maybe"]), 2)
            self.assertEqual(su.main(["config", "nope", "on"]), 2)
        self.assertFalse((self.sdir / ".maintenance.json").exists())


class RestoreTests(Base):
    def archive(self, name="alpha"):
        _, d = self.run_json("prune", "--apply", name)
        return d["moved"][0]["id"]

    def test_roundtrip_reseeds_usage(self):
        self.write_usage(
            {"alpha": {"uses": 9, "last_used": ago(40), "first_seen": ago(90)}}
        )
        (self.sdir / "alpha" / "extra.md").write_text("keep me")
        tid = self.archive()
        self.assertFalse((self.sdir / "alpha").exists())
        rc, d = self.run_json("restore", tid)
        self.assertEqual((rc, d), (0, {"restored": "alpha", "id": tid}))
        self.assertTrue((self.sdir / "alpha" / "SKILL.md").exists())
        self.assertEqual((self.sdir / "alpha" / "extra.md").read_text(), "keep me")
        e = self.usage()["alpha"]
        self.assertEqual(e["uses"], 0)
        self.assertNotIn("last_used", e)
        # fresh grace: not stale, not archive-due
        by = {r["name"]: r["state"] for r in su.classify(self.sdir)}
        self.assertEqual(by["alpha"], "active")
        # empty timestamp dir is cleaned up, trash no longer lists it
        _, rep = self.run_json("report")
        self.assertEqual(rep["trash"], [])
        self.assertFalse((self.sdir / ".trash" / tid.split("/")[0]).exists())
        self.assertEqual([e["event"] for e in self.log()], ["archive", "restore"])
        self.assertEqual(self.log()[-1]["id"], tid)

    def test_text_output(self):
        tid = self.archive()
        _, out = self.run_cmd("restore", tid)
        self.assertEqual(out, f"restored alpha <- .trash/{tid}\n")

    def test_sibling_in_same_ts_dir_kept(self):
        _, d = self.run_json("prune", "--apply", "alpha", "beta")
        ids = [m["id"] for m in d["moved"]]
        self.run_cmd("restore", ids[0])
        self.assertTrue((self.sdir / ".trash" / ids[1] / "SKILL.md").exists())
        _, rep = self.run_json("report")
        self.assertEqual([t["id"] for t in rep["trash"]], [ids[1]])

    def test_bad_ids_refused(self):
        tid = self.archive()
        ts = tid.split("/")[0]
        bad = [
            "",
            "alpha",
            f"{ts}",
            f"{ts}/",
            f"{ts}/../alpha",
            f"../{tid}",
            f"{ts}/alpha/extra",
            f"/{tid}",
            f"{tid}\n",
            "2026/alpha",
            f"{ts}/.alpha",
            f"{ts}/a b",
        ]
        for b in bad:
            with self.subTest(id=b):
                rc, d = self.run_json("restore", b)
                self.assertEqual(rc, 1)
                self.assertIn("error", d)
        self.assertTrue((self.sdir / ".trash" / tid / "SKILL.md").exists())
        self.assertFalse((self.sdir / "alpha").exists())

    def test_missing_from_trash(self):
        rc, d = self.run_json("restore", "20260101T000000Z/ghost")
        self.assertEqual(rc, 1)
        self.assertIn("not in trash", d["error"])

    def test_trash_dir_without_skill_md_refused(self):
        (self.sdir / ".trash" / "20260101T000000Z" / "odd").mkdir(parents=True)
        rc, _ = self.run_json("restore", "20260101T000000Z/odd")
        self.assertEqual(rc, 1)
        self.assertFalse((self.sdir / "odd").exists())

    def test_collision_refused_and_nothing_changed(self):
        tid = self.archive()
        (self.sdir / "alpha").mkdir()
        (self.sdir / "alpha" / "SKILL.md").write_text("NEW")
        rc, d = self.run_json("restore", tid)
        self.assertEqual(rc, 1)
        self.assertIn("overwrite", d["error"])
        self.assertEqual((self.sdir / "alpha" / "SKILL.md").read_text(), "NEW")
        self.assertTrue((self.sdir / ".trash" / tid / "SKILL.md").exists())

    def test_collision_with_plain_file_or_dangling_symlink(self):
        tid = self.archive()
        (self.sdir / "alpha").symlink_to(self.sdir / "nowhere")
        rc, _ = self.run_json("restore", tid)
        self.assertEqual(rc, 1)

    def test_error_text_goes_to_stderr(self):
        err = io.StringIO()
        with mock.patch("sys.stderr", err):
            rc, out = self.run_cmd("restore", "bogus")
        self.assertEqual((rc, out), (1, ""))
        self.assertIn("bad id", err.getvalue())


class PinTests(Base):
    def test_pin_appends_and_preserves_comments(self):
        (self.sdir / ".pinned").write_text(
            "# header\nbrowser-use  # keep: reviews\n\n# tail\n"
        )
        rc, out = self.run_cmd("pin", "alpha")
        self.assertEqual((rc, out), (0, "pinned alpha\n"))
        self.assertEqual(
            (self.sdir / ".pinned").read_text(),
            "# header\nbrowser-use  # keep: reviews\n\n# tail\nalpha\n",
        )
        self.assertIn("alpha", su.pins(self.sdir))

    def test_pin_idempotent(self):
        self.run_cmd("pin", "alpha")
        first = (self.sdir / ".pinned").read_text()
        self.run_cmd("pin", "alpha")
        self.assertEqual((self.sdir / ".pinned").read_text(), first)

    def test_pin_already_pinned_with_inline_comment_not_duplicated(self):
        (self.sdir / ".pinned").write_text("alpha # why\n")
        self.run_cmd("pin", "alpha")
        self.assertEqual((self.sdir / ".pinned").read_text(), "alpha # why\n")

    def test_unpin_removes_only_that_line_and_keeps_comments(self):
        (self.sdir / ".pinned").write_text(
            "# header\nalpha\nbeta  # b\nalpha-two\n# alpha is great\n"
        )
        self.run_cmd("unpin", "alpha")
        self.assertEqual(
            (self.sdir / ".pinned").read_text(),
            "# header\nbeta  # b\nalpha-two\n# alpha is great\n",
        )
        self.run_cmd("unpin", "beta")
        self.assertNotIn("beta", su.pins(self.sdir))

    def test_unpin_missing_name_is_noop(self):
        (self.sdir / ".pinned").write_text("# c\nbeta\n")
        rc, _ = self.run_cmd("unpin", "alpha")
        self.assertEqual(rc, 0)
        self.assertEqual((self.sdir / ".pinned").read_text(), "# c\nbeta\n")

    def test_missing_file_starts_from_defaults_with_comment(self):
        self.run_cmd("pin", "alpha")
        text = (self.sdir / ".pinned").read_text()
        self.assertTrue(text.startswith("#"))
        self.assertEqual(su.pins(self.sdir), {*su.DEFAULT_PINS, "alpha"})

    def test_unpin_default_pin_without_file(self):
        self.run_cmd("unpin", "browser-use")
        self.assertTrue((self.sdir / ".pinned").read_text().startswith("#"))
        self.assertEqual(su.pins(self.sdir), set(su.DEFAULT_PINS) - {"browser-use"})

    def test_empty_file_has_no_defaults(self):
        (self.sdir / ".pinned").write_text("")
        self.run_cmd("pin", "alpha")
        self.assertEqual(su.pins(self.sdir), {"alpha"})

    def test_no_trailing_newline_input(self):
        (self.sdir / ".pinned").write_text("browser-use")
        self.run_cmd("pin", "alpha")
        self.assertEqual((self.sdir / ".pinned").read_text(), "browser-use\nalpha\n")

    def test_pin_then_prune_refuses_then_unpin_allows(self):
        self.write_usage(
            {"alpha": {"uses": 1, "last_used": ago(40), "first_seen": ago(90)}}
        )
        self.run_cmd("pin", "alpha")
        _, d = self.run_json("prune", "--apply", "alpha")
        self.assertEqual(d["moved"], [])
        self.assertIn("unpin", d["skipped"][0]["why"])
        self.run_cmd("unpin", "alpha")
        _, d = self.run_json("prune", "--apply", "alpha")
        self.assertEqual([m["name"] for m in d["moved"]], ["alpha"])

    def test_json_and_log(self):
        _, d = self.run_json("pin", "alpha")
        self.assertEqual(d, {"pinned": "alpha"})
        _, d = self.run_json("unpin", "alpha")
        self.assertEqual(d, {"unpinned": "alpha"})
        self.assertEqual(
            [(e["event"], e["name"]) for e in self.log()],
            [("pin", "alpha"), ("unpin", "alpha")],
        )

    def test_bad_name_refused(self):
        for bad in ("../x", "a b", ".hidden", "a/b"):
            with self.subTest(name=bad):
                rc, d = self.run_json("pin", bad)
                self.assertEqual(rc, 1)
                self.assertIn("error", d)
        self.assertFalse((self.sdir / ".pinned").exists())


class ScheduledTests(Base):
    def states(self):
        return {r["name"]: r["state"] for r in su.classify(self.sdir)}

    def sched(self):
        return {"cron": "0 9 * * 1"}

    def test_slash_name_in_prompt_and_command_and_path(self):
        self.write_tasks(
            {"id": "a", "prompt": "please /alpha now", "schedule": self.sched()},
            {
                "id": "b",
                "command": "~/.claude/skills/beta/run.sh",
                "schedule": self.sched(),
            },
            {"id": "c", "command": "cd x && foo /gamma", "schedule": self.sched()},
        )
        s = self.states()
        self.assertEqual((s["alpha"], s["beta"], s["gamma"]), ("scheduled",) * 3)

    def test_paused_included(self):
        self.write_tasks(
            {"id": "a", "prompt": "/alpha", "schedule": self.sched(), "paused": True}
        )
        self.assertEqual(self.states()["alpha"], "scheduled")

    def test_task_without_schedule_not_exempt(self):
        self.write_tasks(
            {"id": "a", "prompt": "/alpha"},
            {"id": "b", "prompt": "/beta", "schedule": None},
            {"id": "c", "prompt": "/gamma", "schedule": {}},
        )
        s = self.states()
        self.assertEqual((s["alpha"], s["beta"], s["gamma"]), ("active",) * 3)

    def test_token_bounded(self):
        self.write_tasks(
            {
                "id": "a",
                "prompt": "run /alpha-two and /alphabet and x/alpha",
                "schedule": self.sched(),
            },
            {
                "id": "b",
                "prompt": "see skills/betamax/x and myskills/beta/x",
                "schedule": self.sched(),
            },
            {
                "id": "c",
                "prompt": "/usr/bin/gamma /gamma/sub",
                "schedule": self.sched(),
            },
        )
        s = self.states()
        self.assertEqual((s["alpha"], s["beta"], s["gamma"]), ("active",) * 3)

    def test_token_boundaries_that_do_match(self):
        self.write_tasks(
            {"id": "a", "prompt": "(/alpha), then", "schedule": self.sched()},
            {"id": "b", "prompt": '"/beta".', "schedule": self.sched()},
            {"id": "c", "prompt": "/gamma\n", "schedule": self.sched()},
        )
        s = self.states()
        self.assertEqual((s["alpha"], s["beta"], s["gamma"]), ("scheduled",) * 3)

    def test_missing_or_broken_file_means_no_exemption(self):
        self.assertEqual(self.states()["alpha"], "active")  # tasks file missing
        self.tasks.write_text("{broken")
        self.assertEqual(self.states()["alpha"], "active")
        self.tasks.write_text("[]")
        self.assertEqual(self.states()["alpha"], "active")
        _, d = self.run_json("report")
        self.assertEqual(d["skills"][0]["state"], "active")

    def test_multiple_files_colon_separated(self):
        other = self.sdir.parent / (self.sdir.name + "-other.json")
        self.addCleanup(lambda: other.unlink(missing_ok=True))
        other.write_text(
            json.dumps(
                {"tasks": [{"prompt": "/beta", "schedule": {"cron": "* * * * *"}}]}
            )
        )
        self.write_tasks({"prompt": "/alpha", "schedule": self.sched()})
        with mock.patch.dict(
            os.environ,
            {"SKILL_PROTECT_FILES": f"/nonexistent/a.json::{self.tasks}:{other}"},
        ):
            s = self.states()
        self.assertEqual(
            (s["alpha"], s["beta"], s["gamma"]), ("scheduled", "scheduled", "active")
        )

    def test_other_folders_and_nested(self):
        self.write_tasks(
            {"id": "a", "prompt": "/alpha", "schedule": self.sched()},
            folder="/some/proj",
        )
        self.assertEqual(self.states()["alpha"], "scheduled")

    def test_pinned_wins_over_scheduled_and_scheduled_never_archive_due(self):
        self.write_usage(
            {
                "alpha": {"uses": 0, "first_seen": ago(99)},
                "browser-use": {"uses": 0, "first_seen": ago(99)},
            }
        )
        self.write_tasks({"prompt": "/alpha /browser-use", "schedule": self.sched()})
        s = self.states()
        self.assertEqual((s["alpha"], s["browser-use"]), ("scheduled", "pinned"))
        _, d = self.run_json("prune")
        self.assertEqual(d["candidates"], [])

    def test_default_path_used_when_env_unset(self):
        with mock.patch.dict(os.environ):
            os.environ.pop("SKILL_PROTECT_FILES")
            self.assertEqual(
                su.DEFAULT_TASKS_FILE, "~/.config/herdr-app/data/tasks/tasks.json"
            )
            with mock.patch.object(
                su.Path, "expanduser", lambda p: Path("/nonexistent/t.json")
            ):
                self.assertEqual(su.scheduled_set(["alpha"]), set())

    def test_report_json_state(self):
        self.write_tasks({"prompt": "/alpha", "schedule": self.sched()})
        _, d = self.run_json("report")
        self.assertEqual(d["skills"][0]["state"], "scheduled")


class MaintenanceLogTests(Base):
    def test_keeps_last_200_lines(self):
        for i in range(230):
            su.log_event(self.sdir, "check", i=i)
        lines = self.log()
        self.assertEqual(len(lines), 200)
        self.assertEqual([e["i"] for e in lines][:1], [30])
        self.assertEqual(lines[-1]["i"], 229)

    def test_lines_are_json_with_event_and_time(self):
        su.log_event(self.sdir, "pin", name="alpha")
        (e,) = self.log()
        self.assertEqual((e["event"], e["name"]), ("pin", "alpha"))
        self.assertRegex(e["at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")

    def test_blank_lines_dropped_and_missing_dir_fail_open(self):
        (self.sdir / ".maintenance.log").write_text('\n{"event":"x"}\n\n')
        su.log_event(self.sdir, "pin", name="a")
        self.assertEqual(len(self.log()), 2)
        su.log_event(self.sdir / "nope", "pin", name="a")  # no exception

    def test_gitignore_lists_runtime_files(self):
        gi = (SCRIPT.parents[2] / ".gitignore").read_text().split()
        for f in ("skills/.maintenance.log", "skills/.maintenance.json"):
            self.assertIn(f, gi)


class DoctorDispatchTests(Base):
    def test_missing_doctor_exits_2_with_message(self):
        err = io.StringIO()
        with (
            mock.patch.dict(sys.modules, {"skill_doctor": None}),
            mock.patch("sys.stderr", err),
        ):
            rc, out = self.run_cmd("doctor", "--json")
        self.assertEqual((rc, out), (2, ""))
        self.assertIn("skill_doctor.py", err.getvalue())

    def test_delegates_to_doctor_main(self):
        fake = mock.Mock()
        fake.main.return_value = 1
        with mock.patch.dict(sys.modules, {"skill_doctor": fake}):
            self.assertEqual(su.main(["doctor", "--json"]), 1)
            fake.main.assert_called_with(["--json"])
            self.assertEqual(su.main(["doctor"]), 1)
            fake.main.assert_called_with([])


class CliSubprocessTests(Base):
    def cli(self, *argv, **env):
        return subprocess.run(
            [sys.executable, str(SCRIPT), *argv],
            capture_output=True,
            text=True,
            check=False,
            env={**os.environ, **env},
        )

    def test_report_json_and_text(self):
        r = self.cli("report", "--json")
        self.assertEqual(r.returncode, 0)
        self.assertEqual(json.loads(r.stdout)["v"], 1)
        r = self.cli("report")
        self.assertTrue(r.stdout.startswith("skill "))

    def test_archive_restore_roundtrip(self):
        r = self.cli("prune", "--apply", "alpha", "--json")
        tid = json.loads(r.stdout)["moved"][0]["id"]
        r = self.cli("restore", tid, "--json")
        self.assertEqual(json.loads(r.stdout)["restored"], "alpha")
        self.assertTrue((self.sdir / "alpha" / "SKILL.md").exists())

    def test_misuse_exits_2(self):
        self.assertEqual(self.cli("bogus").returncode, 2)
        self.assertEqual(self.cli("prune", "--auto", "--apply").returncode, 2)

    def test_doctor_missing_exits_2_in_isolated_copy(self):
        with tempfile.TemporaryDirectory() as d:
            copy = Path(d) / "skill_usage.py"
            copy.write_text(SCRIPT.read_text())
            r = subprocess.run(
                [sys.executable, str(copy), "doctor"],
                capture_output=True,
                text=True,
                check=False,
                env={**os.environ},
            )
        self.assertEqual(r.returncode, 2)
        self.assertIn("skill_doctor.py", r.stderr)


if __name__ == "__main__":
    unittest.main()
