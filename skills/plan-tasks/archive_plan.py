#!/usr/bin/env python3
"""Archive a plan and its spec once every Todo box is checked.

Usage: archive_plan.py docs/tasks/plan-<slug>.md
Exit 0 = moved to archive/YYYY-MM-<slug>[.spec].md, 1 = open boxes (listed), 2 = bad input.
"""

import logging
import re
import sys
from collections.abc import Iterator
from datetime import date
from pathlib import Path

logger = logging.getLogger("archive_plan")
OPEN_BOX = re.compile(r"^\s*[-*] \[ \]")


def main(argv: list[str]) -> int:
    """Archive the plan named in argv[1] and its spec when no Todo box is open.

    Args:
        argv: Command line; argv[1] is the path of docs/tasks/plan-<slug>.md.

    Returns:
        0 when archived, 1 when boxes are open, 2 on bad input or an existing target.
    """
    logging.basicConfig(level=logging.INFO, format="%(message)s", stream=sys.stdout)
    if len(argv) != 2:
        logger.error("usage: archive_plan.py docs/tasks/plan-<slug>.md")
        return 2
    plan = Path(argv[1]).resolve()
    if (
        not plan.name.startswith("plan-")
        or plan.name.endswith(".spec.md")
        or plan.suffix != ".md"
    ):
        logger.error("error: pass docs/tasks/plan-<slug>.md")
        return 2
    files = [p for p in (plan, plan.with_suffix(".spec.md")) if p.exists()]
    blocked = [line for p in files for line in _open_boxes(p)]
    if blocked:
        logger.info("\n".join(blocked))
        return 1
    archive = plan.parent / "archive"
    month = date.today().strftime("%Y-%m")
    moves = [(p, archive / f"{month}-{p.name.removeprefix('plan-')}") for p in files]
    if existing := [dst for _, dst in moves if dst.exists()]:
        logger.error("error: target exists: %s", existing[0])
        return 2
    archive.mkdir(exist_ok=True)
    for src, dst in moves:
        src.rename(dst)
        logger.info("archived: %s -> %s", src, dst)
    return 0


def _open_boxes(path: Path) -> Iterator[str]:
    """Yield a `blocked:` line per unchecked box outside code fences."""
    fenced = False
    for number, line in enumerate(path.read_text().splitlines(), 1):
        if line.lstrip().startswith("```"):
            fenced = not fenced
        elif not fenced and OPEN_BOX.match(line):
            yield f"blocked: {path}:{number}: {line.strip()}"


if __name__ == "__main__":
    sys.exit(main(sys.argv))
