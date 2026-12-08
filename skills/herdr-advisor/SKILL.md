---
name: herdr-advisor
description: >-
  Cross-agent read-only strategic advisor via Herdr (`hc`), inspired by Claude Code's `/advisor` and `plan-tasks`'s
  consultant ladder. Lets a fast or low-cost main driver (e.g. OpenCode DeepSeek/GLM, AGY Hydrogen, Claude Haiku)
  consult a stronger read-only model (e.g. Claude Opus, AGY Neon) at key decision points with a compact brief,
  persistent terminal reuse, and a strict call cap. TRIGGER when the user asks to enable or use a cross-agent
  advisor, consult Opus or Neon from OpenCode or another agent, or mentions "herdr-advisor", "advisor via herdr", or
  "consult stronger model".
---

# Herdr Cross-Agent Advisor

Run from **any** driver harness (OpenCode, AGY, Claude Code, Codex, or shell) and consult **any** stronger read-only advisor (`claude`, `agy`, `opencode`, `codex`, or `custom`, locally or remotely via `--on <machine>`) over `hc` only at high-leverage moments.

## 1. Configure at the Start

Run discovery first:
```sh
python3 -I <SKILL_DIR>/scripts/herdr_advisor.py discover
```
`<SKILL_DIR>` is this file's directory. Profiles are stored **per harness** (`opencode`, `agy`, `claude`, `codex`, `default`) in `~/.config/herdr-advisor/config.json` (`version: 2`), so e.g. `opencode` can keep `claude/opus`, `agy` can keep `claude/opus`, and `claude` can keep `agy/gemini-4-neon-high`. Pass `--harness <name>` only to override auto-detection.

- **If `saved_config` exists for `current_harness`:** ask the user (using your question tool if available, otherwise directly in chat): keep the saved `[<current_harness>]` preset (named explicitly, e.g. `Keep saved [opencode] (claude/opus high, max 3 calls, auto)` — recommended) or change it.
- **If `saved_config` is null, or user chooses Change:** **ask all 3 as separate tabs in a single multi-question tool call** (never bundled into one combo and never 1-per-turn), using live options from `discover`:
  1. **Advisor agent & model** (concrete live options: `claude/opus (high)`, `agy/gemini-4-neon-high`, `claude/sonnet (high)`, `opencode/<model>`, `codex`, or `custom` + optional `"on": "<machine>"`).
  2. **Call cap (`max_calls`)** (`3 (Recommended)`, `2`, `5`; range `1–10`).
  3. **Mode** (`auto — architecture, stuck 2x, pre-finish (Recommended)` vs `manual — only when asked`).
- Save the preset for `current_harness`:
  ```sh
  python3 -I <SKILL_DIR>/scripts/herdr_advisor.py save-config '<json>'
  ```
  If the user asked for setup only, report the saved profile and **stop**.
  Schema (one profile per harness):
  ```json
  {
    "advisor": {"agent": "claude", "model": "opus", "effort": "high"},
    "max_calls": 3,
    "mode": "auto"
  }
  ```

## 2. When to Consult (`auto` mode)

Consult **only** on:
1. **Architecture / commitment:** before committing to a public API, schema, concurrency design, or close trade-off.
2. **Stuck / recurring failure:** after 2 failed attempts on the same bug or test failure.
3. **Pre-finish sanity check:** before declaring a 3+ file change complete (send `git diff --stat` + key risks).

Never consult for routine edits, formatting, or simple file lookups.

## 3. How to Consult

1. Write a compact brief (`<=150` lines) following `<SKILL_DIR>/brief-template.md` to `/tmp/herdr-advisor/brief.md`.
2. Call `consult`:
   ```sh
   python3 -I <SKILL_DIR>/scripts/herdr_advisor.py consult \
     --name advisor-<slug> --cwd <repo> --brief-file /tmp/herdr-advisor/brief.md
   ```
   - Call 1 launches one persistent read-only terminal (`claude --tools Read,Grep,Glob`, `agy --mode plan`, `codex --sandbox read-only`, `opencode mini --agent plan`, or `custom`), waits for readiness, sends the brief, and captures the response.
   - `claude` and `agy` emit OSC 7501, so `hc send --wait` returns `screen` automatically when the turn completes. For CLIs that do not emit OSC 7501 (such as `opencode mini` or custom scripts), pass `--no-wait` and include an explicit reply-file or `hc send <HC_TERMINAL_ID>` instruction in the brief (then wait with `hc wait --children all` or inspect `hc read`).
   - Follow-up calls with the same `--name advisor-<slug>` reuse that live terminal via `hc send`, keeping context cached without resending history.
   - Never exceed `max_calls` (`exit 3`) unless the user explicitly approves `--force-over-cap`.
3. Read the advice, verify any cited `path:line` directly in files, and act on the verdict (`proceed | revise | escalate`).

## 4. Close When Finished

Always clean up the advisor terminal when the task finishes:
```sh
python3 -I <SKILL_DIR>/scripts/herdr_advisor.py close --name advisor-<slug>
```

## 5. Safety Rules
- The advisor is strictly read-only; never ask it to edit files or run mutating commands.
- If `hc` reports `blocked` (e.g. a startup trust prompt or permission dialog), run `hc read --lines 40 <target>` and ask the user — never bypass with `hc send --force`.
- Only `close` terminals created for this task (`hc ls` lists all live user terminals).
