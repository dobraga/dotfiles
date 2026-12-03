#!/usr/bin/env python3
"""Skill-learning install doctor (stdlib only).

run(home) returns a list of checks {id, status: pass|warn|fail, detail, fix}.
Usage: skill_doctor.py [--json]   exit 1 when any check fails.
Env: HOME (injectable), SKILLS_DIR (same convention as skill_usage.py).
Herdr checks (tasks, inbox, mod) are warn-only and skipped without ~/.config/herdr-app.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path


def skills_dir() -> Path:
    env = os.environ.get("SKILLS_DIR")
    if env:
        return Path(env)
    return Path(__file__).resolve().parents[2] / "skills"


def check(cid: str, status: str, detail: str, fix: str = "") -> dict:
    return {"id": cid, "status": status, "detail": detail, "fix": fix}


def load_json(path: Path):
    """Return (data, error); error is None on success."""
    try:
        return json.loads(path.read_text()), None
    except FileNotFoundError:
        return None, "missing"
    except (OSError, ValueError) as e:
        return None, f"unreadable: {e}"


def entries(groups) -> list[tuple[str, str]]:
    """Flatten an event's list into (matcher, command); handles nested and flat forms."""
    out = []
    for g in groups if isinstance(groups, list) else []:
        if not isinstance(g, dict):
            continue
        matcher = str(g.get("matcher", ""))
        if isinstance(g.get("hooks"), list):
            for h in g["hooks"]:
                if isinstance(h, dict) and h.get("command"):
                    out.append((matcher, str(h["command"])))
        elif g.get("command"):
            out.append((matcher, str(g["command"])))
    return out


def has(items, needle: str, matcher: str | None = None) -> bool:
    for m, cmd in items:
        if needle not in cmd:
            continue
        if matcher is None or re.search(rf"(^|\|){matcher}($|\|)", m) or m in ("", "*"):
            return True
    return False


def claude_hooks(home: Path) -> dict:
    p = home / ".claude" / "settings.json"
    fix = "add skill_usage.py record (PostToolUse matcher Skill, UserPromptSubmit) and skill-nudge.py (Stop) to ~/.claude/settings.json hooks"
    data, err = load_json(p)
    if err:
        return check("claude-hooks", "fail", f"{p}: {err}", fix)
    hooks = data.get("hooks", {}) if isinstance(data, dict) else {}
    want = [
        ("PostToolUse", "skill_usage.py record", "Skill"),
        ("UserPromptSubmit", "skill_usage.py record", None),
        ("Stop", "skill-nudge.py", None),
    ]
    missing = [f"{ev}:{n}" for ev, n, m in want if not has(entries(hooks.get(ev)), n, m)]
    if missing:
        return check("claude-hooks", "fail", "missing " + ", ".join(missing), fix)
    return check("claude-hooks", "pass", "record on PostToolUse(Skill) and UserPromptSubmit, nudge on Stop")


def agy_hooks(home: Path) -> dict:
    p = home / ".gemini" / "config" / "hooks.json"
    fix = (
        "cd ~/src/dotfiles && python3 .gemini/merge_hooks.py .gemini/hooks.json ~/.gemini/config/hooks.json "
        "(skill-learning needs record --agy on PostToolUse and PreInvocation, skill-nudge.py --agy on Stop)"
    )
    data, err = load_json(p)
    if err:
        return check("agy-hooks", "fail", f"{p}: {err}", fix)
    grp = data.get("skill-learning") if isinstance(data, dict) else None
    if not isinstance(grp, dict):
        return check("agy-hooks", "fail", "skill-learning group missing", fix)
    if grp.get("enabled") is False:
        return check("agy-hooks", "fail", "skill-learning is enabled:false", 'remove "enabled": false from skill-learning in ~/.gemini/config/hooks.json')
    want = [
        ("PostToolUse", "skill_usage.py record --agy"),
        ("PreInvocation", "skill_usage.py record --agy"),
        ("Stop", "skill-nudge.py --agy"),
    ]
    missing = [f"{ev}:{n}" for ev, n in want if not has(entries(grp.get(ev)), n)]
    if missing:
        return check("agy-hooks", "fail", "missing " + ", ".join(missing), fix)
    return check("agy-hooks", "pass", "record --agy on PostToolUse and PreInvocation, nudge --agy on Stop")


def scripts(home: Path) -> dict:
    names = ["skill_usage.py", "skill_doctor.py", "skill-nudge.py"]
    bad = []
    for base in (home / ".claude" / "hooks", home / ".gemini" / "hooks"):
        for n in names:
            f = base / n
            if not f.is_file():
                bad.append(f"{f} missing")
            elif not os.access(f, os.X_OK):
                bad.append(f"{f} not executable")
    if bad:
        return check("scripts", "fail", "; ".join(bad), "link ~/.claude/hooks and ~/.gemini/hooks to ~/src/dotfiles/.claude/hooks and chmod +x the scripts")
    return check("scripts", "pass", "3 scripts executable via ~/.claude/hooks and ~/.gemini/hooks")


def skills_links(home: Path, sdir: Path) -> dict:
    want = os.path.realpath(sdir)
    bad = []
    for link in (home / ".claude" / "skills", home / ".gemini" / "skills"):
        if not link.exists():
            bad.append(f"{link} missing")
        elif os.path.realpath(link) != want:
            bad.append(f"{link} -> {os.path.realpath(link)}")
    if bad:
        return check("skills-links", "fail", "; ".join(bad) + f" (expected {want})", f"ln -sfn {want} ~/.claude/skills; ln -sfn {want} ~/.gemini/skills")
    return check("skills-links", "pass", f"both resolve to {want}")


def writable_dir(d: Path) -> bool:
    try:
        d.mkdir(parents=True, exist_ok=True)
    except OSError:
        return False
    return os.access(d, os.W_OK)


def json_state(sdir: Path) -> tuple[list, list]:
    warn, fail = [], []
    # .maintenance.json is optional: the engine applies defaults when it is absent.
    for name, optional in ((".usage.json", False), (".maintenance.json", True)):
        _, err = load_json(sdir / name)
        if err == "missing" and not optional:
            warn.append(f"{name} missing")
        elif err and err != "missing":
            fail.append(f"{name} {err}")
    return warn, fail


def data(home: Path, sdir: Path) -> dict:
    warn, fail = json_state(sdir)
    pin = sdir / ".pinned"
    if not pin.exists():
        warn.append(".pinned missing")
    else:
        try:
            pin.read_text()
        except OSError as e:
            fail.append(f".pinned unreadable: {e}")
    nudge = Path(os.environ.get("SKILL_NUDGE_DIR") or home / ".local" / "state" / "skill-learning" / "nudges")
    for d in (sdir / ".trash", nudge):
        if not writable_dir(d):
            fail.append(f"{d} not writable")
    if fail:
        return check("data", "fail", "; ".join(fail + warn), "repair or delete the broken file (it is recreated on next use) and fix permissions")
    if warn:
        return check(
            "data",
            "warn",
            "; ".join(warn),
            "created on first record/pin; run skill_usage.py report to seed .usage.json",
        )
    return check("data", "pass", "state files parse, trash and nudge dirs writable")


def tasks(herdr: Path) -> dict:
    p = herdr / "data" / "tasks" / "tasks.json"
    fix = "install the dg-skills mod (./install.sh dg-skills in herdr-mods) so dg-skills.weekly is synced"
    data_, err = load_json(p)
    if err:
        return check("tasks", "warn", f"{p}: {err}", fix)
    found = False
    for lst in (data_.get("folders", {}) if isinstance(data_, dict) else {}).values():
        for t in lst if isinstance(lst, list) else []:
            sched = t.get("schedule") if isinstance(t, dict) else None
            if sched and sched.get("cron") and "skill_usage.py prune --auto" in str(t.get("command", "")):
                found = True
    if not found:
        return check("tasks", "warn", "no scheduled task runs skill_usage.py prune --auto", fix)
    return check("tasks", "pass", "weekly prune --auto is scheduled")


def inbox(herdr: Path) -> dict:
    if not (herdr / "mods" / "dg-inbox").exists():
        return check("inbox", "warn", "mods/dg-inbox not installed", "cd ~/src/herdr-mods && ./install.sh dg-inbox")
    data_, _ = load_json(herdr / "data" / "inbox" / "settings.json")
    src = data_.get("sources") if isinstance(data_, dict) else None
    if isinstance(src, dict) and src.get("skills") is False:
        return check("inbox", "warn", "Inbox sources.skills is false", 'set "skills": true under sources in ~/.config/herdr-app/data/inbox/settings.json')
    return check("inbox", "pass", "dg-inbox installed, skills source on")


def mod(herdr: Path) -> dict:
    mods = herdr / "mods"
    if (mods / "dg-loadout").is_symlink() or (mods / "dg-loadout").exists():
        return check("mod", "warn", "stale mods/dg-loadout link", "cd ~/src/herdr-mods && ./install.sh --uninstall dg-loadout && ./install.sh dg-skills")
    if not (mods / "dg-skills").exists():
        return check("mod", "warn", "mods/dg-skills not linked", "cd ~/src/herdr-mods && ./install.sh dg-skills")
    return check("mod", "pass", "dg-skills linked")


def requires(sdir: Path) -> dict:
    fix = "fix or remove the requires: entry in the skill's frontmatter"
    try:
        import skill_requires
    except ImportError:
        return check("requires", "warn", "skill_requires.py not found next to skill_doctor.py", fix)
    found = skill_requires.issues(sdir)
    if found:
        return check("requires", "warn", "; ".join(f"{i['skill']}: {i['detail']}" for i in found), fix)
    return check("requires", "pass", "all skill dependencies resolve")


def run(home=None, sdir=None) -> list[dict]:
    home = Path(home or os.environ.get("HOME") or Path.home())
    sdir = Path(sdir) if sdir else skills_dir()
    out = [claude_hooks(home), agy_hooks(home), scripts(home), skills_links(home, sdir), data(home, sdir), requires(sdir)]
    herdr = home / ".config" / "herdr-app"
    if herdr.is_dir():
        out += [tasks(herdr), inbox(herdr), mod(herdr)]
    else:
        out += [check(c, "pass", "skipped: ~/.config/herdr-app absent") for c in ("tasks", "inbox", "mod")]
    return out


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    checks = run()
    if "--json" in argv:
        print(json.dumps({"checks": checks}))
    else:
        for c in checks:
            print(f"{c['status'].upper():4} {c['id']}: {c['detail']}")
            if c["status"] != "pass" and c["fix"]:
                print(f"     fix: {c['fix']}")
    return 1 if any(c["status"] == "fail" for c in checks) else 0


if __name__ == "__main__":
    sys.exit(main())
