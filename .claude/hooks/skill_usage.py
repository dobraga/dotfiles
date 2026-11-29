#!/usr/bin/env python3
"""Skill usage tracking and lifecycle (stdlib only).

Subcommands:
  record                      read hook JSON on stdin, count a skill use (fail-open)
  report                      table of skills: uses, last use, age, state
  prune [--apply [names...]]  list archive candidates; --apply moves them to
                              skills/.trash/<UTC-ts>/<name>/ (dry-run by default)

Env: SKILLS_DIR, SKILL_STALE_DAYS (14), SKILL_ARCHIVE_DAYS (30).
"""

import argparse
import fcntl
import json
import os
import re
import shutil
import sys
from datetime import UTC, datetime
from pathlib import Path

DEFAULT_PINS = ["skill-evolve", "plan-tasks", "revu", "browser-harness"]
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*$")


def skills_dir() -> Path:
    env = os.environ.get("SKILLS_DIR")
    if env:
        return Path(env)
    return Path(__file__).resolve().parents[2] / "skills"


def now() -> datetime:
    return datetime.now(UTC)


def iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def parse(ts: str) -> datetime:
    return datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)


def env_days(key: str, default: int) -> float:
    try:
        return float(os.environ.get(key, default))
    except ValueError:
        return float(default)


def installed(sdir: Path) -> list[str]:
    out = []
    if not sdir.is_dir():
        return out
    for p in sorted(sdir.iterdir()):
        if p.name.startswith(".") or p.name == "synced":
            continue
        if p.is_dir() and (p / "SKILL.md").is_file():
            out.append(p.name)
    return out


def pins(sdir: Path) -> set[str]:
    f = sdir / ".pinned"
    if not f.is_file():
        return set(DEFAULT_PINS)
    names = set()
    for line in f.read_text().splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            names.add(line)
    return names


def load(sdir: Path) -> dict:
    try:
        data = json.loads((sdir / ".usage.json").read_text())
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def update(sdir: Path, fn) -> None:
    """Locked read-modify-write of .usage.json with atomic replace."""
    path = sdir / ".usage.json"
    with open(sdir / ".usage.lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        data = load(sdir)
        fn(data)
        tmp = path.with_name(f".usage.json.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")
        os.replace(tmp, path)


def extract_name(payload: dict) -> str | None:
    tool_input = payload.get("tool_input")
    if payload.get("tool_name") == "Skill" and isinstance(tool_input, dict):
        name = tool_input.get("skill")
        return name if isinstance(name, str) else None
    prompt = payload.get("prompt")
    if isinstance(prompt, str):
        text = prompt.lstrip()
        if text.startswith("/"):
            tokens = text[1:].split(None, 1)
            return tokens[0] if tokens else None
    return None


def cmd_record(_args) -> int:
    try:
        payload = json.loads(sys.stdin.read())
        name = extract_name(payload)
        sdir = skills_dir()
        if not name or not NAME_RE.match(name):
            return 0
        if not (sdir / name / "SKILL.md").is_file():
            return 0
        ts = iso(now())

        def bump(data):
            e = data.setdefault(name, {})
            e["uses"] = int(e.get("uses", 0)) + 1
            e["last_used"] = ts
            e.setdefault("first_seen", ts)

        update(sdir, bump)
    except Exception:  # noqa: BLE001, S110 - hooks must fail open
        pass
    return 0


def classify(sdir: Path) -> list[dict]:
    """Seed first_seen for new skills, then compute state per skill."""
    names = installed(sdir)
    ts = iso(now())

    def seed(data):
        for n in names:
            e = data.setdefault(n, {})
            e.setdefault("uses", 0)
            e.setdefault("first_seen", ts)

    update(sdir, seed)
    data = load(sdir)
    stale_d = env_days("SKILL_STALE_DAYS", 14)
    arch_d = env_days("SKILL_ARCHIVE_DAYS", 30)
    pinned = pins(sdir)
    rows = []
    for n in names:
        e = data.get(n, {})
        anchor = e.get("last_used") or e.get("first_seen") or ts
        age = (now() - parse(anchor)).total_seconds() / 86400
        if n in pinned:
            state = "pinned"
        elif age >= arch_d:
            state = "archive"
        elif age >= stale_d:
            state = "stale"
        else:
            state = "active"
        rows.append(
            {
                "name": n,
                "uses": int(e.get("uses", 0)),
                "last_used": e.get("last_used") or "-",
                "age": age,
                "state": state,
            }
        )
    return rows


def cmd_report(_args) -> int:
    rows = classify(skills_dir())
    print(f"{'skill':<24} {'uses':>5}  {'last_used':<21} {'age_d':>6}  state")
    for r in rows:
        print(
            f"{r['name']:<24} {r['uses']:>5}  {r['last_used']:<21} "
            f"{r['age']:>6.1f}  {r['state']}"
        )
    stale = [r["name"] for r in rows if r["state"] == "stale"]
    arch = [r["name"] for r in rows if r["state"] == "archive"]
    print(f"\nstale: {', '.join(stale) or '-'}")
    print(f"archive-due: {', '.join(arch) or '-'}")
    return 0


def cmd_prune(args) -> int:
    sdir = skills_dir()
    rows = classify(sdir)
    cands = [r["name"] for r in rows if r["state"] == "archive"]
    if args.apply is None:
        print("dry-run: archive candidates (nothing moved)")
        for n in cands:
            print(f"  {n}")
        if not cands:
            print("  none")
        return 0
    targets = args.apply or cands
    trash = sdir / ".trash" / now().strftime("%Y%m%dT%H%M%SZ")
    moved = []
    for n in targets:
        if n not in cands:
            print(f"skip {n}: not an archive candidate (pinned, active or unknown)")
            continue
        trash.mkdir(parents=True, exist_ok=True)
        shutil.move(str(sdir / n), str(trash / n))
        moved.append(n)
        print(f"moved {n} -> {trash / n}")
        print(f"  restore: mv {trash / n} {sdir / n}")
    if moved:
        update(sdir, lambda d: [d.pop(n, None) for n in moved])
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("record").set_defaults(fn=cmd_record)
    sub.add_parser("report").set_defaults(fn=cmd_report)
    p = sub.add_parser("prune")
    p.add_argument("--apply", nargs="*", default=None, metavar="name")
    p.set_defaults(fn=cmd_prune)
    try:
        args = ap.parse_args(argv)
    except SystemExit as e:
        # hook misuse must not fail the session; real CLI misuse still exits 2
        return int(e.code or 0)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
