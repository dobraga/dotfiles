from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skills" / "code-review" / "scripts"
PREP_SCRIPT = SCRIPTS / "prepare_review.py"
BB_SCRIPT = ROOT / "skills" / "bitbucket" / "bb.py"
sys.path.insert(0, str(SCRIPTS))
import prepare_review as pr  # noqa: E402


SAMPLE_MULTI_DIFF = """\
diff --git a/src/app.py b/src/app.py
index 1111111..2222222 100644
--- a/src/app.py
+++ b/src/app.py
@@ -1,4 +1,5 @@
 def greet(name):
-    return "hi " + name
+    if not name:
+        return "hi"
+    return f"hi {name}"
diff --git a/src/added.py b/src/added.py
new file mode 100644
index 0000000..3333333
--- /dev/null
+++ b/src/added.py
@@ -0,0 +1,2 @@
+def ok():
+    return True
diff --git a/src/old.py b/src/old.py
deleted file mode 100644
index 4444444..0000000
--- a/src/old.py
+++ /dev/null
@@ -1,2 +0,0 @@
-def gone():
-    pass
diff --git a/src/before.py b/src/after.py
similarity index 80%
rename from src/before.py
rename to src/after.py
index 5555555..6666666 100644
--- a/src/before.py
+++ b/src/after.py
@@ -1 +1 @@
-x = 1
+x = 2
diff --git a/assets/logo.png b/assets/logo.png
index 7777777..8888888 100644
Binary files a/assets/logo.png and b/assets/logo.png differ
diff --git "a/dir/with spaces.py" "b/dir/with spaces.py"
new file mode 100644
--- /dev/null
+++ "b/dir/with spaces.py"
@@ -0,0 +1,1 @@
+val = 42
"""


def _fd(path: str, ins: int = 5, dels: int = 2, status: str = "modified", binary: bool = False, raw: str = "") -> pr.FileDiff:
    if not raw:
        raw = f"diff --git a/{path} b/{path}\n--- a/{path}\n+++ b/{path}\n@@ -1 +1 @@\n+x\n"
    return pr.FileDiff(
        path=path,
        old_path=path,
        status=status,
        insertions=ins,
        deletions=dels,
        is_binary=binary,
        raw_diff=raw,
    )


class ParseUnifiedDiffTest(unittest.TestCase):
    def test_parses_statuses_paths_and_accurate_churn(self) -> None:
        files = pr.parse_unified_diff(SAMPLE_MULTI_DIFF)
        by_path = {f.path: f for f in files}
        self.assertEqual(
            set(by_path),
            {"src/app.py", "src/added.py", "src/old.py", "src/after.py", "assets/logo.png", "dir/with spaces.py"},
        )

        mod = by_path["src/app.py"]
        self.assertEqual(mod.status, "modified")
        # Must NOT count --- a/... or +++ b/... headers
        self.assertEqual(mod.insertions, 3)
        self.assertEqual(mod.deletions, 1)

        added = by_path["src/added.py"]
        self.assertEqual(added.status, "added")
        self.assertEqual((added.insertions, added.deletions), (2, 0))

        deleted = by_path["src/old.py"]
        self.assertEqual(deleted.status, "deleted")
        self.assertEqual((deleted.insertions, deleted.deletions), (0, 2))

        renamed = by_path["src/after.py"]
        self.assertEqual(renamed.status, "renamed")
        self.assertEqual(renamed.old_path, "src/before.py")
        self.assertEqual((renamed.insertions, renamed.deletions), (1, 1))

        binary = by_path["assets/logo.png"]
        self.assertTrue(binary.is_binary)

        quoted = by_path["dir/with spaces.py"]
        self.assertEqual(quoted.status, "added")
        self.assertEqual(quoted.insertions, 1)


class ExclusionsAndTriggersTest(unittest.TestCase):
    def test_exclusions_and_include_tests(self) -> None:
        cases = [
            (_fd("deleted.py", ins=0, dels=10, status="deleted"), "deleted"),
            (_fd("img.png", ins=0, dels=0, binary=True), "binary"),
            (_fd(".env"), "secret"),
            (_fd(".env.production"), "secret"),
            (_fd("certs/server.key"), "secret"),
            (_fd(".env.example"), None),
            (_fd("node_modules/pkg/index.js"), "vendor_or_build"),
            (_fd("dist/bundle.js"), "vendor_or_build"),
            (_fd("package-lock.json"), "lockfile"),
            (_fd("uv.lock"), "lockfile"),
            (_fd("api/types.generated.ts"), "generated"),
            (_fd("static/app.min.js"), "generated"),
            (_fd("tests/test_foo.py"), "test"),
            (_fd("src/widget.test.tsx"), "test"),
            (_fd("pkg/handler_test.go"), "test"),
            (_fd("src/service.py", ins=1600, dels=0), "too_large"),
            (_fd("src/big.py", ins=10, dels=0, raw="x" * 2000), "too_large"),
            (_fd("docs/notes.md"), "user_exclude"),
            (_fd("src/service.py"), None),
        ]
        for fd, expected in cases:
            got = pr.classify_exclusion(
                fd,
                include_tests=False,
                extra_excludes=["docs/*.md"],
                max_file_lines=1500,
                max_file_bytes=1024,
            )
            self.assertEqual(got, expected, f"failed for {fd.path}")

        self.assertIsNone(
            pr.classify_exclusion(
                _fd("tests/test_foo.py"),
                include_tests=True,
                extra_excludes=[],
                max_file_lines=1500,
                max_file_bytes=1024,
            )
        )

    def test_manual_review_triggers(self) -> None:
        reviewable = [
            _fd("src/auth/jwt_validator.py", ins=15, dels=5),
            _fd("db/migrations/001_init.sql", ins=20, dels=0),
            _fd("Dockerfile.prod", ins=10, dels=2),
            _fd(".github/workflows/deploy.yml", ins=12, dels=1),
            _fd("src/billing/checkout.ts", ins=10, dels=0),
            _fd("src/engine/rewrite.py", ins=200, dels=60),
            _fd("src/engine/cleanup.py", ins=10, dels=105),
            _fd("src/utils/strings.py", ins=12, dels=3),
        ]
        excluded = [
            (_fd("src/huge_parser.py", ins=1800, dels=50), "too_large"),
            (_fd("package-lock.json", ins=500, dels=200), "lockfile"),
        ]
        triggers = pr.detect_manual_triggers(reviewable, excluded)
        by_path = {t["path"]: t for t in triggers}

        self.assertIn("excluded-too-large", by_path["src/huge_parser.py"]["reasons"])
        self.assertNotIn("package-lock.json", by_path)
        for critical in (
            "src/auth/jwt_validator.py",
            "db/migrations/001_init.sql",
            "Dockerfile.prod",
            ".github/workflows/deploy.yml",
            "src/billing/checkout.ts",
        ):
            self.assertIn("critical-path", by_path[critical]["reasons"], critical)

        self.assertIn("heavy-churn", by_path["src/engine/rewrite.py"]["reasons"])
        self.assertIn("heavy-churn", by_path["src/engine/cleanup.py"]["reasons"])
        self.assertNotIn("src/utils/strings.py", by_path)


class GroupingAndBundleTest(unittest.TestCase):
    def test_grouping_modes(self) -> None:
        self.assertEqual(pr.group_files([], 4, 200, 8, 400), [])

        single = pr.group_files([_fd("src/a.py", ins=10, dels=2)], 4, 200, 8, 400)
        self.assertEqual(len(single), 1)
        self.assertEqual(single[0].label, "src/a.py")

        small = pr.group_files(
            [_fd("a.py", 20, 5), _fd("b/c.py", 30, 10)],
            bundle_max_files=4,
            bundle_max_lines=200,
            max_group_files=8,
            max_group_lines=400,
        )
        self.assertEqual(len(small), 1)
        self.assertEqual(small[0].label, "small change set")

        large = [
            _fd("api/v1/a.py", 150, 0),
            _fd("api/v1/b.py", 150, 0),
            _fd("api/v1/c.py", 150, 0),
            _fd("api/v2/d.py", 60, 0),
            _fd("worker/huge.py", 500, 0),
            _fd("worker/small.py", 40, 0),
        ]
        groups = pr.group_files(large, bundle_max_files=4, bundle_max_lines=200, max_group_files=8, max_group_lines=400)
        self.assertGreaterEqual(len(groups), 4)
        flat_paths = [f.path for g in groups for f in g.files]
        self.assertEqual(sorted(flat_paths), sorted(f.path for f in large))
        for g in groups:
            if len(g.files) > 1:
                self.assertLessEqual(g.changed_lines, 400)
                self.assertLessEqual(len(g.files), 8)
            if "worker/huge.py" in [f.path for f in g.files]:
                self.assertEqual(len(g.files), 1)

    def test_bundle_includes_other_changed_files(self) -> None:
        f1 = _fd("api/one.py", 10, 1)
        f2 = _fd("worker/two.py", 20, 2)
        with tempfile.TemporaryDirectory() as tmp:
            b1 = pr._write_bundle(Path(tmp), pr.Group(1, "api", [f1]), [f1, f2], None, ["Check auth"])
            content = b1.read_text(encoding="utf-8")
            self.assertIn("<other_changed_files>\n- worker/two.py (+20/-2, modified)\n</other_changed_files>", content)
            self.assertIn("<repo_rules>\nCheck auth\n---", content)
            self.assertIn('<file path="api/one.py"', content)

    def test_bundle_includes_changed_test_files_metadata(self) -> None:
        f1 = _fd("api/one.py", 10, 1)
        t1 = _fd("tests/test_one.py", 4, 0, status="added")
        with tempfile.TemporaryDirectory() as tmp:
            b1 = pr._write_bundle(
                Path(tmp),
                pr.Group(1, "api", [f1]),
                [f1],
                None,
                [],
                excluded_tests=[t1],
            )
            content = b1.read_text(encoding="utf-8")
            self.assertIn(
                "<changed_test_files>\n- tests/test_one.py (+4/-0, added)\n</changed_test_files>",
                content,
            )
            self.assertLess(
                content.index("<other_changed_files>"),
                content.index("<changed_test_files>"),
            )
            self.assertLess(
                content.index("</changed_test_files>"),
                content.index("<review_files>"),
            )

        with tempfile.TemporaryDirectory() as tmp:
            b2 = pr._write_bundle(Path(tmp), pr.Group(1, "api", [f1]), [f1], None, [])
            self.assertNotIn("<changed_test_files>", b2.read_text(encoding="utf-8"))


class GitCliIntegrationTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name) / "repo"
        self.out = Path(self.tmp.name) / "out"
        self.repo.mkdir()
        self._git("init", "-b", "main")
        self._git("config", "user.email", "test@example.com")
        self._git("config", "user.name", "Tester")

    def _git(self, *args: str) -> str:
        proc = subprocess.run(
            ["git", *args],
            cwd=str(self.repo),
            capture_output=True,
            text=True,
            check=True,
        )
        return proc.stdout.strip()

    def _run_prep(self, *args: str) -> dict:
        proc = subprocess.run(
            [sys.executable, "-I", str(PREP_SCRIPT), "--repo", str(self.repo), "--out-dir", str(self.out), *args],
            capture_output=True,
            text=True,
            check=True,
        )
        return json.loads(proc.stdout)

    def test_unborn_workspace_and_gitignore(self) -> None:
        (self.repo / ".gitignore").write_text("ignored.py\n", encoding="utf-8")
        (self.repo / "ignored.py").write_text("secret = 1\n", encoding="utf-8")
        (self.repo / "main.py").write_text("print('ok')\n", encoding="utf-8")
        (self.repo / "staged.py").write_text("x = 1\n", encoding="utf-8")
        self._git("add", ".gitignore", "staged.py")

        manifest = self._run_prep("--mode", "workspace")
        reviewed = [f for g in manifest["groups"] for f in g["files"]]
        self.assertEqual(sorted(reviewed), [".gitignore", "main.py", "staged.py"])
        self.assertNotIn("ignored.py", reviewed)

    def test_workspace_range_commit_diff_file_and_rules(self) -> None:
        (self.repo / "app.py").write_text("a = 1\n", encoding="utf-8")
        (self.repo / "package-lock.json").write_text("{}\n", encoding="utf-8")
        (self.repo / ".opencodereview").mkdir()
        (self.repo / ".opencodereview" / "rule.json").write_text(
            json.dumps({"rules": [{"path": "src/*.py", "rule": "Always validate inputs."}]}),
            encoding="utf-8",
        )
        self._git("add", ".")
        self._git("commit", "-m", "init")

        # Feature branch commit
        self._git("checkout", "-b", "feat")
        (self.repo / "src").mkdir()
        (self.repo / "src" / "handler.py").write_text("def handle(x):\n    return x\n", encoding="utf-8")
        (self.repo / "tests").mkdir()
        (self.repo / "tests" / "test_handler.py").write_text("def test_ok():\n    assert True\n", encoding="utf-8")
        self._git("add", ".")
        self._git("commit", "-m", "add handler")
        feat_sha = self._git("rev-parse", "HEAD")

        # Uncommitted edit (must NOT appear in range/commit modes, MUST appear in workspace mode)
        (self.repo / "app.py").write_text("a = 2\n", encoding="utf-8")
        (self.repo / "new_untracked.py").write_text("y = 3\n", encoding="utf-8")

        ws = self._run_prep("--mode", "workspace")
        ws_files = sorted(f for g in ws["groups"] for f in g["files"])
        self.assertEqual(ws_files, ["app.py", "new_untracked.py"])

        out_range = Path(self.tmp.name) / "out_range"
        proc_range = subprocess.run(
            [sys.executable, "-I", str(PREP_SCRIPT), "--repo", str(self.repo), "--out-dir", str(out_range), "--from", "main"],
            capture_output=True,
            text=True,
            check=True,
        )
        rng = json.loads(proc_range.stdout)
        rng_files = [f for g in rng["groups"] for f in g["files"]]
        self.assertEqual(rng_files, ["src/handler.py"])
        self.assertEqual(rng["excluded_counts"].get("test"), 1)
        bundle_txt = Path(rng["groups"][0]["bundle_path"]).read_text(encoding="utf-8")
        self.assertIn("Always validate inputs.", bundle_txt)
        self.assertTrue((out_range / "manifest.json").is_file())
        manifest_txt = (out_range / "manifest.json").read_text(encoding="utf-8")
        self.assertEqual(json.loads(manifest_txt)["run_dir"], str(out_range.resolve()))
        self.assertIn("<changed_test_files>\n- tests/test_handler.py", bundle_txt)

        out_commit = Path(self.tmp.name) / "out_commit"
        proc_commit = subprocess.run(
            [sys.executable, "-I", str(PREP_SCRIPT), "--repo", str(self.repo), "--out-dir", str(out_commit), "--commit", feat_sha],
            capture_output=True,
            text=True,
            check=True,
        )
        cmt = json.loads(proc_commit.stdout)
        self.assertEqual([f for g in cmt["groups"] for f in g["files"]], ["src/handler.py"])

        diff_file = Path(self.tmp.name) / "pr.diff"
        diff_file.write_text(SAMPLE_MULTI_DIFF, encoding="utf-8")
        out_df = Path(self.tmp.name) / "out_df"
        proc_df = subprocess.run(
            [sys.executable, "-I", str(PREP_SCRIPT), "--out-dir", str(out_df), "--diff-file", str(diff_file)],
            capture_output=True,
            text=True,
            check=True,
        )
        df = json.loads(proc_df.stdout)
        self.assertEqual(df["mode"], "diff-file")
        self.assertEqual(df["excluded_counts"].get("deleted"), 1)
        self.assertEqual(df["excluded_counts"].get("binary"), 1)
        self.assertEqual(df["reviewable_count"], 4)


class BitbucketDiffCliTest(unittest.TestCase):
    def test_bb_diff_help(self) -> None:
        uv = shutil.which("uv")
        if not uv:
            self.skipTest("uv not installed")
        proc = subprocess.run(
            [uv, "run", "--offline", str(BB_SCRIPT), "diff", "--help"],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0 and "cache" in proc.stderr.lower():
            self.skipTest(f"uv offline cache unavailable: {proc.stderr.strip()}")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("ref", proc.stdout.lower())


if __name__ == "__main__":
    unittest.main()
