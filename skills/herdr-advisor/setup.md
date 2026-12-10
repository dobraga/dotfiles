# Advisor Setup Wizard (`herdr-advisor`)

Configures the active harness's advisor preset (`current_harness`; override with `--harness <name>`) in `~/.config/herdr-advisor/config.json` (`version: 2`).

## Rules
- **If `models_probed` was `false`**, run `python3 -I <SKILL_DIR>/scripts/herdr_advisor.py discover --with-models` first to populate live model choices and supported efforts (`agents.<agent>.efforts`, `agents.opencode.model_efforts`).
- **Only offer efforts supported by the chosen agent/model** (`claude` `--effort`, `codex` `-c model_reasoning_effort=...`, `opencode` `provider/model#<variant>`; omit `effort` for OpenCode models with empty `model_efforts`).
- **Ask all 3 as separate tabs in a single multi-question tool call** (never bundled into one combo and never 1-per-turn), populating concrete advisor options from live `discover --with-models` output (`claude`, `opencode.models`, `codex`, `hc_machines`, or `custom`; never `agy`, which is refused).

## Read-only Matrix
The advisor is only trustworthy when the agent itself enforces read-only:

| agent | enforced by | status |
|---|---|---|
| `claude` | `--tools Read,Grep,Glob` | strict |
| `codex` | `--sandbox read-only` | strict |
| `opencode` | private `herdr-advisor` agent (`*` denied; read/grep/glob/list allowed), own server via `--standalone` | strict |
| `agy` | none — plan mode stops at a plan-approval dialog, strict permissions block reads | refused (fail closed) |
| `custom` | nothing — the command is arbitrary | never read-only |

- **OpenCode** always runs with `--standalone`: without it the inline agent config is ignored and the shared `plan` agent allows shell. There is no user-facing flag; the script passes it.
- **AGY** is refused in this release: no strict answering mode exists because plan mode ends in a plan-approval dialog and strict permissions block reads. `consult` raises `agy advisor cannot be made read-only` (fail closed), so do not offer it.
- **Custom** can edit files and run anything. It is refused unless `advisor.allow_writable: true` (or `consult --allow-writable-advisor`) is set, and its result reports `"read_only": false`. Warn the user and offer a built-in agent first; never describe a custom advisor as read-only.

## The 3 Tabs
1. **Advisor agent & model:** e.g. `claude/opus (high)`, `claude/sonnet (high)`, `opencode/<model>`, `codex`, or `custom` (+ optional `"on": "<machine>"`; for `custom`, `cmd` and only with the user's consent `"allow_writable": true`). Do not offer `agy`: it is refused in this release.
2. **Call cap (`max_calls`):** `3 (Recommended)`, `2`, `5` (allowed range `1–10`).
3. **Mode:** `auto — architecture, stuck 2x, pre-finish (Recommended)` vs `manual — only when asked`.

## Save Preset
Persist for `current_harness`, passing the driver's model so the pairing guard can run:
```sh
python3 -I <SKILL_DIR>/scripts/herdr_advisor.py save-config '<json>' --driver-model "<driver model>"
```

Schema:
```json
{
  "advisor": {"agent": "claude", "model": "opus", "effort": "high"},
  "max_calls": 3,
  "mode": "auto"
}
```
`advisor.allow_writable` is accepted only when `advisor.agent` is `custom` (booleans only); any other agent rejects it.

## Pairing
Recommend an advisor **stronger than the driver**. With `--driver-model`, `save-config` returns a `warnings` entry when the advisor ranks below the driver in the same family; without it, it returns `"recommend": "pick an advisor stronger than your driver"`.

Ranks come from the model name: Anthropic `fable` > `opus` > `sonnet` > `haiku`; AGY `neon` > `argon` > `hydrogen`. Other families are unranked, so no warning is produced. `consult` applies the same guard (or `HERDR_ADVISOR_DRIVER_MODEL`); `--allow-weaker` silences it, and pairing never blocks a save.

## Setup-Only Requests
If the user asked for setup only (e.g. "vamos só fazer o setup"), report the saved `[<current_harness>]` preset and **stop**.
