#!/usr/bin/env python3
"""Stop hook: suggest /skill-evolve to the user after many tool calls or a correction.

Prints {"systemMessage": "..."} (shown to the user only, never blocks, adds no
model turn). Counts main-thread tool_use blocks and correction-like human prompts
since the last skill-evolve run in the transcript. Fails open: exit 0 on any error.

Also writes a marker (~/.local/state/skill-learning/nudges/<tool>-<session>.json, or
SKILL_NUDGE_DIR) that the Herdr inbox reads; it is deleted once a new review is seen.
`--agy` runs the same logic for the AGY Stop hook on its transcriptPath and always
prints exactly {} (any unknown stdout field voids an AGY reply).

Env: SKILL_NUDGE=0 disables; SKILL_NUDGE_CALLS (40) tool calls trigger and re-nudge
step; SKILL_NUDGE_CORRECTION_CALLS (10) minimum calls when a correction was typed.
"""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

UTC = timezone.utc

CORRECTION_RE = re.compile(
    r"stop doing|too verbose|don['’]?t|i said|remember this|from now on"
    r"|não faça|nao faça|pare de|errado|já falei|ja falei|de novo|a partir de agora",
    re.IGNORECASE,
)
EVOLVE_CMD_RE = re.compile(r"<command-name>\s*/?skill-evolve\s*</command-name>")

AGY_REQUEST_RE = re.compile(r"<USER_REQUEST>(.*?)</USER_REQUEST>", re.DOTALL)
AGY_EVOLVE_RE = re.compile(r"invoked the \(skill-evolve\) skill")
AGY_LEAD_RE = re.compile(r"\s*(?:<hc\b[^>]*>\s*)?/skill-evolve\b")
AGY_READ_TOOLS = ("view_file", "read_file")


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


def scan_agy(path: str) -> tuple[int, int, int]:
    """AGY transcript variant of scan(): (tool_calls, corrections, review_count)."""
    calls = corrections = reviews = 0
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            try:
                step = json.loads(line)
            except ValueError:
                continue
            if not isinstance(step, dict):
                continue
            if step.get("type") == "USER_INPUT":
                content = step.get("content")
                if not isinstance(content, str):
                    continue
                m = AGY_REQUEST_RE.search(content)
                text = m.group(1) if m else ""
                if AGY_LEAD_RE.match(text) or AGY_EVOLVE_RE.search(content):
                    reviews += 1
                    calls = corrections = 0
                elif CORRECTION_RE.search(text):
                    corrections += 1
                continue
            tcs = step.get("tool_calls")
            if step.get("type") != "PLANNER_RESPONSE" or not isinstance(tcs, list):
                continue
            for tc in tcs:
                if not isinstance(tc, dict):
                    continue
                args = tc.get("args")
                vals = [str(v) for v in args.values()] if isinstance(args, dict) else []
                if tc.get("name") in AGY_READ_TOOLS and any(
                    "skill-evolve/SKILL.md" in v for v in vals
                ):
                    reviews += 1
                    calls = corrections = 0
                else:
                    calls += 1
    return calls, corrections, reviews


def _safe(session_id: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]", "_", session_id).lstrip(".") or "unknown"


def marker_file(tool: str, session_id: str) -> Path:
    base = os.environ.get("SKILL_NUDGE_DIR") or str(
        Path.home() / ".local" / "state" / "skill-learning" / "nudges"
    )
    return Path(base) / f"{tool}-{_safe(session_id)}.json"


def _atomic_write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent)
    with os.fdopen(fd, "w") as fh:
        json.dump(data, fh)
    os.replace(tmp, path)


def state_file(session_id: str) -> Path:
    base = os.environ.get("XDG_RUNTIME_DIR") or ("/tmp" if os.name == "posix" else tempfile.gettempdir())
    uid = os.getuid() if hasattr(os, "getuid") else os.environ.get("USERNAME", "user")  # no getuid on Windows
    d = Path(base) / f"claude-skill-nudge-{uid}"
    d.mkdir(parents=True, exist_ok=True)
    return d / f"{_safe(session_id)}.json"


def decide(tool: str, session: str, cwd: str, counts: tuple[int, int, int]) -> str | None:
    """Apply thresholds and the no-repeat state; write the marker. Return the nudge text."""
    calls, corrections, reviews = counts
    mf = marker_file(tool, session)
    sf = state_file(f"{tool}-{session}" if tool != "claude" else session)
    last_calls = last_corr = 0
    try:
        st = json.loads(sf.read_text())
        if st.get("reviews") == reviews:
            last_calls, last_corr = int(st["calls"]), int(st["corrections"])
        elif reviews > int(st.get("reviews", 0)):
            mf.unlink(missing_ok=True)  # a new skill-evolve review happened
    except (OSError, ValueError, KeyError):
        pass

    delta = calls - last_calls
    new_corr = corrections > last_corr
    if not (
        delta >= _int_env("SKILL_NUDGE_CALLS", 40)
        or (new_corr and delta >= _int_env("SKILL_NUDGE_CORRECTION_CALLS", 10))
    ):
        return None

    _atomic_write(sf, {"calls": calls, "corrections": corrections, "reviews": reviews})
    why = "a correction was typed" if new_corr else "a long stretch of work"
    try:
        _atomic_write(
            mf,
            {
                "v": 1,
                "tool": tool,
                "session": session,
                "cwd": cwd,
                "calls": calls,
                "corrections": corrections,
                "why": why,
                "at": datetime.now(UTC).isoformat(timespec="seconds"),
            },
        )
    except OSError:
        pass
    return (
        f"skill-evolve: {calls} tool calls and {corrections} correction(s) since the "
        f"last review ({why}). Consider running /skill-evolve."
    )


def main() -> None:
    agy = "--agy" in sys.argv[1:]
    if os.environ.get("SKILL_NUDGE") == "0":
        return
    payload = json.load(sys.stdin)
    if agy:
        decide(
            "agy",
            str(payload.get("conversationId", "")),
            str(payload.get("cwd", "")),
            scan_agy(payload["transcriptPath"]),
        )
        return
    if payload.get("stop_hook_active"):
        return
    msg = decide(
        "claude",
        str(payload.get("session_id", "")),
        str(payload.get("cwd", "")),
        scan(payload["transcript_path"]),
    )
    if msg:
        print(json.dumps({"systemMessage": msg}))


if __name__ == "__main__":
    try:
        main()
    except Exception:  # noqa: BLE001, S110 - a Stop hook must fail open
        pass
    if "--agy" in sys.argv[1:]:
        print("{}")
    sys.exit(0)
