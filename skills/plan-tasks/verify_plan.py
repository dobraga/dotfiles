#!/usr/bin/env python3
"""Record a plan's baseline, or verify and close the plan.

Usage:
  verify_plan.py --baseline docs/tasks/plan-<slug>.md  (before the first group)
  verify_plan.py docs/tasks/plan-<slug>.md             (the verify row)
--baseline appends HEAD and `git status` to the spec under `## Baseline`.
The default mode runs every `V<n>: <command>` line of the plan's ```verify block from
the repo root (pass = exit 0), lists changed paths outside every task's owns, then ticks
the spec's open boxes whose cited V ids all passed, sets the plan's Status line and runs
archive_plan.py. Exit 0 = archived, 1 = open boxes block the archive (listed),
2 = bad input, 3 = a check failed or a path is outside owns (nothing written).
"""

from __future__ import annotations

import fnmatch
import logging
import re
import subprocess
import sys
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
TIMEOUT_S = 600


def main(argv: list[str]) -> int:
    """Run the mode named in argv.

    Args:
        argv: Command line: [--baseline] docs/tasks/plan-<slug>.md.

    Returns:
        0 archived or baseline recorded, 1 open boxes, 2 bad input, 3 failed checks.
    """
    logging.basicConfig(level=logging.INFO, format="%(message)s", stream=sys.stdout)
    args = argv[1:]
    baseline = args[:1] == ["--baseline"]
    args = args[1:] if baseline else args
    if len(args) != 1:
        logger.error("usage: verify_plan.py [--baseline] docs/tasks/plan-<slug>.md")
        return 2
    plan = Path(args[0]).resolve()
    spec = plan.with_suffix(".spec.md")
    if not plan.name.startswith("plan-") or plan.name.endswith(".spec.md"):
        logger.error("error: pass docs/tasks/plan-<slug>.md")
        return 2
    if plan.suffix != ".md" or not plan.is_file() or not spec.is_file():
        logger.error("error: the plan and its .spec.md must exist")
        return 2
    try:
        root = Path(_git(plan.parent, "rev-parse", "--show-toplevel").strip())
        if baseline:
            return _record_baseline(root, spec)
        return _verify(root, plan, spec)
    except subprocess.CalledProcessError as err:
        logger.error("error: %s failed: %s", " ".join(err.cmd), err.stderr.strip())
        return 2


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


def _verify(root: Path, plan: Path, spec: Path) -> int:
    """Run the checks and the owns check; on success tick, set Status and archive."""
    plan_text, spec_text = plan.read_text(), spec.read_text()
    checks = _checks(plan_text)
    baseline = _baseline(spec_text)
    if not checks or not STATUS_LINE.search(plan_text):
        logger.error(
            "error: legacy plan: needs a ```verify block and a Status: line "
            "in the plan (verify it by hand)"
        )
        return 2
    if baseline is None:
        logger.error(
            "error: no ## Baseline in the spec: run verify_plan.py --baseline first"
        )
        return 2
    passed = [vid for vid, command in checks if _run_check(root, vid, command)]
    outside = _outside_owns(root, plan, spec, plan_text, baseline)
    for path in outside:
        logger.info("outside owns: %s", path)
    if len(passed) < len(checks) or outside:
        return 3
    spec.write_text(_tick(spec_text, set(passed)))
    status = (
        f"Status: checks pass ({', '.join(passed)}, owns) on {date.today()}; "
        "validated by checks only, NOT tested live."
    )
    plan.write_text(STATUS_LINE.sub(lambda _: status, plan_text, count=1))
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
    root: Path, plan: Path, spec: Path, plan_text: str, baseline: tuple[str, set[str]]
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
        *_owns(plan_text),
        plan.relative_to(root).as_posix(),
        spec.relative_to(root).as_posix(),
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
    lines = plan_text.splitlines()
    start = next((i for i, line in enumerate(lines) if TABLE_HEADER.match(line)), None)
    if start is None:
        return []
    header = [
        cell.strip().lower() for cell in lines[start].strip().strip("|").split("|")
    ]
    col = next((i for i, cell in enumerate(header) if cell.startswith("owns")), None)
    if col is None:
        return []
    paths = []
    for line in lines[start + 1 :]:
        if not line.startswith("|"):
            break
        cells = line.strip().strip("|").split("|")
        if len(cells) > col and not set(cells[0].strip()) <= set("-: "):
            paths += re.findall(r"`([^`]+)`", cells[col])
    return paths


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
