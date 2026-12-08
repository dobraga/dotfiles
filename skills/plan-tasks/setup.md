# Routing Setup Wizard (`plan-tasks`)

Configures the active harness's profile (`current_harness`; override with `--harness <name>`) in `~/.config/plan-tasks/routing.json` (`version: 2`) — the **single source of truth** for all `/plan-tasks` models (both `"current"` native slots and external `hc` slots). Every slot stores a concrete `"model"` (e.g. `"opus"`, `"sonnet"`, `"haiku"`, `"gemini-4-neon-high"`, `"opencode-go/deepseek-v4.1-flash"`) plus optional `"effort"` (and optional `workers.xstrong`).

## Rules
- **Never bundle roles into a single combo question** (no "All native" / "Cheap on opencode" catch-all).
- Ask **one separate question/tab per slot**, batched into as few multi-question (tabbed) tool calls as your question tool allows:
  - Send all 5 tabs in one call if your question tool supports 5+ questions.
  - If capped at 4 questions per call (e.g. Claude Code's `AskUserQuestion`), send the first 4 tabs in one call and the 5th tab in the next call — never 1-per-turn.
- Populate every tab's choices directly from the live `discover` output (`current`, `opencode.models`, `agy.models`, `claude`, `codex`, `custom`, plus optional `"on": "<machine>"`).

## The 5 Tabs
**Every tab must pick a concrete `model`** (even when `agent == "current"`, e.g. `current/opus`, `current/sonnet`, `current/haiku`, `current/fable` in Claude Code; `current/gemini-4-neon-high`, `current/gemini-4-argon`, `current/gemini-4-hydrogen-high` in AGY) — never save abstract `"tier"` without `"model"`.

1. **Planner:** `current` with concrete `model` + `effort` (e.g. `opus` + `high`/`medium`, or `gemini-4-neon-high`) or an external agent/model. (Skip if explicitly named in the user's request.)
2. **Explorer (read-only research):** `current/<model>` or an external read-only worker (e.g. `opencode/<model>`, `claude/haiku`, `agy/<model>`).
3. **Worker `cheap`:** basic/mechanical tasks (`agent` + concrete `model`).
4. **Worker `mid`:** medium tasks (`agent` + concrete `model`).
5. **Worker `strong`:** complex tasks and escalation (`agent` + concrete `model`).

## Save Profile
Persist the active harness's profile immediately (never write secrets):
```sh
python3 -I <DOTFILES_SKILLS>/herdr-delegate/scripts/herdr_delegate.py save-routing '<json>'
```
(`<DOTFILES_SKILLS>` is the `skills/` root containing `plan-tasks` and `herdr-delegate`.)

Profile schema:
```json
{
  "planner": {"agent": "current", "model": "opus", "effort": "high"},
  "explorer": {"agent": "opencode", "model": "opencode-go/deepseek-v4.1-flash"},
  "workers": {
    "cheap": {"agent": "opencode", "model": "opencode-go/deepseek-v4.1-flash"},
    "mid": {"agent": "current", "model": "sonnet"},
    "strong": {"agent": "current", "model": "opus"}
  }
}
```
Any slot can target `current`, `opencode`, `claude`, `agy`, `codex`, or `custom` (`"cmd": [...]`), plus optional `"on": "<machine>"`.

`save-routing` returns `needs_delegate` and `external_slots`: `false` = all slots run natively; `true` = slots in `external_slots` run via `hc` (`herdr-delegate`), while `"current"` slots remain native.

## Setup-Only Requests
If the user asked for setup only (e.g. "vamos só fazer o setup"), report the saved `[<current_harness>]` profile (`needs_delegate` and `external_slots`) and **stop** — do not ask for a task scope or launch a planner.
