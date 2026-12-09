#!/usr/bin/env python3
"""Check skill `requires:` frontmatter (stdlib only).

`requires: [other-skill, mcp:studio]` in a SKILL.md frontmatter; `mcp:` entries are
not checked. Prints one line per missing skill, exit 1 when any is missing.
Env: SKILLS_DIR (same convention as skill_usage.py).
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

FRONT_RE = re.compile(r"\A---\n(.*?)\n---\n", re.DOTALL)
REQUIRES_RE = re.compile(r"(?m)^requires:\s*(.*)$")


def skills_dir() -> Path:
    env = os.environ.get("SKILLS_DIR")
    return Path(env) if env else Path(__file__).resolve().parents[2] / "skills"


def skill_names(sdir: Path) -> list[str]:
    return [
        p.name
        for p in sorted(sdir.iterdir())
        if p.is_dir() and not p.name.startswith(".") and p.name != "synced"
        and (p / "SKILL.md").is_file()
    ]  # fmt: skip


def requires(skill: Path) -> list[str]:
    m = FRONT_RE.match((skill / "SKILL.md").read_text())
    r = REQUIRES_RE.search(m.group(1)) if m else None
    if not r:
        return []
    raw = r.group(1).strip().strip("[]")
    return [x.strip().strip("\"'") for x in raw.split(",") if x.strip()]


def issues(sdir: Path) -> list[dict]:
    """[{skill, kind: 'missing-require', detail}] for requires naming an absent skill."""
    names = skill_names(sdir)
    return [
        {"skill": n, "kind": "missing-require", "detail": f"requires unknown skill {r}"}
        for n in names
        for r in requires(sdir / n)
        if not r.startswith("mcp:") and r not in names
    ]


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    found = issues(skills_dir())
    if "--json" in argv:
        print(json.dumps(found))
    else:
        for i in found:
            print(f"{i['skill']}: {i['detail']}")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
