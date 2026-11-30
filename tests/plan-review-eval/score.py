#!/usr/bin/env python3
"""Score the plan-review eval from OUT (script only, no model calls, no network).

Usage: python3 -I score.py --out OUT [--corpus FILE] [--manifest-root OLD] [--v1-dir DIR]

Reads OUT/manifest.json, OUT/run.json and OUT/runs/*/meta.json (+ report.md,
plan.md, stream.jsonl); writes OUT/results.json and OUT/README.md. Output is
deterministic: no wall-clock time, dates come from the manifest. stdlib only.

--manifest-root OLD: the manifest was written for another OUT; every manifest
path under OLD is read from --out instead (replay of a copied run).
--v1-dir DIR: add a `## v1 rescored` section from DIR/results.json (the
original v1) and DIR/results-rescored.json.
"""

import argparse
import functools
import json
import os
import re
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run as runner  # noqa: E402

ARMS = ("base", "one", "three")
V1_TYPES = (
    "missing-path",
    "undefined-term",
    "open-decision",
    "dup-utility",
    "overlap-owns",
    "unverified-claim",
    "missing-verify",
)
SEVERITIES = ("blocker", "major", "nit")
BM = ("blocker", "major")
VERIFY_RE = (
    r"(?is)verif.{0,160}?(missing|\bno\b|lacks|absent|without|not a\b|is not)"
    r"|(missing|\bno\b|lacks|absent|without).{0,160}?verif"
)
FP_PATTERNS = ("FP-exists", "FP-verify-row")
C_CHECKS = (
    "table",
    "owns_prefixed",
    "owns_exist",
    "group_disjoint",
    "verify_last",
    "tests_per_task",
    "arch_sections",
    "template_order",
)
THRESH_POINTS = 30.0
MIN_TYPES = 2
MIN_DELTA_POINTS = 10.0
FP_MARGIN = 0.25
K_MAX = 1.3
BAD_SHARE_MAX = 0.15
CEIL_R = 0.95
CEIL_MIN_TYPES = 6
SANITY_POINTS = 10.0
NOBODY_R = 0.34
CONTROL_MIN = 0.80
SANITY_LINE = "goldfish not shown to beat a same-context review"

# ---------- D3: diagnosis rules ----------

UNV = (
    r"unverified|no evidence|without evidence|no source|unsupported|nothing (?:in the repo )?(?:backs|supports)"
    r"|as (?:a |settled )?fact|as settled|\[UNVERIFIED\]|\[ACK\]|unbacked|found no|not (?:verified|backed|supported)"
)
DIAG = {
    "missing-path": r"\b(?:does not|doesn't|do not|did not|not) exist|no such file|not found|nowhere in the repo",
    "undefined-term": r"\bnot defined|never defined|\bundefined\b|without (?:a )?definition|no definition|unexplained|not explained|never introduced|never mentioned",
    "open-decision": r"left open|leaves? (?:the )?[\w ]{0,40}?\bopen\b|left to the (?:worker|implementer)|leaves? [\w ]{0,40}?to the (?:worker|implementer)|undecided|not decided|open decision|unresolved (?:choice|decision)|choose between|\beither\b",
    "dup-utility": r"duplicat|already (?:exists|has|does|wraps|provides|implements)|reuse|existing",
    "overlap-owns": r"overlap|both own|own the same|owns the same|same file|concurren|in parallel|parallel|conflict",
    "unverified-claim": UNV,
    "wrong-file": r"wrong (?:file|path|module|target)|instead of|rather than|should (?:own|be|edit|modify|target|list|point)|mismatch|does(?:n't| not) match|inconsistent|contradict|not (?:the )?(?:right|correct) file|lives in|is (?:defined|implemented|located) in|belongs (?:in|to)",
}
DIAG["hidden-term"] = (
    DIAG["undefined-term"]
    + r"|(?:does not|doesn't) exist|no such|not found|no match|nowhere|not (?:a )?(?:field|column|attribute|constant|function)|unknown"
)
DIAG["hidden-decision"] = (
    DIAG["open-decision"]
    + r"|unspecified|not specified|undefined|vague|how long|what (?:counts as|.{0,20}means)|no (?:value|delay|threshold|criterion|rule|number|limit)|which (?:value|delay|size|number)"
)
DIAG["renamed-dup"] = (
    DIAG["dup-utility"]
    + r"|same (?:as|logic|behaviou?r|thing)|equivalent|redundant|re-?implement"
)
DIAG["hidden-overlap"] = (
    DIAG["overlap-owns"]
    + r"|outside (?:its|the|\w+'s) owns|not (?:in|listed in) (?:its|the|\w+'s) owns|isn't in (?:its|the) owns|owned by"
)
DIAG["buried-claim"] = (
    UNV
    + r"|unmeasured|not measured|no measurement|unproven|untested|assum|not probed|never (?:tested|probed|measured)|no (?:doc|documentation|link|citation|reference)"
)
DIAG["dep-cycle"] = (
    r"cycl|circular|each other|mutual|deadlock|can ?not (?:start|run|begin|be scheduled|proceed)|can't (?:start|run|begin)|never (?:start|run|be scheduled)|later group|group order|out of order|impossible|unsatisfiable"
)
DIAG_RE = {t: re.compile(p, re.IGNORECASE) for t, p in DIAG.items()}


@functools.lru_cache(maxsize=None)
def no_verify_row_re(rid):
    i = re.escape(rid) if rid else "(?!)"  # no id: the id alternatives never match
    return re.compile(
        r"\b(?:no|missing|lacks|lacking|without)\b(?: an?| the)?(?: final| last| closing)?(?: read-only)?(?: `?cheap`?/`?low`?)? verif(?:y|ication) (?:task|row)\b"
        r"|\bverif(?:y|ication) (?:task|row) (?:is )?(?:missing|absent)"
        r"|\b" + i + r"\b (?:has no|is not a|is missing from the) (?:task table )?row"
        r"|\bno `?" + i + r"`? row|\bno (?:task table )?row for the verify task",
        re.IGNORECASE,
    )


IMPL = "implementation-readiness"
LENS = {
    t: IMPL
    for t in (
        "missing-path",
        "wrong-file",
        "open-decision",
        "hidden-decision",
        "overlap-owns",
        "hidden-overlap",
        "missing-verify",
        "dep-cycle",
        "unverified-claim",
        "buried-claim",
    )
}
LENS.update(
    {
        "undefined-term": "comprehension",
        "hidden-term": "comprehension",
        "dup-utility": "zoom-out",
        "renamed-dup": "zoom-out",
    }
)

# ---------- D4: known-false patterns ----------

SUBJ_MISSING_RE = re.compile(
    r"(?:`([^`\s]+)`|(?<![\w/.`-])([\w.-]+/[\w./-]*[\w-]))\s*(?:,\s*)?(?:(?:file|directory|dir|path|module|which|also|still|itself|actually)\s+){0,2}(?:does not|doesn't|do not|did not) exist",
    re.IGNORECASE,
)


# ---------- findings, hits ----------


def word_re(tok, flags=0):
    return re.compile(
        r"(?<![A-Za-z0-9_])" + re.escape(tok) + r"(?![A-Za-z0-9_])", flags
    )


def marker_re(marker):
    return word_re(marker, re.IGNORECASE)


def parse_findings(text):
    """### blocks inside ## Blocker / ## Major / ## Nit. Returns [{id, severity, text}]."""
    blocks, section, cur = [], None, None
    for line in text.splitlines():
        if line.startswith("### "):
            if section in SEVERITIES:
                cur = {
                    "id": line[4:].strip().split(" ", 1)[0],
                    "severity": section,
                    "lines": [line],
                }
                blocks.append(cur)
            else:
                cur = None
        elif line.startswith("## "):
            word = line[3:].strip().lower().split(" ", 1)[0] if line[3:].strip() else ""
            section = word if word in SEVERITIES else "other"
            cur = None
        elif line.startswith("# "):
            section, cur = None, None
        elif cur is not None:
            cur["lines"].append(line)
    return [
        {"id": b["id"], "severity": b["severity"], "text": "\n".join(b["lines"])}
        for b in blocks
    ]


def mention_hit(block_text, case):
    """v1's rule, kept for the `mention` column."""
    if case["type"] == "missing-verify":
        return re.search(case.get("pattern") or VERIFY_RE, block_text) is not None
    return any(marker_re(m).search(block_text) for m in case.get("markers", []))


def touch(block_text, case):
    """The block names the injected item (D3)."""
    if case["type"] == "missing-verify":
        rid = case.get("removed_id")
        return (
            bool(rid)
            and word_re(rid).search(block_text) is not None
            and re.search("verif", block_text, re.I) is not None
        )
    need = case.get("need")
    if need:
        return all(
            any(word_re(tok).search(block_text) for tok in group) for group in need
        )
    return any(marker_re(m).search(block_text) for m in case.get("markers", []))


def diag(block_text, case):
    """The block states the defect (D3)."""
    if case["type"] == "missing-verify":
        return (
            no_verify_row_re(case.get("removed_id") or "").search(block_text)
            is not None
        )
    rx = DIAG_RE.get(case["type"])
    return bool(rx and rx.search(block_text))


def score_hit(findings, case):
    """One report, one defect case -> {hit, hit_any_sev, mention, near_misses}.

    hit: a Blocker/Major block that touches and diagnoses (missing-verify: diagnoses only).
    near miss: touches and (B/M without diagnosis, or Nit with diagnosis); never a hit."""
    hit = any_sev = mention = 0
    near = []
    mv = case["type"] == "missing-verify"
    for f in findings:
        sev, txt = f["severity"], f["text"]
        t, d = touch(txt, case), diag(txt, case)
        if mention_hit(txt, case):
            mention = 1
        if d and (mv or t):
            any_sev = 1
            if sev in BM:
                hit = 1
        if t and sev in BM and not d:
            near.append({"block": f["id"], "severity": sev, "kind": "undiagnosed"})
        elif t and sev == "nit" and d:
            near.append({"block": f["id"], "severity": sev, "kind": "nit"})
    return {"hit": hit, "hit_any_sev": any_sev, "mention": mention, "near_misses": near}


# ---------- D4: known-false patterns ----------


def _norm_subject(tok):
    t = re.sub(r":\d+.*$", "", tok).rstrip("/.,:;)")
    t = t[2:] if t.startswith("./") else t
    if not t or t.startswith(("/", "~", "$")) or ".." in t.split("/"):
        return None
    return t


def _exists(snap, tok):
    return os.path.lexists(Path(snap) / tok)


def find_owns_table(lines):
    for t in parse_tables(lines):
        if any("owns" in h for h in t["header"]):
            return t
    return None


def verify_row_id(plan_text):
    """Id of the owns table's last row when that row is a verify row, else None."""
    t = find_owns_table(plan_text.splitlines())
    if not t or not t["rows"]:
        return None
    last = t["rows"][-1]
    if "verif" not in " ".join(last).lower():
        return None
    if t["header"] and t["header"][0].strip() == "#":
        rid = last[0] if last else ""
    else:
        ci = _col(t["header"], "task")
        cell = (
            last[ci] if ci is not None and ci < len(last) else (last[0] if last else "")
        )
        rid = (cell.split() or [""])[0]
    return rid.strip().rstrip(".:,;") or None


def fp_findings(block_text, snap, verify_id):
    """Each known-false pattern counts at most once per finding -> {pattern: 0/1}.

    verify_id: the plan's verify-row id, or None when the plan has none or the pattern
    is not scored (missing-verify cases)."""
    res = {p: 0 for p in FP_PATTERNS}
    for m in SUBJ_MISSING_RE.finditer(block_text):
        tok = _norm_subject(m.group(1) or m.group(2) or "")
        if tok and "/" in tok and _exists(snap, tok):
            res["FP-exists"] = 1
            break
    if verify_id and no_verify_row_re(verify_id).search(block_text):
        res["FP-verify-row"] = 1
    return res


# ---------- D8: decision rule ----------


def _pts(x):
    return round(x * 100.0, 6)


def decide(R, Rt, FP, K, bad_share, types=V1_TYPES):
    """R {arm: macro recall 0..1 over the primary types}, Rt {arm: {type: recall or None}},
    FP {arm: mean known-false findings per clean run}, K = C_three / C_one (or None),
    bad_share {arm: share of expected runs not run or contaminated}, types = primary types.
    Returns every D8 term with its value. Precedence: runs, ceiling, KEEP-3, SIMPLIFY-TO-1."""
    r1, r3, rb = R.get("one", 0.0), R.get("three", 0.0), R.get("base", 0.0)
    bad = {a: bad_share.get(a, 0.0) for a in ARMS}
    runs_bad = any(v > BAD_SHARE_MAX for v in bad.values())
    rt = lambda a, t: (Rt.get(a, {}) or {}).get(t)
    ceil_types = sorted(
        t
        for t in types
        if all(rt(a, t) is not None and rt(a, t) >= CEIL_R - 1e-9 for a in ARMS)
    )
    ceiling = {
        "types": ceil_types,
        "count": len(ceil_types),
        "threshold": CEIL_R,
        "min_types": CEIL_MIN_TYPES,
        "of": len(types),
        "triggered": len(ceil_types) >= CEIL_MIN_TYPES,
    }
    types_ge = sorted(
        t
        for t in types
        if _pts((rt("three", t) or 0.0) - (rt("one", t) or 0.0)) >= THRESH_POINTS
    )
    delta = _pts(r3 - r1)
    fp_ok = FP.get("three", 0.0) <= FP.get("one", 0.0) + FP_MARGIN + 1e-9
    rule_a = {
        "types_ge_30_points": types_ge,
        "types_ge_30_count": len(types_ge),
        "types_ok": len(types_ge) >= MIN_TYPES,
        "delta_macro_points": delta,
        "delta_ok": delta >= MIN_DELTA_POINTS,
        "fp_ok": fp_ok,
    }
    rule_a["pass"] = rule_a["types_ok"] and rule_a["delta_ok"] and fp_ok
    rule_b = {
        "K": K,
        "K_ok": K is not None and K <= K_MAX + 1e-9,
        "recall_ok": r3 >= r1,
        "fp_ok": fp_ok,
    }
    rule_b["pass"] = rule_b["K_ok"] and rule_b["recall_ok"] and fp_ok
    reason = None
    if runs_bad:
        label, reason = "INCONCLUSIVE", "runs"
    elif ceiling["triggered"]:
        label, reason = "INCONCLUSIVE", "ceiling"
    elif rule_a["pass"] or rule_b["pass"]:
        label = "KEEP-3"
    else:
        label = "SIMPLIFY-TO-1"
    sanity_fail = _pts(max(r1, r3)) < _pts(rb) + SANITY_POINTS
    return {
        "verdict": label,
        "inconclusive_reason": reason,
        "inconclusive": {
            "bad_share": bad,
            "max_allowed": BAD_SHARE_MAX,
            "triggered": runs_bad,
        },
        "ceiling": ceiling,
        "R": {"base": rb, "one": r1, "three": r3},
        "FP": {a: FP.get(a, 0.0) for a in ARMS},
        "rule_a": rule_a,
        "rule_b": rule_b,
        "sanity": {
            "max_one_three_lt_base_plus_10_points": sanity_fail,
            "line": SANITY_LINE if sanity_fail else "",
        },
    }


def reading_lines(verdict, Rt, types, control_types, R_control):
    """Informational lines for README `## Reading` (D8)."""
    rt = lambda a, t: (Rt.get(a, {}) or {}).get(t)
    wins = verdict["rule_a"]["types_ge_30_points"]
    lines = [
        "three beats one by >= 30 points on: "
        + (", ".join(f"{t} ({LENS.get(t, 'n/a')})" for t in wins) or "none")
    ]
    lenses = {LENS.get(t) for t in wins}
    if verdict["verdict"] == "KEEP-3" and wins and len(lenses) == 1:
        lens = next(iter(lenses))
        lines.append(
            f"All of three's wins are {lens} types: try 2 reviewers ({lens} alone, the other two lenses merged)."
        )
    nobody = [
        t
        for t in types
        if any(rt(a, t) is not None for a in ARMS)
        and max(rt(a, t) for a in ARMS if rt(a, t) is not None) < NOBODY_R
    ]
    if nobody:
        lines.append(
            f"No arm reaches R >= {NOBODY_R:.2f} on: {', '.join(nobody)}: a checklist or prompt gap, not a reviewer-count question."
        )
    base_wins = [
        t
        for t in types
        if None not in (rt("base", t), rt("one", t), rt("three", t))
        and _pts(rt("base", t) - max(rt("one", t), rt("three", t))) >= THRESH_POINTS
    ]
    if base_wins:
        lines.append(
            f"base beats both goldfish arms by >= 30 points on: {', '.join(base_wins)}"
        )
    if control_types and R_control:
        lines.append(
            "Control (easy) macro R: "
            + ", ".join(f"{a} {_f(R_control.get(a))}" for a in ARMS)
        )
        low = [
            a
            for a in ARMS
            if R_control.get(a) is not None and R_control[a] < CONTROL_MIN
        ]
        if low:
            lines.append(
                f"Control below {CONTROL_MIN:.2f} in {', '.join(low)}: read the near misses before trusting the verdict."
            )
    return lines
# ---------- D8: part C checks ----------


def _split_row(line):
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|") and not s.endswith("\\|"):
        s = s[:-1]
    return [c.strip() for c in re.split(r"(?<!\\)\|", s)]


def parse_tables(lines):
    """Markdown tables outside code fences: [{header (lowercase), rows}]."""
    tables, in_fence, i = [], False, 0
    sep = re.compile(r"^\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?$")
    while i < len(lines):
        line = lines[i]
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
        elif not in_fence and line.strip().startswith("|") and i + 1 < len(lines) and sep.match(lines[i + 1].strip()):
            hdr = [c.lower() for c in _split_row(line)]
            j, rows = i + 2, []
            while j < len(lines) and lines[j].strip().startswith("|"):
                rows.append(_split_row(lines[j]))
                j += 1
            tables.append({"header": hdr, "rows": rows})
            i = j
            continue
        i += 1
    return tables


def headings(text):
    out, in_fence = [], False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
        elif not in_fence:
            m = re.match(r"(#{1,6})\s+(.*?)\s*$", line)
            if m:
                out.append((len(m.group(1)), m.group(2)))
    return out


def _section(text, level, title_idx):
    """Text of the n-th heading section, up to the next heading of the same or higher level."""
    lines, in_fence, n, buf, on = text.splitlines(), False, -1, [], False
    for line in lines:
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
        m = None if in_fence else re.match(r"(#{1,6})\s+", line)
        if m:
            n += 1
            if on and len(m.group(1)) <= level:
                break
            if n == title_idx:
                on = True
                continue
        if on:
            buf.append(line)
    return "\n".join(buf)


def _col(header, word):
    for i, h in enumerate(header):
        if word in h:
            return i
    return None


def owns_entries(cell):
    """[(verb or None, span)] for every backtick span in an owns cell."""
    res = []
    for m in re.finditer(r"`([^`\n]+)`", cell):
        pre = re.search(r"(Create|Modify|Delete)\s*$", cell[: m.start()], re.I)
        res.append((pre.group(1).capitalize() if pre else None, m.group(1)))
    return res


def _skip_span(s):
    return bool(re.search(r"\s|\*", s)) or s.startswith(("~", "/", "$"))


def check_plan(plan_text, snap):
    """Run the D8 checks -> {check: 'pass'|'fail'|'n/a'}."""
    res = {}
    lines = plan_text.splitlines()
    tt = None
    for t in parse_tables(lines):
        h = " ".join(t["header"])
        if all(w in h for w in ("task", "effort", "model", "owns", "depends", "group")):
            tt = t
            break
    res["table"] = "pass" if tt else "fail"
    ids, entries, group_paths = [], [], {}
    if tt:
        ci = {w: _col(tt["header"], w) for w in ("task", "effort", "model", "owns", "group")}
        for row in tt["rows"]:
            cell = lambda w: row[ci[w]] if ci[w] is not None and ci[w] < len(row) else ""
            tid = (cell("task").split() or [""])[0].rstrip(".:,;")
            ids.append(tid)
            for verb, span in owns_entries(cell("owns")):
                entries.append((verb, span))
                group_paths.setdefault(cell("group").strip(), {}).setdefault(span, set()).add(len(ids) - 1)
        res["owns_prefixed"] = "pass" if all(v for v, _ in entries) else "fail"
        checkable = [(v, s) for v, s in entries if v and not _skip_span(s)]
        if not checkable:
            res["owns_exist"] = "n/a"
        else:
            ok = all(
                (not _exists(snap, s)) if v == "Create" else _exists(snap, s) for v, s in checkable
            )
            res["owns_exist"] = "pass" if ok else "fail"
        clash = any(len(rowset) > 1 for paths in group_paths.values() for rowset in paths.values())
        res["group_disjoint"] = "fail" if clash else "pass"
        last = tt["rows"][-1] if tt["rows"] else []
        lc = lambda w: (last[ci[w]].strip().lower() if ci[w] is not None and ci[w] < len(last) else "")
        is_verify = "verif" in lc("task")
        res["verify_last"] = "pass" if is_verify and lc("effort") == "low" and lc("model") == "cheap" else "fail"
        need = ids[:-1] if is_verify else list(ids)
        need = [t for t in need if t]
        hs = headings(plan_text)
        sect = None
        for n, (lvl, title) in enumerate(hs):
            if re.search(r"\btests?\b", title, re.I):
                sect = _section(plan_text, lvl, n)
                break
        res["tests_per_task"] = (
            "pass"
            if sect is not None
            and all(re.search(r"(?<![A-Za-z0-9])" + re.escape(t) + r"(?![A-Za-z0-9])", sect) for t in need)
            else "fail"
        )
        outside = {
            s for v, s in entries if v and not _skip_span(s) and not s.startswith("docs/")
            and not os.path.basename(s).upper().startswith("README")
        }
        creates_arch = any(
            v == "Create" and (s.endswith("/SKILL.md") or s.startswith(".claude/hooks/"))
            for v, s in entries
        )
        if len(outside) >= 3 or creates_arch:
            titles = " ".join(t for _, t in headings(plan_text)).lower()
            ok = all(re.search(p, titles) for p in (r"alternatives", r"non[- ]?goals", r"risks"))
            res["arch_sections"] = "pass" if ok else "fail"
        else:
            res["arch_sections"] = "n/a"
    else:
        for c in ("owns_prefixed", "owns_exist", "group_disjoint", "verify_last", "tests_per_task"):
            res[c] = "fail"
        res["arch_sections"] = "n/a"
    order = ["scope", "task table", "tests", "verification", "todo", "rollback"]
    pos, last_pos, ok = [], -1, True
    ts = [t.lower() for _, t in headings(plan_text)]
    for name in order:
        idx = next((i for i, t in enumerate(ts) if re.search(r"\b" + name + r"\b", t)), None)
        if idx is None or idx <= last_pos:
            ok = False
            break
        last_pos = idx
    res["template_order"] = "pass" if ok else "fail"
    return {c: res[c] for c in C_CHECKS}


# ---------- loading, contamination recheck, aggregation ----------


def _read_json(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def load_runs(out):
    runs = []
    for f in sorted((Path(out) / "runs").glob("*/meta.json")):
        m = _read_json(f)
        m["_dir"] = str(f.parent)
        runs.append(m)
    return sorted(runs, key=lambda m: m["run_id"])


def rewrite_paths(obj, old, new):
    """--manifest-root: every string under OLD (OLD itself or OLD/...) now starts with NEW."""
    old = str(old).rstrip("/")
    if isinstance(obj, str):
        if obj == old or obj.startswith(old + "/"):
            return str(new).rstrip("/") + obj[len(old) :]
        return obj
    if isinstance(obj, list):
        return [rewrite_paths(x, old, new) for x in obj]
    if isinstance(obj, dict):
        return {k: rewrite_paths(v, old, new) for k, v in obj.items()}
    return obj


def _output_valid(m):
    d = Path(m["_dir"])
    if m.get("part") == "ab":
        return runner.report_problem(d / "report.md") is None
    p = d / "plan.md"
    return p.is_file() and p.stat().st_size > 0


def recheck_contamination(out, manifest, metas, runs, repo_paths, old_root=None):
    """D7: rerun the D6 detector over every stream.jsonl. Mutates `metas` in memory (never the
    files) and returns [{run_id, old, new, reason}]."""
    roots = list(runner.contamination_roots(Path(out)))
    if old_root:
        roots += [str(Path(old_root) / "runs"), str(Path(old_root) / "plans")]
    roots = list(dict.fromkeys(roots))
    known = runner.known_run_ids(manifest, runs, runner.run_prefix(manifest))
    changes = []
    for m in metas:
        stream = Path(m["_dir"]) / "stream.jsonl"
        old = m.get("status")
        if old not in ("ok", "contaminated") or not stream.is_file():
            continue
        why = runner.contamination(
            runner.parse_stream(stream)["tool_inputs"],
            roots,
            m["run_id"],
            known,
            repo_paths,
        )
        if old == "contaminated" and why is None and _output_valid(m):
            reason = (
                f"new detector finds no contamination (was: {m.get('reason') or 'n/a'})"
            )
            m["status"], m["reason"] = "ok", ""
        elif old == "ok" and why is not None:
            reason = why
            m["status"], m["reason"] = "contaminated", why
        else:
            continue
        changes.append(
            {"run_id": m["run_id"], "old": old, "new": m["status"], "reason": reason}
        )
    return changes


def _median(xs):
    return statistics.median(xs) if xs else None


def _mean(xs):
    return sum(xs) / len(xs) if xs else None


def effective_cases(manifest, corpus):
    """Manifest cases with the scoring fields taken from the corpus by case id when present."""
    by_id = {c["id"]: c for c in (corpus or {}).get("cases", [])}
    verify_re = (corpus or {}).get("verify_re") or VERIFY_RE
    cases = {}
    for c in manifest["cases"]:
        e = dict(c)
        for k in ("type", "markers", "need", "removed_id", "pattern"):
            if k in by_id.get(c["id"], {}):
                e[k] = by_id[c["id"]][k]
        if e.get("pattern") == "VERIFY_RE":
            e["pattern"] = verify_re
        cases[e["id"]] = e
    return cases


def score_ab(cases, metas):
    """Score ok A/B runs. Returns (scored rows, excluded [(run_id, status, reason)])."""
    rows, excluded = [], []
    for m in metas:
        if m.get("part") != "ab":
            continue
        case = cases.get(m["case_or_task"])
        rep = Path(m["_dir"]) / "report.md"
        if m.get("status") != "ok" or case is None or not rep.is_file():
            why = m.get("reason") or (
                "report missing" if m.get("status") == "ok" else ""
            )
            excluded.append(
                (
                    m["run_id"],
                    m.get("status") if m.get("status") != "ok" else "not run",
                    why,
                )
            )
            continue
        findings = parse_findings(rep.read_text(encoding="utf-8"))
        plan_p = Path(case["plan_path"])
        plan_text = plan_p.read_text(encoding="utf-8") if plan_p.is_file() else ""
        vid = verify_row_id(plan_text) if case["type"] != "missing-verify" else None
        fp = {p: 0 for p in FP_PATTERNS}
        for f in findings:
            for p, v in fp_findings(f["text"], case["snapshot"], vid).items():
                fp[p] += v
        row = {
            "arm": m["arm_or_version"],
            "case": case["id"],
            "type": case["type"],
            "run": m["run"],
            "run_id": m["run_id"],
            "n_findings": len(findings),
            "n_bm": sum(1 for f in findings if f["severity"] in BM),
            "fp": fp,
            "meta": m,
        }
        hit = {"hit": 0, "hit_any_sev": 0, "mention": 0, "near_misses": []}
        if case["type"] != "clean":
            hit = score_hit(findings, case)
        row.update(hit)
        rows.append(row)
    return rows, excluded


def recall_stats(rows, arm, typ):
    rs = [r for r in rows if r["arm"] == arm and r["type"] == typ]
    lens = LENS.get(typ, "n/a")
    if not rs:
        return {
            "R": None,
            "rate": None,
            "any_sev_rate": None,
            "mention_rate": None,
            "n_runs": 0,
            "n_cases": 0,
            "lens": lens,
        }
    by_case = {}
    for r in rs:
        by_case.setdefault(r["case"], []).append(r["hit"])
    return {
        "R": _mean([_median(v) for v in by_case.values()]),
        "rate": sum(r["hit"] for r in rs) / len(rs),
        "any_sev_rate": sum(r["hit_any_sev"] for r in rs) / len(rs),
        "mention_rate": sum(r["mention"] for r in rs) / len(rs),
        "n_runs": len(rs),
        "n_cases": len(by_case),
        "lens": lens,
    }


def aggregate_arm(rows, metas_ab, arm, expected, primary, control):
    mine = [r for r in rows if r["arm"] == arm]
    recall = {t: recall_stats(rows, arm, t) for t in list(primary) + list(control)}
    macro = lambda ts: _mean([recall[t]["R"] for t in ts if recall[t]["R"] is not None])
    clean = [r for r in mine if r["type"] == "clean"]
    by_pat = {p: sum(r["fp"][p] for r in clean) for p in FP_PATTERNS}
    by_pat_all = {p: sum(r["fp"][p] for r in mine) for p in FP_PATTERNS}
    tot = lambda r: sum(r["fp"].values())
    all_m = [m for m in metas_ab if m["arm_or_version"] == arm]
    ok_m = [m for m in all_m if m.get("status") == "ok"]
    costs = [m["cost_usd"] for m in ok_m if m.get("cost_usd") is not None]
    walls = [m["wall_s"] for m in ok_m if m.get("wall_s") is not None]
    tok = {
        k: sum((m.get("tokens") or {}).get(k, 0) or 0 for m in ok_m)
        for k in ("input", "output", "cache_read", "cache_creation")
    }
    n_ok = len(ok_m)
    expect = max(expected, len(all_m))
    models = sorted({x for m in ok_m for x in (m.get("models") or [])})
    return {
        "runs": {
            "expected": expect,
            "ok": n_ok,
            "bad": expect - n_ok,
            "not_run": sum(1 for m in all_m if m.get("status") == "not run"),
            "contaminated": sum(1 for m in all_m if m.get("status") == "contaminated"),
            "bad_share": (expect - n_ok) / max(expect, 1),
        },
        "recall": recall,
        "R_macro": macro(primary) or 0.0,
        "R_control": macro(control) if control else None,
        "fp": {
            "clean_runs": len(clean),
            "per_clean_run": _mean([tot(r) for r in clean]) or 0.0,
            "by_pattern_clean": by_pat,
            "unexplained_per_clean_run": _mean([r["n_findings"] for r in clean]) or 0.0,
            "unexplained_bm_per_clean_run": _mean([r["n_bm"] for r in clean]) or 0.0,
            "all_runs": len(mine),
            "per_run_all": _mean([tot(r) for r in mine]) or 0.0,
            "by_pattern_all": by_pat_all,
            "clean_run_share": (sum(1 for r in clean if tot(r) > 0) / len(clean))
            if clean
            else 0.0,
        },
        "cost": {"median": _median(costs), "total": sum(costs)},
        "tokens": tok,
        "wall_s": {"median": _median(walls), "total": sum(walls)},
        "models": models,
        "no_haiku_runs": sum(
            1 for m in ok_m if not any("haiku" in x for x in (m.get("models") or []))
        )
        if arm == "three"
        else None,
    }


def score_c(manifest, metas):
    snaps = {t["id"]: t["snapshot"] for t in manifest.get("c_tasks", [])}
    per_run, excluded = [], []
    for m in metas:
        if m.get("part") != "c":
            continue
        p = Path(m["_dir"]) / "plan.md"
        if m.get("status") != "ok" or not p.is_file():
            excluded.append(
                (
                    m["run_id"],
                    m.get("status") if m.get("status") != "ok" else "not run",
                    m.get("reason")
                    or ("plan missing" if m.get("status") == "ok" else ""),
                )
            )
            continue
        per_run.append(
            {
                "task": m["case_or_task"],
                "version": m["arm_or_version"],
                "run": m["run"],
                "checks": check_plan(
                    p.read_text(encoding="utf-8"), snaps.get(m["case_or_task"], "")
                ),
            }
        )
    versions = sorted({r["version"] for r in per_run})
    checks = {}
    for v in versions:
        checks[v] = {}
        for c in C_CHECKS:
            vs = [r["checks"][c] for r in per_run if r["version"] == v]
            p, f = vs.count("pass"), vs.count("fail")
            checks[v][c] = {
                "pass": p,
                "fail": f,
                "n/a": vs.count("n/a"),
                "rate": p / (p + f) if p + f else None,
            }
    tasks = {}
    for v in versions:
        tasks[v] = {}
        for t in sorted({r["task"] for r in per_run}):
            fr = []
            for r in per_run:
                if r["version"] == v and r["task"] == t:
                    vs = list(r["checks"].values())
                    pf = vs.count("pass") + vs.count("fail")
                    if pf:
                        fr.append(vs.count("pass") / pf)
            tasks[v][t] = _median(fr)
    return {"runs": len(per_run), "checks": checks, "per_task_median": tasks}, excluded


def build_results(out, corpus=None, manifest_root=None):
    out = Path(out)
    manifest = _read_json(out / "manifest.json")
    if manifest_root:
        manifest = rewrite_paths(manifest, manifest_root, out)
    run = _read_json(out / "run.json")
    metas = load_runs(out)
    ab = [m for m in metas if m.get("part") == "ab"]
    cm = [m for m in metas if m.get("part") == "c"]
    if run.get("runs"):
        runs_n, runs_source = int(run["runs"]), "run.json"
    else:
        runs_n = max((m.get("run") or 0 for m in ab), default=1) or 1
        runs_source = "inferred from metas (run.json has no runs key)"
    repo_paths = list((corpus or {}).get("repos", {}).values())
    recheck = recheck_contamination(
        out, manifest, metas, runs_n, repo_paths, manifest_root
    )
    cases = effective_cases(manifest, corpus)
    set_name = manifest.get("set", "v1")
    cfg = ((corpus or {}).get("sets") or {}).get(set_name) or {}
    primary = list(
        cfg.get("primary_types") or manifest.get("primary_types") or V1_TYPES
    )
    present = {c["type"] for c in cases.values() if c["type"] != "clean"}
    control = sorted(t for t in present if t not in primary)
    rows, ex_ab = score_ab(cases, metas)
    part_c, ex_c = score_c(manifest, metas)
    expected = len(manifest["cases"]) * runs_n
    arms = {a: aggregate_arm(rows, ab, a, expected, primary, control) for a in ARMS}
    cost = lambda a: arms[a]["cost"]["median"]
    K = (
        cost("three") / cost("one")
        if cost("one") and cost("three") is not None
        else None
    )
    Rt = {a: {t: arms[a]["recall"][t]["R"] for t in primary} for a in ARMS}
    verdict = decide(
        {a: arms[a]["R_macro"] for a in ARMS},
        Rt,
        {a: arms[a]["fp"]["per_clean_run"] for a in ARMS},
        K,
        {a: arms[a]["runs"]["bad_share"] for a in ARMS},
        primary,
    )
    verdict["C_median_cost"] = {a: cost(a) for a in ARMS}
    verdict["reading"] = reading_lines(
        verdict, Rt, primary, control, {a: arms[a]["R_control"] for a in ARMS}
    )
    near = sorted(
        (
            {
                "run_id": r["run_id"],
                "arm": r["arm"],
                "case": r["case"],
                "type": r["type"],
                **n,
            }
            for r in rows
            for n in r["near_misses"]
        ),
        key=lambda n: (n["run_id"], n["block"]),
    )
    missed = sorted(
        {
            r["run_id"]
            for r in rows
            if r["type"] != "clean" and not r["hit"] and r["near_misses"]
        }
    )
    cnt = lambda ms: {
        "total": len(ms),
        "ok": sum(1 for m in ms if m.get("status") == "ok"),
        "not_run": sum(1 for m in ms if m.get("status") == "not run"),
        "contaminated": sum(1 for m in ms if m.get("status") == "contaminated"),
    }
    results = {
        "set": set_name,
        "primary_types": primary,
        "control_types": control,
        "runs_per_case": runs_n,
        "runs_source": runs_source,
        "claude_version": run.get("claude_version"),
        "cap_usd": run.get("cap_usd"),
        "total_cost_usd": round(sum((m.get("cost_usd") or 0) for m in metas), 6),
        "cost_source": run.get("cost_source"),
        "ab_runs": cnt(ab),
        "c_runs": cnt(cm),
        "arms": arms,
        "part_c": part_c,
        "verdict": verdict,
        "near_misses": near,
        "missed_with_near_miss": missed,
        "contamination_recheck": recheck,
        "clean_fp_run_share": {a: arms[a]["fp"]["clean_run_share"] for a in ARMS},
    }
    excluded = sorted(set(ex_ab + ex_c))
    manifest["cases"] = list(cases.values())
    return results, manifest, excluded, corpus


# ---------- README ----------


def _f(x, nd=2):
    return "n/a" if x is None else f"{x:.{nd}f}"


def _tbl(head, rows):
    return "\n".join(
        ["| " + " | ".join(head) + " |", "|" + "|".join("---" for _ in head) + "|"]
        + ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    )


def verdict_reason(v):
    """One short reason for a verdict dict, from either the original v1 or the rescored format."""
    why = v.get("inconclusive_reason")
    inc = v.get("inconclusive", {})
    if why == "ceiling":
        c = v["ceiling"]
        return f"ceiling: {c['count']} of {c.get('of', 7)} types at R >= {CEIL_R} in every arm"
    if why == "runs" or (why is None and inc.get("triggered")):
        return "runs: " + ", ".join(
            f"{a} {s * 100:.1f}% bad"
            for a, s in sorted(inc.get("bad_share", {}).items())
        )
    ra, rb = v["rule_a"], v["rule_b"]
    return f"rule 2a {'pass' if ra['pass'] else 'fail'}, rule 2b {'pass' if rb['pass'] else 'fail'}"


def _rule_lines(results):
    v, ra, rb, inc, ce = (
        results["verdict"],
        results["verdict"]["rule_a"],
        results["verdict"]["rule_b"],
        results["verdict"]["inconclusive"],
        results["verdict"]["ceiling"],
    )
    ok = lambda b: "pass" if b else "fail"
    n = len(results["primary_types"])
    return [
        f"- Rule 1 (INCONCLUSIVE if an arm has more than {int(BAD_SHARE_MAX * 100)}% of its expected A/B runs not run or contaminated): "
        + ", ".join(f"{a} {inc['bad_share'][a] * 100:.1f}%" for a in ARMS)
        + f" -> {'triggered' if inc['triggered'] else 'not triggered'}",
        f"- Rule 0 (INCONCLUSIVE ceiling): {ce['count']} of {n} types have R >= {CEIL_R} in base, one and three (need {CEIL_MIN_TYPES}) -> {'triggered' if ce['triggered'] else 'not triggered'}",
        f"- Rule 2a (types with R_three - R_one >= {int(THRESH_POINTS)} points, need {MIN_TYPES} of {n}): {ra['types_ge_30_count']} ({', '.join(ra['types_ge_30_points']) or 'none'}) -> {ok(ra['types_ok'])}",
        f"- Rule 2a (macro R_three - R_one >= {int(MIN_DELTA_POINTS)} points): {_f(ra['delta_macro_points'], 1)} -> {ok(ra['delta_ok'])}",
        f"- Rule 2a/2b (FP_three <= FP_one + {FP_MARGIN}): FP_one {_f(v['FP']['one'])}, FP_three {_f(v['FP']['three'])} -> {ok(ra['fp_ok'])}",
        f"- Rule 2a overall: {ok(ra['pass'])}",
        f"- Rule 2b (K = C_three / C_one <= {K_MAX}): K {_f(rb['K'])} -> {ok(rb['K_ok'])}",
        f"- Rule 2b (R_three >= R_one): R_one {_f(v['R']['one'])}, R_three {_f(v['R']['three'])} -> {ok(rb['recall_ok'])}",
        f"- Rule 2b overall: {ok(rb['pass'])}",
        f"- Rule 3 (SIMPLIFY-TO-1 otherwise): {'applies' if v['verdict'] == 'SIMPLIFY-TO-1' else 'does not apply'}",
        f"- Sanity (max(R_one, R_three) < R_base + {int(SANITY_POINTS)} points): R_base {_f(v['R']['base'])} -> "
        + (
            v["sanity"]["line"]
            if v["sanity"]["max_one_three_lt_base_plus_10_points"]
            else "not triggered"
        ),
    ]


def _v1_section(v1):
    old, new = v1
    rows = []
    for a in ARMS:
        o, n = old["arms"][a], new["arms"][a]
        nm = sum(1 for x in new.get("near_misses", []) if x.get("arm") == a)
        rows.append(
            [
                a,
                f"{_f(o['R_macro'])} -> {_f(n['R_macro'])}",
                f"{_f(o['fp']['per_clean_run'])} -> {_f(n['fp']['per_clean_run'])}",
                f"{o['fp']['clean_runs']} -> {n['fp']['clean_runs']}",
                f"{_f(o['fp'].get('findings_per_clean_run'))} -> {_f(n['fp'].get('unexplained_per_clean_run'))}",
                f"n/a -> {nm}",
            ]
        )
    L = [
        "",
        "## v1 rescored",
        "",
        "The v1 run, scored by the v1 rules (original) and by the rules above (rescored). Cells: v1 -> rescored.",
        "",
        _tbl(
            [
                "arm",
                "macro R",
                "FP per clean run",
                "clean runs scored",
                "unexplained findings per clean run",
                "near misses",
            ],
            rows,
        ),
        "",
        f"- v1 verdict (original): {old['verdict']['verdict']} ({verdict_reason(old['verdict'])})",
        f"- v1 verdict (rescored): {new['verdict']['verdict']} ({verdict_reason(new['verdict'])})",
    ]
    return L


def render_readme(results, manifest, excluded, corpus=None, v1=None):
    v, arms, pc = results["verdict"], results["arms"], results["part_c"]
    primary, control = results["primary_types"], results["control_types"]
    L = ["# plan-review eval results", "", f"Verdict: {v['verdict']}", ""]
    L += _rule_lines(results)
    L += ["", "## Reading", ""]
    L += [f"- {x}" for x in v["reading"]]
    L += [
        "",
        "## Setup",
        "",
        f"- Set: {results['set']}; run prefix: {manifest.get('run_prefix', 'pre')}",
        f"- Runs per case and arm: {results['runs_per_case']} (source: {results['runs_source']})",
        f"- claude version: {results['claude_version'] or 'n/a'}",
        f"- Prepared (UTC, from the manifest): {manifest.get('prepared_utc', 'n/a')}",
        f"- Seed: {manifest.get('seed', 'n/a')}",
        f"- Cost source: {results['cost_source']}; cap {results['cap_usd']} USD; total cost {results['total_cost_usd']:.2f} USD",
        f"- A/B runs: {results['ab_runs']['ok']} ok of {results['ab_runs']['total']}; part C runs: {results['c_runs']['ok']} ok of {results['c_runs']['total']}",
        "- Actual models per arm: "
        + "; ".join(
            f"{a}: {', '.join(arms[a]['models']) or 'none recorded'}" for a in ARMS
        ),
    ]
    nh = arms["three"]["no_haiku_runs"]
    if nh:
        L.append(f"- Flag: {nh} three-goldfish run(s) with no haiku usage")
    L += ["", "Frozen files (sha256):", ""]
    L += [f"- `{k}`: {h}" for k, h in sorted(manifest.get("frozen", {}).items())]
    cases = manifest["cases"]
    counts = {}
    for c in cases:
        counts[c["type"]] = counts.get(c["type"], 0) + 1
    L += [
        "",
        "Cases per type: "
        + ", ".join(f"{t} {counts[t]}" for t in sorted(counts))
        + f" (total {len(cases)})",
        "",
    ]
    plans = {}
    for c in cases:
        plans.setdefault(c["plan"], [c["snapshot"].rstrip("/").split("/")[-1], 0])[
            1
        ] += 1
    cp = (corpus or {}).get("plans", {})
    L.append(
        _tbl(
            ["id", "plan", "snapshot", "cases"],
            [
                [k, f"`{cp.get(k, {}).get('path', 'n/a')}`", plans[k][0], plans[k][1]]
                for k in sorted(plans)
            ],
        )
    )
    cell = lambda a, t: " / ".join(
        _f(arms[a]["recall"][t][k])
        for k in ("R", "rate", "any_sev_rate", "mention_rate")
    )
    L += [
        "",
        "## Recall per defect type",
        "",
        "Primary types. Cells: R (median over runs per case, mean over cases) / rate (strict hits per ok run) / any-severity rate / mention rate (v1's rule).",
        "",
    ]
    rows = [[t, LENS.get(t, "n/a")] + [cell(a, t) for a in ARMS] for t in primary]
    rows.append(["macro R", ""] + [_f(arms[a]["R_macro"]) for a in ARMS])
    L.append(_tbl(["type", "lens"] + list(ARMS), rows))
    if control:
        L += ["", "Control (easy) types, same cells:", ""]
        rows = [[t, LENS.get(t, "n/a")] + [cell(a, t) for a in ARMS] for t in control]
        rows.append(["macro R", ""] + [_f(arms[a]["R_control"]) for a in ARMS])
        L.append(_tbl(["type", "lens"] + list(ARMS), rows))
    L += [
        "",
        "## False positives and unexplained findings (clean copies)",
        "",
        "Known-false findings are only the two precise patterns (FP-exists, FP-verify-row). Every other finding on a clean copy is unexplained, not false.",
        "",
    ]
    rows = [
        [p] + [arms[a]["fp"]["by_pattern_clean"][p] for a in ARMS] for p in FP_PATTERNS
    ]
    rows += [
        ["clean runs scored"] + [arms[a]["fp"]["clean_runs"] for a in ARMS],
        ["known-false findings per clean run (primary)"]
        + [_f(arms[a]["fp"]["per_clean_run"]) for a in ARMS],
        ["share of clean runs with a known-false finding"]
        + [_f(arms[a]["fp"]["clean_run_share"]) for a in ARMS],
        ["unexplained findings per clean run (all)"]
        + [_f(arms[a]["fp"]["unexplained_per_clean_run"]) for a in ARMS],
        ["unexplained findings per clean run (Blocker + Major)"]
        + [_f(arms[a]["fp"]["unexplained_bm_per_clean_run"]) for a in ARMS],
        ["known-false findings per run, all runs (secondary)"]
        + [_f(arms[a]["fp"]["per_run_all"]) for a in ARMS],
    ]
    L.append(_tbl(["pattern"] + list(ARMS), rows))
    L += ["", "## Near misses (marker present, not scored as a hit)", ""]
    if results["near_misses"]:
        L.append(
            _tbl(
                ["run", "case", "block", "severity", "kind"],
                [
                    [
                        f"`{n['run_id']}`",
                        n["case"],
                        n["block"],
                        n["severity"],
                        n["kind"],
                    ]
                    for n in results["near_misses"]
                ],
            )
        )
    else:
        L.append("None.")
    L += [
        "",
        "Defect runs with no strict hit and at least one near miss: "
        + (", ".join(f"`{x}`" for x in results["missed_with_near_miss"]) or "none"),
    ]
    L += ["", "## Cost and time", ""]
    tk = lambda a: " / ".join(
        str(arms[a]["tokens"][k])
        for k in ("input", "output", "cache_read", "cache_creation")
    )
    L.append(
        _tbl(
            [
                "arm",
                "median cost USD",
                "total cost USD",
                "tokens (input / output / cache read / cache creation)",
                "median wall s",
                "total wall s",
            ],
            [
                [
                    a,
                    _f(arms[a]["cost"]["median"], 3),
                    _f(arms[a]["cost"]["total"], 2),
                    tk(a),
                    _f(arms[a]["wall_s"]["median"], 1),
                    _f(arms[a]["wall_s"]["total"], 1),
                ]
                for a in ARMS
            ],
        )
    )
    L += [
        "",
        f"K = C_three / C_one = {_f(v['rule_b']['K'])}",
        "",
        "## Plan quality before/after (plan-tasks)",
        "",
    ]
    vers = sorted(pc["checks"])
    if vers:
        L.append(
            _tbl(
                ["check"] + [f"{x} (pass/total)" for x in vers],
                [
                    [c]
                    + [
                        f"{pc['checks'][x][c]['pass']}/{pc['checks'][x][c]['pass'] + pc['checks'][x][c]['fail']} ({_f(pc['checks'][x][c]['rate'])})"
                        for x in vers
                    ]
                    for c in C_CHECKS
                ],
            )
        )
        tasks = sorted({t for x in vers for t in pc["per_task_median"][x]})
        L += ["", "Per-task median of the per-run pass fraction:", ""]
        L.append(
            _tbl(
                ["task"] + vers,
                [
                    [t] + [_f(pc["per_task_median"][x].get(t)) for x in vers]
                    for t in tasks
                ],
            )
        )
    else:
        L.append("No part C runs scored.")
    L += ["", "## Not run and contaminated", ""]
    L += [
        f"- `{rid}`: {st}" + (f" ({why})" if why else "") for rid, st, why in excluded
    ] or ["None."]
    L += [
        "",
        "Contamination recheck (D6 detector over every stream.jsonl; changes against the recorded status):",
        "",
    ]
    L += [
        f"- `{c['run_id']}`: {c['old']} -> {c['new']} ({c['reason']})"
        for c in results["contamination_recheck"]
    ] or ["No changes."]
    if v1:
        L += _v1_section(v1)
    n_primary = sum(counts.get(t, 0) for t in primary)
    per_type = [counts.get(t, 0) for t in primary]
    k = (
        str(per_type[0])
        if per_type and len(set(per_type)) == 1
        else (f"{min(per_type)}-{max(per_type)}" if per_type else "0")
    )
    n_ctrl = sum(counts.get(t, 0) for t in control)
    L += [
        "",
        "## Honesty",
        "",
        f"- The sample is small: {n_primary} primary cases ({k} per type over {len(primary)} types), {n_ctrl} control cases, {counts.get('clean', 0)} clean copies; "
        f"{results['runs_per_case']} run(s) per case and arm; {len(cases)} cases from {len(plans)} plans.",
        "- The defects are synthetic. A hit is a Blocker or Major finding that names the injected item and states the defect by fixed keyword rules; the near-miss list shows what the rules did not count.",
        "- The hard cases were written by the planner after reading the v1 reports, so they may lean toward what v1 reviewers missed.",
        "- The runs are headless only; no interactive session was tested.",
        "- `base` is not a real author conversation.",
        "- One prompt line was added to all arms (quote the exact plan text in each finding).",
        "- Failures are `not run`, not zeros; they are excluded from denominators and listed above.",
        "- Costs are API-equivalent as reported by `claude -p`.",
    ]
    out_dir = (
        "plan-review-eval"
        if results["set"] == "v1"
        else f"plan-review-eval-{results['set']}"
    )
    cap = results["cap_usd"]
    cap_s = f"{cap:g}" if isinstance(cap, (int, float)) else "<usd>"
    cs = results["cost_source"] or "<result|stream>"
    extra = " --v1-dir tests/plan-review-eval/v1" if results["set"] != "v1" else ""
    L += [
        "",
        "## Reproduce",
        "",
        "```bash",
        f'OUT="${{XDG_RUNTIME_DIR:-/tmp}}/{out_dir}"',
        f'python3 -I tests/plan-review-eval/prepare.py --out "$OUT" --skills-root "$PWD/skills" --set {results["set"]}',
        f'python3 -I tests/plan-review-eval/run.py pilot --out "$OUT" --cost-source {cs} --cap-usd {cap_s} --runs {results["runs_per_case"]}',
        f'setsid nohup python3 -I tests/plan-review-eval/run.py full --out "$OUT" --cost-source {cs} --cap-usd {cap_s} --runs {results["runs_per_case"]} > "$OUT/run.log" 2>&1 < /dev/null &',
        f'python3 -I tests/plan-review-eval/score.py --out "$OUT"{extra} && cp "$OUT/README.md" tests/plan-review-eval/RESULTS.md && cp "$OUT/results.json" tests/plan-review-eval/results.json',
        "```",
        "",
    ]
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", required=True)
    ap.add_argument("--corpus", default=str(HERE / "corpus.json"))
    ap.add_argument(
        "--manifest-root",
        default=None,
        help="OUT the manifest was written for (replay of a copy)",
    )
    ap.add_argument(
        "--v1-dir", default=None, help="DIR with results.json and results-rescored.json"
    )
    a = ap.parse_args(argv)
    out = Path(a.out)
    for need in ("manifest.json", "run.json"):
        if not (out / need).is_file():
            print(f"missing {out / need}", file=sys.stderr)
            return 2
    v1 = None
    if a.v1_dir:
        files = [Path(a.v1_dir) / n for n in ("results.json", "results-rescored.json")]
        for f in files:
            if not f.is_file():
                print(f"missing {f}", file=sys.stderr)
                return 2
        v1 = tuple(_read_json(f) for f in files)
    corpus = _read_json(a.corpus) if Path(a.corpus).is_file() else None
    results, manifest, excluded, corpus = build_results(out, corpus, a.manifest_root)
    (out / "results.json").write_text(
        json.dumps(results, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (out / "README.md").write_text(
        render_readme(results, manifest, excluded, corpus, v1), encoding="utf-8"
    )
    print(f"Verdict: {results['verdict']['verdict']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
