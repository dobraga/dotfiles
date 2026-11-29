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
        self.env = {**os.environ, "XDG_RUNTIME_DIR": self.tmp.name}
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

    def run_hook(self, active=False, env=None, path=None):
        p = subprocess.run(
            [sys.executable, str(SCRIPT)],
            input=json.dumps({"session_id": "s1", "transcript_path": str(path or self.tp),
                              "stop_hook_active": active}),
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


if __name__ == "__main__":
    unittest.main()
