#!/usr/bin/env python3
"""Skill usage tracking and lifecycle (stdlib only).

Subcommands:
  record [--agy]              read hook JSON on stdin, count a skill use (fail-open);
                              AGY payloads are auto-detected and always print {}
  report [--json]             table of skills: uses, last use, age, state
                              (active|stale|archive|pinned|scheduled)
  prune [--apply [names...]]  list archive candidates; --apply moves them to
        [--reason T] [--auto] skills/.trash/<UTC-ts>/<name>/ (dry-run by default).
        [--json]              Named skills move even when active or stale, but never
                              pinned or scheduled ones. --auto is the weekly job: it
                              logs a check and archives due skills if auto_archive is on
  config auto_archive [on|off]  persist the auto-archive switch (skills/.maintenance.json)
  restore <id> [--json]       move skills/.trash/<id> (<UTC-ts>/<name>) back
  pin|unpin <name>            edit skills/.pinned, keeping its comments
  doctor [--json]             install health check (delegates to skill_doctor.py)

Env: SKILLS_DIR, SKILL_STALE_DAYS (14), SKILL_ARCHIVE_DAYS (30),
SKILL_PROTECT_FILES (":"-separated task files; default
~/.config/herdr-app/data/tasks/tasks.json): skills referenced by a task that has a
schedule are "scheduled" and never archived.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

UTC = timezone.utc

DEFAULT_PINS = ["skill-evolve", "plan-tasks", "revu", "browser-use"]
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


AGENT_USAGE = ".agent-usage.json"


def load(sdir: Path, fname: str = ".usage.json") -> dict:
    try:
        data = json.loads((sdir / fname).read_text())
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


@contextmanager
def locked(sdir: Path):
    """Exclusive lock shared by .usage.json, .maintenance.log and .pinned writes.

    flock is not reentrant across descriptors: never nest locked() calls.
    """
    with open(sdir / ".usage.lock", "a") as lock:
        if sys.platform == "win32":
            import msvcrt  # no fcntl on Windows: lock the first byte instead

            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)  # retries ~10s, then OSError
            try:
                yield
            finally:
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl

            fcntl.flock(lock, fcntl.LOCK_EX)
            yield


def write_atomic(path: Path, text: str) -> None:
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.write_text(text)
    os.replace(tmp, path)


def update(sdir: Path, fn, fname: str = ".usage.json") -> None:
    """Locked read-modify-write of a usage file with atomic replace."""
    with locked(sdir):
        data = load(sdir, fname)
        fn(data)
        write_atomic(sdir / fname, json.dumps(data, indent=2, sort_keys=True) + "\n")


def extract_agent(payload: dict) -> str | None:
    """subagent_type of an Agent tool call (None for anything else)."""
    tool_input = payload.get("tool_input")
    if payload.get("tool_name") == "Agent" and isinstance(tool_input, dict):
        name = tool_input.get("subagent_type")
        return name if isinstance(name, str) else None
    return None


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


def route_part(value: object) -> str:
    """One half of a routes key: absent/empty is inherit, bad values are other."""
    if value is None or value == "":
        return "inherit"
    if isinstance(value, str) and NAME_RE.match(value):
        return value
    return "other"


def bump_agent(sdir: Path, name: str, tool_input: dict | None = None) -> None:
    ts = iso(now())
    tool_input = tool_input or {}
    route = (
        f"{route_part(tool_input.get('model'))}/{route_part(tool_input.get('effort'))}"
    )

    def bump(data):
        e = data.setdefault(name, {})
        e["uses"] = int(e.get("uses", 0)) + 1
        e["last_used"] = ts
        e.setdefault("first_seen", ts)
        routes = e.get("routes")
        routes = routes if isinstance(routes, dict) else {}
        routes[route] = int(routes.get(route, 0)) + 1
        e["routes"] = routes

    update(sdir, bump, AGENT_USAGE)


def resolve_agy(payload: dict, sdir: Path) -> tuple[str | None, str | None]:
    """(skill name, conversation id to dedupe on) for an AGY hook payload."""
    name = agy_read_name(payload, sdir)
    if not name:
        return agy_typed_name(payload), None
    cid = payload.get("conversationId")
    return name, cid if isinstance(cid, str) and cid else None


def record_payload(payload: dict, agy: bool) -> None:
    sdir = skills_dir()
    if agy:
        name, conv = resolve_agy(payload, sdir)
    else:
        agent = extract_agent(payload)
        if agent:
            if NAME_RE.match(agent):
                bump_agent(sdir, agent, payload["tool_input"])
            return
        name, conv = extract_name(payload), None
    if name and NAME_RE.match(name) and (sdir / name / "SKILL.md").is_file():
        bump_usage(sdir, name, conv)


def cmd_record(args) -> int:
    agy = bool(getattr(args, "agy", False))
    try:
        payload = json.loads(sys.stdin.read())
        if isinstance(payload, dict):
            agy = agy or is_agy(payload)
            record_payload(payload, agy)
    except Exception:  # noqa: BLE001, S110 - hooks must fail open
        pass
    finally:
        if agy:
            print("{}")  # AGY voids replies with unknown fields: only {} is safe
    return 0


# ---------------------------------------------------------------- maintenance

TRASH_TS_RE = re.compile(r"^\d{8}T\d{6}Z$")
TRASH_ID_RE = re.compile(r"^(\d{8}T\d{6}Z)/([A-Za-z0-9][A-Za-z0-9_-]*)$")
LOG_KEEP = 200
PIN_HEADER = "# Skills exempt from stale/archive (one name per line)"
DEFAULT_TASKS_FILE = "~/.config/herdr-app/data/tasks/tasks.json"


def emit(obj) -> None:
    print(json.dumps(obj, ensure_ascii=False))


def maint_config(sdir: Path) -> dict:
    try:
        data = json.loads((sdir / ".maintenance.json").read_text())
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def auto_archive_on(sdir: Path) -> bool:
    return maint_config(sdir).get("auto_archive") is True


def log_event(sdir: Path, event: str, **fields) -> None:
    """Append one JSONL line to .maintenance.log (last LOG_KEEP lines kept)."""
    line = json.dumps({"at": iso(now()), "event": event, **fields}, ensure_ascii=False)
    path = sdir / ".maintenance.log"
    try:
        with locked(sdir):
            try:
                lines = path.read_text().splitlines()
            except OSError:
                lines = []
            lines = [ln for ln in lines if ln.strip()][-(LOG_KEEP - 1) :]
            write_atomic(path, "\n".join([*lines, line]) + "\n")
    except OSError:  # a log failure must not undo the action
        pass


def strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from strings(v)


def scheduled_tasks_text() -> list[str]:
    """Text of every task that has a schedule (paused included), per protect file."""
    raw = os.environ.get("SKILL_PROTECT_FILES", DEFAULT_TASKS_FILE)
    texts: list[str] = []

    def walk(obj):
        if isinstance(obj, dict):
            if obj.get("schedule"):
                texts.append("\n".join(strings(obj)))
            else:
                for v in obj.values():
                    walk(v)
        elif isinstance(obj, list):
            for v in obj:
                walk(v)

    for f in raw.split(":"):
        if not f.strip():
            continue
        try:
            walk(json.loads(Path(f.strip()).expanduser().read_text()))
        except (OSError, ValueError):
            continue  # missing or broken file: no exemption, never an error
    return texts


def scheduled_set(names: list[str]) -> set[str]:
    texts = scheduled_tasks_text()
    if not texts:
        return set()
    out = set()
    for n in names:
        e = re.escape(n)
        pat = re.compile(
            rf"(?<![A-Za-z0-9_./-])/{e}(?![A-Za-z0-9_/-])"
            rf"|(?<![A-Za-z0-9_-])skills/{e}/"
        )
        if any(pat.search(t) for t in texts):
            out.add(n)
    return out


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
    sched = scheduled_set(names)
    rows = []
    for n in names:
        e = data.get(n, {})
        first = e.get("first_seen") or ts
        anchor = e.get("last_used") or first
        age = (now() - parse(anchor)).total_seconds() / 86400
        if n in pinned:
            state = "pinned"
        elif n in sched:
            state = "scheduled"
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
                "first_seen": first,
                "age": age,
                "state": state,
            }
        )
    return rows


def trash_entries(sdir: Path) -> list[dict]:
    """Archived skills: .trash/<UTC-ts>/<name>/SKILL.md only; odd entries ignored."""
    out = []
    root = sdir / ".trash"
    if not root.is_dir():
        return out
    for tsd in sorted(root.iterdir()):
        if not TRASH_TS_RE.match(tsd.name) or not tsd.is_dir():
            continue
        for sk in sorted(tsd.iterdir()):
            if NAME_RE.match(sk.name) and sk.is_dir() and (sk / "SKILL.md").is_file():
                t = tsd.name
                out.append(
                    {
                        "id": f"{t}/{sk.name}",
                        "name": sk.name,
                        "archived_at": (
                            f"{t[:4]}-{t[4:6]}-{t[6:8]}T{t[9:11]}:{t[11:13]}:{t[13:15]}Z"
                        ),
                    }
                )
    return out


def trigger_scores(sdir: Path) -> dict:
    """Latest trigger-eval scores written by tools/skill_eval.py (.evals.json)."""
    return load(sdir, ".evals.json")


def trigger_text(e: dict | None) -> str:
    if not e:
        return "-"
    return f"p{e.get('precision', 0):.2f}/r{e.get('recall', 0):.2f}@{e.get('commit') or '?'}"


def cmd_report(args) -> int:
    sdir = skills_dir()
    rows = classify(sdir)
    evals = trigger_scores(sdir) if args.evals else None
    if args.json:
        emit(
            {
                "v": 1,
                "skills_dir": str(sdir),
                "generated_at": iso(now()),
                "stale_days": env_days("SKILL_STALE_DAYS", 14),
                "archive_days": env_days("SKILL_ARCHIVE_DAYS", 30),
                "auto_archive": auto_archive_on(sdir),
                "skills": [
                    {
                        "name": r["name"],
                        "uses": r["uses"],
                        "last_used": None if r["last_used"] == "-" else r["last_used"],
                        "first_seen": r["first_seen"],
                        "age_days": round(r["age"], 2),
                        "state": r["state"],
                        **({"trigger": evals.get(r["name"])} if evals is not None else {}),
                    }
                    for r in rows
                ],
                "trash": trash_entries(sdir),
            }
        )
        return 0
    head = f"{'skill':<24} {'uses':>5}  {'last_used':<21} {'age_d':>6}  state"
    print(head + (f"{'':3}trigger" if evals is not None else ""))
    for r in rows:
        print(
            f"{r['name']:<24} {r['uses']:>5}  {r['last_used']:<21} "
            f"{r['age']:>6.1f}  {r['state']}"
            + (f"{'':{9 - len(r['state'])}}{trigger_text(evals.get(r['name']))}" if evals is not None else "")
        )
    stale = [r["name"] for r in rows if r["state"] == "stale"]
    arch = [r["name"] for r in rows if r["state"] == "archive"]
    print(f"\nstale: {', '.join(stale) or '-'}")
    print(f"archive-due: {', '.join(arch) or '-'}")
    return 0


def archive_skills(sdir: Path, names: list[str], rows: list[dict]):
    """Move named skills to .trash; returns (moved, skipped, trash_dir)."""
    by_name = {r["name"]: r for r in rows}
    ts = now()
    while any(
        (sdir / ".trash" / ts.strftime("%Y%m%dT%H%M%SZ") / n).exists() for n in names
    ):
        ts += timedelta(seconds=1)  # same-second re-archive of a restored skill
    tid = ts.strftime("%Y%m%dT%H%M%SZ")
    trash = sdir / ".trash" / tid
    moved, skipped = [], []
    for n in dict.fromkeys(names):
        r = by_name.get(n)
        if r is None:
            skipped.append({"name": n, "why": "not installed"})
        elif r["state"] == "pinned":
            skipped.append({"name": n, "why": "pinned (unpin first)"})
        elif r["state"] == "scheduled":
            skipped.append({"name": n, "why": "referenced by a scheduled task"})
        else:
            trash.mkdir(parents=True, exist_ok=True)
            shutil.move(str(sdir / n), str(trash / n))
            moved.append({"name": n, "id": f"{tid}/{n}"})
    if moved:
        update(sdir, lambda d: [d.pop(m["name"], None) for m in moved])
    return moved, skipped, trash


def doctor_fail_count() -> int:
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import skill_doctor

        checks = skill_doctor.run(Path.home())
        return sum(1 for c in checks if c.get("status") == "fail")
    except Exception:  # noqa: BLE001 - a missing or broken doctor is not a failure here
        return 0


def cmd_prune(args) -> int:
    sdir = skills_dir()
    rows = classify(sdir)
    cands = [r["name"] for r in rows if r["state"] == "archive"]
    result = {"candidates": cands, "moved": [], "skipped": []}
    reason = args.reason
    if args.auto:
        stale = [r["name"] for r in rows if r["state"] == "stale"]
        log_event(
            sdir,
            "check",
            stale=stale,
            archive_due=cands,
            doctor_fail=doctor_fail_count(),
        )
        if auto_archive_on(sdir) and cands:
            moved, skipped, _ = archive_skills(sdir, cands, rows)
            result["moved"], result["skipped"] = moved, skipped
            extra = {"reason": reason} if reason else {}
            log_event(sdir, "archive", auto=True, moved=moved, **extra)
        if args.json:
            emit(result)
            return 0
        print(f"check: stale {len(stale)}, archive-due {len(cands)}")
        for m in result["moved"]:
            print(f"auto-archived {m['name']} -> .trash/{m['id']}")
        return 0
    if args.apply is None:
        if args.json:
            emit(result)
            return 0
        print("dry-run: archive candidates (nothing moved)")
        for n in cands:
            print(f"  {n}")
        if not cands:
            print("  none")
        return 0
    targets = args.apply or cands
    moved, skipped, trash = archive_skills(sdir, targets, rows)
    result["moved"], result["skipped"] = moved, skipped
    if moved:
        extra = {"reason": reason} if reason else {}
        log_event(sdir, "archive", auto=False, moved=moved, **extra)
    if args.json:
        emit(result)
        return 0
    for s in skipped:
        print(f"skip {s['name']}: {s['why']}")
    for m in moved:
        n = m["name"]
        print(f"moved {n} -> {trash / n}")
        print(f"  restore: mv {trash / n} {sdir / n}")
    return 0


def fail(args, msg: str) -> int:
    if args.json:
        emit({"error": msg})
    else:
        print(msg, file=sys.stderr)
    return 1


def cmd_config(args) -> int:
    sdir = skills_dir()
    if args.value is not None:
        on = args.value == "on"
        with locked(sdir):
            cfg = maint_config(sdir)
            cfg[args.key] = on
            write_atomic(
                sdir / ".maintenance.json",
                json.dumps(cfg, indent=2, sort_keys=True) + "\n",
            )
        log_event(sdir, "config", key=args.key, value=on)
    val = auto_archive_on(sdir)
    if args.json:
        emit({args.key: val})
    else:
        print(f"{args.key} {'on' if val else 'off'}")
    return 0


def cmd_restore(args) -> int:
    sdir = skills_dir()
    m = TRASH_ID_RE.fullmatch(args.id)
    if not m:
        return fail(args, f"bad id {args.id!r}: expected <UTC-ts>/<name>")
    ts, name = m.groups()
    src = sdir / ".trash" / ts / name
    dst = sdir / name
    if not (src.is_dir() and (src / "SKILL.md").is_file()):
        return fail(args, f"not in trash: {args.id}")
    if os.path.lexists(dst):
        return fail(args, f"refusing to overwrite existing skill: {name}")
    shutil.move(str(src), str(dst))
    try:
        (sdir / ".trash" / ts).rmdir()  # only when empty
    except OSError:
        pass
    seeded = iso(now())
    update(sdir, lambda d: d.__setitem__(name, {"uses": 0, "first_seen": seeded}))
    log_event(sdir, "restore", id=args.id, name=name)
    if args.json:
        emit({"restored": name, "id": args.id})
    else:
        print(f"restored {name} <- .trash/{args.id}")
    return 0


def pin_lines(sdir: Path) -> list[str]:
    f = sdir / ".pinned"
    if f.is_file():
        return f.read_text().splitlines()
    return [PIN_HEADER, *DEFAULT_PINS]


def pin_name(line: str) -> str:
    return line.split("#", 1)[0].strip()


def cmd_pin(args, pin: bool) -> int:
    sdir = skills_dir()
    name = args.name
    if not NAME_RE.fullmatch(name):
        return fail(args, f"bad skill name {name!r}")
    with locked(sdir):
        lines = pin_lines(sdir)
        has = any(pin_name(ln) == name for ln in lines)
        if pin and not has:
            lines.append(name)
        elif not pin:
            lines = [ln for ln in lines if pin_name(ln) != name]
        write_atomic(sdir / ".pinned", "\n".join(lines) + "\n")
    log_event(sdir, "pin" if pin else "unpin", name=name)
    if args.json:
        emit({"pinned" if pin else "unpinned": name})
    else:
        print(f"{'pinned' if pin else 'unpinned'} {name}")
    return 0


def cmd_doctor(args) -> int:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        import skill_doctor
    except ImportError:
        print(
            "skill_doctor.py not found next to skill_usage.py (not installed yet?)",
            file=sys.stderr,
        )
        return 2
    return int(skill_doctor.main(["--json"] if args.json else []) or 0)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def add(name, fn, json_flag=True):
        sp = sub.add_parser(name)
        if json_flag:
            sp.add_argument("--json", action="store_true")
        sp.set_defaults(fn=fn)
        return sp

    r = sub.add_parser("record")
    r.add_argument("--agy", action="store_true")
    r.set_defaults(fn=cmd_record)
    add("report", cmd_report).add_argument(
        "--evals", action="store_true", help="add trigger-eval scores (.evals.json)"
    )
    p = add("prune", cmd_prune)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--apply", nargs="*", default=None, metavar="name")
    mode.add_argument("--auto", action="store_true")
    p.add_argument("--reason", default=None)
    c = add("config", cmd_config)
    c.add_argument("key", choices=["auto_archive"])
    c.add_argument("value", nargs="?", choices=["on", "off"])
    add("restore", cmd_restore).add_argument("id")
    add("pin", lambda a: cmd_pin(a, True)).add_argument("name")
    add("unpin", lambda a: cmd_pin(a, False)).add_argument("name")
    add("doctor", cmd_doctor)
    try:
        args = ap.parse_args(argv)
    except SystemExit as e:
        # hook misuse must not fail the session; real CLI misuse still exits 2
        return int(e.code or 0)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
