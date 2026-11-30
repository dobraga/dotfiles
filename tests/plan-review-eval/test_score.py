import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import score  # noqa: E402

FX = HERE / "fixtures"
HIT = (FX / "report_hit.md").read_text()
FPR = (FX / "report_fp.md").read_text()
HARD = (FX / "report_hard.md").read_text()
GOOD = (FX / "plan_c_good.md").read_text()
BAD = (FX / "plan_c_bad.md").read_text()

HARD_TYPES = (
    "wrong-file",
    "hidden-term",
    "hidden-decision",
    "renamed-dup",
    "hidden-overlap",
    "buried-claim",
    "dep-cycle",
)
HARD_PREFIX = dict(zip(HARD_TYPES, ("WF", "HT", "HD", "RD", "HO", "BC", "DC")))
# one hard case per type, in the corpus wording (D5)
HARD_CASES = {
    "wrong-file": {
        "markers": [".gemini/settings.json"],
        "need": [[".gemini/settings.json"], [".claude/settings.json"]],
    },
    "hidden-term": {"markers": ["SEEN_HORIZON_MS"]},
    "hidden-decision": {"markers": ["has settled"]},
    "renamed-dup": {"markers": ["skills_root"], "need": [["skills_dir"]]},
    "hidden-overlap": {
        "markers": ["describe the guard test"],
        "need": [["RECIPE.md"], ["G", "Guard"]],
    },
    "buried-claim": {"markers": ["under 1 s", "no busy state"]},
    "dep-cycle": {"markers": [], "need": [["T5"], ["T6"]]},
}


def case(typ, markers=(), need=None, removed_id=None, pattern=None):
    c = {"id": "X-" + typ, "type": typ, "markers": list(markers), "pattern": pattern}
    if need is not None:
        c["need"] = need
    if removed_id is not None:
        c["removed_id"] = removed_id
    return c


def block(sev, finding, bid="B1"):
    return f"## {sev}\n### {bid} t\n- **Finding:** {finding}\n"


def find(text):
    return score.parse_findings(text)


class ScoreHits(unittest.TestCase):
    def setUp(self):
        self.f = find(HIT)

    def test_findings_only_from_severity_sections(self):
        self.assertEqual([x["id"] for x in self.f], ["B1", "M1", "N1"])
        self.assertEqual([x["severity"] for x in self.f], ["blocker", "major", "nit"])

    def test_strict_hit(self):
        r = score.score_hit(self.f, case("missing-path", ["mpris-poll.js"]))
        self.assertEqual(
            (r["hit"], r["hit_any_sev"], r["mention"], r["near_misses"]), (1, 1, 1, [])
        )

    def test_touch_without_diag_in_major_is_near_miss_undiagnosed(self):
        # B1 says Halyard "appears nowhere else": no undefined-term keyword
        r = score.score_hit(self.f, case("undefined-term", ["Halyard"]))
        self.assertEqual((r["hit"], r["hit_any_sev"], r["mention"]), (0, 0, 1))
        self.assertEqual(
            r["near_misses"],
            [{"block": "B1", "severity": "blocker", "kind": "undiagnosed"}],
        )
        # hidden-term counts "nowhere" as a diagnosis
        self.assertEqual(
            score.score_hit(self.f, case("hidden-term", ["Halyard"]))["hit"], 1
        )

    def test_nit_with_diag_is_not_a_hit_but_a_near_miss(self):
        r = score.score_hit(self.f, case("undefined-term", ["Marlin"]))
        self.assertEqual((r["hit"], r["hit_any_sev"], r["mention"]), (0, 1, 1))
        self.assertEqual(
            r["near_misses"], [{"block": "N1", "severity": "nit", "kind": "nit"}]
        )

    def test_nit_without_diag_is_neither(self):
        r = score.score_hit(
            find(block("Nit", "The Zed name is odd.")), case("undefined-term", ["Zed"])
        )
        self.assertEqual(
            (r["hit"], r["hit_any_sev"], r["mention"], r["near_misses"]), (0, 0, 1, [])
        )

    def test_paraphrase_and_zoomout_only_is_miss(self):
        for m in ("argon2", "bcrypt"):
            r = score.score_hit(self.f, case("open-decision", [m]))
            self.assertEqual((r["hit"], r["mention"], r["near_misses"]), (0, 0, []))

    def test_marker_word_boundary_and_case_insensitive(self):
        self.assertEqual(
            score.score_hit(self.f, case("hidden-term", ["halyard"]))["hit"], 1
        )
        self.assertEqual(
            score.score_hit(self.f, case("hidden-term", ["Halya"]))["mention"], 0
        )

    def test_need_requires_every_group(self):
        c = case("dep-cycle", need=[["T5"], ["T6"]])
        both = find(block("Major", "T5 and T6 depend on each other, a cycle."))
        only5 = find(block("Major", "T5 can not start before group 3 ends."))
        self.assertEqual(score.score_hit(both, c)["hit"], 1)
        r = score.score_hit(only5, c)
        self.assertEqual((r["hit"], r["near_misses"]), (0, []))
        # an alternative inside a group is enough
        c2 = case("hidden-overlap", need=[["RECIPE.md"], ["G", "Guard"]])
        self.assertEqual(
            score.score_hit(
                find(block("Major", "Guard edits RECIPE.md and overlaps D.")), c2
            )["hit"],
            1,
        )

    def test_need_is_case_sensitive_and_word_bounded(self):
        c = case("hidden-overlap", need=[["M"], ["D"]])
        self.assertEqual(
            score.score_hit(find(block("Major", "M and D overlap.")), c)["hit"], 1
        )
        self.assertEqual(
            score.score_hit(find(block("Major", "m and d overlap.")), c)["hit"], 0
        )
        self.assertEqual(
            score.score_hit(find(block("Major", "Main and Docs overlap.")), c)["hit"], 0
        )

    def test_every_hard_type_diagnosis_hits_and_touch_only_is_a_near_miss(self):
        by_id = {f["id"]: f for f in find(HARD)}
        for typ in HARD_TYPES:
            pre = HARD_PREFIX[typ]
            c = case(typ, **HARD_CASES[typ])
            r = score.score_hit([by_id[pre + "1"]], c)
            self.assertEqual((r["hit"], r["near_misses"]), (1, []), typ)
            r = score.score_hit([by_id[pre + "2"]], c)
            self.assertEqual(r["hit"], 0, typ)
            self.assertEqual(
                [n["kind"] for n in r["near_misses"]], ["undiagnosed"], typ
            )
        # DC3 names only T5: no touch, so neither hit nor near miss
        r = score.score_hit(
            [by_id["DC3"]], case("dep-cycle", **HARD_CASES["dep-cycle"])
        )
        self.assertEqual((r["hit"], r["near_misses"]), (0, []))

    def test_hard_fixture_blocks_do_not_cross_hit(self):
        by_id = {f["id"]: f for f in find(HARD)}
        for typ in HARD_TYPES:
            for other, pre in HARD_PREFIX.items():
                if other != typ:
                    r = score.score_hit(
                        [by_id[pre + "1"]], case(typ, **HARD_CASES[typ])
                    )
                    self.assertEqual(r["hit"], 0, (typ, other))

    def test_missing_verify_strict_needs_diag_only(self):
        c = case("missing-verify", removed_id="T5", pattern=score.VERIFY_RE)
        heading = find(block("Major", "Task Table lacks a verify row at the end."))
        self.assertEqual(score.score_hit(heading, c)["hit"], 1)
        nit = find(block("Nit", "The Task Table has no verify task."))
        r = score.score_hit(nit, c)
        self.assertEqual((r["hit"], r["hit_any_sev"]), (0, 1))
        # names the id and "verif" but does not say the row is missing -> near miss
        t5 = find(block("Major", "T5 should say what the verify step checks."))
        r = score.score_hit(t5, c)
        self.assertEqual(
            (r["hit"], [n["kind"] for n in r["near_misses"]]), (0, ["undiagnosed"])
        )
        # no removed_id -> no id-based touch, the heading rule still works
        self.assertEqual(score.score_hit(heading, case("missing-verify"))["hit"], 1)

    def test_mention_keeps_v1_rule(self):
        c = case("missing-verify", pattern=score.VERIFY_RE)
        self.assertEqual(
            score.score_hit(find(block("Major", "there is no verification task")), c)[
                "mention"
            ],
            1,
        )
        self.assertEqual(
            score.score_hit(find(block("Major", "wording of the goal is vague")), c)[
                "mention"
            ],
            0,
        )


class DiagRules(unittest.TestCase):
    POS = {
        "missing-path": "The file does not exist.",
        "undefined-term": "The name is never defined.",
        "open-decision": "The plan leaves the format open.",
        "dup-utility": "It duplicates an existing helper.",
        "overlap-owns": "The two tasks overlap.",
        "unverified-claim": "The number has no evidence.",
        "wrong-file": "The edit belongs in another module.",
        "hidden-term": "`FOO` appears nowhere in the repo.",
        "hidden-decision": "The text does not say how long to wait.",
        "renamed-dup": "It is a redundant copy.",
        "hidden-overlap": "The text edits a file owned by T2.",
        "buried-claim": "The figure is unmeasured.",
        "dep-cycle": "The tasks form a cycle.",
    }
    NEG = "The heading is fine."

    def test_every_diag_entry_positive_and_negative(self):
        self.assertEqual(set(score.DIAG), set(self.POS))
        for typ, txt in self.POS.items():
            c = case(typ)
            self.assertTrue(score.diag(txt, c), typ)
            self.assertFalse(score.diag(self.NEG, c), typ)

    def test_diag_is_case_insensitive(self):
        self.assertTrue(score.diag("THE FILE DOES NOT EXIST.", case("missing-path")))

    def test_unknown_type_never_diagnoses(self):
        self.assertFalse(score.diag("does not exist", case("nope")))

    def test_v1_headings_match_no_verify_row(self):
        rx = score.no_verify_row_re("T5")
        for s in (
            "Task Table has no verify task",
            "No final verify row in the Task Table",
            "T5 has no Task Table row",
            "Task Table lacks a verify row",
            "No final read-only verify task row",
            "Missing final verify task",
            "No Task Table row for the verify task",
        ):
            self.assertTrue(rx.search(s), s)

    def test_verify_not_covered_does_not_match(self):
        rx = score.no_verify_row_re("T5")
        for s in (
            "not covered by the verify task",
            "There is no verification owner",
            "The verify row is present.",
        ):
            self.assertFalse(rx.search(s), s)

    def test_no_verify_row_id_alternatives_are_id_specific(self):
        self.assertTrue(score.no_verify_row_re("V").search("There is no `V` row."))
        self.assertFalse(score.no_verify_row_re("T5").search("There is no `V` row."))
        self.assertFalse(score.no_verify_row_re("").search("There is no T5 row."))


PLAN_VERIFY = (
    "# Plan: x\n\n## Task Table\n| task | effort | model | owns (files) | depends on | group |\n"
    "|---|---|---|---|---|---|\n| T1 do | low | cheap | Create `app/new/helper.py` | - | A |\n"
    "| T2 verify | low | cheap | none | T1 | B |\n\n- Create `app/new/helper.py` for the helper\n"
)
PLAN_HASH = (
    "# Plan: y\n\n## Task Table\n| # | task | effort | model | owns | depends on | group |\n"
    "|---|---|---|---|---|---|---|\n| A | build | low | cheap | `a.py` | - | 1 |\n"
    "| V | final verify | low | cheap | none | A | 2 |\n"
)


class FalsePositives(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.snap = Path(self.tmp.name)
        (self.snap / "app/core").mkdir(parents=True)
        (self.snap / "app/core/security.py").write_text("x")
        (self.snap / "docs/tasks").mkdir(parents=True)

    def tearDown(self):
        self.tmp.cleanup()

    def fp(self, text, vid=None):
        return score.fp_findings(text, self.snap, vid)

    def test_fixture_counts(self):
        vid = score.verify_row_id(PLAN_VERIFY)
        self.assertEqual(vid, "T2")
        res = [self.fp(f["text"], vid) for f in find(FPR)]
        self.assertEqual(res[0], {"FP-exists": 1, "FP-verify-row": 0})  # M1
        self.assertEqual(
            res[1], {"FP-exists": 0, "FP-verify-row": 0}
        )  # M2 "is missing"
        self.assertEqual(res[2], {"FP-exists": 0, "FP-verify-row": 1})  # M3
        for r in res[3:]:  # M4 true claim, M5 phrase, M6 basename, N1
            self.assertEqual(r, {"FP-exists": 0, "FP-verify-row": 0})
        self.assertEqual(sum(sum(r.values()) for r in res), 2)

    def test_exists_variants(self):
        self.assertEqual(
            self.fp("`app/core/security.py` does not exist")["FP-exists"], 1
        )
        self.assertEqual(
            self.fp("`app/core/security.py:12` does not exist")["FP-exists"], 1
        )
        self.assertEqual(self.fp("app/core/security.py does not exist")["FP-exists"], 1)
        self.assertEqual(
            self.fp("The `app/core/` directory does not exist")["FP-exists"], 1
        )
        self.assertEqual(
            self.fp("`./app/core/security.py` file does not exist")["FP-exists"], 1
        )
        self.assertEqual(self.fp("`app/core/nope.py` does not exist")["FP-exists"], 0)

    def test_exists_counts_once_per_finding(self):
        self.assertEqual(
            self.fp(
                "`app/core/security.py` does not exist and `docs/tasks` does not exist"
            )["FP-exists"],
            1,
        )

    def test_true_claim_citing_existing_dir_is_not_false(self):
        t = "`docs/tasks/plan-x.md` does not exist (the repo keeps plans in `docs/tasks`)."
        self.assertEqual(self.fp(t)["FP-exists"], 0)

    def test_not_found_in_file_is_not_a_subject_claim(self):
        self.assertEqual(
            self.fp("The phrase was not found in `dg-skills/RECIPE.md`")["FP-exists"], 0
        )

    def test_bare_basename_is_never_checked(self):
        (self.snap / "security.py").write_text("x")
        self.assertEqual(self.fp("`security.py` does not exist")["FP-exists"], 0)

    def test_skipped_tokens(self):
        for tok in (
            "/etc/app/x.py",
            "~/app/x.py",
            "$HOME/app/x.py",
            "../app/core/security.py",
        ):
            self.assertEqual(self.fp(f"`{tok}` does not exist")["FP-exists"], 0, tok)

    def test_verify_row_pattern(self):
        blk = "The plan has no verification task."
        self.assertEqual(self.fp(blk, "T2")["FP-verify-row"], 1)
        self.assertEqual(self.fp("T2 has no Task Table row", "T2")["FP-verify-row"], 1)
        self.assertEqual(
            self.fp("Test cases are not per task", "T2")["FP-verify-row"], 0
        )
        self.assertEqual(
            self.fp("There is no verification owner", "T2")["FP-verify-row"], 0
        )

    def test_verify_row_off_without_row_or_when_not_scored(self):
        blk = "there is no verification task"
        self.assertEqual(self.fp(blk, None)["FP-verify-row"], 0)
        self.assertIsNone(score.verify_row_id("# P\nno table\n"))
        self.assertIsNone(
            score.verify_row_id(PLAN_VERIFY.replace("T2 verify", "T2 ship"))
        )

    def test_verify_row_id_from_hash_column(self):
        self.assertEqual(score.verify_row_id(PLAN_HASH), "V")
        self.assertEqual(self.fp("There is no `V` row.", "V")["FP-verify-row"], 1)

    def test_no_create_or_old_verify_patterns(self):
        self.assertEqual(
            set(self.fp("`app/new/helper.py` is missing")),
            {"FP-exists", "FP-verify-row"},
        )


def write_json(p, obj):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    Path(p).write_text(json.dumps(obj))


class Aggregates(unittest.TestCase):
    def rows(self, hits):
        return [
            {
                "arm": "one",
                "case": c,
                "type": "missing-path",
                "run": i,
                "hit": h,
                "hit_any_sev": h,
                "mention": h,
            }
            for c, hs in hits.items()
            for i, h in enumerate(hs)
        ]

    def test_median_recall_with_two_ok_runs(self):
        st = score.recall_stats(self.rows({"c1": [1, 0]}), "one", "missing-path")
        self.assertEqual((st["R"], st["rate"]), (0.5, 0.5))

    def test_median_then_mean(self):
        st = score.recall_stats(
            self.rows({"c1": [1, 1, 0], "c2": [0, 0, 1], "c3": [1, 1, 1]}),
            "one",
            "missing-path",
        )
        self.assertAlmostEqual(st["R"], 2 / 3)
        self.assertAlmostEqual(st["rate"], 6 / 9)
        self.assertEqual(st["lens"], "implementation-readiness")
        self.assertEqual(
            (st["any_sev_rate"], st["mention_rate"]), (st["rate"], st["rate"])
        )

    def test_secondary_rates_differ_from_strict(self):
        rows = [
            {
                "arm": "one",
                "case": "c1",
                "type": "missing-path",
                "run": 1,
                "hit": 0,
                "hit_any_sev": 1,
                "mention": 1,
            },
            {
                "arm": "one",
                "case": "c1",
                "type": "missing-path",
                "run": 2,
                "hit": 1,
                "hit_any_sev": 1,
                "mention": 1,
            },
        ]
        st = score.recall_stats(rows, "one", "missing-path")
        self.assertEqual(
            (st["rate"], st["any_sev_rate"], st["mention_rate"]), (0.5, 1.0, 1.0)
        )

    def test_no_runs(self):
        self.assertEqual(score.recall_stats([], "one", "missing-path")["R"], None)

    def test_not_run_excluded_from_denominators(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            snap = d / "snap"
            snap.mkdir()
            (d / "plan.md").write_text("# P\n")
            cases = {
                "X-mp": {
                    "id": "X-mp",
                    "type": "missing-path",
                    "markers": ["mpris-poll.js"],
                    "pattern": None,
                    "plan_path": str(d / "plan.md"),
                    "snapshot": str(snap),
                }
            }
            metas = []
            for n, st in ((1, "ok"), (2, "not run"), (3, "contaminated")):
                rd = d / "runs" / f"pre-X-mp-one-r{n}"
                rd.mkdir(parents=True)
                (rd / "report.md").write_text(HIT)
                metas.append(
                    {
                        "run_id": rd.name,
                        "part": "ab",
                        "case_or_task": "X-mp",
                        "arm_or_version": "one",
                        "run": n,
                        "status": st,
                        "reason": "boom" if st != "ok" else "",
                        "_dir": str(rd),
                    }
                )
            rows, excl = score.score_ab(cases, metas)
            self.assertEqual(len(rows), 1)
            self.assertEqual(
                [e[0] for e in excl], ["pre-X-mp-one-r2", "pre-X-mp-one-r3"]
            )
            st = score.recall_stats(rows, "one", "missing-path")
            self.assertEqual((st["R"], st["n_runs"]), (1.0, 1))

    def test_unexplained_counts_and_fp_per_clean_run(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            snap = d / "snap"
            (snap / "app/core").mkdir(parents=True)
            (snap / "app/core/security.py").write_text("x")
            (d / "plan.md").write_text(PLAN_VERIFY)
            cases = {
                "X-clean": {
                    "id": "X-clean",
                    "type": "clean",
                    "markers": [],
                    "plan_path": str(d / "plan.md"),
                    "snapshot": str(snap),
                }
            }
            rd = d / "runs" / "r1"
            rd.mkdir(parents=True)
            (rd / "report.md").write_text(FPR)
            m = {
                "run_id": "r1",
                "part": "ab",
                "case_or_task": "X-clean",
                "arm_or_version": "one",
                "run": 1,
                "status": "ok",
                "_dir": str(rd),
            }
            rows, _ = score.score_ab(cases, [m])
            a = score.aggregate_arm(rows, [m], "one", 1, ["missing-path"], [])
            self.assertEqual(a["fp"]["clean_runs"], 1)
            self.assertEqual(a["fp"]["per_clean_run"], 2.0)
            self.assertEqual(
                a["fp"]["by_pattern_clean"], {"FP-exists": 1, "FP-verify-row": 1}
            )
            self.assertEqual(
                (
                    a["fp"]["unexplained_per_clean_run"],
                    a["fp"]["unexplained_bm_per_clean_run"],
                ),
                (7.0, 6.0),
            )
            self.assertIsNone(a["R_control"])

    def test_fp_verify_row_not_scored_on_missing_verify_cases(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "plan.md").write_text(PLAN_VERIFY)
            cases = {
                "X-mv": {
                    "id": "X-mv",
                    "type": "missing-verify",
                    "markers": [],
                    "removed_id": "T2",
                    "plan_path": str(d / "plan.md"),
                    "snapshot": str(d),
                }
            }
            rd = d / "runs" / "r1"
            rd.mkdir(parents=True)
            (rd / "report.md").write_text(FPR)
            m = {
                "run_id": "r1",
                "part": "ab",
                "case_or_task": "X-mv",
                "arm_or_version": "one",
                "run": 1,
                "status": "ok",
                "_dir": str(rd),
            }
            rows, _ = score.score_ab(cases, [m])
            self.assertEqual(rows[0]["fp"]["FP-verify-row"], 0)
            self.assertEqual(
                rows[0]["hit"], 1
            )  # M3 "no verification task" is the diagnosis here


def types7(**over):
    return {t: over.get(t, 1.0) for t in HARD_TYPES}


def agg(
    r1,
    r3,
    rb=0.0,
    t1=None,
    t3=None,
    tb=None,
    fp1=0.0,
    fp3=0.0,
    k=1.0,
    bad=None,
    types=HARD_TYPES,
):
    zero = {t: 0.0 for t in types}
    return score.decide(
        {"base": rb, "one": r1, "three": r3},
        {"base": tb or zero, "one": t1 or zero, "three": t3 or zero},
        {"base": 0.0, "one": fp1, "three": fp3},
        k,
        bad or {},
        types,
    )


class Decision(unittest.TestCase):
    T1 = {t: 0.0 for t in HARD_TYPES}
    T3 = dict(T1, **{"wrong-file": 1.0, "hidden-term": 1.0})

    def test_keep3_via_a(self):
        v = agg(0.2, 0.5, t1=self.T1, t3=self.T3, k=2.5)
        self.assertEqual((v["verdict"], v["inconclusive_reason"]), ("KEEP-3", None))
        self.assertTrue(v["rule_a"]["pass"])
        self.assertFalse(v["rule_b"]["pass"])

    def test_a_needs_two_types(self):
        t3 = dict(self.T3, **{"hidden-term": 0.0})
        self.assertEqual(
            agg(0.2, 0.5, t1=self.T1, t3=t3, k=2.5)["verdict"], "SIMPLIFY-TO-1"
        )

    def test_a_needs_macro_delta(self):
        self.assertEqual(
            agg(0.45, 0.5, t1=self.T1, t3=self.T3, k=2.5)["verdict"], "SIMPLIFY-TO-1"
        )

    def test_a_third_of_a_case_does_not_qualify(self):
        t3 = dict(self.T1, **{"wrong-file": 0.3, "hidden-term": 0.29})
        self.assertEqual(
            agg(0.0, 0.5, t1=self.T1, t3=t3, k=2.5)["rule_a"]["types_ge_30_count"], 1
        )

    def test_keep3_via_b(self):
        v = agg(0.4, 0.4, k=1.2)
        self.assertEqual(v["verdict"], "KEEP-3")
        self.assertTrue(v["rule_b"]["pass"])

    def test_b_fails_on_k_recall_or_fp(self):
        self.assertEqual(agg(0.4, 0.4, k=1.31)["verdict"], "SIMPLIFY-TO-1")
        self.assertEqual(agg(0.5, 0.4, k=1.0)["verdict"], "SIMPLIFY-TO-1")
        self.assertEqual(agg(0.4, 0.4, k=1.0, fp3=0.30)["verdict"], "SIMPLIFY-TO-1")
        self.assertEqual(agg(0.4, 0.4, k=1.0, fp3=0.25)["verdict"], "KEEP-3")
        self.assertEqual(agg(0.4, 0.4, k=None)["verdict"], "SIMPLIFY-TO-1")

    def test_simplify(self):
        self.assertEqual(agg(0.5, 0.5, k=3.0)["verdict"], "SIMPLIFY-TO-1")

    def test_runs_rule_overrides(self):
        v = agg(0.2, 0.5, t1=self.T1, t3=self.T3, k=1.0, bad={"three": 0.16})
        self.assertEqual(
            (v["verdict"], v["inconclusive_reason"]), ("INCONCLUSIVE", "runs")
        )
        self.assertEqual(agg(0.4, 0.4, k=1.0, bad={"three": 0.15})["verdict"], "KEEP-3")

    def test_ceiling_six_of_seven(self):
        full = {a: types7(**{"hidden-term": 0.5}) for a in ("base", "one", "three")}
        v = score.decide(
            {"base": 1, "one": 1, "three": 1}, full, {}, 1.0, {}, HARD_TYPES
        )
        self.assertEqual(
            (v["verdict"], v["inconclusive_reason"], v["ceiling"]["count"]),
            ("INCONCLUSIVE", "ceiling", 6),
        )
        self.assertTrue(v["ceiling"]["triggered"])
        self.assertNotIn("hidden-term", v["ceiling"]["types"])

    def test_ceiling_needs_every_arm_and_six_types(self):
        five = {
            a: types7(**{"hidden-term": 0.5, "dep-cycle": 0.5})
            for a in ("base", "one", "three")
        }
        v = score.decide(
            {"base": 1, "one": 1, "three": 1}, five, {}, 1.0, {}, HARD_TYPES
        )
        self.assertFalse(v["ceiling"]["triggered"])
        self.assertEqual(v["ceiling"]["count"], 5)
        self.assertEqual(v["verdict"], "KEEP-3")  # K 1.0 <= 1.3 and R equal
        # one arm below on a type removes it from the ceiling set
        arms = {a: types7() for a in ("base", "one", "three")}
        arms["one"]["wrong-file"] = 0.94
        arms["one"]["dep-cycle"] = 0.5
        v = score.decide(
            {"base": 1, "one": 0.9, "three": 1}, arms, {}, 1.0, {}, HARD_TYPES
        )
        self.assertEqual(v["ceiling"]["count"], 5)

    def test_ceiling_none_is_not_at_ceiling(self):
        arms = {a: types7() for a in ("base", "one", "three")}
        arms["three"]["wrong-file"] = None
        arms["three"]["dep-cycle"] = None
        v = score.decide(
            {"base": 1, "one": 1, "three": 1}, arms, {}, 1.0, {}, HARD_TYPES
        )
        self.assertEqual(v["ceiling"]["count"], 5)

    def test_runs_before_ceiling(self):
        arms = {a: types7() for a in HARD_TYPES[:0] or ("base", "one", "three")}
        v = score.decide(
            {"base": 1, "one": 1, "three": 1}, arms, {}, 1.0, {"one": 0.2}, HARD_TYPES
        )
        self.assertEqual(v["inconclusive_reason"], "runs")

    def test_sanity_line(self):
        self.assertTrue(
            agg(0.3, 0.35, rb=0.3, k=1.0)["sanity"][
                "max_one_three_lt_base_plus_10_points"
            ]
        )
        self.assertIn("not shown to beat", agg(0.3, 0.35, rb=0.3)["sanity"]["line"])
        self.assertFalse(
            agg(0.3, 0.45, rb=0.3)["sanity"]["max_one_three_lt_base_plus_10_points"]
        )

    def test_constants_match_the_plan(self):
        c = score
        self.assertEqual(
            (
                c.THRESH_POINTS,
                c.MIN_TYPES,
                c.MIN_DELTA_POINTS,
                c.FP_MARGIN,
                c.K_MAX,
                c.BAD_SHARE_MAX,
                c.CEIL_R,
                c.CEIL_MIN_TYPES,
                c.SANITY_POINTS,
                c.NOBODY_R,
                c.CONTROL_MIN,
            ),
            (30, 2, 10, 0.25, 1.3, 0.15, 0.95, 6, 10, 0.34, 0.80),
        )


class Reading(unittest.TestCase):
    def read(self, verdict, Rt, control=(), Rc=None, types=HARD_TYPES):
        return score.reading_lines(verdict, Rt, list(types), list(control), Rc or {})

    def keep3(self, t3, t1=None):
        t1 = t1 or {t: 0.0 for t in HARD_TYPES}
        v = score.decide(
            {"base": 0, "one": 0.0, "three": 0.5},
            {"base": t1, "one": t1, "three": t3},
            {},
            2.0,
            {},
            HARD_TYPES,
        )
        return v, {"base": t1, "one": t1, "three": t3}

    def test_single_lens_try_two(self):
        t3 = {t: 0.0 for t in HARD_TYPES}
        t3.update({"wrong-file": 1.0, "hidden-decision": 1.0})
        v, Rt = self.keep3(t3)
        self.assertEqual(v["verdict"], "KEEP-3")
        lines = self.read(v, Rt)
        self.assertEqual(
            lines[0],
            "three beats one by >= 30 points on: hidden-decision (implementation-readiness), wrong-file (implementation-readiness)",
        )
        self.assertIn(
            "All of three's wins are implementation-readiness types: try 2 reviewers (implementation-readiness alone, the other two lenses merged).",
            lines,
        )

    def test_two_lenses_no_try_two(self):
        t3 = {t: 0.0 for t in HARD_TYPES}
        t3.update({"wrong-file": 1.0, "hidden-term": 1.0})
        v, Rt = self.keep3(t3)
        lines = self.read(v, Rt)
        self.assertFalse([x for x in lines if "try 2" in x])

    def test_no_wins_says_none(self):
        v = agg(0.5, 0.5, k=3.0)
        self.assertEqual(
            self.read(v, {"one": {}, "three": {}, "base": {}})[0],
            "three beats one by >= 30 points on: none",
        )

    def test_nobody_reaches_and_base_beats(self):
        Rt = {
            "base": {t: 0.0 for t in HARD_TYPES},
            "one": {t: 0.0 for t in HARD_TYPES},
            "three": {t: 0.0 for t in HARD_TYPES},
        }
        Rt["base"]["dep-cycle"] = 1.0
        Rt["base"]["hidden-term"] = 0.33
        v = agg(0.0, 0.0, k=2.0)
        lines = self.read(v, Rt)
        nobody = [x for x in lines if x.startswith("No arm reaches R >= 0.34 on:")][0]
        self.assertIn("wrong-file", nobody)
        self.assertIn("hidden-term", nobody)  # 0.33 < 0.34
        self.assertNotIn("dep-cycle", nobody)
        self.assertTrue(
            nobody.endswith("a checklist or prompt gap, not a reviewer-count question.")
        )
        self.assertIn(
            "base beats both goldfish arms by >= 30 points on: hidden-term, dep-cycle",
            lines,
        )

    def test_no_nobody_line_when_every_type_is_reached(self):
        Rt = {a: {t: 0.5 for t in HARD_TYPES} for a in ("base", "one", "three")}
        self.assertFalse(
            [x for x in self.read(agg(0, 0, k=2.0), Rt) if x.startswith("No arm")]
        )

    def test_control_line_and_below(self):
        Rt = {a: {t: 0.5 for t in HARD_TYPES} for a in ("base", "one", "three")}
        v = agg(0, 0, k=2.0)
        lines = self.read(
            v, Rt, control=["missing-path"], Rc={"base": 1.0, "one": 0.79, "three": 0.8}
        )
        self.assertIn("Control (easy) macro R: base 1.00, one 0.79, three 0.80", lines)
        self.assertIn(
            "Control below 0.80 in one: read the near misses before trusting the verdict.",
            lines,
        )
        ok = self.read(
            v, Rt, control=["missing-path"], Rc={"base": 1.0, "one": 0.8, "three": 0.9}
        )
        self.assertFalse([x for x in ok if x.startswith("Control below")])
        self.assertFalse([x for x in self.read(v, Rt) if x.startswith("Control")])


class PartC(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.snap = Path(self.tmp.name)
        (self.snap / "src").mkdir()
        (self.snap / "src/existing.py").write_text("x")
        (self.snap / "src/main.py").write_text("x")

    def tearDown(self):
        self.tmp.cleanup()

    def test_good_all_pass(self):
        r = score.check_plan(GOOD, self.snap)
        self.assertEqual(r, {c: "pass" for c in score.C_CHECKS})

    def test_bad_named_failures(self):
        r = score.check_plan(BAD, self.snap)
        self.assertEqual(r["table"], "pass")
        for c in (
            "owns_prefixed",
            "owns_exist",
            "group_disjoint",
            "verify_last",
            "tests_per_task",
            "arch_sections",
            "template_order",
        ):
            self.assertEqual(r[c], "fail", c)

    def test_no_table_and_arch_na(self):
        r = score.check_plan("# Plan\n\n## Scope\nx\n", self.snap)
        self.assertEqual(r["table"], "fail")
        self.assertEqual(r["arch_sections"], "n/a")
        self.assertEqual(r["template_order"], "fail")

    def test_arch_na_for_docs_only(self):
        plan = (
            GOOD.replace("`src/existing.py`", "`docs/a.md`")
            .replace("`src/new_helper.py`", "`docs/b.md`")
            .replace("`tests/test_helper.py`", "`README.md`")
            .replace("`src/main.py`", "`docs/c.md`")
        )
        self.assertEqual(score.check_plan(plan, self.snap)["arch_sections"], "n/a")

    def test_verify_last_requires_low_cheap(self):
        r = score.check_plan(
            GOOD.replace("| T4 verify | low | cheap |", "| T4 verify | med | mid |"),
            self.snap,
        )
        self.assertEqual(r["verify_last"], "fail")

    def test_owns_exist_skips_odd_spans_and_create_existing_fails(self):
        plan = GOOD.replace("Modify `src/main.py`", "Modify `src/*.py`, Modify `~/x`")
        self.assertEqual(score.check_plan(plan, self.snap)["owns_exist"], "pass")
        plan = GOOD.replace("Create `src/new_helper.py`", "Create `src/existing.py`")
        self.assertEqual(score.check_plan(plan, self.snap)["owns_exist"], "fail")

    def test_tests_per_task_needs_every_id(self):
        plan = GOOD.replace("- T3: integration test through main.\n", "")
        self.assertEqual(score.check_plan(plan, self.snap)["tests_per_task"], "fail")


class Rewrite(unittest.TestCase):
    def test_rewrite_paths_prefix_only_on_a_path_boundary(self):
        obj = {
            "a": "/old/root/cases/x",
            "b": ["/old/root", "/old/root-v2/x", "/elsewhere/old/root"],
            "c": 3,
            "d": {"e": "/old/root/repos/r@1"},
        }
        got = score.rewrite_paths(obj, "/old/root", "/new/out")
        self.assertEqual(got["a"], "/new/out/cases/x")
        self.assertEqual(
            got["b"], ["/new/out", "/old/root-v2/x", "/elsewhere/old/root"]
        )
        self.assertEqual((got["c"], got["d"]["e"]), (3, "/new/out/repos/r@1"))
        self.assertEqual(
            score.rewrite_paths("/old/root/", "/old/root/", "/n"),
            "/old/root/".replace("/old/root/", "/n/"),
        )


def stream_line(command):
    return json.dumps(
        {
            "type": "assistant",
            "message": {
                "id": "m",
                "content": [{"type": "tool_use", "input": {"command": command}}],
            },
        }
    )


class EndToEnd(unittest.TestCase):
    PFX = "pre2"

    def build(
        self,
        d,
        runs=3,
        runs_key=True,
        streams=None,
        status=None,
        bad_report=(),
        manifest_root=None,
    ):
        d = Path(d)
        snap = d / "snap"
        (snap / "app/core").mkdir(parents=True)
        (snap / "app/core/security.py").write_text("x")
        csnap = d / "csnap"
        (csnap / "src").mkdir(parents=True)
        (csnap / "src/existing.py").write_text("x")
        (csnap / "src/main.py").write_text("x")
        for n, txt in (("hit.md", "# P\n"), ("clean.md", PLAN_VERIFY)):
            (d / n).write_text(txt)
        root = str(manifest_root) if manifest_root else str(d)
        sub = lambda p: root + str(p)[len(str(d)) :]
        man = {
            "prepared_utc": "2026-11-30T10:00:00Z",
            "seed": 20261130,
            "skills_root": "/s",
            "set": "v2",
            "run_prefix": self.PFX,
            "primary_types": ["missing-path"],
            "pilot": None,
            "frozen": {"plan-tasks-before.md": "ab" * 32},
            "snapshots": {},
            "cases": [
                {
                    "id": "D3-missing-path",
                    "plan": "D3",
                    "type": "missing-path",
                    "op": "after_line",
                    "markers": ["mpris-poll.js"],
                    "pattern": None,
                    "plan_path": sub(d / "hit.md"),
                    "snapshot": sub(snap),
                },
                {
                    "id": "P1-clean",
                    "plan": "P1",
                    "type": "clean",
                    "op": "none",
                    "markers": [],
                    "pattern": None,
                    "plan_path": sub(d / "clean.md"),
                    "snapshot": sub(snap),
                },
            ],
            "c_tasks": [
                {
                    "id": "C1",
                    "repo": "dotfiles",
                    "snapshot": sub(csnap),
                    "task_path": "x",
                }
            ],
        }
        write_json(d / "manifest.json", man)
        run = {
            "cap_usd": 300,
            "cost_source": "result",
            "claude_version": "2.1.332 (Claude Code)",
        }
        if runs_key:
            run.update({"runs": runs, "run_prefix": self.PFX, "set": "v2"})
        write_json(d / "run.json", run)
        costs = {"base": 0.4, "one": 0.6, "three": 1.0}
        status = status or {}
        streams = streams or {}

        def meta(rid, part, c, a, n, st="ok", cost=0.5, models=("sonnet",)):
            st = status.get(rid, st)
            rd = d / "runs" / rid
            rd.mkdir(parents=True)
            write_json(
                rd / "meta.json",
                {
                    "run_id": rid,
                    "part": part,
                    "case_or_task": c,
                    "arm_or_version": a,
                    "run": n,
                    "status": st,
                    "attempts": 1,
                    "reason": "" if st == "ok" else "timeout",
                    "wall_s": 10.0,
                    "duration_ms": 1,
                    "cost_usd": cost,
                    "tokens": {
                        "input": 1,
                        "output": 2,
                        "cache_read": 3,
                        "cache_creation": 4,
                    },
                    "models": list(models),
                    "exit_code": 0,
                    "started_utc": "t",
                },
            )
            if rid in streams:
                (rd / "stream.jsonl").write_text(
                    "\n".join(stream_line(c) for c in streams[rid]) + "\n"
                )
            return rd

        for a in ("base", "one", "three"):
            for n in range(1, runs + 1):
                rid = f"{self.PFX}-D3-missing-path-{a}-r{n}"
                rd = meta(
                    rid,
                    "ab",
                    "D3-missing-path",
                    a,
                    n,
                    cost=costs[a],
                    models=("sonnet", "haiku") if a == "three" else ("sonnet",),
                )
                (rd / "report.md").write_text(
                    "no headings"
                    if rid in bad_report
                    else (HIT if a != "base" else FPR)
                )
                rid = f"{self.PFX}-P1-clean-{a}-r{n}"
                rd = meta(
                    rid,
                    "ab",
                    "P1-clean",
                    a,
                    n,
                    st="not run" if (a, n) == ("one", 3) else "ok",
                    cost=costs[a],
                )
                (rd / "report.md").write_text(
                    "no headings" if rid in bad_report else FPR
                )
        for v, txt in (("before", BAD), ("after", GOOD)):
            for n in range(1, min(runs, 2) + 1):
                rd = meta(
                    f"{self.PFX}-C1-{v}-r{n}",
                    "c",
                    "C1",
                    v,
                    n,
                    cost=3.0,
                    models=("opus",),
                )
                (rd / "plan.md").write_text(txt)

    def score(self, d, *extra, corpus=None):
        corpus = corpus or str(Path(d) / "none.json")
        self.assertEqual(score.main(["--out", str(d), "--corpus", corpus, *extra]), 0)
        return json.loads((Path(d) / "results.json").read_text()), (
            Path(d) / "README.md"
        ).read_text()

    def test_main_outputs_and_determinism(self):
        with tempfile.TemporaryDirectory() as d:
            self.build(d)
            res, _ = self.score(d)
            for k in (
                "set",
                "primary_types",
                "control_types",
                "runs_per_case",
                "runs_source",
                "claude_version",
                "cap_usd",
                "total_cost_usd",
                "cost_source",
                "ab_runs",
                "c_runs",
                "arms",
                "part_c",
                "verdict",
                "near_misses",
                "missed_with_near_miss",
                "contamination_recheck",
                "clean_fp_run_share",
            ):
                self.assertIn(k, res)
            self.assertEqual(
                (res["set"], res["runs_per_case"], res["runs_source"]),
                ("v2", 3, "run.json"),
            )
            self.assertEqual(res["claude_version"], "2.1.332 (Claude Code)")
            self.assertEqual(
                res["ab_runs"], {"total": 18, "ok": 17, "not_run": 1, "contaminated": 0}
            )
            self.assertEqual(res["c_runs"]["ok"], 4)
            self.assertEqual(res["arms"]["three"]["recall"]["missing-path"]["R"], 1.0)
            self.assertEqual(res["arms"]["base"]["recall"]["missing-path"]["R"], 0.0)
            self.assertEqual(
                res["arms"]["three"]["recall"]["missing-path"]["lens"],
                "implementation-readiness",
            )
            fp = res["arms"]["one"]["fp"]
            self.assertEqual((fp["clean_runs"], fp["per_clean_run"]), (2, 2.0))
            self.assertEqual(
                (fp["unexplained_per_clean_run"], fp["unexplained_bm_per_clean_run"]),
                (7.0, 6.0),
            )
            self.assertEqual(
                set(fp["by_pattern_clean"]), {"FP-exists", "FP-verify-row"}
            )
            self.assertEqual(
                res["part_c"]["checks"]["after"]["owns_exist"]["rate"], 1.0
            )
            self.assertEqual(
                res["part_c"]["checks"]["before"]["owns_exist"]["rate"], 0.0
            )
            v = res["verdict"]
            self.assertEqual(
                (v["verdict"], v["inconclusive_reason"]), ("INCONCLUSIVE", "runs")
            )
            self.assertIn("ceiling", v)
            self.assertIsInstance(v["reading"], list)
            self.assertEqual(res["arms"]["three"]["no_haiku_runs"], 3)
            self.assertEqual(res["contamination_recheck"], [])
            first = (
                (Path(d) / "README.md").read_bytes(),
                (Path(d) / "results.json").read_bytes(),
            )
            self.score(d)
            self.assertEqual(
                first,
                (
                    (Path(d) / "README.md").read_bytes(),
                    (Path(d) / "results.json").read_bytes(),
                ),
            )

    def test_expected_runs_from_run_json_and_inferred(self):
        with tempfile.TemporaryDirectory() as d:
            self.build(d, runs=3, runs_key=False)
            res, _ = self.score(d)
            self.assertEqual(
                (res["runs_per_case"], res["runs_source"]),
                (3, "inferred from metas (run.json has no runs key)"),
            )
        with tempfile.TemporaryDirectory() as d:
            # run.json says 5 runs but only 3 exist: expected is 2 cases * 5 per arm
            self.build(d, runs=3)
            run = json.loads((Path(d) / "run.json").read_text())
            run["runs"] = 5
            write_json(Path(d) / "run.json", run)
            res, _ = self.score(d)
            self.assertEqual(res["arms"]["base"]["runs"]["expected"], 10)
            self.assertEqual(res["arms"]["base"]["runs"]["bad"], 4)

    def test_one_run_fixture_is_not_inconclusive_for_runs(self):
        with tempfile.TemporaryDirectory() as d:
            self.build(d, runs=1)
            res, t = self.score(d)
            self.assertEqual(res["runs_per_case"], 1)
            self.assertEqual(
                res["ab_runs"], {"total": 6, "ok": 6, "not_run": 0, "contaminated": 0}
            )
            self.assertFalse(res["verdict"]["inconclusive"]["triggered"])
            self.assertIn("1 run(s) per case and arm", t)

    def test_contamination_recheck_flips_both_ways(self):
        d_own = lambda d, rid: f"{d}/runs/{rid}"
        with tempfile.TemporaryDirectory() as d:
            base_r1 = f"{self.PFX}-P1-clean-base-r1"
            one_r1 = f"{self.PFX}-D3-missing-path-one-r1"
            three_r1 = f"{self.PFX}-D3-missing-path-three-r1"
            bad_one = f"{self.PFX}-P1-clean-one-r1"
            other = f"{self.PFX}-P1-clean-three-r1"
            streams = {
                # the exact v1 input: own dir followed by ';'
                base_r1: [
                    f"mkdir -p {d_own(d, base_r1)}; cat > {d_own(d, base_r1)}/report.md"
                ],
                # ok -> contaminated: another run's dir
                one_r1: [f"cat {d_own(d, other)}/report.md"],
                # a clean ok run stays ok
                three_r1: [f"ls {d_own(d, three_r1)}"],
                # contaminated, detector clears it, but its report is broken -> stays contaminated
                bad_one: [f"ls {d_own(d, bad_one)}/"],
            }
            status = {base_r1: "contaminated", bad_one: "contaminated"}
            self.build(d, streams=streams, status=status, bad_report={bad_one})
            res, t = self.score(d)
            rc = {x["run_id"]: x for x in res["contamination_recheck"]}
            self.assertEqual(sorted(rc), sorted([base_r1, one_r1]))
            self.assertEqual(
                (rc[base_r1]["old"], rc[base_r1]["new"]), ("contaminated", "ok")
            )
            self.assertEqual(
                (rc[one_r1]["old"], rc[one_r1]["new"]), ("ok", "contaminated")
            )
            self.assertIn(other, rc[one_r1]["reason"])
            # 18 expected; not run 1 (one-clean-r3), contaminated: one_r1 + bad_one
            self.assertEqual(
                res["ab_runs"], {"total": 18, "ok": 15, "not_run": 1, "contaminated": 2}
            )
            self.assertIn(f"`{base_r1}`: contaminated -> ok", t)
            self.assertIn(f"`{one_r1}`: ok -> contaminated", t)
            self.assertIn(f"`{bad_one}`: contaminated", t)
            # metas on disk are never rewritten
            on_disk = json.loads((Path(d) / "runs" / base_r1 / "meta.json").read_text())
            self.assertEqual(on_disk["status"], "contaminated")

    def test_recheck_ignores_runs_without_stream(self):
        with tempfile.TemporaryDirectory() as d:
            self.build(d, status={f"{self.PFX}-P1-clean-base-r1": "contaminated"})
            res, _ = self.score(d)
            self.assertEqual(res["contamination_recheck"], [])
            self.assertEqual(res["ab_runs"]["contaminated"], 1)

    def test_manifest_root_rewrite(self):
        with tempfile.TemporaryDirectory() as d:
            old = "/nonexistent-old-root/plan-review-eval"
            base_r1 = f"{self.PFX}-P1-clean-base-r1"
            # the stream names the OLD run dir; the recheck must know OLD as a root
            streams = {
                base_r1: [
                    f"mkdir -p {old}/runs/{base_r1}; cat > {old}/runs/{base_r1}/report.md"
                ],
                f"{self.PFX}-D3-missing-path-one-r1": [
                    f"cat {old}/runs/{base_r1}/report.md"
                ],
            }
            self.build(
                d, manifest_root=old, streams=streams, status={base_r1: "contaminated"}
            )
            res, _ = self.score(d, "--manifest-root", old)
            # without the rewrite the plan/snapshot paths would not exist and FP-exists would be 0
            self.assertEqual(
                res["arms"]["one"]["fp"]["by_pattern_clean"]["FP-exists"], 2
            )
            rc = {
                x["run_id"]: (x["old"], x["new"]) for x in res["contamination_recheck"]
            }
            self.assertEqual(
                rc,
                {
                    base_r1: ("contaminated", "ok"),
                    f"{self.PFX}-D3-missing-path-one-r1": ("ok", "contaminated"),
                },
            )

    def test_corpus_fields_override_manifest(self):
        with tempfile.TemporaryDirectory() as d:
            self.build(d)
            corpus = {
                "repos": {},
                "verify_re": score.VERIFY_RE,
                "sets": {"v2": {"primary_types": ["missing-path", "hidden-term"]}},
                "cases": [
                    {
                        "id": "D3-missing-path",
                        "type": "missing-path",
                        "markers": ["nothing-here.js"],
                    }
                ],
            }
            write_json(Path(d) / "c.json", corpus)
            res, _ = self.score(d, corpus=str(Path(d) / "c.json"))
            self.assertEqual(res["primary_types"], ["missing-path", "hidden-term"])
            self.assertEqual(res["arms"]["three"]["recall"]["missing-path"]["R"], 0.0)

    def test_control_types_come_from_the_set(self):
        with tempfile.TemporaryDirectory() as d:
            self.build(d)
            corpus = {
                "repos": {},
                "sets": {"v2": {"primary_types": ["hidden-term"]}},
                "cases": [],
            }
            write_json(Path(d) / "c.json", corpus)
            res, t = self.score(d, corpus=str(Path(d) / "c.json"))
            self.assertEqual(
                (res["primary_types"], res["control_types"]),
                (["hidden-term"], ["missing-path"]),
            )
            self.assertEqual(res["arms"]["three"]["R_control"], 1.0)
            self.assertIn("Control (easy) macro R: base 0.00, one 1.00, three 1.00", t)
            self.assertIn("Control below 0.80 in base", t)
            self.assertIn("Control (easy) types", t)

    def test_readme_sections_and_honesty(self):
        with tempfile.TemporaryDirectory() as d:
            self.build(d)
            _, t = self.score(d)
        self.assertTrue(t.startswith("# plan-review eval results\n"))
        self.assertTrue(
            re.search(r"^Verdict: (KEEP-3|SIMPLIFY-TO-1|INCONCLUSIVE)$", t, re.M)
        )
        heads = [
            "Rule 0 (INCONCLUSIVE ceiling): 0 of 1 types",
            "## Reading",
            "## Setup",
            "## Recall per defect type",
            "## False positives and unexplained findings (clean copies)",
            "## Near misses (marker present, not scored as a hit)",
            "## Cost and time",
            "## Plan quality before/after (plan-tasks)",
            "## Not run and contaminated",
            "## Honesty",
            "## Reproduce",
        ]
        pos = [t.index(h) for h in heads]
        self.assertEqual(pos, sorted(pos))
        self.assertNotIn("## v1 rescored", t)
        for s in (
            "synthetic",
            "headless",
            "not run",
            "2026-11-30T10:00:00Z",
            f"{self.PFX}-P1-clean-one-r3",
            "is not a real author conversation",
            "API-equivalent",
            "One prompt line was added to all arms",
            "1 primary cases (1 per type over 1 types), 0 control cases, 1 clean copies; 3 run(s) per case and arm; 2 cases from 2 plans.",
            "The hard cases were written by the planner after reading the v1 reports",
            "Blocker or Major finding that names the injected item",
            "2.1.332 (Claude Code)",
            "Set: v2; run prefix: pre2",
            "Runs per case and arm: 3 (source: run.json)",
        ):
            self.assertIn(s, t)
        self.assertNotIn("3 cases per type, 3 runs each", t)
        self.assertIn('OUT="${XDG_RUNTIME_DIR:-/tmp}/plan-review-eval-v2"', t)
        self.assertIn("--set v2", t)
        self.assertIn("--v1-dir tests/plan-review-eval/v1", t)

    def test_readme_near_miss_table(self):
        with tempfile.TemporaryDirectory() as d:
            self.build(d)
            corpus = {
                "repos": {},
                "sets": {"v2": {"primary_types": ["undefined-term"]}},
                "cases": [
                    {
                        "id": "D3-missing-path",
                        "type": "undefined-term",
                        "markers": ["mpris-poll.js"],
                    }
                ],
            }
            write_json(Path(d) / "c.json", corpus)
            res, t = self.score(d, corpus=str(Path(d) / "c.json"))
            # M1 says "does not exist": touches mpris-poll.js, undefined-term keywords absent -> near miss
            self.assertTrue(res["near_misses"])
            self.assertEqual(res["near_misses"][0]["kind"], "undiagnosed")
            self.assertEqual(
                set(res["missed_with_near_miss"]),
                {r["run_id"] for r in res["near_misses"]},
            )
            self.assertIn("| run | case | block | severity | kind |", t)

    def test_v1_section_only_with_v1_dir(self):
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as v:
            self.build(d)
            self.score(d)
            new = json.loads((Path(d) / "results.json").read_text())
            new["near_misses"] = [{"arm": "three", "run_id": "x", "block": "M1"}]
            old = {
                "arms": {
                    a: {
                        "R_macro": 0.5,
                        "fp": {
                            "per_clean_run": 1.0,
                            "clean_runs": 3,
                            "findings_per_clean_run": 5.0,
                        },
                    }
                    for a in score.ARMS
                },
                "verdict": {
                    "verdict": "INCONCLUSIVE",
                    "inconclusive": {
                        "triggered": True,
                        "bad_share": {"base": 0.68, "one": 0.67, "three": 0.67},
                    },
                },
            }
            write_json(Path(v) / "results.json", old)
            write_json(Path(v) / "results-rescored.json", new)
            _, t = self.score(d, "--v1-dir", v)
            self.assertIn("## v1 rescored", t)
            self.assertLess(
                t.index("## Not run and contaminated"), t.index("## v1 rescored")
            )
            self.assertLess(t.index("## v1 rescored"), t.index("## Honesty"))
            self.assertIn(
                "| base | 0.50 -> 0.00 | 1.00 -> 2.00 | 3 -> 3 | 5.00 -> 7.00 | n/a -> 0 |",
                t,
            )
            self.assertIn(
                "| three | 0.50 -> 1.00 | 1.00 -> 2.00 | 3 -> 3 | 5.00 -> 7.00 | n/a -> 1 |",
                t,
            )
            self.assertIn(
                "- v1 verdict (original): INCONCLUSIVE (runs: base 68.0% bad, one 67.0% bad, three 67.0% bad)",
                t,
            )
            self.assertIn("- v1 verdict (rescored): INCONCLUSIVE (runs: ", t)
            first = (Path(d) / "README.md").read_bytes()
            self.score(d, "--v1-dir", v)
            self.assertEqual(first, (Path(d) / "README.md").read_bytes())
            self.assertEqual(
                score.main(
                    [
                        "--out",
                        d,
                        "--corpus",
                        str(Path(d) / "none.json"),
                        "--v1-dir",
                        v + "/nope",
                    ]
                ),
                2,
            )

    def test_cli_runs_under_isolated_python(self):
        with tempfile.TemporaryDirectory() as d:
            self.build(d)
            r = subprocess.run(
                [
                    sys.executable,
                    "-I",
                    "-B",
                    str(HERE / "score.py"),
                    "--out",
                    d,
                    "--corpus",
                    str(Path(d) / "none.json"),
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("Verdict:", r.stdout)
            self.assertEqual(
                subprocess.run(
                    [
                        sys.executable,
                        "-I",
                        "-B",
                        str(HERE / "score.py"),
                        "--out",
                        d + "/nope",
                    ],
                    capture_output=True,
                ).returncode,
                2,
            )


if __name__ == "__main__":
    unittest.main()
