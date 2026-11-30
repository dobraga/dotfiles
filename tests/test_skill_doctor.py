import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HOOKS = Path(__file__).resolve().parent.parent / ".claude" / "hooks"
sys.path.insert(0, str(HOOKS))
import skill_doctor

SCRIPT = HOOKS / "skill_doctor.py"
NAMES = ["skill_usage.py", "skill_doctor.py", "skill-nudge.py"]


def cmd(c, matcher=None):
    g = {"hooks": [{"type": "command", "command": c}]}
    if matcher:
        g["matcher"] = matcher
    return g


class DoctorTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name) / "home"
        self.sdir = Path(self.tmp.name) / "skills"
        self.nudge = Path(self.tmp.name) / "nudges"
        self._old = os.environ.get("SKILL_NUDGE_DIR")
        os.environ["SKILL_NUDGE_DIR"] = str(self.nudge)
        self.sdir.mkdir()
        self.home.mkdir()

    def tearDown(self):
        if self._old is None:
            os.environ.pop("SKILL_NUDGE_DIR", None)
        else:
            os.environ["SKILL_NUDGE_DIR"] = self._old
        self.tmp.cleanup()

    def write(self, rel, obj):
        p = self.home / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(obj if isinstance(obj, str) else json.dumps(obj))
        return p

    def good(self):
        self.write(".claude/settings.json", {"hooks": {
            "PostToolUse": [cmd("~/.claude/hooks/skill_usage.py record", "Skill")],
            "UserPromptSubmit": [cmd("~/.claude/hooks/skill_usage.py record")],
            "Stop": [cmd("~/.claude/hooks/skill-nudge.py")],
        }})
        self.write(".gemini/config/hooks.json", {"skill-learning": {
            "PostToolUse": [cmd("~/.gemini/hooks/skill_usage.py record --agy", "view_file|read_file")],
            "PreInvocation": [{"type": "command", "command": "~/.gemini/hooks/skill_usage.py record --agy"}],
            "Stop": [{"type": "command", "command": "~/.gemini/hooks/skill-nudge.py --agy"}],
        }})
        for base in (".claude/hooks", ".gemini/hooks"):
            for n in NAMES:
                f = self.home / base / n
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text("#!/bin/sh\n")
                f.chmod(0o755)
        for d in (".claude", ".gemini"):
            (self.home / d / "skills").symlink_to(self.sdir)
        (self.sdir / ".pinned").write_text("# x\n")
        (self.sdir / ".usage.json").write_text("{}")
        (self.sdir / ".maintenance.json").write_text("{}")

    def herdr(self, weekly=True, skills_src=True, loadout=False):
        h = self.home / ".config" / "herdr-app"
        (h / "mods").mkdir(parents=True)
        (h / "mods" / "dg-inbox").mkdir()
        (h / "mods" / "dg-skills").mkdir()
        if loadout:
            (h / "mods" / "dg-loadout").mkdir()
        tasks = [{"id": "dg-skills.weekly", "command": "~/.claude/hooks/skill_usage.py prune --auto",
                  "schedule": {"cron": "0 9 * * 1"}}] if weekly else []
        self.write(".config/herdr-app/data/tasks/tasks.json", {"folders": {"@*": tasks}})
        self.write(".config/herdr-app/data/inbox/settings.json", {"sources": {"skills": skills_src}})

    def res(self):
        return {c["id"]: c for c in skill_doctor.run(self.home, self.sdir)}

    def test_requires_warns_on_unknown_skill(self):
        self.good()
        (self.sdir / "a").mkdir()
        (self.sdir / "a" / "SKILL.md").write_text("---\nname: a\nrequires: [ghost]\n---\nx\n")
        self.assertEqual(self.res()["requires"]["status"], "warn")

    def test_all_pass(self):
        self.good()
        self.herdr()
        r = self.res()
        self.assertEqual(len(r), 9)
        for c in r.values():
            self.assertEqual(c["status"], "pass", c)

    def test_every_nonpass_has_fix(self):
        for c in skill_doctor.run(self.home, self.sdir):
            if c["status"] != "pass":
                self.assertTrue(c["fix"], c)

    def test_empty_home_fails(self):
        r = self.res()
        for k in ("claude-hooks", "agy-hooks", "scripts", "skills-links"):
            self.assertEqual(r[k]["status"], "fail", k)

    def test_claude_hooks_missing_event(self):
        self.good()
        self.write(".claude/settings.json", {"hooks": {"Stop": [cmd("~/.claude/hooks/skill-nudge.py")]}})
        c = self.res()["claude-hooks"]
        self.assertEqual(c["status"], "fail")
        self.assertIn("UserPromptSubmit", c["detail"])

    def test_claude_post_matcher_must_cover_skill(self):
        self.good()
        s = json.loads((self.home / ".claude/settings.json").read_text())
        s["hooks"]["PostToolUse"] = [cmd("~/.claude/hooks/skill_usage.py record", "Bash")]
        self.write(".claude/settings.json", s)
        self.assertEqual(self.res()["claude-hooks"]["status"], "fail")

    def test_agy_disabled_and_missing_stop(self):
        self.good()
        p = self.home / ".gemini/config/hooks.json"
        d = json.loads(p.read_text())
        d["skill-learning"]["enabled"] = False
        self.write(".gemini/config/hooks.json", d)
        self.assertEqual(self.res()["agy-hooks"]["status"], "fail")
        del d["skill-learning"]["enabled"]
        del d["skill-learning"]["Stop"]
        self.write(".gemini/config/hooks.json", d)
        c = self.res()["agy-hooks"]
        self.assertEqual(c["status"], "fail")
        self.assertIn("Stop", c["detail"])

    def test_scripts_not_executable(self):
        self.good()
        (self.home / ".gemini/hooks/skill-nudge.py").chmod(0o644)
        self.assertEqual(self.res()["scripts"]["status"], "fail")

    def test_skills_link_wrong_target(self):
        self.good()
        other = Path(self.tmp.name) / "other"
        other.mkdir()
        link = self.home / ".gemini" / "skills"
        link.unlink()
        link.symlink_to(other)
        self.assertEqual(self.res()["skills-links"]["status"], "fail")

    def test_data_missing_maintenance_passes(self):
        self.good()
        (self.sdir / ".maintenance.json").unlink()
        self.assertEqual(self.res()["data"]["status"], "pass")

    def test_data_malformed_maintenance_fails(self):
        self.good()
        (self.sdir / ".maintenance.json").write_text("{bad")
        self.assertEqual(self.res()["data"]["status"], "fail")

    def test_data_missing_usage_warns(self):
        self.good()
        (self.sdir / ".usage.json").unlink()
        self.assertEqual(self.res()["data"]["status"], "warn")

    def test_data_corrupt_usage_fails(self):
        self.good()
        (self.sdir / ".usage.json").write_text("{bad")
        self.assertEqual(self.res()["data"]["status"], "fail")

    def test_herdr_absent_skipped(self):
        self.good()
        r = self.res()
        for k in ("tasks", "inbox", "mod"):
            self.assertEqual(r[k]["status"], "pass")
            self.assertIn("skipped", r[k]["detail"])

    def test_tasks_warn_without_weekly(self):
        self.good()
        self.herdr(weekly=False)
        self.assertEqual(self.res()["tasks"]["status"], "warn")

    def test_inbox_source_off_warns(self):
        self.good()
        self.herdr(skills_src=False)
        self.assertEqual(self.res()["inbox"]["status"], "warn")

    def test_mod_stale_loadout_warns(self):
        self.good()
        self.herdr(loadout=True)
        self.assertEqual(self.res()["mod"]["status"], "warn")

    def test_cli_json_and_exit_code(self):
        env = {**os.environ, "HOME": str(self.home), "SKILLS_DIR": str(self.sdir)}
        p = subprocess.run([sys.executable, str(SCRIPT), "--json"], check=False, env=env, capture_output=True, text=True)
        self.assertEqual(p.returncode, 1)
        checks = json.loads(p.stdout)["checks"]
        self.assertGreaterEqual(len(checks), 8)
        self.assertEqual(set(checks[0]), {"id", "status", "detail", "fix"})
        t = subprocess.run([sys.executable, str(SCRIPT)], check=False, env=env, capture_output=True, text=True)
        self.assertEqual(t.returncode, 1)
        self.assertIn("fix:", t.stdout)

    def test_cli_exit_zero_when_green(self):
        self.good()
        env = {**os.environ, "HOME": str(self.home), "SKILLS_DIR": str(self.sdir)}
        p = subprocess.run([sys.executable, str(SCRIPT)], check=False, env=env, capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout)


if __name__ == "__main__":
    unittest.main()
