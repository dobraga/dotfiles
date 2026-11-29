#!/usr/bin/env python3
"""Stop hook: suggest /skill-evolve to the user after many tool calls or a correction.

Prints {"systemMessage": "..."} (shown to the user only, never blocks, adds no
model turn). Counts main-thread tool_use blocks and correction-like human prompts
since the last skill-evolve run in the transcript. Fails open: exit 0 on any error.

Env: SKILL_NUDGE=0 disables; SKILL_NUDGE_CALLS (40) tool calls trigger and re-nudge
step; SKILL_NUDGE_CORRECTION_CALLS (10) minimum calls when a correction was typed.
"""

import json
import os
import re
import sys
import tempfile
from pathlib import Path

CORRECTION_RE = re.compile(
    r"stop doing|too verbose|don['’]?t|i said|remember this|from now on"
    r"|não faça|nao faça|pare de|errado|já falei|ja falei|de novo|a partir de agora",
    re.IGNORECASE,
)
EVOLVE_CMD_RE = re.compile(r"<command-name>\s*/?skill-evolve\s*</command-name>")


def _int_env(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        return default


def _human_text(msg: dict) -> str | None:
    """Return typed text of a human prompt, or None for tool results / injected content."""
    if msg.get("type") != "user" or msg.get("isMeta"):
        return None
    origin = msg.get("origin")
    if isinstance(origin, dict) and origin.get("kind") not in (None, "human"):
        return None
    content = (msg.get("message") or {}).get("content")
    if isinstance(content, list):
        if any(isinstance(b, dict) and b.get("type") == "tool_result" for b in content):
            return None
        content = "\n".join(
            b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text"
        )
    if not isinstance(content, str) or content.lstrip().startswith("<system-reminder"):
        return None
    return content


def scan(path: str) -> tuple[int, int, int]:
    """Return (tool_calls, corrections, review_count) since the last skill-evolve run."""
    calls: set[str] = set()
    corrections = 0
    reviews = 0
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            try:
                msg = json.loads(line)
            except ValueError:
                continue
            if not isinstance(msg, dict) or msg.get("isSidechain"):
                continue
            blocks = (msg.get("message") or {}).get("content")
            if msg.get("type") == "assistant" and isinstance(blocks, list):
                for i, b in enumerate(blocks):
                    if not (isinstance(b, dict) and b.get("type") == "tool_use"):
                        continue
                    inp = b.get("input") or {}
                    if b.get("name") == "Skill" and inp.get("skill") == "skill-evolve":
                        reviews += 1
                        calls.clear()
                        corrections = 0
                    else:
                        calls.add(str(b.get("id") or f"{msg.get('uuid')}:{i}"))
                continue
            text = _human_text(msg)
            if text is None:
                continue
            if EVOLVE_CMD_RE.search(text):
                reviews += 1
                calls.clear()
                corrections = 0
            elif CORRECTION_RE.search(text):
                corrections += 1
    return len(calls), corrections, reviews


def state_file(session_id: str) -> Path:
    base = os.environ.get("XDG_RUNTIME_DIR") or "/tmp"
    d = Path(base) / f"claude-skill-nudge-{os.getuid()}"
    d.mkdir(parents=True, exist_ok=True)
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", session_id) or "unknown"
    return d / f"{safe}.json"


def main() -> None:
    if os.environ.get("SKILL_NUDGE") == "0":
        return
    payload = json.load(sys.stdin)
    if payload.get("stop_hook_active"):
        return
    calls, corrections, reviews = scan(payload["transcript_path"])

    sf = state_file(str(payload.get("session_id", "")))
    last_calls = last_corr = 0
    try:
        st = json.loads(sf.read_text())
        if st.get("reviews") == reviews:
            last_calls, last_corr = int(st["calls"]), int(st["corrections"])
    except (OSError, ValueError, KeyError):
        pass

    delta = calls - last_calls
    new_corr = corrections > last_corr
    if not (
        delta >= _int_env("SKILL_NUDGE_CALLS", 40)
        or (new_corr and delta >= _int_env("SKILL_NUDGE_CORRECTION_CALLS", 10))
    ):
        return

    fd, tmp = tempfile.mkstemp(dir=sf.parent)
    with os.fdopen(fd, "w") as fh:
        json.dump({"calls": calls, "corrections": corrections, "reviews": reviews}, fh)
    os.replace(tmp, sf)

    why = "a correction was typed" if new_corr else "a long stretch of work"
    print(
        json.dumps(
            {
                "systemMessage": (
                    f"skill-evolve: {calls} tool calls and {corrections} correction(s) since the "
                    f"last review ({why}). Consider running /skill-evolve."
                )
            }
        )
    )


if __name__ == "__main__":
    try:
        main()
    except Exception:  # noqa: BLE001, S110 - a Stop hook must fail open
        pass
    sys.exit(0)
