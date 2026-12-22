# Setup Wizard (`plan-review`)

Configures the active harness's profile (`current_harness`; override with `--harness <name>`) in `~/.config/plan-review/config.json` (`version: 2`) — the **single source of truth** for the `/plan-review` `reviewer` slot (native `"current"` or external `hc`). Every agent supports effort/variants when configured: `claude` (`--effort`), `codex` (`-c model_reasoning_effort=...`), `agy` (`--effort`), and `opencode` (`provider/model#<variant>`).

## Rules
- **If `models_probed` was `false`**, run `python3 -I <DOTFILES_SKILLS>/plan-review/scripts/plan_review.py discover --with-models` first (or reuse `plan-tasks`'s `discover --with-models` output).
- **Only offer efforts supported by the chosen agent/model:** `discover --with-models` returns `agents.<agent>.efforts` (for `claude`, `agy`, `codex`) and `agents.opencode.model_efforts` (per-model variant list from `opencode api model.list`). Omit `"effort"` when an `opencode` model has empty `model_efforts` (e.g. `mimo-v2.6-flash`) or when an `agy` model encodes effort in its model ID.
- **Never use `"agent": "current"` on `agy`:** AGY's native `invoke_subagent` ignores concrete model IDs and effort (`Model` only accepts `inherit|flash_lite|flash|pro`, where `pro` resolves to Hydrogen instead of Neon). When `current_harness == "agy"`, never offer `current` — always use explicit `"agent": "agy"` (or `opencode`/`claude`/`codex`) so `herdr-delegate` passes `--model` and `--effort` directly. `save-config` rejects `"agent": "current"` for `agy`.
- Populate the choices directly from live `discover --with-models` output (`current` for non-`agy` harnesses, `opencode.models`, `agy.models`, `claude`, `codex`, `custom`, plus optional `"on": "<machine>"`).

## The Tab
Ask one question, `Reviewer (read-only)`: **include a concrete `model` (unless `custom`) plus a supported `effort` (`none|low|medium|high|xhigh|max`)** (required for `current`, `claude`, `codex`; pick from `agents.opencode.model_efforts[<model>]` for `opencode`, and omit when empty). It checks clarity, reuse/YAGNI and verification in one pass, so pick a strong model (e.g. `current/opus (medium)`, `agy/gemini-4-neon-high (medium)`).

## Save Config
Persist the active harness's profile immediately (never write secrets):
```sh
python3 -I <DOTFILES_SKILLS>/plan-review/scripts/plan_review.py save-config '<json>'
```
(`<DOTFILES_SKILLS>` is the `skills/` root containing `plan-review`, `plan-tasks`, and `herdr-delegate`.)

Profile schema:
```json
{
  "reviewer": {"agent": "current", "model": "opus", "effort": "medium"}
}
```
The slot can target `current` (non-`agy` harnesses only), `opencode`, `claude`, `agy`, `codex`, or `custom` (`"cmd": [...]`), plus optional `"on": "<machine>"`.

`save-config` returns `needs_delegate` and `external_slots`: `false` = the reviewer runs natively; `true` = it runs via `hc` (`herdr-delegate`).

## Setup-Only Requests
If the user asked for setup only (e.g. "vamos só fazer o setup"), report the saved `[<current_harness>]` profile (`needs_delegate` and `external_slots`) and **stop**.
