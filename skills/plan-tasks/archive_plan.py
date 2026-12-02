#!/usr/bin/env python3
"""Archive a finished plan and its spec.

Usage: archive_plan.py <plan path> [--dry-run] [--month YYYY-MM]

Exit 0 archived (or dry run ok), 1 blocked (open boxes or undecided open
questions, nothing moved), 2 usage error, existing target or move failure.
"""

import argparse
import datetime
import os
import re
import shutil
import subprocess
import sys

BOX = re.compile(r"^\s*[-*] \[ \]")
ITEM = re.compile(r"^\s*(?:[-*]|\d+\.)\s+(.*)$")
GIT = shutil.which("git") or "git"


def blockers(path):
    """Return (line number, text) for every open box or undecided question."""
    is_plan = not path.endswith(".spec.md")
    out = []
    fence = False
    in_oq = False
    with open(path, encoding="utf-8") as f:
        for n, raw in enumerate(f, 1):
            line = raw.rstrip("\n")
            if line.lstrip().startswith("```"):
                fence = not fence
            elif fence:
                continue
            elif line.startswith("## "):
                in_oq = is_plan and line[3:].strip() == "Open questions"
            elif _is_blocker(line, in_oq):
                out.append((n, line.strip()))
    return out


def _is_blocker(line, in_oq):
    if BOX.match(line):
        return True
    m = ITEM.match(line) if in_oq else None
    return bool(m) and not m.group(1).startswith("Decided:")


def parse_plan_path(arg):
    """Return (plan, dir, slug) or None when the path is not a plan file."""
    plan = os.path.abspath(arg)
    d, base = os.path.split(plan)
    m = re.fullmatch(r"plan-(.+)\.md", base)
    parts = d.rstrip("/").split("/")
    ok = bool(m) and not base.endswith(".spec.md") and parts[-2:] == ["docs", "tasks"]
    if not ok or not os.path.isfile(plan):
        return None
    return plan, d, m.group(1)


def resolve_targets(d, slug, month, files):
    """Map each source file to its archive target."""
    arch = os.path.join(d, "archive")
    return [
        (
            p,
            os.path.join(
                arch, f"{month}-{slug}{'.spec.md' if p.endswith('.spec.md') else '.md'}"
            ),
        )
        for p in files
    ]


def tracked(d, name):
    """Return True when git tracks name inside d."""
    r = subprocess.run(  # noqa: S603
        [GIT, "-C", d, "ls-files", "--error-unmatch", name],
        capture_output=True,
        text=True,
        check=False,
    )
    return r.returncode == 0


def move_file(d, src, dst):
    """Move src to dst with git mv when tracked, else os.rename. Return error text or None."""
    if not tracked(d, os.path.basename(src)):
        os.rename(src, dst)
        return None
    r = subprocess.run(  # noqa: S603
        [GIT, "-C", d, "mv", src, dst],
        capture_output=True,
        text=True,
        check=False,
    )
    return None if r.returncode == 0 else r.stderr.strip()


def archive(d, moves):
    """Move every file, reporting each; return the exit code."""
    os.makedirs(os.path.join(d, "archive"), exist_ok=True)
    for src, dst in moves:
        err = move_file(d, src, dst)
        if err is not None:
            print(f"error: {err}", file=sys.stderr)
            return 2
        print(f"archived: {src} -> {dst}")
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("plan")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--month", default=datetime.date.today().strftime("%Y-%m"))
    a = ap.parse_args()

    parsed = parse_plan_path(a.plan)
    if parsed is None:
        print(
            "error: path must be .../docs/tasks/plan-<slug>.md (not .spec.md)",
            file=sys.stderr,
        )
        return 2
    plan, d, slug = parsed
    spec = os.path.join(d, f"plan-{slug}.spec.md")
    files = [plan] + ([spec] if os.path.isfile(spec) else [])

    blocked = [f"blocked: {p}:{n}: {t}" for p in files for n, t in blockers(p)]
    if blocked:
        print("\n".join(blocked))
        return 1

    moves = resolve_targets(d, slug, a.month, files)
    for _, dst in moves:
        if os.path.exists(dst):
            print(f"error: target exists: {dst}", file=sys.stderr)
            return 2

    if a.dry_run:
        for src, dst in moves:
            print(f"would archive: {src} -> {dst}")
        return 0
    return archive(d, moves)


if __name__ == "__main__":
    sys.exit(main())
