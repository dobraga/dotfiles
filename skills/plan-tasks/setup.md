# Routing Setup Wizard (`plan-tasks`)

Configures the active harness's profile (`current_harness`; override with `--harness <name>`) in `~/.config/plan-tasks/routing.json` (`version: 2`) — the **single source of truth** for all `/plan-tasks` models (both `"current"` native slots and external `hc` slots) — **and** `~/.config/plan-review/config.json` (4 tabs via `<DOTFILES_SKILLS>/plan-review/setup.md`) together. Every agent supports effort/variants when configured: `claude` (`--effort`), `codex` (`-c model_reasoning_effort=...`), `agy` (`--effort`), and `opencode` (`provider/model#<variant>`).

## Rules
- **If `models_probed` was `false` from initial `discover`**, run `python3 -I <DOTFILES_SKILLS>/plan-tasks/scripts/plan_tasks.py discover --with-models` once first to populate live model choices (and reuse that output for `plan-review/setup.md`).
- **Only offer efforts supported by the chosen agent/model:** `discover --with-models` returns `agents.<agent>.efforts` (for `claude`, `agy`, `codex`) and `agents.opencode.model_efforts` (per-model variant list from `opencode api model.list`). Omit `"effort"` when an `opencode` model has an empty `model_efforts` list (e.g. `mimo-v2.6-flash`) or when an `agy` model encodes effort in its model ID.
- **Never use `"agent": "current"` on `agy`:** AGY's native `invoke_subagent` ignores concrete model IDs and effort (`Model` only accepts `inherit|flash_lite|flash|pro`, where `pro` resolves to Hydrogen instead of Neon). When `current_harness == "agy"`, never offer `current` — always use explicit `"agent": "agy"` (or `opencode`/`claude`/`codex`) so `herdr-delegate` passes `--model` and `--effort` directly. `save-routing` rejects `"agent": "current"` for `agy`.
- **Never bundle roles into a single combo question** (no "All native" / "Cheap on opencode" catch-all).
- Ask **one separate question/tab per slot**, batched into as few multi-question (tabbed) tool calls as your question tool allows:
  - Send all 5 tabs in one call if your question tool supports 5+ questions.
  - If capped at 4 questions per call (e.g. Claude Code's `AskUserQuestion`), send the first 4 tabs in one call and the 5th tab in the next call — never 1-per-turn.
- Populate every tab's choices directly from the live `discover --with-models` output (`current` for non-`agy` harnesses, `opencode.models`, `agy.models`, `claude`, `codex`, `custom`, plus optional `"on": "<machine>"`).

## The 5 Tabs
**Include concrete `model` on every non-custom tab, plus a supported `effort` (`none|low|medium|high|xhigh|max`)** (required for `current`, `claude`, `codex`; pick from `agents.opencode.model_efforts[<model>]` for `opencode`, and omit when empty).

1. **Planner:** `current/opus (high|medium)` or external agent/model + effort. (Skip if explicitly named in the user's request.)
2. **Explorer (read-only research):** `opencode/<model> (low)`, `current/haiku (low)`, `agy/<model> (low)`, etc.
3. **Worker `cheap`:** basic/mechanical tasks (`agent`, concrete `model`, `effort` e.g. `low`).
4. **Worker `mid`:** medium tasks (`agent`, concrete `model`, `effort` e.g. `medium`).
5. **Worker `strong`:** complex tasks and escalation (`agent`, concrete `model`, `effort` e.g. `high`).

## Save Profile
Persist the active harness's profile immediately (never write secrets):
```sh
python3 -I <DOTFILES_SKILLS>/plan-tasks/scripts/plan_tasks.py save-routing '<json>'
```
(`<DOTFILES_SKILLS>` is the `skills/` root containing `plan-tasks`, `plan-review`, and `herdr-delegate`.)

Profile schema:
```json
{
  "planner": {"agent": "current", "model": "opus", "effort": "high"},
  "explorer": {"agent": "opencode", "model": "opencode-go/deepseek-v4.1-flash", "effort": "low"},
  "workers": {
    "cheap": {"agent": "opencode", "model": "opencode-go/deepseek-v4.1-flash", "effort": "low"},
    "mid": {"agent": "current", "model": "sonnet", "effort": "medium"},
    "strong": {"agent": "current", "model": "opus", "effort": "high"}
  }
}
```
Any slot can target `current` (non-`agy` harnesses only), `opencode`, `claude`, `agy`, `codex`, or `custom` (`"cmd": [...]`), plus optional `"on": "<machine>"`.

`save-routing` returns `needs_delegate` and `external_slots`: `false` = all slots run natively; `true` = slots in `external_slots` run via `hc` (`herdr-delegate`), while `"current"` slots remain native.

## Also Configure `plan-review`
Immediately after saving `routing.json`, read `<DOTFILES_SKILLS>/plan-review/setup.md`, run its 4-tab wizard (reusing the same `discover --with-models` output), and save `~/.config/plan-review/config.json` via `plan_review.py save-config`.

## Setup-Only Requests
If the user asked for setup only (e.g. "vamos só fazer o setup"), report both saved `[<current_harness>]` profiles (`plan-tasks` + `plan-review`, with `needs_delegate` and `external_slots`) and **stop** — do not ask for a task scope or launch a planner.
