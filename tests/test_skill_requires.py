import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".claude" / "hooks"))
import skill_requires as sr


class Requires(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.sdir = Path(self.tmp.name)
        p = mock.patch.dict(os.environ, {"SKILLS_DIR": str(self.sdir)})
        p.start()
        self.addCleanup(p.stop)

    def skill(self, name, front=""):
        d = self.sdir / name
        d.mkdir()
        (d / "SKILL.md").write_text(f"---\nname: {name}\n{front}---\nbody\n")

    def test_missing_require_reported_mcp_ignored(self):
        self.skill("a")
        self.skill("b", "requires: [a, ghost, mcp:studio]\n")
        found = sr.issues(self.sdir)
        self.assertEqual([(i["skill"], i["detail"]) for i in found],
                         [("b", "requires unknown skill ghost")])

    def test_no_frontmatter_requires_is_clean(self):
        self.skill("a")
        self.assertEqual(sr.issues(self.sdir), [])
        self.assertEqual(sr.main([]), 0)

    def test_exit_code_and_skips(self):
        self.skill("b", "requires: [ghost]\n")
        (self.sdir / "synced" / "x").mkdir(parents=True)
        (self.sdir / ".trash").mkdir()
        self.assertEqual(sr.main(["--json"]), 1)


if __name__ == "__main__":
    unittest.main()
