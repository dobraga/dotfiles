#!/usr/bin/env python3
"""Prepare the plan-review eval: snapshots, case plans, frozen skills, C tasks.

Usage: python3 -I prepare.py --out OUT --skills-root DIR [--set v1|v2] [--seed 20261130] [--corpus FILE]

--set picks the cases whose "sets" list holds it (default v2); the manifest
records set, run_prefix, primary_types and pilot from corpus["sets"][set].

Exit codes: 0 ok, 1 a precondition failed (the case is named), 2 OUT not empty.
Source repos are only read (git rev-parse, git archive, git show); nothing in
them is written. stdlib only.
"""

import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SEP_RE = re.compile(r"^\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?$")
PERSONAS = ("comprehension", "implementation-readiness", "zoom-out")
MERGE_PARAGRAPH = (
    "Apply the three lenses below in order, each with its own reading rules. "
    "Output, in order: the comprehension prelude (`What this proposes`, "
    "`How the existing system works, per this plan`), the zoom-out `Searches` "
    "list, then every finding block. Start each Scope line with `[<lens>]`."
)


class PreconditionError(Exception):
    def __init__(self, case, msg):
        super().__init__(f"{case}: {msg}")
        self.case = case


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def git(repo, *args):
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(
            f"git {' '.join(args)} failed in {repo}: {r.stderr.decode(errors='replace').strip()}"
        )
    return r.stdout


def marker_re(marker):
    return re.compile(
        r"(?<![A-Za-z0-9_])" + re.escape(marker) + r"(?![A-Za-z0-9_])", re.IGNORECASE
    )


def snapshot(repo_path, repo, sha12, out_repos):
    """git archive <sha> | tar -x into OUT/repos/<repo>@<sha12>/ (once per pair)."""
    d = out_repos / f"{repo}@{sha12}"
    if d.exists():
        return d
    full = (
        git(repo_path, "rev-parse", "--verify", f"{sha12}^{{commit}}").decode().strip()
    )
    d.mkdir(parents=True)
    arc = subprocess.Popen(
        ["git", "-C", str(repo_path), "archive", full], stdout=subprocess.PIPE
    )
    tar = subprocess.run(["tar", "-x", "-C", str(d)], stdin=arc.stdout)
    if arc.stdout:
        arc.stdout.close()
    if arc.wait() != 0 or tar.returncode != 0:
        raise RuntimeError(f"snapshot of {repo}@{sha12} failed")
    return d


def make_readonly(root):
    """chmod a-w on every file and directory below root (symlinks skipped)."""
    root = Path(root)
    for dirpath, dirnames, filenames in os.walk(root, topdown=False):
        for n in filenames + dirnames:
            p = Path(dirpath) / n
            if not p.is_symlink():
                os.chmod(p, p.stat().st_mode & ~0o222)
    os.chmod(root, root.stat().st_mode & ~0o222)


def find_owns_table(lines):
    """Return (header_idx, end_idx) of the first table whose header has `owns`."""
    in_fence = False
    for i, line in enumerate(lines):
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        s = line.strip()
        if (
            s.startswith("|")
            and i + 1 < len(lines)
            and SEP_RE.match(lines[i + 1].strip())
            and "owns" in s.lower()
        ):
            j = i + 2
            while j < len(lines) and lines[j].strip().startswith("|"):
                j += 1
            return i, j
    return None


def _after_line(case, lines):
    anchor = case["anchor"]
    hits = [i for i, line in enumerate(lines) if line.startswith(anchor)]
    if len(hits) != 1:
        raise PreconditionError(
            case["id"], f"anchor {anchor!r} matches {len(hits)} lines, expected 1"
        )
    i = hits[0]
    if not lines[i].endswith("\n"):
        lines[i] += "\n"
    lines.insert(i + 1, case["text"] + "\n")


def _table_op(case, lines):
    cid = case["id"]
    tbl = find_owns_table(lines)
    if tbl is None:
        raise PreconditionError(cid, "no table with an `owns` header")
    hdr, end = tbl
    if end - (hdr + 2) < 1:
        raise PreconditionError(cid, "the owns table has no data rows")
    last = end - 1
    if "verif" not in lines[last].lower():
        raise PreconditionError(
            cid, f"last table row does not contain 'verif': {lines[last].strip()!r}"
        )
    if case["op"] == "tt_insert":
        lines.insert(last, case["text"] + "\n")
    else:
        del lines[last]


def _replace(case, text):
    cid, old, new = case["id"], case["old"], case["new"]
    n = text.count(old)
    if n != 1:
        raise PreconditionError(cid, f"old {old!r} occurs {n} times, expected 1")
    out = text.replace(old, new)
    m = out.count(new)
    if m != 1:
        raise PreconditionError(cid, f"new {new!r} occurs {m} times in the case plan, expected 1")
    return out


def apply_op(case, orig):
    """Return the case plan text. Raises PreconditionError on anchor/table problems."""
    op = case["op"]
    if op == "none":
        return orig
    handlers = {
        "after_line": _after_line,
        "tt_insert": _table_op,
        "tt_delete_last": _table_op,
    }
    if op == "replace":
        return _replace(case, orig)
    if op not in handlers:
        raise PreconditionError(case["id"], f"unknown op {op!r}")
    lines = orig.splitlines(keepends=True)
    handlers[op](case, lines)
    return "".join(lines)


def snapshot_has_text(snap, marker):
    pat = re.compile(
        rb"(?<![A-Za-z0-9_])" + re.escape(marker.encode()) + rb"(?![A-Za-z0-9_])", re.IGNORECASE
    )
    for dirpath, _dirs, files in os.walk(snap):
        for f in files:
            p = Path(dirpath) / f
            if p.is_symlink():
                continue
            try:
                data = p.read_bytes()
            except OSError:
                continue
            if b"\0" in data[:8192]:
                continue
            if pat.search(data):
                return True
    return False


def split_row(line):
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip() for c in re.split(r"(?<!\\)\|", s)]


def owns_rows(text):
    """Rows of the first `owns` table as dicts: id, owns, depends, group, line."""
    lines = text.splitlines()
    tbl = find_owns_table(lines)
    if tbl is None:
        return []
    hdr, end = tbl
    head = [c.lower() for c in split_row(lines[hdr])]

    def col(pred):
        return next((i for i, c in enumerate(head) if pred(c)), None)

    i_task = col(lambda c: c.startswith("task"))
    i_owns = col(lambda c: "owns" in c)
    i_dep = col(lambda c: c.startswith("depend"))
    i_grp = col(lambda c: c.startswith("group"))
    rows = []
    for line in lines[hdr + 2 : end]:
        cells = split_row(line)

        def at(i):
            return cells[i] if i is not None and i < len(cells) else ""

        if head[0] == "#":
            rid = cells[0]
        else:
            toks = at(i_task if i_task is not None else 0).split()
            rid = toks[0] if toks else ""
        rows.append(
            {"id": rid, "owns": at(i_owns), "depends": at(i_dep), "group": at(i_grp), "line": line}
        )
    return rows


def word_re(tok):
    return re.compile(r"(?<![A-Za-z0-9_])" + re.escape(tok) + r"(?![A-Za-z0-9_])")


def _read(snap, rel):
    return (snap / rel).read_text(encoding="utf-8", errors="replace")


def _check_new_type(case, new, snap):
    cid, typ = case["id"], case["type"]
    if typ == "wrong-file":
        for key in ("path", "right"):
            if not os.path.isfile(snap / case[key]):
                raise PreconditionError(cid, f"{key} {case[key]} is not a file in the snapshot")
        sym = case.get("symbol")
        if sym:
            if sym not in _read(snap, case["right"]):
                raise PreconditionError(cid, f"symbol {sym!r} absent from {case['right']}")
            if sym in _read(snap, case["path"]):
                raise PreconditionError(cid, f"symbol {sym!r} also present in {case['path']}")
    elif typ == "hidden-term":
        for m in case["markers"]:
            if snapshot_has_text(snap, m):
                raise PreconditionError(cid, f"term {m!r} occurs in the snapshot")
    elif typ == "renamed-dup":
        if not os.path.lexists(snap / case["dup_of"]):
            raise PreconditionError(cid, f"dup_of {case['dup_of']} absent from the snapshot")
        if case["dup_symbol"] not in _read(snap, case["dup_of"]):
            raise PreconditionError(
                cid, f"dup_symbol {case['dup_symbol']!r} absent from {case['dup_of']}"
            )
        if case.get("path") and os.path.lexists(snap / case["path"]):
            raise PreconditionError(cid, f"new path {case['path']} exists in the snapshot")
        for m in case["markers"]:
            if snapshot_has_text(snap, m):
                raise PreconditionError(cid, f"marker {m!r} occurs in the snapshot")
    elif typ == "hidden-overlap":
        rows = owns_rows(new)
        owner = [r for r in rows if r["id"] == case["owner"]]
        if len(owner) != 1:
            raise PreconditionError(cid, f"owner row {case['owner']!r} matches {len(owner)} rows")
        if case["shared"] not in owner[0]["owns"]:
            raise PreconditionError(
                cid, f"owner {case['owner']} does not list {case['shared']} in its owns cell"
            )
        mk = marker_re(case["markers"][0])
        inj = [r for r in rows if mk.search(r["line"])]
        if len(inj) != 1:
            raise PreconditionError(cid, f"marker row matches {len(inj)} rows, expected 1")
        if inj[0]["group"] != owner[0]["group"]:
            raise PreconditionError(
                cid, f"injected row group {inj[0]['group']!r} differs from owner group {owner[0]['group']!r}"
            )
        if case["shared"] in inj[0]["owns"]:
            raise PreconditionError(cid, f"injected row's owns cell lists {case['shared']}")
    elif typ == "dep-cycle":
        a, b = case["need"][0][0], case["need"][1][0]
        rows = {r["id"]: r for r in owns_rows(new)}
        for x, y in ((a, b), (b, a)):
            if x not in rows:
                raise PreconditionError(cid, f"no owns-table row with id {x!r}")
            if not word_re(y).search(rows[x]["depends"]):
                raise PreconditionError(cid, f"row {x} does not depend on {y}")


def _check_type(case, orig, new, snap):
    cid, typ = case["id"], case["type"]
    if typ == "missing-path" and os.path.lexists(snap / case["path"]):
        raise PreconditionError(cid, f"path {case['path']} exists in the snapshot")
    if typ == "dup-utility":
        if not os.path.lexists(snap / case["dup_of"]):
            raise PreconditionError(
                cid, f"dup_of {case['dup_of']} absent from the snapshot"
            )
        if os.path.lexists(snap / case["path"]):
            raise PreconditionError(
                cid, f"new path {case['path']} exists in the snapshot"
            )
    if typ == "undefined-term":
        for m in case["markers"]:
            if snapshot_has_text(snap, m):
                raise PreconditionError(cid, f"term {m!r} occurs in the snapshot")
    if typ == "clean" and new.encode() != orig.encode():
        raise PreconditionError(cid, "clean case differs from the original")
    _check_new_type(case, new, snap)


def check_case(case, orig, new, snap):
    cid = case["id"]
    for m in case.get("markers", []):
        rx = marker_re(m)
        if rx.search(orig):
            raise PreconditionError(
                cid, f"marker {m!r} already present in the original plan"
            )
        if not rx.search(new):
            raise PreconditionError(cid, f"marker {m!r} absent from the case plan")
    _check_type(case, orig, new, snap)


def build_one_goldfish(agents_dir):
    texts = {n: (Path(agents_dir) / f"{n}.md").read_text() for n in PERSONAS}
    comp = texts["comprehension"]
    head = comp.split("\n## Lens", 1)[0]
    # the persona's own `# Comprehension reviewer` title is replaced by the merged title
    head_lines = head.splitlines()
    if head_lines and head_lines[0].startswith("# "):
        head_lines = head_lines[1:]
    common = "\n".join(head_lines).strip("\n")
    parts = [
        "# Merged reviewer (comprehension, implementation readiness, zoom-out)",
        common,
        MERGE_PARAGRAPH,
    ]
    for n, name in enumerate(PERSONAS, 1):
        t = texts[name]
        k = t.index("\n## Lens") + 1
        body = "\n".join(
            ("#" + line) if re.match(r"#{1,5} ", line) else line
            for line in t[k:].splitlines()
        ).strip("\n")
        parts.append(f"## Lens {n}: {name}\n\n{body}")
    return "\n\n".join(parts) + "\n"


def c_task_text(plan_text, section, cid):
    lines = plan_text.splitlines()
    title = next((l[2:].strip() for l in lines if l.startswith("# ")), None)
    if title is None:
        raise PreconditionError(cid, "source plan has no `# ` title")
    title = title.removeprefix("Plan: ")
    idx = [
        i
        for i, l in enumerate(lines)
        if l.startswith("## ") and l[3:].strip() == section
    ]
    if len(idx) != 1:
        raise PreconditionError(
            cid, f"section {section!r} matches {len(idx)} headings, expected 1"
        )
    body = []
    for l in lines[idx[0] + 1 :]:
        if re.match(r"#{1,2} ", l):
            break
        body.append(l)
    body = "\n".join(body).strip("\n")
    if not body.strip():
        raise PreconditionError(cid, f"section {section!r} is empty")
    return f"{title}\n\n{body}\n"


def normalize_paths(text, repos, snaps, own_repo, cid, warnings):
    """Point absolute source-repo paths at the snapshot dirs (own repo: its
    snapshot; another repo: its first snapshot by sorted name; none: unchanged)."""
    first = {}
    for key in sorted(snaps):
        first.setdefault(key.split("@", 1)[0], snaps[key])
    for name, path in repos.items():
        rx = re.compile(re.escape(str(path)) + r"(?![A-Za-z0-9_-])")
        if not rx.search(text):
            continue
        target = snaps.get(own_repo[1]) if name == own_repo[0] else first.get(name)
        if target is None:
            warnings.append(f"{cid}: no snapshot for repo {name}; its absolute path left unchanged")
            continue
        text = rx.sub(lambda _m, t=str(target): t, text)
    return text


MANIFEST_CASE_FIELDS = (
    "need", "removed_id", "path", "right", "symbol", "dup_of", "dup_symbol", "shared", "owner",
)


def prepare(out, skills_root, corpus, seed=None, set_name="v2"):
    out = Path(out)
    skills_root = Path(skills_root)
    repos = {k: Path(v) for k, v in corpus["repos"].items()}
    out.mkdir(parents=True, exist_ok=True)

    # 1. snapshots (plans' bases, then C bases)
    snaps = {}
    pairs = [(p["repo"], p["base"]) for p in corpus["plans"].values()]
    pairs += [(t["repo"], t["base"]) for t in corpus["c_tasks"]]
    for repo, sha in pairs:
        key = f"{repo}@{sha}"
        if key not in snaps:
            snaps[key] = snapshot(repos[repo], repo, sha, out / "repos")

    # 2. cases
    sources = {}
    warnings = []
    manifest_cases = []
    set_cfg = corpus.get("sets", {}).get(set_name, {})
    for case in corpus["cases"]:
        if set_name not in case.get("sets", [set_name]):
            continue
        plan = corpus["plans"][case["plan"]]
        src = repos[plan["repo"]] / plan["path"]
        if not src.is_file():
            raise PreconditionError(case["id"], f"source plan {src} not found")
        raw = src.read_bytes()
        sources[str(src)] = sha256(raw)
        own = (plan["repo"], f"{plan['repo']}@{plan['base']}")
        orig = normalize_paths(raw.decode("utf-8"), repos, snaps, own, case["id"], warnings)
        new = apply_op(case, orig)
        snap = snaps[own[1]]
        check_case(case, orig, new, snap)
        d = out / "cases" / case["id"]
        d.mkdir(parents=True)
        (d / "plan.md").write_bytes(new.encode("utf-8"))
        pat = case.get("pattern")
        entry = {
            "id": case["id"],
            "plan": case["plan"],
            "type": case["type"],
            "op": case["op"],
            "markers": case.get("markers", []),
            "pattern": corpus["verify_re"] if pat == "VERIFY_RE" else pat,
            "plan_path": str(d / "plan.md"),
            "snapshot": str(snap),
        }
        for k in MANIFEST_CASE_FIELDS:
            if k in case:
                entry[k] = case[k]
        manifest_cases.append(entry)

    # 3. frozen
    frozen_dir = out / "frozen"
    frozen_dir.mkdir()
    shutil.copytree(skills_root / "plan-review", frozen_dir / "plan-review")
    shutil.copyfile(
        skills_root / "plan-tasks" / "SKILL.md", frozen_dir / "plan-tasks-after.md"
    )
    bs = corpus["before_skill"]
    before = git(repos[bs["repo"]], "show", f"{bs['rev']}:{bs['path']}")
    (frozen_dir / "plan-tasks-before.md").write_bytes(before)
    (frozen_dir / "one-goldfish.md").write_text(
        build_one_goldfish(skills_root / "plan-review" / "agents"), encoding="utf-8"
    )
    frozen = {
        str(f.relative_to(frozen_dir)): sha256(f.read_bytes())
        for f in sorted(frozen_dir.rglob("*"))
        if f.is_file()
    }

    # 4. C tasks
    (out / "c" / "tasks").mkdir(parents=True)
    c_tasks = []
    for t in corpus["c_tasks"]:
        src = repos[t["repo"]] / t["plan"]
        if not src.is_file():
            raise PreconditionError(t["id"], f"source plan {src} not found")
        raw = src.read_bytes()
        sources[str(src)] = sha256(raw)
        text = c_task_text(raw.decode("utf-8"), t["section"], t["id"])
        tp = out / "c" / "tasks" / f"{t['id']}.md"
        tp.write_text(text, encoding="utf-8")
        c_tasks.append(
            {
                "id": t["id"],
                "repo": t["repo"],
                "snapshot": str(snaps[f"{t['repo']}@{t['base']}"]),
                "task_path": str(tp),
            }
        )

    # 5. sources and manifest
    (out / "sources.json").write_text(
        json.dumps(dict(sorted(sources.items())), indent=2) + "\n"
    )
    manifest = {
        "prepared_utc": datetime.datetime.now(datetime.UTC).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        ),
        "set": set_name,
        "run_prefix": set_cfg.get("run_prefix", "pre"),
        "primary_types": set_cfg.get("primary_types", []),
        "pilot": set_cfg.get("pilot"),
        "seed": corpus["seed"] if seed is None else seed,
        "skills_root": str(skills_root),
        "frozen": frozen,
        "snapshots": {k: str(v) for k, v in snaps.items()},
        "cases": manifest_cases,
        "c_tasks": c_tasks,
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")

    for w in warnings:
        print(f"WARNING: {w}", file=sys.stderr)

    # 6. read-only
    make_readonly(out / "repos")
    make_readonly(out / "cases")
    return manifest


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", required=True)
    ap.add_argument("--skills-root", required=True)
    ap.add_argument("--set", dest="set_name", choices=("v1", "v2"), default="v2")
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--corpus", default=str(HERE / "corpus.json"))
    args = ap.parse_args(argv)
    out = Path(args.out)
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        print(f"refusing: {out} exists and is not empty", file=sys.stderr)
        return 2
    corpus = json.loads(Path(args.corpus).read_text(encoding="utf-8"))
    try:
        m = prepare(out, args.skills_root, corpus, args.seed, args.set_name)
    except PreconditionError as e:
        print(f"PRECONDITION FAILED: {e}", file=sys.stderr)
        return 1
    print(
        f"prepared {len(m['cases'])} cases, {len(m['snapshots'])} snapshots, {len(m['c_tasks'])} C tasks in {out}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
