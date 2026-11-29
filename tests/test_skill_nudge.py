import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / ".claude" / "hooks" / "skill-nudge.py"


def tool(n, name="Bash", inp=None, side=False):
    return {
        "type": "assistant",
        "isSidechain": side,
        "message": {"content": [{"type": "tool_use", "id": f"t{n}", "name": name, "input": inp or {}}]},
    }


def prompt(text):
    return {"type": "user", "isSidechain": False, "origin": {"kind": "human"},
            "message": {"role": "user", "content": text}}


def result():
    return {"type": "user", "message": {"content": [{"type": "tool_result", "content": "don't"}]}}


class NudgeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.tp = Path(self.tmp.name) / "t.jsonl"
        self.nd = Path(self.tmp.name) / "nudges"
        self.env = {**os.environ, "XDG_RUNTIME_DIR": self.tmp.name, "SKILL_NUDGE_DIR": str(self.nd)}
        self.env.pop("SKILL_NUDGE", None)
        self.n = 0

    def write(self, msgs):
        self.tp.write_text("\n".join(m if isinstance(m, str) else json.dumps(m) for m in msgs) + "\n")

    def tools(self, k, **kw):
        out = []
        for _ in range(k):
            self.n += 1
            out.append(tool(self.n, **kw))
        return out

    def run_hook(self, active=False, env=None, path=None, sid="s1"):
        p = subprocess.run(
            [sys.executable, str(SCRIPT)],
            input=json.dumps({"session_id": sid, "transcript_path": str(path or self.tp),
                              "stop_hook_active": active, "cwd": "/w"}),
            check=False, capture_output=True, text=True, env={**self.env, **(env or {})},
        )
        self.assertEqual(p.returncode, 0)
        return p.stdout.strip()

    def test_below_threshold_silent(self):
        self.write(self.tools(39))
        self.assertEqual(self.run_hook(), "")

    def test_threshold_nudges_with_system_message(self):
        self.write(self.tools(40))
        out = json.loads(self.run_hook())
        self.assertEqual(list(out), ["systemMessage"])
        self.assertIn("/skill-evolve", out["systemMessage"])

    def test_no_repeat_then_renudge_after_40_more(self):
        msgs = self.tools(40)
        self.write(msgs)
        self.assertTrue(self.run_hook())
        self.assertEqual(self.run_hook(), "")
        msgs += self.tools(39)
        self.write(msgs)
        self.assertEqual(self.run_hook(), "")
        msgs += self.tools(1)
        self.write(msgs)
        self.assertTrue(self.run_hook())

    def test_sidechain_not_counted(self):
        self.write(self.tools(40, side=True))
        self.assertEqual(self.run_hook(), "")

    def test_correction_en_with_10_calls(self):
        self.write(self.tools(10) + [prompt("stop doing that, too verbose")])
        self.assertTrue(self.run_hook())

    def test_correction_pt_with_10_calls(self):
        self.write(self.tools(10) + [prompt("Não faça isso de novo")])
        self.assertTrue(self.run_hook())

    def test_correction_needs_10_calls(self):
        self.write(self.tools(9) + [prompt("I said no")])
        self.assertEqual(self.run_hook(), "")

    def test_tool_result_and_non_correction_ignored(self):
        self.write(self.tools(10) + [result(), prompt("looks good, continue")])
        self.assertEqual(self.run_hook(), "")

    def test_new_correction_renudges(self):
        msgs = self.tools(10) + [prompt("errado")]
        self.write(msgs)
        self.assertTrue(self.run_hook())
        msgs += self.tools(10) + [prompt("já falei")]
        self.write(msgs)
        self.assertTrue(self.run_hook())

    def test_boundary_typed_command(self):
        cmd = prompt("<command-message>skill-evolve</command-message>\n<command-name>/skill-evolve</command-name>")
        self.write(self.tools(50) + [cmd] + self.tools(5))
        self.assertEqual(self.run_hook(), "")

    def test_boundary_skill_call_and_counters_reset(self):
        self.write(self.tools(40))
        self.assertTrue(self.run_hook())
        evo = tool(999, name="Skill", inp={"skill": "skill-evolve"})
        msgs = self.tools(40) + [evo] + self.tools(39)
        self.write(msgs)
        self.assertEqual(self.run_hook(), "")
        msgs += self.tools(1)
        self.write(msgs)
        self.assertTrue(self.run_hook())

    def test_correction_before_boundary_ignored(self):
        evo = tool(999, name="Skill", inp={"skill": "skill-evolve"})
        self.write([prompt("errado")] + self.tools(5) + [evo] + self.tools(10))
        self.assertEqual(self.run_hook(), "")

    def test_stop_hook_active_and_env_off(self):
        self.write(self.tools(40))
        self.assertEqual(self.run_hook(active=True), "")
        self.assertEqual(self.run_hook(env={"SKILL_NUDGE": "0"}), "")
        self.assertTrue(self.run_hook())

    def test_env_thresholds(self):
        self.write(self.tools(5))
        self.assertTrue(self.run_hook(env={"SKILL_NUDGE_CALLS": "5"}))

    def test_fail_open(self):
        self.assertEqual(self.run_hook(path="/nonexistent"), "")
        self.write(["not json", "{", json.dumps([1]), json.dumps(tool(1))])
        self.assertEqual(self.run_hook(), "")
        p = subprocess.run([sys.executable, str(SCRIPT)], input="garbage", check=False, capture_output=True,
                           text=True, env=self.env)
        self.assertEqual((p.returncode, p.stdout), (0, ""))

    def test_claude_marker_written_and_removed_after_review(self):
        self.write(self.tools(40))
        self.assertTrue(self.run_hook())
        m = self.nd / "claude-s1.json"
        d = json.loads(m.read_text())
        self.assertEqual((d["v"], d["tool"], d["session"], d["cwd"], d["calls"]),
                         (1, "claude", "s1", "/w", 40))
        self.assertEqual(set(d), {"v", "tool", "session", "cwd", "calls", "corrections", "why", "at"})
        evo = tool(999, name="Skill", inp={"skill": "skill-evolve"})
        self.write(self.tools(40) + [evo] + self.tools(2))
        self.assertEqual(self.run_hook(), "")
        self.assertFalse(m.exists())

    def test_claude_no_marker_below_threshold(self):
        self.write(self.tools(5))
        self.run_hook()
        self.assertFalse(self.nd.exists() and list(self.nd.iterdir()))

    def test_safe_filenames(self):
        self.write(self.tools(40))
        self.run_hook(sid="../../etc/x y")
        names = [p.name for p in self.nd.iterdir()]
        self.assertEqual(len(names), 1)
        self.assertNotIn("/", names[0])
        self.assertTrue(names[0].startswith("claude-"))
        self.assertEqual([p for p in Path(self.tmp.name).parent.glob("etc*")], [])


def a_user(text, extra=""):
    return {"type": "USER_INPUT", "source": "USER_EXPLICIT",
            "content": f"<USER_REQUEST>\n{text}\n</USER_REQUEST>\n<ADDITIONAL_METADATA>\n{extra}\n</ADDITIONAL_METADATA>"}

def a_tool(n, name="run_command", args=None):
    return {"type": "PLANNER_RESPONSE", "source": "MODEL",
            "tool_calls": [{"name": name, "args": args or {"n": n}}]}

class AgyNudgeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.tp = Path(self.tmp.name) / "transcript_full.jsonl"
        self.nd = Path(self.tmp.name) / "nudges"
        self.env = {**os.environ, "XDG_RUNTIME_DIR": self.tmp.name, "SKILL_NUDGE_DIR": str(self.nd)}
        self.env.pop("SKILL_NUDGE", None)
        self.marker = self.nd / "agy-c1.json"

    def write(self, steps):
        self.tp.write_text("\n".join(s if isinstance(s, str) else json.dumps(s) for s in steps) + "\n")

    def tools(self, k):
        return [a_tool(i) for i in range(k)]

    def run_hook(self, path=None, env=None, sid="c1", raw=None):
        p = subprocess.run(
            [sys.executable, str(SCRIPT), "--agy"],
            input=raw if raw is not None else json.dumps(
                {"conversationId": sid, "hookEventName": "Stop", "cwd": "/w",
                 "transcriptPath": str(path or self.tp)}),
            check=False, capture_output=True, text=True, env={**self.env, **(env or {})},
        )
        self.assertEqual(p.returncode, 0)
        self.assertEqual(p.stdout, "{}\n")
        return self.marker.exists()

    def test_below_threshold_no_marker(self):
        self.write(self.tools(39))
        self.assertFalse(self.run_hook())

    def test_threshold_writes_marker_prints_empty_object(self):
        self.write(self.tools(40))
        self.assertTrue(self.run_hook())
        d = json.loads(self.marker.read_text())
        self.assertEqual((d["v"], d["tool"], d["session"], d["cwd"], d["calls"]),
                         (1, "agy", "c1", "/w", 40))

    def test_no_repeat_then_renudge(self):
        self.write(self.tools(40))
        self.run_hook()
        at = self.marker.read_text()
        self.marker.unlink()
        self.run_hook()
        self.assertFalse(self.marker.exists())
        self.write(self.tools(80))
        self.assertTrue(self.run_hook())
        self.assertNotEqual(at, "")

    def test_correction_only_in_user_request(self):
        self.write(self.tools(10) + [a_user("looks fine", extra="don't stop doing errado")])
        self.assertFalse(self.run_hook())
        self.write(self.tools(10) + [a_user("stop doing that")])
        self.assertTrue(self.run_hook())
        self.assertEqual(json.loads(self.marker.read_text())["why"], "a correction was typed")

    def test_correction_needs_10_calls(self):
        self.write(self.tools(9) + [a_user("errado")])
        self.assertFalse(self.run_hook())

    def test_boundary_typed_command(self):
        self.write(self.tools(50) + [a_user("/skill-evolve now")] + self.tools(5))
        self.assertFalse(self.run_hook())

    def test_boundary_metadata_text(self):
        meta = "<SKILL>The user has explicitly invoked the (skill-evolve) skill"
        self.write(self.tools(50) + [a_user("go", extra=meta)] + self.tools(5))
        self.assertFalse(self.run_hook())

    def test_boundary_read_skill_file_quoted(self):
        rd = a_tool(0, "read_file", {"Path": '"/home/u/.gemini/skills/skill-evolve/SKILL.md"'})
        self.write(self.tools(50) + [rd] + self.tools(39))
        self.assertFalse(self.run_hook())
        self.write(self.tools(50) + [rd] + self.tools(40))
        self.assertTrue(self.run_hook())

    def test_other_skill_read_is_a_normal_call(self):
        rd = a_tool(0, "view_file", {"AbsolutePath": "/x/skills/commit/SKILL.md"})
        self.write([rd] * 40)
        self.assertTrue(self.run_hook())

    def test_correction_before_boundary_ignored(self):
        self.write([a_user("errado")] + self.tools(5) + [a_user("/skill-evolve")] + self.tools(10))
        self.assertFalse(self.run_hook())

    def test_marker_removed_after_review(self):
        self.write(self.tools(40))
        self.assertTrue(self.run_hook())
        self.write(self.tools(40) + [a_user("/skill-evolve")] + self.tools(2))
        self.assertFalse(self.run_hook())

    def test_env_thresholds_and_off(self):
        self.write(self.tools(5))
        self.assertTrue(self.run_hook(env={"SKILL_NUDGE_CALLS": "5"}))
        self.marker.unlink()
        self.assertFalse(self.run_hook(env={"SKILL_NUDGE": "0", "SKILL_NUDGE_CALLS": "1"}))

    def test_fail_open_always_empty_object(self):
        self.assertFalse(self.run_hook(path="/nonexistent"))
        self.assertFalse(self.run_hook(raw="not json"))
        self.assertFalse(self.run_hook(raw="{}"))
        self.write(["garbage", "[1]", {"type": "USER_INPUT", "content": 5},
                    {"type": "PLANNER_RESPONSE", "tool_calls": ["x", {"args": 3}]}])
        self.assertFalse(self.run_hook())

    def test_safe_filename(self):
        self.write(self.tools(40))
        self.run_hook(sid="../../evil/id")
        names = [p.name for p in self.nd.iterdir()]
        self.assertEqual(len(names), 1)
        self.assertTrue(names[0].startswith("agy-"))
        self.assertNotIn("/", names[0])

if __name__ == "__main__":
    unittest.main()
