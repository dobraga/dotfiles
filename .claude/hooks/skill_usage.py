#!/usr/bin/env python3
"""Skill usage tracking and lifecycle (stdlib only).

Subcommands:
  record [--agy]              read hook JSON on stdin, count a skill use (fail-open);
                              AGY payloads are auto-detected and always print {}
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


AGY_KEYS = ("conversationId", "hookEventName", "toolCall")
AGY_READ_TOOLS = ("read_file", "view_file")
AGY_PATH_KEYS = ("AbsolutePath", "Path")
HC_WRAP_RE = re.compile(r"^\s*<hc\b[^>]*>(.*?)(?:</hc>\s*)?$", re.DOTALL)
AGY_CONV_CAP = 20


def is_agy(payload: dict) -> bool:
    return any(k in payload for k in AGY_KEYS)


def unquote(value):
    """AGY transcripts JSON-quote arg values; hook payloads should not."""
    if isinstance(value, str) and len(value) >= 2 and value[0] == value[-1] == '"':
        try:
            value = json.loads(value)
        except ValueError:
            pass
    return value


def agy_read_name(payload: dict, sdir: Path) -> str | None:
    """Skill name when a read_file/view_file hook call targets skills_dir()/<name>/SKILL.md."""
    if payload.get("hookEventName") != "PostToolUse" or payload.get("error"):
        return None
    call = payload.get("toolCall")
    if not isinstance(call, dict) or call.get("name") not in AGY_READ_TOOLS:
        return None
    args = call.get("args")
    if not isinstance(args, dict):
        return None
    raw = next((unquote(args[k]) for k in AGY_PATH_KEYS if k in args), None)
    if not isinstance(raw, str) or not raw:
        return None
    path = Path(raw).expanduser()
    if not path.is_absolute():
        cwd = payload.get("cwd")
        if not isinstance(cwd, str) or not cwd:
            return None
        path = Path(cwd) / path
    real = Path(os.path.realpath(path))
    if real.name != "SKILL.md" or real.parent.parent != Path(os.path.realpath(sdir)):
        return None
    return real.parent.name if real.is_file() else None


def agy_typed_name(payload: dict) -> str | None:
    """Skill name from a typed /name on the first invocation of a user turn."""
    if payload.get("hookEventName") != "PreInvocation":
        return None
    if payload.get("invocationNum") != 0:
        return None
    text = payload.get("lastUserInput")
    if not isinstance(text, str):
        return None
    m = HC_WRAP_RE.match(text)
    text = (m.group(1) if m else text).lstrip()
    if not text.startswith("/"):
        return None
    tokens = text[1:].split(None, 1)
    return tokens[0] if tokens else None


def bump_usage(sdir: Path, name: str, conv: str | None = None) -> None:
    """Count a use; with conv, count at most once per (conversation, name)."""
    ts = iso(now())

    def bump(data):
        e = data.setdefault(name, {})
        if conv is not None:
            seen = e.get("agy_convs")
            seen = seen if isinstance(seen, list) else []
            if conv in seen:
                return
            e["agy_convs"] = (seen + [conv])[-AGY_CONV_CAP:]
        e["uses"] = int(e.get("uses", 0)) + 1
        e["last_used"] = ts
        e.setdefault("first_seen", ts)

    update(sdir, bump)


def cmd_record(args) -> int:
    agy = bool(getattr(args, "agy", False))
    try:
        payload = json.loads(sys.stdin.read())
        if not isinstance(payload, dict):
            return 0
        agy = agy or is_agy(payload)
        sdir = skills_dir()
        conv = None
        if agy:
            name = agy_read_name(payload, sdir)
            if name:
                cid = payload.get("conversationId")
                conv = cid if isinstance(cid, str) and cid else None
            else:
                name = agy_typed_name(payload)
        else:
            name = extract_name(payload)
        if not name or not NAME_RE.match(name):
            return 0
        if not (sdir / name / "SKILL.md").is_file():
            return 0
        bump_usage(sdir, name, conv)
    except Exception:  # noqa: BLE001, S110 - hooks must fail open
        pass
    finally:
        if agy:
            print("{}")  # AGY voids replies with unknown fields: only {} is safe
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
    r = sub.add_parser("record")
    r.add_argument("--agy", action="store_true")
    r.set_defaults(fn=cmd_record)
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
