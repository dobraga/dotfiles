import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HOOKS = Path(__file__).resolve().parent.parent / ".claude" / "hooks"
NUDGE = HOOKS / "context-nudge.py"


def run(script, payload, env_extra):
    env = {**os.environ, **env_extra}
    proc = subprocess.run(  # noqa: S603 - fixed local scripts
        [sys.executable, "-I", str(script)],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    assert proc.returncode == 0
    return json.loads(proc.stdout)["systemMessage"] if proc.stdout.strip() else None


class HookCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.cache = Path(self.tmp.name) / "cache"
        self.cache.mkdir()
        self.env = {
            "HC_TERMINAL_ID": "t1",
            "HERDR_STATUSLINE_DIR": str(self.cache),
            "CONTEXT_NUDGE_DIR": str(Path(self.tmp.name) / "markers"),
        }

    def write_cache(self, **fields):
        (self.cache / "t1.json").write_text(json.dumps({"terminal": "t1", **fields}))


class ContextNudgeTest(HookCase):
    def stop(self, session="s1"):
        return run(NUDGE, {"session_id": session}, self.env)

    def test_below_threshold_is_silent(self):
        self.write_cache(ctx_pct=40)
        self.assertIsNone(self.stop())

    def test_nudges_once_then_again_after_step(self):
        self.write_cache(ctx_pct=66)
        self.assertIn("66%", self.stop())
        self.assertIsNone(self.stop())
        self.write_cache(ctx_pct=70)
        self.assertIsNone(self.stop())
        self.write_cache(ctx_pct=77)
        self.assertIn("77%", self.stop())

    def test_sessions_are_independent(self):
        self.write_cache(ctx_pct=80)
        self.assertIsNotNone(self.stop("a"))
        self.assertIsNotNone(self.stop("b"))

    def test_missing_cache_or_terminal_fails_open(self):
        self.assertIsNone(self.stop())
        self.env["HC_TERMINAL_ID"] = ""
        self.assertIsNone(self.stop())

    def test_disabled(self):
        self.write_cache(ctx_pct=90)
        self.env["CONTEXT_NUDGE"] = "0"
        self.assertIsNone(self.stop())


if __name__ == "__main__":
    unittest.main()
