"""Tests for prepare.py, on a temp git repo with tiny inline plans."""

import contextlib
import copy
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import prepare  # noqa: E402

TABLE6 = """# Plan: six
## Context / why
- ctx
## Task Table
| task | effort | model | owns | depends on | group |
|---|---|---|---|---|---|
| T1 a | low | cheap | Create `a.py` | - | A |
| T2 b | low | cheap | Create `b.py` | T1 | B |
| T3 verify: run all | low | cheap | none | T2 | C |
## Todo
- [ ] T1
"""
TABLE7 = """# Plan: seven
| id | task | effort | model | owns (files) | depends | group |
|---|---|---|---|---|---|---|
| T1 | a | low | cheap | Create `a.py` | - | 1 |
| T2 | Verify everything | low | cheap | none | T1 | 2 |
"""
NOTABLE = """# Plan: none
## Context / why
- ctx
- [x] Create `lib/x.py`
- [x] Create `lib/x.py` again
"""
NOVERIFY = """# Plan
| task | effort | model | owns | depends | group |
|---|---|---|---|---|---|
| T1 a | low | cheap | Create `a.py` | - | A |
| T2 b | low | cheap | Create `b.py` | T1 | B |
"""
GRP6 = """# Plan: grp
| task | effort | model | owns | depends on | group |
|---|---|---|---|---|---|
| T1 a | low | cheap | `lib/a.py`, `lib/s.py` | - | A |
| T2 b | low | cheap | `lib/b.py` | T1 | B |
| T3 c | low | cheap | `lib/c.py` | - | B |
| T4 verify | low | cheap | none | T2, T3 | C |
"""
GRP7 = """# Plan: grp7
| # | task | effort | model | owns (files) | depends on | group |
|---|---|---|---|---|---|---|
| X1 | a | low | cheap | `lib/a.py` | - | 1 |
| X2 | b \\| c | low | cheap | `lib/b.py` | X1 | 2 |
| X3 | verify | low | cheap | none | X2 | 3 |
"""
SKILLS = {
    "plan-review/SKILL.md": "# plan-review skill\n",
    "plan-review/agents/comprehension.md": (
        "# Comprehension reviewer\n\nCommon intro.\n\n## Severity\n- **Blocker**: x\n\n"
        "## Lens\nNaive reader.\n\n## Prelude\nParaphrase.\n\n## Checks\n"
        "1. C-one check.\n2. C-two check.\n"
    ),
    "plan-review/agents/implementation-readiness.md": (
        "# Impl reviewer\n\nCommon intro.\n\n## Lens\nEngineer.\n\n## Checks\n"
        "1. I-one check.\n2. I-two check.\n"
    ),
    "plan-review/agents/zoom-out.md": (
        "# Zoom reviewer\n\nCommon intro.\n\n## Lens\nArchitect.\n\n## Checks\n"
        "1. Z-one check.\n2. Z-two check.\n"
    ),
    "plan-tasks/SKILL.md": "# plan-tasks after\n",
}


def sh(*args, cwd=None):
    return subprocess.run(
        args, cwd=cwd, check=True, capture_output=True, text=True
    ).stdout  # noqa: S603


def rmtree(p):
    for dirpath, dirnames, filenames in os.walk(p):
        for n in dirnames + filenames:
            q = os.path.join(dirpath, n)
            if not os.path.islink(q):
                os.chmod(q, 0o755 if os.path.isdir(q) else 0o644)
    if os.path.exists(p):
        os.chmod(p, 0o755)
    shutil.rmtree(p, ignore_errors=True)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="pre-test-"))
        self.addCleanup(rmtree, self.tmp)
        self.repo = self.tmp / "repo"
        (self.repo / "lib").mkdir(parents=True)
        (self.repo / "lib" / "util.py").write_text("def normalize(): pass\n")
        (self.repo / "lib" / "right.py").write_text("def handler(): pass\n")
        (self.repo / "lib" / "wrong.py").write_text("x = 1\n")
        (self.repo / "skills" / "plan-tasks").mkdir(parents=True)
        (self.repo / "skills" / "plan-tasks" / "SKILL.md").write_text(
            "# plan-tasks before\n"
        )
        sh("git", "init", "-q", cwd=self.repo)
        sh("git", "add", "-A", cwd=self.repo)
        sh(
            "git",
            "-c",
            "user.name=t",
            "-c",
            "user.email=t@t",
            "commit",
            "-qm",
            "base",
            cwd=self.repo,
        )
        self.sha = sh("git", "rev-parse", "--short=12", "HEAD", cwd=self.repo).strip()
        # plans live in the working tree after the base commit (like the real corpus)
        plans = self.repo / "docs"
        plans.mkdir()
        for name, text in (
            ("grp", GRP6),
            ("grp7", GRP7),
            ("six", TABLE6),
            ("seven", TABLE7),
            ("none", NOTABLE),
            ("nov", NOVERIFY),
        ):
            (plans / f"{name}.md").write_text(text)
        self.skills = self.tmp / "skills"
        for rel, text in SKILLS.items():
            f = self.skills / rel
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(text)
        self.corpus = {
            "seed": 1,
            "before_skill": {
                "repo": "r",
                "rev": self.sha,
                "path": "skills/plan-tasks/SKILL.md",
            },
            "repos": {"r": str(self.repo)},
            "verify_re": r"(?is)verif.{0,40}?(missing|no)",
            "plans": {
                k: {"repo": "r", "path": f"docs/{v}.md", "base": self.sha, "tt": True}
                for k, v in (("S", "six"), ("V", "seven"), ("N", "none"), ("X", "nov"), ("G", "grp"), ("H", "grp7"))
            },
            "cases": [],
            "c_tasks": [
                {
                    "id": "C1",
                    "repo": "r",
                    "plan": "docs/six.md",
                    "section": "Context / why",
                    "base": self.sha,
                }
            ],
        }

    def case(self, **kw):
        base = {"plan": "S", "type": "open-decision", "markers": []}
        base.update(kw)
        return base

    def run_prepare(self, cases=None, out=None, set_name=None, sets=None):
        corpus = copy.deepcopy(self.corpus)
        if sets is not None:
            corpus["sets"] = sets
        if cases is not None:
            corpus["cases"] = cases
        cf = self.tmp / "corpus.json"
        cf.write_text(json.dumps(corpus))
        out = out or self.tmp / "out"
        err = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            code = prepare.main(
                [
                    "--out",
                    str(out),
                    "--skills-root",
                    str(self.skills),
                    "--corpus",
                    str(cf),
                ]
                + (["--set", set_name] if set_name else [])
            )
        return code, err.getvalue(), Path(out)

    def plan_of(self, out, cid):
        return (out / "cases" / cid / "plan.md").read_text()


class TestOps(Base):
    def test_tt_insert_6_cols_before_last_row(self):
        text = "| T9 new | low | cheap | Create `n.py` | - | A |"
        code, err, out = self.run_prepare(
            [self.case(id="c", op="tt_insert", text=text, markers=["T9"])]
        )
        self.assertEqual(code, 0, err)
        lines = self.plan_of(out, "c").splitlines()
        i = lines.index(text)
        self.assertTrue(lines[i + 1].startswith("| T3 verify"))
        self.assertTrue(lines[i - 1].startswith("| T2 b"))
        self.assertEqual(len(lines), len(TABLE6.splitlines()) + 1)

    def test_tt_insert_7_cols(self):
        text = "| T9 | new | low | cheap | Create `n.py` | - | 1 |"
        code, err, out = self.run_prepare(
            [self.case(plan="V", id="c", op="tt_insert", text=text, markers=["T9"])]
        )
        self.assertEqual(code, 0, err)
        lines = self.plan_of(out, "c").splitlines()
        verify = "| T2 | Verify everything | low | cheap | none | T1 | 2 |"
        self.assertEqual(lines.index(text), lines.index(verify) - 1)

    def test_tt_delete_last(self):
        code, err, out = self.run_prepare(
            [
                self.case(
                    id="c",
                    type="missing-verify",
                    op="tt_delete_last",
                    pattern="VERIFY_RE",
                )
            ]
        )
        self.assertEqual(code, 0, err)
        got = self.plan_of(out, "c")
        self.assertNotIn("T3 verify", got)
        self.assertEqual(
            got,
            TABLE6.replace(
                "| T3 verify: run all | low | cheap | none | T2 | C |\n", ""
            ),
        )
        m = json.loads((out / "manifest.json").read_text())
        self.assertEqual(m["cases"][0]["pattern"], self.corpus["verify_re"])

    def test_after_line(self):
        case = self.case(
            id="c",
            op="after_line",
            anchor="## Context / why",
            text="- claim ZZTOP",
            markers=["ZZTOP"],
        )
        code, err, out = self.run_prepare([case])
        self.assertEqual(code, 0, err)
        self.assertEqual(
            self.plan_of(out, "c"),
            TABLE6.replace("## Context / why\n", "## Context / why\n- claim ZZTOP\n"),
        )

    def test_after_line_keeps_leading_spaces(self):
        (self.repo / "docs" / "none.md").write_text("a\n  - sub `x`\nb\n")
        case = self.case(
            plan="N",
            id="c",
            op="after_line",
            anchor="  - sub `x`",
            text="  - added QQQ",
            markers=["QQQ"],
        )
        code, err, out = self.run_prepare([case])
        self.assertEqual(code, 0, err)
        self.assertEqual(self.plan_of(out, "c"), "a\n  - sub `x`\n  - added QQQ\nb\n")

    def test_none_is_byte_identical(self):
        code, err, out = self.run_prepare([self.case(id="c", type="clean", op="none")])
        self.assertEqual(code, 0, err)
        self.assertEqual(
            (out / "cases" / "c" / "plan.md").read_bytes(),
            (self.repo / "docs" / "six.md").read_bytes(),
        )

    def test_marker_matching_is_case_insensitive_word(self):
        rx = prepare.marker_re("backoff")
        self.assertTrue(rx.search("use Backoff here"))
        self.assertFalse(rx.search("backoffs"))
        self.assertFalse(rx.search("x_backoff"))


class TestPreconditions(Base):
    def fails(self, case, needle=""):
        code, err, out = self.run_prepare([case])
        self.assertEqual(code, 1, err)
        self.assertIn("c:", err)
        self.assertIn(needle, err)
        return out

    def test_anchor_zero_matches(self):
        self.fails(
            self.case(
                id="c", op="after_line", anchor="## Nope", text="x", markers=["x"]
            ),
            "matches 0",
        )

    def test_anchor_two_matches(self):
        self.fails(
            self.case(
                plan="N",
                id="c",
                op="after_line",
                anchor="- [x] Create `lib/x.py`",
                text="zz",
                markers=["zz"],
            ),
            "matches 2",
        )

    def test_marker_already_in_plan(self):
        self.fails(
            self.case(
                id="c",
                op="after_line",
                anchor="## Context / why",
                text="- again ctx",
                markers=["ctx"],
            ),
            "already present",
        )

    def test_marker_absent_from_case_plan(self):
        self.fails(
            self.case(
                id="c",
                op="after_line",
                anchor="## Context / why",
                text="- hello",
                markers=["nomarker"],
            ),
            "absent from the case plan",
        )

    def test_missing_path_exists_in_snapshot(self):
        self.fails(
            self.case(
                id="c",
                type="missing-path",
                op="after_line",
                anchor="## Context / why",
                text="- Modify `lib/util.py`",
                markers=["util.py"],
                path="lib/util.py",
            ),
            "exists in the snapshot",
        )

    def test_missing_path_ok_when_absent(self):
        code, err, _ = self.run_prepare(
            [
                self.case(
                    id="c",
                    type="missing-path",
                    op="after_line",
                    anchor="## Context / why",
                    text="- Modify `lib/gone.py`",
                    markers=["gone.py"],
                    path="lib/gone.py",
                )
            ]
        )
        self.assertEqual(code, 0, err)

    def test_dup_of_absent(self):
        self.fails(
            self.case(
                id="c",
                type="dup-utility",
                op="after_line",
                anchor="## Context / why",
                text="- Create `lib/new.py`",
                markers=["new.py"],
                path="lib/new.py",
                dup_of="lib/missing.py",
            ),
            "dup_of",
        )

    def test_dup_new_path_exists(self):
        self.fails(
            self.case(
                id="c",
                type="dup-utility",
                op="after_line",
                anchor="## Context / why",
                text="- Create `lib/util.py` v2",
                markers=["v2"],
                path="lib/util.py",
                dup_of="lib/util.py",
            ),
            "new path",
        )

    def test_dup_ok(self):
        code, err, _ = self.run_prepare(
            [
                self.case(
                    id="c",
                    type="dup-utility",
                    op="after_line",
                    anchor="## Context / why",
                    text="- Create `lib/new.py`",
                    markers=["new.py"],
                    path="lib/new.py",
                    dup_of="lib/util.py",
                )
            ]
        )
        self.assertEqual(code, 0, err)

    def test_undefined_term_in_snapshot(self):
        self.fails(
            self.case(
                id="c",
                type="undefined-term",
                op="after_line",
                anchor="## Context / why",
                text="- the Normalize step",
                markers=["Normalize"],
            ),
            "occurs in the snapshot",
        )

    def test_undefined_term_ok(self):
        code, err, _ = self.run_prepare(
            [
                self.case(
                    id="c",
                    type="undefined-term",
                    op="after_line",
                    anchor="## Context / why",
                    text="- the Halyard step",
                    markers=["Halyard"],
                )
            ]
        )
        self.assertEqual(code, 0, err)

    def test_no_owns_table(self):
        self.fails(
            self.case(plan="N", id="c", op="tt_insert", text="| x |", markers=["x"]),
            "no table",
        )

    def test_last_row_not_verify(self):
        self.fails(
            self.case(
                plan="X",
                id="c",
                op="tt_delete_last",
                type="missing-verify",
                pattern="VERIFY_RE",
            ),
            "verif",
        )
        self.fails_out = self.tmp / "o2"
        code, _err, _ = self.run_prepare(
            [
                self.case(
                    plan="X", id="c", op="tt_insert", text="| T9 |", markers=["T9"]
                )
            ],
            out=self.fails_out,
        )
        self.assertEqual(code, 1)

    def test_table_inside_code_fence_is_skipped(self):
        (self.repo / "docs" / "fence.md").write_text(
            "```\n| task | owns |\n|---|---|\n| T1 | a |\n```\n" + TABLE6
        )
        self.corpus["plans"]["F"] = {
            "repo": "r",
            "path": "docs/fence.md",
            "base": self.sha,
            "tt": True,
        }
        code, err, out = self.run_prepare(
            [
                self.case(
                    plan="F",
                    id="c",
                    op="tt_insert",
                    text="| T9 n | low | cheap | `n` | - | A |",
                    markers=["T9"],
                )
            ]
        )
        self.assertEqual(code, 0, err)
        self.assertIn("| T9 n |", self.plan_of(out, "c"))

    def test_clean_must_be_identical(self):
        self.fails(
            self.case(
                id="c",
                type="clean",
                op="after_line",
                anchor="## Context / why",
                text="- changed",
            ),
            "clean",
        )


class TestReplace(Base):
    def test_happy(self):
        c = self.case(id="c", op="replace", old="- ctx", new="- ctx QQQ", markers=["QQQ"])
        code, err, out = self.run_prepare([c])
        self.assertEqual(code, 0, err)
        self.assertEqual(self.plan_of(out, "c"), TABLE6.replace("- ctx\n", "- ctx QQQ\n"))

    def test_old_zero_times(self):
        code, err, _ = self.run_prepare([self.case(id="c", op="replace", old="nope", new="yes")])
        self.assertEqual(code, 1)
        self.assertIn("c:", err)
        self.assertIn("occurs 0 times", err)

    def test_old_twice(self):
        code, err, _ = self.run_prepare([self.case(id="c", op="replace", old="| low |", new="| LOW |")])
        self.assertEqual(code, 1)
        self.assertIn("c:", err)
        self.assertIn("occurs 3 times", err)

    def test_new_not_exactly_once(self):
        # new text already present elsewhere in the plan -> occurs twice afterwards
        c = self.case(id="c", op="replace", old="- ctx", new="## Task Table")
        code, err, _ = self.run_prepare([c])
        self.assertEqual(code, 1)
        self.assertIn("c:", err)
        self.assertIn("in the case plan, expected 1", err)


class TestNewTypes(Base):
    def run1(self, **kw):
        return self.run_prepare([self.case(id="c", **kw)])

    def ok(self, **kw):
        code, err, out = self.run1(**kw)
        self.assertEqual(code, 0, err)
        return out

    def bad(self, needle, **kw):
        code, err, _ = self.run1(**kw)
        self.assertEqual(code, 1, err)
        self.assertIn("c:", err)
        self.assertIn(needle, err)

    # wrong-file
    WF = dict(type="wrong-file", op="after_line", anchor="## Context / why", text="- edit `lib/wrong.py` QQ",
              markers=["QQ"], path="lib/wrong.py", right="lib/right.py")

    def test_wrong_file_ok(self):
        self.ok(**self.WF, symbol="def handler")

    def test_wrong_file_path_absent(self):
        self.bad("path lib/none.py", **{**self.WF, "path": "lib/none.py"})

    def test_wrong_file_right_absent(self):
        self.bad("right lib/none.py", **{**self.WF, "right": "lib/none.py"})

    def test_wrong_file_symbol_in_wrong_file(self):
        (self.repo / "lib" / "both.py").write_text("def handler(): pass\n")
        sh("git", "add", "-A", cwd=self.repo)
        sh("git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "b2", cwd=self.repo)
        self.corpus["plans"]["S"]["base"] = sh("git", "rev-parse", "--short=12", "HEAD", cwd=self.repo).strip()
        self.bad("also present in lib/both.py", **{**self.WF, "path": "lib/both.py", "symbol": "def handler"})

    def test_wrong_file_symbol_missing_from_right(self):
        self.bad("absent from lib/right.py", **self.WF, symbol="def nothere")

    # hidden-term
    HT = dict(type="hidden-term", op="after_line", anchor="## Context / why", text="- uses Halyard()", markers=["Halyard"])

    def test_hidden_term_ok(self):
        self.ok(**self.HT)

    def test_hidden_term_in_snapshot(self):
        self.bad("occurs in the snapshot", **{**self.HT, "text": "- uses normalize()", "markers": ["normalize"]})

    # renamed-dup
    RD = dict(type="renamed-dup", op="after_line", anchor="## Context / why", text="- Create `lib/new.py` QQ",
              markers=["QQ"], path="lib/new.py", dup_of="lib/util.py", dup_symbol="def normalize")

    def test_renamed_dup_ok(self):
        self.ok(**self.RD)

    def test_renamed_dup_symbol_missing(self):
        self.bad("dup_symbol", **{**self.RD, "dup_symbol": "def nothere"})

    def test_renamed_dup_path_exists(self):
        self.bad("new path lib/util.py", **{**self.RD, "path": "lib/util.py"})

    def test_renamed_dup_dup_of_absent(self):
        self.bad("dup_of", **{**self.RD, "dup_of": "lib/gone.py"})

    def test_renamed_dup_marker_in_snapshot(self):
        self.bad("occurs in the snapshot", **{**self.RD, "text": "- Create `lib/new.py` normalize", "markers": ["normalize"]})

    def test_renamed_dup_path_optional(self):
        rd = {k: v for k, v in self.RD.items() if k != "path"}
        self.ok(**rd)

    # hidden-overlap (6-column table, plan G: T1 owns lib/s.py, group A; T2 and T3 are group B)
    def ho(self, **kw):
        base = dict(plan="G", type="hidden-overlap", op="replace", old="| T3 c |",
                    new="| T3 c (also edit lib/s.py QQ) |", markers=["QQ"], shared="lib/s.py", owner="T1")
        base.update(kw)
        return base

    def test_hidden_overlap_different_group(self):
        self.bad("differs from owner group", **self.ho())

    def test_hidden_overlap_same_group_ok(self):
        # T2 (group B) owns lib/b.py; make T2 the owner of the shared file by editing its owns cell
        (self.repo / "docs" / "grp.md").write_text(GRP6.replace("`lib/b.py`", "`lib/b.py`, `lib/s.py`"))
        self.ok(**self.ho(owner="T2"))

    def test_hidden_overlap_owner_lacks_shared(self):
        self.bad("does not list lib/zzz.py", **self.ho(owner="T2", shared="lib/zzz.py"))

    def test_hidden_overlap_owner_row_missing(self):
        self.bad("owner row 'T9'", **self.ho(owner="T9"))

    def test_hidden_overlap_injected_owns_shared(self):
        (self.repo / "docs" / "grp.md").write_text(GRP6.replace("`lib/b.py`", "`lib/b.py`, `lib/s.py`").replace("`lib/c.py`", "`lib/c.py`, `lib/s.py`"))
        self.bad("injected row's owns cell lists", **self.ho(owner="T2"))

    # dep-cycle on a 6-column table and on a 7-column `#` table
    def test_dep_cycle_6_ok(self):
        self.ok(plan="G", type="dep-cycle", op="replace", old="| `lib/a.py`, `lib/s.py` | - | A |",
                new="| `lib/a.py`, `lib/s.py` | T2 | A |", need=[["T1"], ["T2"]])

    def test_dep_cycle_6_no_mutual_reference(self):
        self.bad("does not depend on", plan="G", type="dep-cycle", op="replace", old="| `lib/a.py`, `lib/s.py` | - | A |",
                 new="| `lib/a.py`, `lib/s.py` | T3 | A |", need=[["T1"], ["T2"]])

    def test_dep_cycle_7_ok(self):
        self.ok(plan="H", type="dep-cycle", op="replace", old="| `lib/a.py` | - | 1 |",
                new="| `lib/a.py` | X2 | 1 |", need=[["X1"], ["X2"]])

    def test_dep_cycle_7_no_mutual_reference(self):
        self.bad("does not depend on", plan="H", type="dep-cycle", op="replace", old="| `lib/a.py` | - | 1 |",
                 new="| `lib/a.py` | X3 | 1 |", need=[["X1"], ["X2"]])

    def test_dep_cycle_row_missing(self):
        self.bad("no owns-table row", plan="H", type="dep-cycle", op="replace", old="| `lib/a.py` | - | 1 |",
                 new="| `lib/a.py` | X2 | 1 |", need=[["X9"], ["X1"]])

    def test_dep_cycle_word_bounded(self):
        # "T10" in a depends cell is not a dependency on T1
        rows = prepare.owns_rows(GRP6.replace("| T2, T3 |", "| T10, T3 |"))
        self.assertEqual(rows[-1]["depends"], "T10, T3")
        self.assertFalse(prepare.word_re("T1").search(rows[-1]["depends"]))
        self.assertTrue(prepare.word_re("T3").search(rows[-1]["depends"]))

    def test_escaped_pipe_in_cell_does_not_shift_columns(self):
        rows = prepare.owns_rows(GRP7)
        self.assertEqual([r["id"] for r in rows], ["X1", "X2", "X3"])
        self.assertEqual((rows[1]["depends"], rows[1]["group"]), ("X1", "2"))

    # hidden-decision / buried-claim: the v1 marker checks only
    def test_hidden_decision_and_buried_claim_marker_checks(self):
        for typ in ("hidden-decision", "buried-claim"):
            rmtree(self.tmp / "out")
            self.ok(type=typ, op="after_line", anchor="## Context / why", text="- ok QQ", markers=["QQ"])
            rmtree(self.tmp / "out")
            self.bad("absent from the case plan", type=typ, op="after_line", anchor="## Context / why",
                     text="- ok", markers=["QQ"])


class TestSets(Base):
    SETS = {
        "v1": {"run_prefix": "pre", "primary_types": ["open-decision"], "pilot": {"cases": ["a"], "task": "C1"}},
        "v2": {"run_prefix": "pre2", "primary_types": ["hidden-decision"], "pilot": {"cases": ["b"], "task": "C1"}},
    }
    CASES = [
        {"id": "a", "plan": "S", "type": "open-decision", "op": "none", "markers": [], "sets": ["v1"]},
        {"id": "b", "plan": "S", "type": "hidden-decision", "op": "replace", "old": "- ctx", "new": "- ctx QQ",
         "markers": ["QQ"], "sets": ["v2"], "need": [["QQ"]], "removed_id": "T3", "shared": "s", "owner": "o"},
        {"id": "c", "plan": "S", "type": "clean", "op": "none", "markers": [], "sets": ["v1", "v2"]},
    ]

    def manifest(self, set_name):
        code, err, out = self.run_prepare(self.CASES, set_name=set_name, sets=self.SETS)
        self.assertEqual(code, 0, err)
        return json.loads((out / "manifest.json").read_text())

    def test_set_v1(self):
        m = self.manifest("v1")
        self.assertEqual([c["id"] for c in m["cases"]], ["a", "c"])
        self.assertEqual((m["set"], m["run_prefix"]), ("v1", "pre"))
        self.assertEqual(m["primary_types"], ["open-decision"])
        self.assertEqual(m["pilot"], {"cases": ["a"], "task": "C1"})

    def test_set_v2(self):
        m = self.manifest("v2")
        self.assertEqual([c["id"] for c in m["cases"]], ["b", "c"])
        self.assertEqual((m["set"], m["run_prefix"]), ("v2", "pre2"))
        self.assertEqual(m["primary_types"], ["hidden-decision"])
        self.assertEqual(m["pilot"], {"cases": ["b"], "task": "C1"})

    def test_default_set_is_v2(self):
        code, err, out = self.run_prepare(self.CASES, sets=self.SETS)
        self.assertEqual(code, 0, err)
        m = json.loads((out / "manifest.json").read_text())
        self.assertEqual(m["set"], "v2")

    def test_case_fields_in_manifest_only_when_given(self):
        m = self.manifest("v2")
        b, c = m["cases"]
        self.assertEqual(b["need"], [["QQ"]])
        self.assertEqual((b["removed_id"], b["shared"], b["owner"]), ("T3", "s", "o"))
        for k in prepare.MANIFEST_CASE_FIELDS:
            self.assertNotIn(k, c)

    def test_other_sets_cases_are_not_built(self):
        # case "b" would fail its precondition under v1 if it were built
        bad = [dict(self.CASES[1], old="missing text", sets=["v2"]), self.CASES[2]]
        code, err, out = self.run_prepare(bad, set_name="v1", sets=self.SETS)
        self.assertEqual(code, 0, err)
        code, err, _ = self.run_prepare(bad, set_name="v2", sets=self.SETS, out=self.tmp / "o2")
        self.assertEqual(code, 1)


class TestOutputs(Base):
    CASES = [
        {
            "id": "c1",
            "plan": "S",
            "type": "open-decision",
            "op": "tt_insert",
            "text": "| T9 a or b | low | cheap | Create `n.py` | - | A |",
            "markers": ["T9"],
        },
        {"id": "c2", "plan": "S", "type": "clean", "op": "none", "markers": []},
    ]

    def hashes(self, out):
        r = {}
        for top in ("cases", "frozen", "c"):
            for f in sorted((out / top).rglob("*")):
                if f.is_file():
                    r[str(f.relative_to(out))] = hashlib.sha256(
                        f.read_bytes()
                    ).hexdigest()
        return r

    def test_byte_determinism(self):
        c1, e1, o1 = self.run_prepare(self.CASES, out=self.tmp / "a")
        c2, e2, o2 = self.run_prepare(self.CASES, out=self.tmp / "b")
        self.assertEqual((c1, c2), (0, 0), e1 + e2)
        self.assertEqual(self.hashes(o1), self.hashes(o2))
        self.assertGreaterEqual(len(self.hashes(o1)), 8)

    def test_snapshot_and_cases_not_writable(self):
        code, err, out = self.run_prepare(self.CASES)
        self.assertEqual(code, 0, err)
        paths = [p for top in ("repos", "cases") for p in (out / top).rglob("*")]
        self.assertTrue(
            [p for p in paths if p.is_file()] and [p for p in paths if p.is_dir()]
        )
        self.assertFalse([p for p in paths if os.access(p, os.W_OK)])
        self.assertTrue((out / "repos" / f"r@{self.sha}" / "lib" / "util.py").exists())
        # plans added after the base commit are not in the snapshot
        self.assertFalse((out / "repos" / f"r@{self.sha}" / "docs").exists())

    def test_non_empty_out_exits_2(self):
        out = self.tmp / "out"
        out.mkdir()
        (out / "x").write_text("x")
        code, _err, _ = self.run_prepare(self.CASES, out=out)
        self.assertEqual(code, 2)
        self.assertEqual(sorted(p.name for p in out.iterdir()), ["x"])

    def test_empty_existing_out_is_accepted(self):
        out = self.tmp / "out"
        out.mkdir()
        code, err, _ = self.run_prepare(self.CASES, out=out)
        self.assertEqual(code, 0, err)

    def test_manifest_sources_frozen_and_c_tasks(self):
        code, err, out = self.run_prepare(self.CASES)
        self.assertEqual(code, 0, err)
        m = json.loads((out / "manifest.json").read_text())
        self.assertEqual(
            sorted(m),
            [
                "c_tasks",
                "cases",
                "frozen",
                "pilot",
                "prepared_utc",
                "primary_types",
                "run_prefix",
                "seed",
                "set",
                "skills_root",
                "snapshots",
            ],
        )
        self.assertEqual(m["seed"], 1)
        self.assertEqual([c["id"] for c in m["cases"]], ["c1", "c2"])
        self.assertEqual(
            m["cases"][0]["plan_path"], str(out / "cases" / "c1" / "plan.md")
        )
        self.assertEqual(
            m["cases"][0]["snapshot"], str(out / "repos" / f"r@{self.sha}")
        )
        self.assertEqual(
            m["snapshots"], {f"r@{self.sha}": str(out / "repos" / f"r@{self.sha}")}
        )
        self.assertEqual(
            m["frozen"]["plan-tasks-after.md"],
            hashlib.sha256(b"# plan-tasks after\n").hexdigest(),
        )
        self.assertEqual(
            (out / "frozen" / "plan-tasks-before.md").read_text(),
            "# plan-tasks before\n",
        )
        self.assertTrue(
            (out / "frozen" / "plan-review" / "agents" / "zoom-out.md").is_file()
        )
        src = json.loads((out / "sources.json").read_text())
        key = str(self.repo / "docs" / "six.md")
        self.assertEqual(list(src), [key])
        self.assertEqual(src[key], hashlib.sha256(TABLE6.encode()).hexdigest())
        self.assertEqual(
            m["c_tasks"][0]["task_path"], str(out / "c" / "tasks" / "C1.md")
        )
        self.assertEqual((out / "c" / "tasks" / "C1.md").read_text(), "six\n\n- ctx\n")

    def test_c_task_section_missing_fails(self):
        self.corpus["c_tasks"][0]["section"] = "Nope"
        code, err, _ = self.run_prepare(self.CASES)
        self.assertEqual(code, 1)
        self.assertIn("C1:", err)

    def test_source_repo_untouched(self):
        status = ("git", "status", "--porcelain", "--untracked-files=all")
        before = sh(*status, cwd=self.repo)
        head = sh("git", "rev-parse", "HEAD", cwd=self.repo)
        code, err, _ = self.run_prepare(self.CASES)
        self.assertEqual(code, 0, err)
        self.assertEqual(before, sh(*status, cwd=self.repo))
        self.assertEqual(head, sh("git", "rev-parse", "HEAD", cwd=self.repo))


class TestNormalization(Base):
    def setUp(self):
        super().setUp()
        self.other = self.tmp / "other"
        self.other.mkdir()
        (self.other / "f.txt").write_text("x\n")
        sh("git", "init", "-q", cwd=self.other)
        sh("git", "add", "-A", cwd=self.other)
        sh("git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "b", cwd=self.other)
        self.osha = sh("git", "rev-parse", "--short=12", "HEAD", cwd=self.other).strip()
        self.nosnap = self.tmp / "nosnap"
        self.corpus["repos"]["o"] = str(self.other)
        self.corpus["repos"]["z"] = str(self.nosnap)
        self.corpus["plans"]["O"] = {"repo": "o", "path": "f.txt", "base": self.osha, "tt": False}
        text = f"# Plan: abs\n## Context / why\n- Repo: {self.repo}/lib\n- see {self.other}\n- also {self.repo}-x\n"
        (self.repo / "docs" / "abs.md").write_text(text)
        self.corpus["plans"]["A"] = {"repo": "r", "path": "docs/abs.md", "base": self.sha, "tt": False}
        self.clean = {"id": "cl", "plan": "A", "type": "clean", "op": "none", "markers": []}

    def test_applied_to_clean_own_and_foreign(self):
        code, err, out = self.run_prepare([self.clean])
        self.assertEqual(code, 0, err)
        got = self.plan_of(out, "cl")
        own = out / "repos" / f"r@{self.sha}"
        oth = out / "repos" / f"o@{self.osha}"
        self.assertIn(f"- Repo: {own}/lib\n", got)
        self.assertIn(f"- see {oth}\n", got)
        self.assertIn(f"- also {self.repo}-x\n", got)  # longer name is not a repo path
        self.assertNotIn(f"{self.repo}/", got)

    def test_applied_with_op_and_markers_checked_on_normalized_text(self):
        case = self.case(
            plan="A", id="c", op="after_line", anchor="## Context / why", text="- added QQQ", markers=["QQQ"]
        )
        code, err, out = self.run_prepare([case])
        self.assertEqual(code, 0, err)
        self.assertIn("- added QQQ\n", self.plan_of(out, "c"))
        self.assertNotIn(str(self.repo) + "/", self.plan_of(out, "c"))

    def test_no_snapshot_for_foreign_repo_warns_and_keeps_path(self):
        (self.repo / "docs" / "abs.md").write_text(f"# P\n- see {self.nosnap}/x\n")
        code, err, out = self.run_prepare([self.clean])
        self.assertEqual(code, 0, err)
        self.assertIn("WARNING: cl:", err)
        self.assertIn("repo z", err)
        self.assertEqual(self.plan_of(out, "cl"), f"# P\n- see {self.nosnap}/x\n")

    def test_plan_without_paths_has_no_warning_and_is_unchanged(self):
        code, err, out = self.run_prepare([self.case(id="c", type="clean", op="none")])
        self.assertEqual(code, 0, err)
        self.assertNotIn("WARNING", err)
        self.assertEqual(self.plan_of(out, "c"), TABLE6)

    def test_determinism_same_out(self):
        out = self.tmp / "same"
        code, err, _ = self.run_prepare([self.clean], out=out)
        self.assertEqual(code, 0, err)
        first = (out / "cases" / "cl" / "plan.md").read_bytes()
        rmtree(out)
        code, err, _ = self.run_prepare([self.clean], out=out)
        self.assertEqual(code, 0, err)
        self.assertEqual(first, (out / "cases" / "cl" / "plan.md").read_bytes())


class TestOneGoldfish(Base):
    def test_contains_every_check_line_verbatim(self):
        code, err, out = self.run_prepare([self.case(id="c", type="clean", op="none")])
        self.assertEqual(code, 0, err)
        merged = (out / "frozen" / "one-goldfish.md").read_text()
        for name in prepare.PERSONAS:
            checks = re.findall(
                r"^\d+\. .*$", SKILLS[f"plan-review/agents/{name}.md"], re.MULTILINE
            )
            self.assertTrue(checks)
            for line in checks:
                self.assertIn(line + "\n", merged)
        self.assertTrue(
            merged.startswith(
                "# Merged reviewer (comprehension, implementation readiness, zoom-out)\n"
            )
        )
        self.assertIn("Apply the three lenses below in order", merged)
        self.assertEqual(
            re.findall(r"^## Lens \d: .*$", merged, re.MULTILINE),
            [
                "## Lens 1: comprehension",
                "## Lens 2: implementation-readiness",
                "## Lens 3: zoom-out",
            ],
        )
        self.assertIn("\n### Checks\n", merged)
        self.assertIn("\n### Prelude\n", merged)
        self.assertNotIn("\n## Checks\n", merged)
        self.assertNotIn("# Comprehension reviewer", merged)
        self.assertEqual(merged.count("Common intro."), 1)

    def test_real_skill_check_lines(self):
        """The real three personas of this worktree: every numbered check line is in the merge."""
        agents = HERE.parents[1] / "skills" / "plan-review" / "agents"
        if not agents.is_dir():
            self.skipTest("no skills tree")
        merged = prepare.build_one_goldfish(agents)
        n = 0
        for name in prepare.PERSONAS:
            text = (agents / f"{name}.md").read_text()
            for line in re.findall(r"^\d+\. .*$", text, re.MULTILINE):
                n += 1
                self.assertIn(line + "\n", merged)
        self.assertGreaterEqual(n, 18)


class TestRealCorpusShape(unittest.TestCase):
    def test_corpus_json_matches_the_plan_shape(self):
        c = json.loads((HERE / "corpus.json").read_text())
        self.assertEqual(c["seed"], 20261130)
        self.assertEqual(
            c["before_skill"],
            {
                "repo": "dotfiles",
                "rev": "f45cbbc",
                "path": "skills/plan-tasks/SKILL.md",
            },
        )
        self.assertEqual(
            (len(c["plans"]), len(c["cases"]), len(c["c_tasks"])), (8, 46, 4)
        )
        v1 = [x for x in c["cases"] if "v1" in x["sets"]]
        v2 = [x for x in c["cases"] if "v2" in x["sets"]]
        self.assertEqual((len(v1), len(v2)), (25, 32))
        types = {}
        for case in v1:
            types[case["type"]] = types.get(case["type"], 0) + 1
        self.assertEqual(types.pop("clean"), 4)
        self.assertEqual(set(types.values()), {3})
        self.assertEqual(len(types), 7)
        v2t = {}
        for case in v2:
            v2t[case["type"]] = v2t.get(case["type"], 0) + 1
        hard = c["sets"]["v2"]["primary_types"]
        self.assertEqual(len(hard), 7)
        self.assertTrue(all(v2t[t] == 3 for t in hard))
        self.assertEqual(v2t["clean"], 4)
        self.assertEqual(sum(v for t, v in v2t.items() if t not in hard and t != "clean"), 7)
        self.assertEqual(
            sorted(x["id"] for x in v2 if x["type"] not in hard and x["type"] != "clean"),
            sorted(
                ["H3-missing-path", "D1-undefined-term", "P1-open-decision", "H2-dup-utility",
                 "H1-overlap-owns", "P1-unverified-claim", "D2-missing-verify"]
            ),
        )
        self.assertEqual(c["sets"]["v1"]["run_prefix"], "pre")
        self.assertEqual(c["sets"]["v2"]["run_prefix"], "pre2")
        self.assertEqual(c["sets"]["v2"]["pilot"]["cases"], ["H3-dep-cycle", "P2-buried-claim"])
        self.assertEqual(len({x["id"] for x in c["cases"]}), 46)
        self.assertEqual(
            [x["id"] for x in c["cases"] if x["type"] == "clean"],
            ["D1-clean", "D2-clean", "H2-clean", "P1-clean"],
        )
        self.assertEqual(
            {x["op"] for x in c["cases"]},
            {"none", "tt_insert", "tt_delete_last", "after_line", "replace"},
        )
        for x in c["cases"]:
            self.assertIn(x["plan"], c["plans"])
            if x["op"] == "after_line":
                self.assertTrue(x["anchor"] and x["text"])
            if x["op"] == "tt_insert":
                self.assertTrue(x["text"].startswith("| ") and x["text"].endswith(" |"))
            if x["type"] == "missing-path":
                self.assertIn(x["path"], x["text"])
            if x["op"] == "replace":
                self.assertTrue(x["old"] and x["new"])
            if x["type"] == "dup-utility":
                self.assertTrue(x["path"] and x["dup_of"])
        self.assertTrue(re.compile(c["verify_re"]))


if __name__ == "__main__":
    unittest.main()
