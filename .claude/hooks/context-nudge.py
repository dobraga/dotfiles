#!/usr/bin/env python3
"""Stop hook: suggest /handoff when the context window passes a threshold.

Reads the context percentage that statusline.py caches for this Herdr terminal
(~/.cache/herdr-statusline/<HC_TERMINAL_ID>.json). Prints {"systemMessage": "..."}
(shown to the user only, never blocks, adds no model turn). Nudges once per session
when the threshold is crossed, then again every STEP points. Fails open.

Env: CONTEXT_NUDGE=0 disables; CONTEXT_NUDGE_PCT (65) threshold; CONTEXT_NUDGE_STEP (10)
re-nudge step; CONTEXT_NUDGE_DIR overrides the marker dir; HERDR_STATUSLINE_DIR the cache dir.
"""

from __future__ import annotations

import contextlib
import json
import os
import sys
import tempfile
from pathlib import Path


def _int_env(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        return default


def context_pct() -> int | None:
    term = os.path.basename(os.environ.get("HC_TERMINAL_ID", "").strip())
    if not term:
        return None
    cache = Path(
        os.environ.get("HERDR_STATUSLINE_DIR") or "~/.cache/herdr-statusline"
    ).expanduser()
    try:
        return int(json.loads((cache / f"{term}.json").read_text()).get("ctx_pct"))
    except (OSError, ValueError, TypeError):
        return None


def decide(session: str, pct: int | None) -> str | None:
    threshold = _int_env("CONTEXT_NUDGE_PCT", 65)
    step = max(1, _int_env("CONTEXT_NUDGE_STEP", 10))
    if not session or pct is None or pct < threshold:
        return None
    marker_dir = Path(
        os.environ.get("CONTEXT_NUDGE_DIR") or "~/.local/state/context-nudge"
    ).expanduser()
    marker = marker_dir / f"{session}.json"
    try:
        last = int(json.loads(marker.read_text()).get("pct", 0))
    except (OSError, ValueError, TypeError):
        last = 0
    if last and pct < last + step:
        return None
    marker_dir.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=marker_dir)
    with os.fdopen(fd, "w") as f:
        json.dump({"pct": pct}, f)
    os.replace(tmp, marker)
    return f"Context is {pct}% full. Consider /handoff and continuing in a fresh chat (cheaper)."


def main() -> None:
    if os.environ.get("CONTEXT_NUDGE") == "0":
        return
    payload = json.load(sys.stdin)
    if payload.get("stop_hook_active"):
        return
    msg = decide(str(payload.get("session_id", "")), context_pct())
    if msg:
        print(json.dumps({"systemMessage": msg}))


if __name__ == "__main__":
    with contextlib.suppress(Exception):  # a hook must fail open
        main()
    sys.exit(0)
