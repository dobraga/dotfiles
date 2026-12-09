# Setup Wizard (`code-review`)

Configures the active harness's profile (`current_harness`; override with `--harness <name>`) in `~/.config/code-review/config.json` (`version: 2`) — the **single source of truth** for both `/code-review` slots (both `"current"` native slots and external `hc` slots). Every agent supports effort/variants when configured: `claude` (`--effort`), `codex` (`-c model_reasoning_effort=...`), `agy` (`--effort`), and `opencode` (`provider/model#<variant>`).

## Rules
- **If `models_probed` was `false`**, run `python3 -I <DOTFILES_SKILLS>/code-review/scripts/code_review.py discover --with-models` first (or reuse `plan-tasks`/`plan-review`'s `discover --with-models` output).
- **Only offer efforts supported by the chosen agent/model:** `discover --with-models` returns `agents.<agent>.efforts` (for `claude`, `agy`, `codex`) and `agents.opencode.model_efforts` (per-model variant list from `opencode api model.list`). Omit `"effort"` when an `opencode` model has empty `model_efforts` (e.g. `mimo-v2.6-flash`) or when an `agy` model encodes effort in its model ID.
- **Never use `"agent": "current"` on `agy`:** AGY's native `invoke_subagent` ignores concrete model IDs and effort (`Model` only accepts `inherit|flash_lite|flash|pro`, where `pro` resolves to Hydrogen instead of Neon). When `current_harness == "agy"`, never offer `current` — always use explicit `"agent": "agy"` (or `opencode`/`claude`/`codex`) so `herdr-delegate` passes `--model` and `--effort` directly. `save-config` rejects `"agent": "current"` for `agy`.
- **Never bundle slots into a single combo question** (no "All native" / "Same as plan-review" catch-all).
- **Ask both slots as separate tabs in a single multi-question tool call** (never 1-per-turn).
- Populate every tab's choices directly from live `discover --with-models` output (`current` for non-`agy` harnesses, `opencode.models`, `agy.models`, `claude`, `codex`, `custom`, plus optional `"on": "<machine>"`).

## The 2 Tabs
**Include concrete `model` on every non-custom tab, plus a supported `effort` (`none|low|medium|high|xhigh|max`)** (required for `current`, `claude`, `codex`; pick from `agents.opencode.model_efforts[<model>]` for `opencode`, and omit when empty).

1. **Reviewer (Stage 1, read-only):** finds defects in diff bundles with capped context lookups; strongest useful tier (e.g. `current/sonnet (medium)`, `claude/sonnet (medium)`, `agy/gemini-4-neon-high (medium)`).
2. **Fact-checker (Stage 2, read-only, diff-only):** removes proven false positives with no repo reads; cheap and fast is correct here (e.g. `current/haiku (low)`, `opencode/<model> (low)`).

## Save Config
Persist the active harness's profile immediately (never write secrets):
```sh
python3 -I <DOTFILES_SKILLS>/code-review/scripts/code_review.py save-config '<json>'
```
(`<DOTFILES_SKILLS>` is the `skills/` root containing `code-review` and `herdr-delegate`.)

Profile schema:
```json
{
  "reviewer": {"agent": "current", "model": "sonnet", "effort": "medium"},
  "fact_checker": {"agent": "opencode", "model": "opencode-go/deepseek-v4.1-flash", "effort": "low"}
}
```

Any slot can target `current` (non-`agy` harnesses only), `opencode`, `claude`, `agy`, `codex`, or `custom` (`"cmd": [...]`), plus optional `"on": "<machine>"`.

`save-config` returns `needs_delegate` and `external_slots`: `false` = all slots run natively; `true` = slots in `external_slots` run via `hc` (`herdr-delegate`), while `"current"` slots remain native.

## Setup-Only Requests
If the user asked for setup only (e.g. "vamos só fazer o setup"), report the saved `[<current_harness>]` profile (`needs_delegate` and `external_slots`) and **stop**.
