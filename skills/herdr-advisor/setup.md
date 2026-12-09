# Advisor Setup Wizard (`herdr-advisor`)

Configures the active harness's advisor preset (`current_harness`; override with `--harness <name>`) in `~/.config/herdr-advisor/config.json` (`version: 2`).

## Rules
- **If `models_probed` was `false`**, run `python3 -I <SKILL_DIR>/scripts/herdr_advisor.py discover --with-models` first to populate live model choices and supported efforts (`agents.<agent>.efforts`, `agents.opencode.model_efforts`).
- **Only offer efforts supported by the chosen agent/model** (`claude` `--effort`, `agy` `--effort`, `codex` `-c model_reasoning_effort=...`, `opencode` `provider/model#<variant>`; omit `effort` for OpenCode models with empty `model_efforts`).
- **Ask all 3 as separate tabs in a single multi-question tool call** (never bundled into one combo and never 1-per-turn), populating concrete advisor options from live `discover --with-models` output (`claude`, `agy.models`, `opencode.models`, `codex`, `hc_machines`, or `custom`).

## The 3 Tabs
1. **Advisor agent & model:** e.g. `claude/opus (high)`, `agy/gemini-4-neon-high`, `claude/sonnet (high)`, `opencode/<model>`, `codex`, or `custom` (+ optional `"on": "<machine>"`).
2. **Call cap (`max_calls`):** `3 (Recommended)`, `2`, `5` (allowed range `1–10`).
3. **Mode:** `auto — architecture, stuck 2x, pre-finish (Recommended)` vs `manual — only when asked`.

## Save Preset
Persist for `current_harness`:
```sh
python3 -I <SKILL_DIR>/scripts/herdr_advisor.py save-config '<json>'
```

Schema:
```json
{
  "advisor": {"agent": "claude", "model": "opus", "effort": "high"},
  "max_calls": 3,
  "mode": "auto"
}
```

## Setup-Only Requests
If the user asked for setup only (e.g. "vamos só fazer o setup"), report the saved `[<current_harness>]` preset and **stop**.
