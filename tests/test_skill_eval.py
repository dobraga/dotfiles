import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import skill_eval as se


def tool_ev(*names, skill=None):
    blocks = [{"type": "text", "text": "hi"}]
    for n in names:
        inp = {"skill": skill} if n == "Skill" else {}
        blocks.append({"type": "tool_use", "name": n, "input": inp})
    return {"type": "assistant", "message": {"content": blocks}}


class SkillsCalled(unittest.TestCase):
    def test_skill_call_detected(self):
        self.assertEqual(se.skills_called([tool_ev("Skill", skill="commit")]), ["commit"])

    def test_no_tool_call(self):
        self.assertEqual(se.skills_called([tool_ev()]), [])

    def test_first_tool_call_decides(self):
        evs = [tool_ev("Other"), tool_ev("Skill", skill="commit")]
        self.assertEqual(se.skills_called(evs), [])

    def test_ignores_non_assistant(self):
        self.assertEqual(se.skills_called([{"type": "system"}, {"type": "result"}]), [])


class Scoring(unittest.TestCase):
    def test_precision_recall_and_failures(self):
        cases = [
            {"prompt": "a", "should_trigger": True},   # tp
            {"prompt": "b", "should_trigger": True},   # fn
            {"prompt": "c", "should_trigger": False},  # fp
            {"prompt": "d", "should_trigger": False},  # tn
        ]
        fires = {"a", "c"}
        r = se.score("commit", cases, lambda p: ["commit"] if p in fires else [])
        self.assertEqual((r["precision"], r["recall"], r["accuracy"]), (0.5, 0.5, 0.5))
        self.assertEqual([f["prompt"] for f in r["failures"]], ["b", "c"])


class Majority(unittest.TestCase):
    def test_majority_vote(self):
        calls = iter([["a"], [], ["a"]])
        self.assertEqual(se.majority(lambda p: next(calls), 3)("x"), ["a"])
        calls = iter([["a"], [], []])
        self.assertEqual(se.majority(lambda p: next(calls), 3)("x"), [])


class Main(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.sdir = Path(self.tmp.name)
        p = mock.patch.dict(os.environ, {"SKILLS_DIR": str(self.sdir)})
        p.start()
        self.addCleanup(p.stop)

    def write(self, name, *cases):
        d = self.sdir / name / "evals"
        d.mkdir(parents=True)
        (d / "triggers.jsonl").write_text("\n".join(json.dumps(c) for c in cases) + "\n")

    def test_pass_and_fail_exit_codes(self):
        self.write("commit", {"prompt": "commit it", "should_trigger": True})
        self.assertEqual(se.main(["--json"], runner=lambda p: ["commit"]), 0)
        self.assertEqual(se.main(["--json"], runner=lambda p: []), 1)

    def test_results_saved_for_report(self):
        self.write("commit", {"prompt": "c", "should_trigger": True})
        se.main([], runner=lambda p: ["commit"])
        saved = json.loads((self.sdir / ".evals.json").read_text())["commit"]
        self.assertEqual((saved["precision"], saved["recall"], saved["cases"]), (1.0, 1.0, 1))

    def test_no_evals_is_not_a_failure(self):
        (self.sdir / "x").mkdir()
        self.assertEqual(se.main([], runner=lambda p: []), 0)

    def test_malformed_case_raises(self):
        self.write("commit", {"prompt": "x", "should_trigger": "yes"})
        with self.assertRaises(TypeError):
            se.load_cases(self.sdir, "commit")


if __name__ == "__main__":
    unittest.main()
