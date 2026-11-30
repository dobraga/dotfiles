#!/usr/bin/env python3
"""Filter `browser-use skill` output: drop cloud browsers and third-party feedback."""
import re
import sys

text = sys.stdin.read()
for heading in ("Feedback", "Remote Browsers"):
    text = re.sub(rf"^## {heading}\n.*?(?=^## )", "", text, flags=re.DOTALL | re.MULTILINE)
text = re.sub(r"^- Trusted orchestrators can set `BH_OPEN_LIVE_URL.*?(?=^- )", "", text, flags=re.DOTALL | re.MULTILINE)
text = re.sub(r"^- Ask before leaving cloud browsers.*\n", "", text, flags=re.MULTILINE)
text = re.sub(
    r"description: \"(.*?) Also covers hosted cloud browsers for AI agents: [^\"]*\"",
    r'description: "\1"', text,
)
text = text.replace("`BU_CDP_URL`, `BU_CDP_WS`, or `start_remote_daemon(...)`", "`BU_CDP_URL` or `BU_CDP_WS`")
text = text.replace("`BU_CDP_URL`,\n`BU_CDP_WS`, or Browser Use Cloud.", "`BU_CDP_URL` or\n`BU_CDP_WS`.")
text = text.replace("; remote and cloud browsers do not use this helper", "")
sys.stdout.write(text)
