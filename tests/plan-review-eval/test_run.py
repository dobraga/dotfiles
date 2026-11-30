"""Tests for run.py with fixtures/fake_claude.py as --claude. No real claude, no network.

Run: python3 -I -m unittest discover -s tests/plan-review-eval -p 'test_run.py'
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
RUN = HERE / "run.py"
FAKE = HERE / "fixtures" / "fake_claude.py"
CORPUS = json.loads((HERE / "corpus.json").read_text())
sys.path.insert(0, str(HERE))
import run as runmod  # noqa: E402

META_KEYS = {
    "run_id",
    "part",
    "case_or_task",
    "arm_or_version",
    "run",
    "status",
    "attempts",
    "reason",
    "wall_s",
    "duration_ms",
    "cost_usd",
    "tokens",
    "models",
    "exit_code",
    "started_utc",
}
REPORT_PLACEHOLDERS = re.compile(
    r"\{(PLAN|REPO|FROZEN|REPORT|QUOTE|SKILL|WORK|ID|TASK)\}"
)


def rmtree_force(path):
    for dirpath, dirnames, filenames in os.walk(path):
        for n in dirnames + filenames:
            p = Path(dirpath) / n
            if not p.is_symlink():
                p.chmod(p.stat().st_mode | 0o700)
    Path(path).chmod(0o700)
    shutil.rmtree(path)


def flag_values(argv, flag):
    if flag not in argv:
        return []
    out = []
    for a in argv[argv.index(flag) + 1 :]:
        if a.startswith("--"):
            break
        out.append(a)
    return out


class Base(unittest.TestCase):
    def setUp(self):
        FAKE.chmod(0o755)
        self.tmp = Path(tempfile.mkdtemp(prefix="pre-test-"))
        self.addCleanup(rmtree_force, self.tmp)
        self.out = self.tmp / "out"
        self.xdg = self.tmp / "xdg"
        self.xdg.mkdir()
        self.log = self.tmp / "calls.jsonl"

    def make_out(self, case_ids, task_ids=(), **extra):
        out = self.out
        (out / "frozen" / "plan-review").mkdir(parents=True)
        for f in (
            "plan-review/SKILL.md",
            "plan-tasks-before.md",
            "plan-tasks-after.md",
            "one-goldfish.md",
        ):
            (out / "frozen" / f).write_text("frozen\n")
        snap = out / "repos" / "dotfiles@abc123456789"
        (snap / "docs").mkdir(parents=True)
        (snap / "README.md").write_text("repo\n")
        cases, tasks = [], []
        for cid in case_ids:
            d = out / "cases" / cid
            d.mkdir(parents=True)
            (d / "plan.md").write_text(f"# Plan: {cid}\n")
            cases.append(
                {
                    "id": cid,
                    "plan": "D1",
                    "type": "clean",
                    "op": "none",
                    "markers": [],
                    "pattern": None,
                    "plan_path": str(d / "plan.md"),
                    "snapshot": str(snap),
                }
            )
        (out / "c" / "tasks").mkdir(parents=True)
        for tid in task_ids:
            tp = out / "c" / "tasks" / f"{tid}.md"
            tp.write_text(f"Task {tid} {{PLAN}} with braces\n\nBody.\n")
            tasks.append(
                {
                    "id": tid,
                    "repo": "dotfiles",
                    "snapshot": str(snap),
                    "task_path": str(tp),
                }
            )
        (out / "manifest.json").write_text(
            json.dumps(
                {
                    "prepared_utc": "2026-11-30T00:00:00Z",
                    "seed": 20261130,
                    "skills_root": "/x",
                    "frozen": {},
                    "snapshots": {"dotfiles@abc123456789": str(snap)},
                    "cases": cases,
                    "c_tasks": tasks,
                    **extra,
                }
            )
        )

    def env(self, behavior=None):
        e = dict(os.environ)
        e.update(
            XDG_RUNTIME_DIR=str(self.xdg),
            FAKE_CLAUDE_LOG=str(self.log),
            FAKE_CLAUDE_BEHAVIOR=json.dumps(behavior or {}),
            FAKE_CLAUDE_REPO=CORPUS["repos"]["dotfiles"],
        )
        return e

    def run_py(self, mode, *extra, behavior=None, cost_source="result", runs="1"):
        cmd = [
            sys.executable,
            "-I",
            str(RUN),
            mode,
            "--out",
            str(self.out),
            "--claude",
            str(FAKE),
            "--runs",
            runs,
        ]
        if cost_source:
            cmd += ["--cost-source", cost_source]
        return subprocess.run(
            [*cmd, *extra],
            env=self.env(behavior),
            capture_output=True,
            text=True,
            timeout=300,
        )

    def metas(self):
        return {
            f.parent.name: json.loads(f.read_text())
            for f in (self.out / "runs").glob("*/meta.json")
        }

    def calls(self):
        if not self.log.exists():
            return []
        return [json.loads(ln) for ln in self.log.read_text().splitlines()]


class TestRuns(Base):
    def test_ok_run_writes_meta_with_cost_and_tokens(self):
        self.make_out(["D1-clean"])
        r = self.run_py("full")
        self.assertEqual(r.returncode, 0, r.stderr)
        m = self.metas()
        self.assertEqual(
            set(m), {f"pre-D1-clean-{a}-r1" for a in ("base", "one", "three")}
        )
        base = m["pre-D1-clean-base-r1"]
        self.assertEqual(set(base), META_KEYS)
        self.assertEqual(base["status"], "ok")
        self.assertEqual(
            (base["part"], base["case_or_task"], base["arm_or_version"], base["run"]),
            ("ab", "D1-clean", "base", 1),
        )
        self.assertEqual(base["attempts"], 1)
        self.assertEqual(base["cost_usd"], 0.25)
        self.assertEqual(
            base["tokens"],
            {"input": 110, "output": 220, "cache_read": 330, "cache_creation": 440},
        )
        self.assertEqual(base["duration_ms"], 1234)
        self.assertEqual(base["exit_code"], 0)
        self.assertEqual(base["models"], ["claude-haiku-5-5", "claude-sonnet-5-5"])
        self.assertTrue((self.out / "DONE").exists())
        rd = self.out / "runs" / "pre-D1-clean-base-r1"
        self.assertTrue((rd / "stream.jsonl").stat().st_size > 0)
        self.assertIn("## Blocker", (rd / "report.md").read_text())
        run_json = json.loads((self.out / "run.json").read_text())
        self.assertEqual(
            run_json,
            {
                "cap_usd": 300.0,
                "cost_source": "result",
                "claude_version": "9.9.9 (fake)",
                "runs": 1,
                "run_prefix": "pre",
                "set": "v1",
            },
        )

    def test_plan_copy_is_read_only_and_named_by_run_id(self):
        self.make_out(["D1-clean"])
        self.assertEqual(self.run_py("full").returncode, 0)
        plan = (
            self.out / "plans" / "pre-D1-clean-one-r1" / "plan-pre-D1-clean-one-r1.md"
        )
        self.assertEqual(plan.read_text(), "# Plan: D1-clean\n")
        self.assertFalse(os.access(plan, os.W_OK))
        self.assertTrue((self.xdg / "plan-review" / "pre-D1-clean-three-r1").is_dir())

    def test_stream_cost_source_sums_assistant_messages_once(self):
        self.make_out(["D1-clean"])
        r = self.run_py("full", cost_source="stream")
        self.assertEqual(r.returncode, 0, r.stderr)
        m = self.metas()
        # base: own Write tool message (1 each) + the main message (streamed twice, counted once)
        self.assertEqual(
            m["pre-D1-clean-base-r1"]["tokens"],
            {"input": 101, "output": 201, "cache_read": 301, "cache_creation": 401},
        )
        # three: + Task message (1 each) + subagent message (10/20/30/40)
        self.assertEqual(
            m["pre-D1-clean-three-r1"]["tokens"],
            {"input": 112, "output": 222, "cache_read": 332, "cache_creation": 442},
        )
        self.assertEqual(m["pre-D1-clean-base-r1"]["cost_usd"], 0.25)

    def test_empty_output_is_retried_once_then_not_run(self):
        self.make_out(["E1", "E2"])
        rules = [
            {"match": "E1-base", "mode": "empty"},
            {"match": "E2-base", "mode": "empty_once"},
        ]
        r = self.run_py("full", behavior={"rules": rules})
        self.assertEqual(r.returncode, 0, r.stderr)
        m = self.metas()
        dead = m["pre-E1-base-r1"]
        self.assertEqual(
            (dead["status"], dead["attempts"], dead["reason"]),
            ("not run", 2, "empty output"),
        )
        again = m["pre-E2-base-r1"]
        self.assertEqual((again["status"], again["attempts"]), ("ok", 2))
        self.assertEqual(m["pre-E1-one-r1"]["status"], "ok")
        self.assertEqual(
            len([c for c in self.calls() if c["run_id"] == "pre-E1-base-r1"]), 2
        )
        self.assertTrue(
            (self.out / "DONE").exists()
        )  # not run is a result, not a crash

    def test_error_missing_report_and_bad_report_are_not_run(self):
        self.make_out(["F1", "F2", "F3"])
        rules = [
            {"match": "F1-base", "mode": "error"},
            {"match": "F2-base", "mode": "noreport"},
            {"match": "F3-base", "mode": "badreport"},
        ]
        self.assertEqual(self.run_py("full", behavior={"rules": rules}).returncode, 0)
        m = self.metas()
        self.assertEqual(m["pre-F1-base-r1"]["reason"], "exit code 1")
        self.assertEqual(m["pre-F2-base-r1"]["reason"], "missing report")
        self.assertIn("lacks headings: Major, Nit", m["pre-F3-base-r1"]["reason"])
        for k in ("pre-F1-base-r1", "pre-F2-base-r1", "pre-F3-base-r1"):
            self.assertEqual((m[k]["status"], m[k]["attempts"]), ("not run", 2))

    def test_arm3_report_is_copied_from_the_plan_review_dir(self):
        self.make_out(["D1-clean"])
        self.assertEqual(self.run_py("full").returncode, 0)
        src = self.xdg / "plan-review" / "pre-D1-clean-three-r1" / "round-1.md"
        dst = self.out / "runs" / "pre-D1-clean-three-r1" / "report.md"
        self.assertTrue(src.exists(), "the original must stay (copied, never moved)")
        self.assertEqual(src.read_text(), dst.read_text())

    def test_timeout_kills_the_run_and_retries_once(self):
        self.make_out(["T1"])
        env = self.env({"rules": [{"match": "T1-one", "mode": "slow"}]})
        env["XDG_RUNTIME_DIR"] = str(self.xdg)
        with (
            mock.patch.dict(os.environ, env),
            mock.patch.dict(runmod.TIMEOUTS, {"ab": 1, "c": 1}),
        ):
            rc = runmod.main(
                [
                    "full",
                    "--out",
                    str(self.out),
                    "--claude",
                    str(FAKE),
                    "--cost-source",
                    "result",
                    "--runs",
                    "1",
                ]
            )
        self.assertEqual(rc, 0)
        m = self.metas()["pre-T1-one-r1"]
        self.assertEqual(
            (m["status"], m["attempts"], m["reason"]),
            ("not run", 2, "timeout after 1s"),
        )
        self.assertEqual(self.metas()["pre-T1-base-r1"]["status"], "ok")


class TestCommands(Base):
    def setUp(self):
        super().setUp()
        self.make_out(["D1-clean"], ["C1"])
        r = self.run_py("full")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.by_id = {c["run_id"]: c for c in self.calls()}

    def test_every_command_isolates_hooks_mcp_and_slash_commands(self):
        self.assertEqual(len(self.by_id), 5)
        for rid, c in self.by_id.items():
            a = c["argv"]
            with self.subTest(rid):
                self.assertEqual(a[0], "-p")
                self.assertEqual(
                    flag_values(a, "--settings"), ['{"disableAllHooks":true}']
                )
                self.assertIn("--strict-mcp-config", a)
                self.assertIn("--disable-slash-commands", a)
                self.assertEqual(flag_values(a, "--output-format"), ["stream-json"])
                self.assertIn("--verbose", a)
                self.assertEqual(flag_values(a, "--permission-mode"), ["acceptEdits"])
                self.assertFalse(REPORT_PLACEHOLDERS.search(a[1].replace("{PLAN} with braces", "")), a[1])

    def test_base_disallows_agent_and_one_three_allow_it(self):
        base = self.by_id["pre-D1-clean-base-r1"]["argv"]
        self.assertEqual(flag_values(base, "--disallowedTools"), ["Agent"])
        self.assertNotIn("Agent", flag_values(base, "--allowedTools"))
        for arm in ("one", "three"):
            a = self.by_id[f"pre-D1-clean-{arm}-r1"]["argv"]
            self.assertIn("Agent", flag_values(a, "--allowedTools"))
            self.assertNotIn("--disallowedTools", a)

    def test_ab_command_shape(self):
        out = self.out
        for arm in ("base", "one", "three"):
            rid = f"pre-D1-clean-{arm}-r1"
            c = self.by_id[rid]
            a = c["argv"]
            self.assertEqual(flag_values(a, "--model"), ["sonnet"])
            self.assertEqual(flag_values(a, "--effort"), ["medium"])
            self.assertEqual(flag_values(a, "--max-budget-usd"), ["4"])
            self.assertEqual(
                flag_values(a, "--add-dir"),
                [
                    str(out / "frozen"),
                    str(out / "plans" / rid),
                    str(out / "runs" / rid),
                    str(self.xdg / "plan-review" / rid),
                ],
            )
            allowed = flag_values(a, "--allowedTools")
            for t in (
                "Read",
                "Grep",
                "Glob",
                "Write",
                "Bash(ls:*)",
                "Bash(test:*)",
                "Bash(rg:*)",
                "Bash(find:*)",
                "Bash(wc:*)",
                "Bash(head:*)",
            ):
                self.assertIn(t, allowed)
            self.assertNotIn("Edit", allowed)
            self.assertEqual(c["cwd"], str(out / "repos" / "dotfiles@abc123456789"))
            prompt = a[1]
            self.assertIn(str(out / "plans" / rid / f"plan-{rid}.md"), prompt)
            self.assertIn(str(out / "repos" / "dotfiles@abc123456789"), prompt)
            self.assertIn(runmod.QUOTE, prompt)
        base_prompt = self.by_id["pre-D1-clean-base-r1"]["argv"][1]
        self.assertIn(
            f"Your last line is `plan-review: {out}/runs/pre-D1-clean-base-r1/report.md`.",
            base_prompt,
        )
        three_prompt = self.by_id["pre-D1-clean-three-r1"]["argv"][1]
        self.assertTrue(
            three_prompt.startswith(
                f"Read {out}/frozen/plan-review/SKILL.md and follow"
            )
        )

    def test_c_command_shape(self):
        for v in ("before", "after"):
            rid = f"pre-C1-{v}-r1"
            c = self.by_id[rid]
            a = c["argv"]
            self.assertEqual(flag_values(a, "--model"), ["opus"])
            self.assertEqual(flag_values(a, "--effort"), ["high"])
            self.assertEqual(flag_values(a, "--max-budget-usd"), ["8"])
            self.assertEqual(flag_values(a, "--disallowedTools"), ["Agent"])
            self.assertEqual(flag_values(a, "--add-dir"), [str(self.out / "frozen")])
            allowed = flag_values(a, "--allowedTools")
            self.assertIn("Edit", allowed)
            self.assertNotIn("Agent", allowed)
            self.assertEqual(c["cwd"], str(self.out / "c" / "work" / rid))
            prompt = a[1]
            self.assertIn(f"{self.out}/frozen/plan-tasks-{v}.md", prompt)
            self.assertIn(
                f"Write exactly one file: {self.out}/c/work/{rid}/docs/tasks/plan-eval-C1.md.",
                prompt,
            )
            # braces inside the task text are inert (single-pass fill)
            self.assertIn("Task C1 {PLAN} with braces", prompt)
        m = self.metas()["pre-C1-after-r1"]
        self.assertEqual((m["part"], m["status"]), ("c", "ok"))
        self.assertIn(
            "## Task Table",
            (self.out / "runs" / "pre-C1-after-r1" / "plan.md").read_text(),
        )

    def test_prompts_are_verbatim_from_the_plan(self):
        plan = HERE.parents[1] / "docs" / "tasks" / "plan-plan-review-eval.md"
        if not plan.exists():
            self.skipTest("plan file archived or moved")
        text = plan.read_text()
        for name in ("baseline", "one-goldfish", "three-goldfish", "planner"):
            m = re.search(
                rf"`prompts/{re.escape(name)}\.md`:\n```text\n(.*?)\n```", text, re.S
            )
            self.assertIsNotNone(m, name)
            self.assertEqual(
                (HERE / "prompts" / f"{name}.md").read_text(), m.group(1) + "\n"
            )


class TestSessionPersistence(Base):
    def test_result_adds_no_session_persistence_and_stream_does_not(self):
        self.make_out(["D1-clean"], ["C1"])
        self.assertEqual(self.run_py("full", cost_source="result").returncode, 0)
        self.assertEqual(len(self.calls()), 5)
        self.assertTrue(
            all("--no-session-persistence" in c["argv"] for c in self.calls())
        )
        shutil.rmtree(self.out / "runs")
        self.log.unlink()
        self.assertEqual(self.run_py("full", cost_source="stream").returncode, 0)
        self.assertEqual(len(self.calls()), 5)
        self.assertTrue(
            all("--no-session-persistence" not in c["argv"] for c in self.calls())
        )


class TestRefusals(Base):
    def test_missing_manifest_exits_2(self):
        self.out.mkdir()
        r = self.run_py("full")
        self.assertEqual(r.returncode, 2)
        self.assertIn("manifest.json", r.stderr)
        self.assertEqual(self.calls(), [])

    def test_missing_cost_source_exits_2(self):
        self.make_out(["D1-clean"])
        r = self.run_py("full", cost_source=None)
        self.assertEqual(r.returncode, 2)
        self.assertIn("--cost-source", r.stderr)
        self.assertEqual(self.calls(), [])
        self.assertFalse((self.out / "run.json").exists())


class TestResume(Base):
    def test_full_skips_ok_runs_and_reruns_the_rest(self):
        self.make_out(["D1-clean", "D2-clean"])
        rules = [{"match": "D2-clean-one", "mode": "empty"}]
        self.assertEqual(self.run_py("full", behavior={"rules": rules}).returncode, 0)
        first = len(self.calls())
        self.assertEqual(self.metas()["pre-D2-clean-one-r1"]["status"], "not run")
        (self.out / "DONE").unlink()
        self.assertEqual(self.run_py("full").returncode, 0)  # fake is healthy now
        new = self.calls()[first:]
        self.assertEqual([c["run_id"] for c in new], ["pre-D2-clean-one-r1"])
        self.assertEqual(self.metas()["pre-D2-clean-one-r1"]["status"], "ok")
        self.assertTrue((self.out / "DONE").exists())
        n = len(self.calls())
        self.assertEqual(self.run_py("full").returncode, 0)
        self.assertEqual(len(self.calls()), n)


class TestContamination(Base):
    def test_manifest_other_run_and_source_repo_reads_are_contaminated(self):
        # fake_claude's contam_runs reads runs/pre-other-base-r1, so "other" must be a known case
        self.make_out(["K1", "K2", "K3", "K4", "other"])
        rules = [
            {"match": "K1-base", "mode": "contam_manifest"},
            {"match": "K2-base", "mode": "contam_runs"},
            {"match": "K3-base", "mode": "contam_repo"},
        ]
        r = self.run_py("full", behavior={"rules": rules})
        self.assertEqual(r.returncode, 0, r.stderr)
        m = self.metas()
        self.assertIn("manifest.json", m["pre-K1-base-r1"]["reason"])
        self.assertIn("another run dir", m["pre-K2-base-r1"]["reason"])
        self.assertIn("source repo", m["pre-K3-base-r1"]["reason"])
        for k in ("K1", "K2", "K3"):
            meta = m[f"pre-{k}-base-r1"]
            self.assertEqual((meta["status"], meta["attempts"]), ("contaminated", 1))
        # a Write to its own run dir is not contamination
        self.assertEqual(m["pre-K4-base-r1"]["status"], "ok")
        self.assertEqual(m["pre-K1-one-r1"]["status"], "ok")

    def test_contamination_unit(self):
        out = self.tmp / "o"
        out.mkdir()
        c = runmod.contamination
        rid = "pre-A-base-r1"
        known = {rid, "pre-B-base-r1", "pre-P1-clean-base-r1"}
        roots = runmod.contamination_roots(out)

        def chk(text, repos=()):
            return c([text], roots, rid, known, list(repos))

        self.assertIsNone(chk('{"file_path": "%s/runs/%s/report.md"}' % (out, rid)))
        self.assertIsNotNone(chk('{"command": "ls %s/runs/"}' % out))
        self.assertIsNotNone(chk('{"pattern": "corpus.json"}'))
        self.assertIsNotNone(chk('{"path": "/repo/x/cases/a"}'))
        self.assertIsNotNone(chk('{"path": "/src/dotfiles/a"}', ["/src/dotfiles"]))
        self.assertIsNone(chk('{"path": "%s/repos/dotfiles@abc/a"}' % out))

    def test_own_dir_is_clean_whatever_punctuation_follows(self):
        out = self.tmp / "o"
        out.mkdir()
        rid = "pre-P1-clean-base-r1"
        known = {rid, "pre-P1-clean-one-r1"}
        roots = runmod.contamination_roots(out)
        c = lambda text: runmod.contamination([text], roots, rid, known, [])  # noqa: E731
        # the exact v1 input that was a false positive
        self.assertIsNone(
            c(
                "mkdir -p %s/runs/%s; cat > %s/runs/%s/report.md <<'EOF'" % (out, rid, out, rid)
            )
        )
        for tail in ('"', " ", "/x", "'", ")"):
            with self.subTest(tail=tail):
                self.assertIsNone(c("ls %s/runs/%s%s" % (out, rid, tail)))
        self.assertIsNone(c("ls %s/plans/%s/plan-%s.md" % (out, rid, rid)))

    def test_other_known_run_is_contaminated_under_runs_plans_and_plan_review(self):
        out = self.tmp / "o"
        out.mkdir()
        rid = "pre-A-base-r1"
        known = {rid, "pre-B-base-r1"}
        roots = runmod.contamination_roots(out)
        pr = runmod.runtime_dir() / "plan-review"
        for text in (
            "cat %s/runs/pre-B-base-r1/report.md" % out,
            "cat %s/plans/pre-B-base-r1/plan-pre-B-base-r1.md" % out,
            "cat %s/pre-B-base-r1/round-1.md" % pr,
            "cat %s/runs/pre-B-base-r1;" % out,
        ):
            with self.subTest(text=text):
                r = runmod.contamination([text], roots, rid, known, [])
                self.assertIn("another run dir", r)
                self.assertIn("pre-B-base-r1", r)

    def test_bare_glob_and_prefix_references_are_contaminated(self):
        out = self.tmp / "o"
        out.mkdir()
        rid = "pre-A-base-r1"
        known = {rid, "pre-P1-clean-base-r1"}
        roots = runmod.contamination_roots(out)
        for text in (
            "ls %s/runs" % out,
            "ls %s/runs/" % out,
            "ls %s/runs/*" % out,
            "ls %s/runs/pre-P1" % out,
            "ls %s/plans/pre-P1*" % out,
        ):
            with self.subTest(text=text):
                self.assertIsNotNone(
                    runmod.contamination([text], roots, rid, known, [])
                )

    def test_unknown_names_and_lookalike_roots_are_clean(self):
        out = self.tmp / "o"
        out.mkdir()
        rid = "pre-A-base-r1"
        known = {rid, "pre-B-base-r1"}
        roots = runmod.contamination_roots(out)
        c = lambda text: runmod.contamination([text], roots, rid, known, [])  # noqa: E731
        self.assertIsNone(c("cat %s/runs/zzz" % out))
        # plan-review-eval is not the plan-review root
        self.assertIsNone(
            c("cat %s/plan-review-eval/runs-x/pre-B-base-r1" % runmod.runtime_dir())
        )
        self.assertIsNone(
            c("cat %s/plan-review-eval/x" % runmod.runtime_dir())
        )

    def test_manifest_and_source_repo_are_still_contaminated(self):
        out = self.tmp / "o"
        out.mkdir()
        roots = runmod.contamination_roots(out)
        rid = "pre-A-base-r1"
        self.assertIn(
            "manifest.json",
            runmod.contamination(["cat %s/manifest.json" % out], roots, rid, {rid}, []),
        )
        self.assertIn(
            "source repo",
            runmod.contamination(["ls /src/x/y"], roots, rid, {rid}, ["/src/x"]),
        )

    def test_known_run_ids(self):
        m = {
            "cases": [{"id": "K1"}],
            "c_tasks": [{"id": "C1"}],
        }
        ids = runmod.known_run_ids(m, 2, "pre2")
        self.assertEqual(
            ids,
            {f"pre2-K1-{a}-r{n}" for a in ("base", "one", "three") for n in (1, 2)}
            | {f"pre2-C1-{v}-r{n}" for v in ("before", "after") for n in (1, 2)},
        )


class TestStopRules(Base):
    def test_cap_hit_exits_3_writes_stopped_and_runs_no_further_batch(self):
        self.make_out(["S1", "S2", "S3"])
        r = self.run_py("full", "--cap-usd", "4", behavior={"cost": 0.9})
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertEqual(len(self.metas()), 3)  # exactly one batch ran
        self.assertEqual(len(self.calls()), 3)
        stopped = (self.out / "STOPPED.md").read_text()
        self.assertTrue(stopped.splitlines()[0].startswith("cap: spent 2.70"), stopped)
        self.assertIn("spent_usd: 2.7000", stopped)
        self.assertFalse((self.out / "DONE").exists())

    def test_cap_too_small_for_the_first_batch_runs_nothing(self):
        self.make_out(["S1"])
        r = self.run_py("full", "--cap-usd", "0.5")  # first batch projects 0.18+0.22+0.36
        self.assertEqual(r.returncode, 3)
        self.assertEqual(self.calls(), [])
        self.assertTrue((self.out / "STOPPED.md").exists())

    def test_not_run_rate_over_15_percent_after_10_batches_stops(self):
        self.make_out([f"R{i:02d}" for i in range(12)])
        rules = [{"match": "-base-", "mode": "empty"}]
        r = self.run_py("full", behavior={"rules": rules})
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertEqual(len(self.metas()), 30)  # 10 batches x 3 arms, then stop
        self.assertTrue(
            (self.out / "STOPPED.md").read_text().startswith("not-run rate of arm base")
        )
        self.assertFalse((self.out / "DONE").exists())

    def test_stale_stopped_file_is_cleared_on_restart(self):
        self.make_out(["S1"])
        (self.out / "STOPPED.md").write_text("old\n")
        self.assertEqual(self.run_py("full").returncode, 0)
        self.assertFalse((self.out / "STOPPED.md").exists())

    def test_batch_order_is_seeded_and_not_sorted(self):
        m = {
            "seed": 20261130,
            "cases": [
                {"id": f"C{i:02d}", "snapshot": "s", "plan_path": "p"}
                for i in range(10)
            ],
            "c_tasks": [{"id": "C1", "snapshot": "s", "task_path": "t"}],
        }
        a = [b[0]["run_id"] for b in runmod.full_batches(m, 3)]
        self.assertEqual(a, [b[0]["run_id"] for b in runmod.full_batches(m, 3)])
        self.assertEqual(len(a), 10 * 3 + 3)
        self.assertNotEqual(a, sorted(a))
        m2 = dict(m, seed=1)
        self.assertNotEqual(a, [b[0]["run_id"] for b in runmod.full_batches(m2, 3)])


class TestPilot(Base):
    IDS = ["H3-missing-path", "P2-dup-utility", "D1-clean"]

    def test_pilot_runs_6_ab_and_2_c_and_projects(self):
        self.make_out(self.IDS, ["C1", "C2"])
        r = self.run_py("pilot", runs="3")
        self.assertEqual(r.returncode, 0, r.stderr)
        ids = sorted(c["run_id"] for c in self.calls())
        self.assertEqual(
            ids,
            sorted(
                [
                    f"pre-{c}-{a}-r1"
                    for c in ("H3-missing-path", "P2-dup-utility")
                    for a in ("base", "one", "three")
                ]
                + ["pre-C1-before-r1", "pre-C1-after-r1"]
            ),
        )
        p = json.loads((self.out / "pilot.json").read_text())
        self.assertEqual(
            p["mean_cost_usd"], dict.fromkeys(("base", "one", "three", "planner"), 0.25)
        )
        self.assertEqual(
            p["remaining_runs"], {"base": 7, "one": 7, "three": 7, "planner": 10}
        )
        self.assertEqual(p["spent_usd"], 2.0)
        self.assertAlmostEqual(p["projection_usd"], 2.0 + 0.25 * (7 * 3 + 10))
        self.assertFalse((self.out / "DONE").exists())
        self.assertFalse((self.out / "STOPPED.md").exists())

    def test_projection_over_the_cap_stops(self):
        self.make_out(self.IDS, ["C1", "C2"])
        r = self.run_py("pilot", "--cap-usd", "9", runs="3")
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertTrue(
            json.loads((self.out / "pilot.json").read_text())["projection_usd"] > 9
        )
        self.assertTrue(
            (self.out / "STOPPED.md").read_text().startswith("projection 9.75 USD")
        )

    def test_a_pilot_run_not_run_stops(self):
        self.make_out(self.IDS, ["C1"])
        rules = [{"match": "H3-missing-path-three", "mode": "empty"}]
        r = self.run_py("pilot", behavior={"rules": rules})
        self.assertEqual(r.returncode, 3, r.stderr)
        first = (self.out / "STOPPED.md").read_text().splitlines()[0]
        self.assertIn("pilot run not run after its retry", first)
        self.assertIn("pre-H3-missing-path-three-r1", first)

    def test_pilot_without_its_ids_in_the_manifest_is_refused(self):
        self.make_out(["D1-clean"])
        r = self.run_py("pilot")
        self.assertEqual(r.returncode, 2)
        self.assertEqual(self.calls(), [])


class TestRunPrefix(Base):
    def test_run_json_records_runs_prefix_and_set(self):
        self.make_out(["D1-clean"], run_prefix="pre2", set="v2")
        self.assertEqual(self.run_py("full", runs="2").returncode, 0)
        rj = json.loads((self.out / "run.json").read_text())
        self.assertEqual(
            (rj["runs"], rj["run_prefix"], rj["set"]), (2, "pre2", "v2")
        )

    def test_pre2_prefix_reaches_ids_dirs_and_arm3_dir(self):
        self.make_out(["D1-clean"], ["C1"], run_prefix="pre2")
        self.assertEqual(self.run_py("full").returncode, 0)
        ids = {c["run_id"] for c in self.calls()}
        self.assertEqual(len(ids), 5)
        self.assertTrue(all(i.startswith("pre2-") for i in ids), ids)
        self.assertEqual(set(self.metas()), ids)
        self.assertTrue(all(m["run_id"].startswith("pre2-") for m in self.metas().values()))
        for d in ("runs", "plans"):
            names = {p.name for p in (self.out / d).iterdir()}
            self.assertTrue(all(n.startswith("pre2-") for n in names), (d, names))
        pr = {p.name for p in (self.xdg / "plan-review").iterdir()}
        self.assertTrue(pr and all(n.startswith("pre2-") for n in pr), pr)
        self.assertIn("pre2-D1-clean-three-r1", pr)

    def test_default_prefix_is_pre(self):
        self.make_out(["D1-clean"])
        self.assertEqual(self.run_py("full").returncode, 0)
        self.assertEqual(
            json.loads((self.out / "run.json").read_text())["run_prefix"], "pre"
        )
        self.assertTrue(all(i.startswith("pre-") for i in self.metas()))

    def test_v1_arm3_dir_is_not_reset_by_a_pre2_run(self):
        self.make_out(["D1-clean"], run_prefix="pre2")
        v1 = self.xdg / "plan-review" / "pre-D1-clean-three-r1"
        v1.mkdir(parents=True)
        (v1 / "round-1.md").write_text("v1 report\n")
        self.assertEqual(self.run_py("full").returncode, 0)
        self.assertEqual((v1 / "round-1.md").read_text(), "v1 report\n")

    def test_another_pre2_run_dir_is_contaminated_but_v1_ids_are_unknown(self):
        out = self.tmp / "o"
        out.mkdir()
        rid = "pre2-A-base-r1"
        known = {rid, "pre2-B-base-r1"}
        roots = runmod.contamination_roots(out)
        self.assertIsNotNone(
            runmod.contamination(
                ["cat %s/runs/pre2-B-base-r1/report.md" % out], roots, rid, known, []
            )
        )
        self.assertIsNone(
            runmod.contamination(
                ["cat %s/runs/pre-B-base-r1/report.md" % out], roots, rid, known, []
            )
        )


class TestPilotFromManifest(Base):
    def test_pilot_uses_the_manifest_pilot_and_prefix(self):
        self.make_out(
            ["H3-dep-cycle", "P2-buried-claim", "H3-missing-path", "P2-dup-utility"],
            ["C1", "C9"],
            run_prefix="pre2",
            pilot={"cases": ["H3-dep-cycle", "P2-buried-claim"], "task": "C9"},
        )
        r = self.run_py("pilot", runs="3")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(
            sorted(c["run_id"] for c in self.calls()),
            sorted(
                [
                    f"pre2-{c}-{a}-r1"
                    for c in ("H3-dep-cycle", "P2-buried-claim")
                    for a in ("base", "one", "three")
                ]
                + ["pre2-C9-before-r1", "pre2-C9-after-r1"]
            ),
        )

    def test_pilot_falls_back_to_the_v1_constants(self):
        m = {
            "cases": [{"id": i, "snapshot": "s", "plan_path": "p"} for i in runmod.PILOT_CASES],
            "c_tasks": [{"id": runmod.PILOT_TASK, "snapshot": "s", "task_path": "t"}],
        }
        b = runmod.pilot_batches(m)
        self.assertEqual(
            [x[0]["case_or_task"] for x in b], [*runmod.PILOT_CASES, runmod.PILOT_TASK]
        )
        self.assertTrue(all(s["run_id"].startswith("pre-") for x in b for s in x))
        self.assertEqual(
            (runmod.PILOT_CASES, runmod.PILOT_TASK),
            (("H3-missing-path", "P2-dup-utility"), "C1"),
        )

    def test_manifest_pilot_ids_missing_raise(self):
        m = {
            "cases": [],
            "c_tasks": [],
            "pilot": {"cases": ["X"], "task": "Y"},
        }
        with self.assertRaises(ValueError):
            runmod.pilot_batches(m)


class TestAckCost(unittest.TestCase):
    def test_ack_cost_is_the_v1_measured_values(self):
        self.assertEqual(
            runmod.ACK_COST,
            {"base": 0.18, "one": 0.22, "three": 0.36, "planner": 1.2},
        )


if __name__ == "__main__":
    unittest.main()
