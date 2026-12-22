#!/usr/bin/env python3
"""Record a plan's baseline, or verify and close the plan.

Usage:
  verify_plan.py --baseline docs/tasks/plan-<slug>.md  (before the first group)
  verify_plan.py docs/tasks/plan-<slug>.md             (the verify row)
  verify_plan.py --lint docs/tasks/plan-<slug>.md      (read-only plan lint)
The spec is the plan file's part from its `# Spec` line (legacy: plan-<slug>.spec.md).
--baseline appends HEAD and `git status` to the spec under `## Baseline`.
The default mode runs every `V<n>: <command>` line of the ```verify block (read from the
spec, or from the plan for a legacy plan) from the repo root (pass = exit 0), lists changed paths outside every task's owns, then ticks
the spec's open boxes whose cited V ids all passed, sets the plan's Status line and runs
archive_plan.py. Exit 0 = archived, 1 = open boxes block the archive (listed),
2 = bad input, 3 = a check failed or a path is outside owns (nothing written).
--lint writes nothing: exit 0 `lint: clean`, 3 = `lint L<n>: ...` lines, 2 = bad input.
Rules: L1 verify lines and ids V1..Vn; L2 cited V ids exist; L3 each V id has a row;
L4 "all N <noun>" counts are true; L5 Scope (spec or plan) names every owned path; L6
verify row is the template; L7 Prerequisites (spec or plan) names overlapping plans that are still open
(an open automated box, or no box at all); L8 no suite counts, -k or unpinned uvx; L9 a check needing a Create path depends on its task; L10 Gate question
first, others have Default:; L11 retired (Terms: is optional); L12 plan has at most 500 words outside mermaid; L13 plan has Goal,
Approach, Steps, Tests, no Task Table or verify block, a Steps line per task and a Tests
line per check; L14 Modify/Delete paths exist and Create paths do not (earlier groups count); L15 tasks of
a group own distinct paths and depend only on earlier groups; L16 Scope line ranges are inside their file;
L17 Rich reference paths exist or are created by a task. L14 and L16 are skipped once a Baseline exists.
The Task Table is read from the spec, or from the plan for a legacy plan.
"""

from __future__ import annotations

import fnmatch
import logging
import re
import subprocess
import sys
from collections import namedtuple
from datetime import date
from pathlib import Path

logger = logging.getLogger("verify_plan")
CHECK = re.compile(r"^(V\d+): (.+)$")
OPEN_BOX = re.compile(r"^(\s*[-*] )\[ \]")
V_IDS = re.compile(r"\bV(\d+)(?:-V(\d+))?\b")
VERIFY_BLOCK = re.compile(r"^```verify\n(.*?)^```", re.MULTILINE | re.DOTALL)
BASELINE_BLOCK = re.compile(
    r"^## Baseline\n```text\n(.*?)^```", re.MULTILINE | re.DOTALL
)
BASELINE_HEADING = re.compile(r"^## Baseline$", re.MULTILINE)
STATUS_LINE = re.compile(r"^Status:.*$", re.MULTILINE)
TABLE_HEADER = re.compile(r"^\|\s*task\s*\|", re.IGNORECASE)
SPEC_H1 = re.compile(r"^# Spec\b", re.MULTILINE)
MERMAID = re.compile(r"^```mermaid\n.*?^```", re.MULTILINE | re.DOTALL)
SCOPE_RANGE = re.compile(r"(?<![:/\w])([\w./-]+\.[A-Za-z0-9]+):(\d+)(?:-(\d+))?")
RICH_REF = re.compile(r"\brich references?\b", re.IGNORECASE)
PLAN_SECTIONS = ("Goal", "Approach", "Steps", "Tests")
TIMEOUT_S = 600


def main(argv: list[str]) -> int:
    """Run the mode named in argv.

    Args:
        argv: Command line: [--baseline|--lint] docs/tasks/plan-<slug>.md.

    Returns:
        0 done or clean, 1 open boxes, 2 bad input, 3 failed checks or lint lines.
    """
    logging.basicConfig(level=logging.INFO, format="%(message)s", stream=sys.stdout)
    args = argv[1:]
    mode = args[0] if args[:1] in (["--baseline"], ["--lint"]) else ""
    args = args[1:] if mode else args
    if len(args) != 1:
        logger.error(
            "usage: verify_plan.py [--baseline|--lint] docs/tasks/plan-<slug>.md"
        )
        return 2
    plan = Path(args[0]).resolve()
    if not plan.name.startswith("plan-") or plan.name.endswith(".spec.md"):
        logger.error("error: pass docs/tasks/plan-<slug>.md")
        return 2
    if plan.suffix != ".md" or not plan.is_file():
        logger.error("error: the plan must exist")
        return 2
    legacy_spec = plan.with_suffix(".spec.md")
    spec = legacy_spec if legacy_spec.is_file() else None
    try:
        root = Path(_git(plan.parent, "rev-parse", "--show-toplevel").strip())
        if mode == "--baseline":
            return _record_baseline(root, spec or plan)
        if mode == "--lint":
            return _lint(root, plan, spec)
        return _verify(root, plan, spec)
    except subprocess.CalledProcessError as err:
        logger.error("error: %s failed: %s", " ".join(err.cmd), err.stderr.strip())
        return 2


WORDS = "one two three four five six seven eight nine ten eleven twelve".split()  # noqa: SIM905
_N = rf"(\d+|{'|'.join(WORDS)})"
COUNT = re.compile(rf"\b(all )?{_N} (Todo boxes|boxes|V checks|checks|tasks)\b", re.IGNORECASE)
BOX = re.compile(r"^\s*[-*] \[[ x]\]")
COLUMNS = ("task", "effort", "model", "owns", "depends on", "group", "check")
VERIFY_CHECK = (
    "`python3 -I {dir}/verify_plan.py {plan}` exits 0 or 1 (run by the session; "
    "read-only except the plan, its spec and their archive/ paths)"
)
L8_BAD = (
    (r"Ran \d+ test", "greps a suite count (`Ran <n> test`)"),
    (r"(?=.*(?:unittest|pytest))(?=.*(?<![\w-])-k(?![\w-]))", "uses a -k filter"),
    (r"^(?!.*(?:@|==)).*uvx", "runs uvx without a pinned version"),
)
_Ctx = namedtuple("_Ctx", "root plan rel plan_text spec_text rows checks both")


def _lint(root: Path, plan: Path, spec: Path | None) -> int:
    """Print one `lint L<n>: ...` line per problem of the plan and spec."""
    plan_text, spec_text = _texts(plan, spec)
    both = plan_text + "\n" + spec_text
    rows = _table(both)
    if VERIFY_BLOCK.search(both) is None or not rows:
        logger.error("error: legacy plan: needs a ```verify block and a Task Table")
        return 2
    rel = tuple(p.relative_to(root).as_posix() for p in (plan, spec) if p)
    ctx = _Ctx(root, plan, rel, plan_text, spec_text, rows, _checks(both), both)
    rules = (_l1, _l2, _l3, _l4, _l5, _l6, _l7, _l8, _l9, _l10, _l11, _l12, _l13,
             _l14, _l15, _l16, _l17)
    problems = [line for rule in rules for line in rule(ctx)]
    for line in problems or ["lint: clean"]:
        logger.info(line)
    return 3 if problems else 0


def _table(plan_text: str) -> list[dict[str, str]]:
    """Return the Task Table rows as dicts by header name (+ `id`); [] if none."""
    lines = plan_text.splitlines()
    start = next((i for i, line in enumerate(lines) if TABLE_HEADER.match(line)), None)
    if start is None:
        return []
    cols = [c.strip().lower() for c in lines[start].strip().strip("|").split("|")]
    header = [next((n for n in COLUMNS if c.startswith(n)), c) for c in cols]
    rows = []
    for line in lines[start + 1 :]:
        if not line.startswith("|"):
            break
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if not set(cells[0]) <= set("-: "):
            row = dict.fromkeys(COLUMNS, "") | dict(zip(header, cells, strict=False))
            row["id"] = (re.match(r"T\d+", row["task"]) or [""])[0]
            rows.append(row)
    return rows


def _prose(text: str) -> str:
    """Return the text outside ``` fenced lines, inline code spans removed."""
    text = re.sub(r"^\s*```.*?(?:^\s*```[^\n]*$|\Z)", "", text, flags=re.MULTILINE | re.DOTALL)
    return re.sub(r"`[^`\n]*`", "", text)


def _section(text: str, heading: str) -> str | None:
    """Return the body of `## <heading>` up to the next `## `, or None."""
    match = re.search(rf"^## {heading}\n(.*?)(?=^## |\Z)", text, re.MULTILINE | re.DOTALL)
    return match.group(1) if match else None


def _entries(cell: str) -> list[tuple[str, str]]:
    """Return (verb, path) for each backticked path of an owns cell."""
    return [
        (part.split()[0], path)
        for part in re.split(r"(?=\b(?:Create|Modify|Delete)\b)", cell)
        if part.strip()
        for path in re.findall(r"`([^`]+)`", part)
    ]


def _l1(c: _Ctx) -> list[str]:
    block = VERIFY_BLOCK.search(c.both).group(1)  # type: ignore[union-attr]
    bad = [x for x in block.splitlines() if x.strip() and not CHECK.match(x)]
    out = [f"lint L1: not a `V<n>: <command>` line: {x[:40]}" for x in bad]
    ids = [vid for vid, _ in c.checks]
    if ids != [f"V{n}" for n in range(1, len(ids) + 1)]:
        out.append(f"lint L1: verify ids {', '.join(ids)} are not V1..V{len(ids)}")
    return out


def _l2(c: _Ctx) -> list[str]:
    known = {vid for vid, _ in c.checks}
    return [
        f"lint L2: {vid} cited in the {name} is not in the verify block"
        for name, text in (("plan", c.plan_text), ("spec", c.spec_text))
        for vid in sorted(_ids(_prose(text)) - known)
    ]


def _l3(c: _Ctx) -> list[str]:
    cited = set().union(*(_ids(row["check"]) for row in c.rows[:-1]))
    return [f"lint L3: {v} is cited by no row" for v, _ in c.checks if v not in cited]


def _l4(c: _Ctx) -> list[str]:
    boxes = sum(bool(BOX.match(x)) for x in _prose(c.spec_text).splitlines())
    actual = {"box": boxes, "check": len(c.checks), "task": len(c.rows)}
    out = []
    for m in COUNT.finditer(_prose(c.plan_text) + "\n" + _prose(c.spec_text)):
        if m[1] or m[3].lower() in ("todo boxes", "v checks"):
            said = int(m[2]) if m[2].isdigit() else WORDS.index(m[2].lower()) + 1
            kind = next(k for k in actual if k in m[3].lower())
            if said != actual[kind]:
                out.append(f"lint L4: '{m[0]}' but there are {actual[kind]} {kind}s")
    return out


def _l5(c: _Ctx) -> list[str]:
    scope = (_section(c.spec_text, "Scope") or "") + (_section(c.plan_text, "Scope") or "")
    braces = re.findall(r"`([^`{]*)\{([^{}`]*)\}([^`]*)`", scope)
    scope += "\n" + "\n".join(
        f"{a}{x}{z}" for a, xs, z in braces for x in xs.split(",")
    )
    paths = [p for r in c.rows[:-1] for _, p in _entries(r["owns"]) if "*" not in p]
    return [
        f"lint L5: Scope does not name {p}"
        for p in dict.fromkeys(paths)
        if p not in scope and p.rsplit("/", 1)[-1] not in scope
    ]


def _l6(c: _Ctx) -> list[str]:
    row, others = c.rows[-1], c.rows[:-1]
    check = re.escape(VERIFY_CHECK.format(dir="DIR", plan=c.rel[0]))
    want = {
        "task": r"T\d+ Verify and close: run verify_plan\.py",
        "effort": "low",
        "model": "cheap",
        "owns": re.escape("; ".join(f"Modify `{p}`" for p in c.rel)),
        "depends on": re.escape(", ".join(r["id"] for r in others)),
        "check": check.replace("DIR", r"[^\s`]+"),
    }
    out = [
        f"lint L6: verify row {col} is '{row[col]}', not the template"
        for col, rx in want.items()
        if not re.fullmatch(rx, row[col])
    ]
    if any(r["group"] == row["group"] for r in others):
        out.append(f"lint L6: verify row group {row['group']} is used by another row")
    return out


def _l7(c: _Ctx) -> list[str]:
    mine = {p for r in c.rows[:-1] for _, p in _entries(r["owns"])}
    line = " ".join(x for x in c.both.splitlines() if "Prerequisites:" in x)
    out = [] if line else ["lint L7: no Prerequisites: line in the plan or spec"]
    for other in sorted(c.plan.parent.glob("plan-*.md")):
        if other == c.plan or other.name.endswith(".spec.md"):
            continue
        text = other.read_text()
        other_spec = other.with_suffix(".spec.md")
        if other_spec.is_file():
            text += "\n" + other_spec.read_text()
        if _plan_done(text):
            continue
        block = VERIFY_BLOCK.search(text)
        tokens = re.split(r"""[\s'"`;&|()<>=,]+""", block[1] if block else "")
        shared = sorted(mine & {*tokens, *_owns(text)})
        stem = re.escape(other.stem)
        if shared and not re.search(rf"(?<![\w-]){stem}(?![\w-])", line):
            out.append(
                f"lint L7: Prerequisites: omits {other.stem} (shares {shared[0]})"
            )
    return out


def _plan_done(text: str) -> bool:
    """True when every automated Todo box is ticked (all boxes if none cites a V id)."""
    boxes = [x for x in _prose(text).splitlines() if BOX.match(x)]
    if not boxes:
        return False
    target = [x for x in boxes if _ids(x)] or boxes
    return not any(OPEN_BOX.match(x) for x in target)


def _l8(c: _Ctx) -> list[str]:
    bad = ((v, why) for v, cmd in c.checks for rx, why in L8_BAD if re.search(rx, cmd))
    return [f"lint L8: {v} {why}" for v, why in bad]


def _l9(c: _Ctx) -> list[str]:
    deps = {r["id"]: set(re.findall(r"T\d+", r["depends on"])) for r in c.rows}
    command, out = dict(c.checks), []
    creates = {
        r["id"]: [p for v, p in _entries(r["owns"]) if v == "Create"]
        for r in c.rows[:-1]
    }
    for row in c.rows[:-1]:
        reach = set(deps[row["id"]])
        while new := {d for t in reach for d in deps.get(t, ())} - reach:
            reach |= new
        cmds = " ".join(command.get(vid, "") for vid in _ids(row["check"]))
        out += [
            f"lint L9: {row['id']} checks a path {t} creates, without depending on it"
            for t, paths in creates.items()
            if t != row["id"] and t not in reach and any(p in cmds for p in paths)
        ]
    return out


def _l10(c: _Ctx) -> list[str]:
    body = _section(c.plan_text, "Open questions") or ""
    out = []
    for i, item in enumerate(re.findall(r"^- (.*)$", body, re.MULTILINE)):
        gate = item.removeprefix("**").startswith("Gate")
        if gate and i:
            out.append(f"lint L10: Gate item is not first: {item[:40]}")
        elif not gate and "Default:" not in item:
            out.append(f"lint L10: no Default: in {item[:40]}")
    return out


def _l11(c: _Ctx) -> list[str]:
    return []  # retired: `Terms:` is optional; kept so L12 and up keep their numbers


def _legacy(c: _Ctx) -> bool:
    """True for an old-format plan: its table is in the plan and it has no Goal."""
    return bool(_table(c.plan_text)) and not re.search(
        r"^## Goal$", c.plan_text, re.MULTILINE
    )


def _l12(c: _Ctx) -> list[str]:
    if _legacy(c):
        return []
    n = len(MERMAID.sub("", c.plan_text).split())
    return [f"lint L12: the plan has {n} words outside mermaid (max 500)"] * (n > 500)


def _l13(c: _Ctx) -> list[str]:
    if _legacy(c):
        return []
    if VERIFY_BLOCK.search(c.plan_text) or _table(c.plan_text):
        return ["lint L13: the Task Table and the verify block go in the spec (`# Spec`)"]
    heads = re.findall(r"^## (\w+)", c.plan_text, re.MULTILINE)
    out = []
    if [h for h in heads if h in PLAN_SECTIONS] != list(PLAN_SECTIONS):
        out.append(
            "lint L13: the plan needs ## Goal, ## Approach, ## Steps, ## Tests in this order"
        )
    for name, ids in (
        ("Steps", [r["id"] for r in c.rows[:-1]]),
        ("Tests", [v for v, _ in c.checks]),
    ):
        body = _section(c.plan_text, name) or ""
        out += [
            f"lint L13: {i} has no line in the plan's {name}"
            for i in ids
            if not re.search(rf"^- {i}\b", body, re.MULTILINE)
        ]
    return out


def _l14(c: _Ctx) -> list[str]:
    if _baseline(c.both) is not None:
        return []
    out: list[str] = []
    created_earlier: set[str] = set()
    for group in dict.fromkeys(r["group"] for r in c.rows[:-1]):
        group_creates: set[str] = set()
        for row in (r for r in c.rows[:-1] if r["group"] == group):
            problems, creates = _l14_row(c.root, row, created_earlier)
            out += problems
            group_creates |= creates
        created_earlier |= group_creates
    return out


def _l14_row(
    root: Path, row: dict[str, str], created_earlier: set[str]
) -> tuple[list[str], set[str]]:
    """Return the row's L14 problems and the paths it validly creates."""
    out: list[str] = []
    creates: set[str] = set()
    for verb, path in _entries(row["owns"]):
        if "*" in path or "?" in path:
            continue
        known = (root / path).exists() or path in created_earlier
        if verb in ("Modify", "Delete") and not known:
            out.append(f"lint L14: {row['id']} {verb} path does not exist: {path}")
        elif verb == "Create" and known:
            out.append(f"lint L14: {row['id']} Create path already exists: {path}")
        elif verb == "Create":
            creates.add(path)
    return out, creates


def _l15(c: _Ctx) -> list[str]:
    rows = c.rows[:-1]
    order = {g: i for i, g in enumerate(dict.fromkeys(r["group"] for r in rows))}
    groups = {r["id"]: r["group"] for r in rows}
    owner: dict[tuple[str, str], str] = {}
    out = []
    for row in rows:
        for _, path in _entries(row["owns"]):
            if "*" in path or "?" in path:
                continue
            first = owner.setdefault((row["group"], path), row["id"])
            if first != row["id"]:
                out.append(
                    f"lint L15: group {row['group']} has overlapping owns on {path} "
                    f"({first}, {row['id']})"
                )
        out += [
            f"lint L15: {row['id']} (group {row['group']}) depends on {dep} "
            f"in same or later group ({groups[dep]})"
            for dep in re.findall(r"T\d+", row["depends on"])
            if dep in groups and order[groups[dep]] >= order[row["group"]]
        ]
    return out


def _l16(c: _Ctx) -> list[str]:
    if _baseline(c.both) is not None:
        return []
    scope = (_section(c.spec_text, "Scope") or "") + "\n" + (_section(c.plan_text, "Scope") or "")
    out = []
    for m in SCOPE_RANGE.finditer(scope):
        path, start, end = m[1], int(m[2]), int(m[3] or m[2])
        target = c.root / path
        if not target.is_file():
            continue
        n_lines = len(target.read_text(encoding="utf-8", errors="replace").splitlines())
        if start < 1 or end < start or end > n_lines:
            out.append(
                f"lint L16: Scope range {path}:{start}-{end} out of bounds "
                f"(file has {n_lines} lines)"
            )
    return out


def _l17(c: _Ctx) -> list[str]:
    creates = {p for r in c.rows[:-1] for v, p in _entries(r["owns"]) if v == "Create"}
    lines, in_section = [], False
    for line in c.both.splitlines():
        if re.match(r"#{1,6} ", line):
            in_section = bool(re.match(r"#{2,6} Rich references?\b", line, re.IGNORECASE))
        if in_section or RICH_REF.search(line):
            lines.append(line)
    out = []
    for token in (t for line in lines for t in re.findall(r"`([^`]+)`", line)):
        path = re.sub(r":\d+(?:-\d+)?$", "", token)
        # A path needs both `/` and `.`, so code such as `c.both` is not one.
        if "/" not in path or "." not in path or re.search(r"[*? <>]|^https?://", path):
            continue
        if not (c.root / path).exists() and path not in creates:
            out.append(f"lint L17: Rich reference path does not exist: {path}")
    return list(dict.fromkeys(out))


def _record_baseline(root: Path, spec: Path) -> int:
    """Append HEAD and the porcelain status to the spec, once."""
    text = spec.read_text()
    if BASELINE_HEADING.search(text):
        logger.error("error: %s already has a ## Baseline", spec)
        return 2
    head = _git(root, "rev-parse", "HEAD").strip()
    status = _git(root, "status", "--porcelain", "--untracked-files=all")
    spec.write_text(f"{text.rstrip()}\n\n## Baseline\n```text\n{head}\n{status}```\n")
    logger.info("baseline: %s", head)
    return 0


def _verify(root: Path, plan: Path, spec: Path | None) -> int:
    """Run the checks and the owns check; on success tick, set Status and archive."""
    plan_text, spec_text = _texts(plan, spec)
    both = plan_text + "\n" + spec_text
    checks = _checks(both)
    baseline = _baseline(both)
    if not checks or not STATUS_LINE.search(plan_text):
        logger.error(
            "error: legacy plan: needs a ```verify block (spec or plan) and a "
            "Status: line in the plan (verify it by hand)"
        )
        return 2
    if baseline is None:
        logger.error(
            "error: no ## Baseline in the spec: run verify_plan.py --baseline first"
        )
        return 2
    passed = [vid for vid, command in checks if _run_check(root, vid, command)]
    outside = _outside_owns(root, plan, spec, both, baseline)
    for path in outside:
        logger.info("outside owns: %s", path)
    if len(passed) < len(checks) or outside:
        return 3
    status = (
        f"Status: checks pass ({', '.join(passed)}, owns) on {date.today()}; "
        "validated by checks only, NOT tested live."
    )
    plan_text = STATUS_LINE.sub(lambda _: status, plan_text, count=1)
    spec_text = _tick(spec_text, set(passed))
    if spec is None:
        plan.write_text(plan_text + spec_text)
    else:
        spec.write_text(spec_text)
        plan.write_text(plan_text)
    archive = Path(__file__).resolve().with_name("archive_plan.py")
    proc = subprocess.run(  # noqa: S603 - sibling script, fixed arguments
        [sys.executable, "-I", str(archive), str(plan)],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.stdout.strip():
        logger.info(proc.stdout.rstrip("\n"))
    return proc.returncode


def _texts(plan: Path, spec: Path | None) -> tuple[str, str]:
    """Return (plan text, spec text): a legacy pair, or one file cut at `# Spec`."""
    text = plan.read_text()
    if spec is not None:
        return text, spec.read_text()
    cut = match.start() if (match := SPEC_H1.search(text)) else len(text)
    return text[:cut], text[cut:]


def _checks(plan_text: str) -> list[tuple[str, str]]:
    """Return (id, command) for each `V<n>: <command>` line of the ```verify block."""
    block = VERIFY_BLOCK.search(plan_text)
    if block is None:
        return []
    matches = (CHECK.match(line) for line in block.group(1).splitlines())
    return [(m.group(1), m.group(2)) for m in matches if m]


def _run_check(root: Path, vid: str, command: str) -> bool:
    """Run one check from the repo root and log pass or FAIL with the output tail."""
    try:
        proc = subprocess.run(  # noqa: S603 - the plan's own reviewed check
            ["bash", "-c", command],  # noqa: S607 - bash from PATH
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
            timeout=TIMEOUT_S,
        )
    except subprocess.TimeoutExpired:
        logger.info("FAIL %s (timeout %ss): %s", vid, TIMEOUT_S, command)
        return False
    if proc.returncode == 0:
        logger.info("pass %s", vid)
        return True
    logger.info("FAIL %s (exit %d): %s", vid, proc.returncode, command)
    for line in (proc.stdout + proc.stderr).strip().splitlines()[-10:]:
        logger.info("  %s", line)
    return False


def _baseline(spec_text: str) -> tuple[str, set[str]] | None:
    """Return the baseline HEAD and the paths already dirty then, or None."""
    block = BASELINE_BLOCK.search(spec_text)
    if block is None:
        return None
    head, *status = block.group(1).splitlines()
    dirty = {p.strip('"') for line in status for p in line[3:].split(" -> ")}
    return head, dirty


def _outside_owns(
    root: Path, plan: Path, spec: Path | None, text: str, baseline: tuple[str, set[str]]
) -> list[str]:
    """List paths changed since the baseline that no task owns."""
    head, dirty = baseline
    changed = set(_git(root, "diff", "--name-only", head).splitlines())
    changed |= set(
        _git(root, "ls-files", "--others", "--exclude-standard").splitlines()
    )
    tasks = plan.parent.relative_to(root).as_posix()
    slug = plan.name[len("plan-") : -len(".md")]
    allowed = [
        *_owns(text),
        plan.relative_to(root).as_posix(),
        f"{tasks}/plan-{slug}.spec.md",
        f"{tasks}/archive/*-{slug}.md",
        f"{tasks}/archive/*-{slug}.spec.md",
    ]
    return sorted(
        path
        for path in changed - dirty
        if not any(fnmatch.fnmatchcase(path, pattern) for pattern in allowed)
    )


def _owns(plan_text: str) -> list[str]:
    """Return every backticked path in the owns column of the Task Table."""
    return [p for row in _table(plan_text) for _, p in _entries(row["owns"])]


def _tick(spec_text: str, passed: set[str]) -> str:
    """Tick each open box outside code fences whose cited V ids all passed."""
    out, fenced = [], False
    for line in spec_text.splitlines(keepends=True):
        if line.lstrip().startswith("```"):
            fenced = not fenced
        elif not fenced and OPEN_BOX.match(line):
            ids = _ids(line)
            if ids and ids <= passed:
                line = OPEN_BOX.sub(r"\1[x]", line, count=1)
        out.append(line)
    return "".join(out)


def _ids(line: str) -> set[str]:
    """Expand the V ids a line cites, ranges such as V1-V3 included."""
    ids = set()
    for first, last in V_IDS.findall(line):
        ids.update(f"V{n}" for n in range(int(first), int(last or first) + 1))
    return ids


def _git(cwd: Path, *args: str) -> str:
    """Run git in cwd and return its stdout; raise CalledProcessError on failure."""
    return subprocess.run(  # noqa: S603 - fixed git arguments
        ["git", *args],  # noqa: S607 - git from PATH
        cwd=cwd,
        capture_output=True,
        text=True,
        check=True,
    ).stdout


if __name__ == "__main__":
    sys.exit(main(sys.argv))
