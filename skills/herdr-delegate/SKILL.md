---
name: herdr-delegate
description: >-
  Process guide for delegating tasks or read-only explorations to another coding agent or model (e.g. OpenCode
  DeepSeek/GLM, Claude, AGY, Codex) via Herdr (`hc`) interactive terminals. TRIGGER when executing external slots
  from plan-tasks, or when the user asks to delegate a task to another agent/model via Herdr or OpenCode (e.g.
  "delegate to opencode", "run this on deepseek", "use herdr-delegate").
---

# Herdr Cross-Agent Delegation (Process)

Run from **any** harness and delegate to **any** other agent/model — locally or on remote machines (`--on <machine>`) — via persistent interactive `hc` terminals. Workers stay watchable and steerable (`hc attach`, `hc send`, `hc read`) and never run headless print modes.

## 1. Pick Target
- **Driven by `plan-tasks`:** use `--tier <row.model>` (or `--role explorer`) already resolved from the active harness's `~/.config/plan-tasks/routing.json` profile.
- **Ad-hoc direct delegation (no target specified yet):** run discovery to inspect available agents, live models, and machines, then ask the user which agent/model to run this task on:
  ```sh
  python3 -I <SKILL_DIR>/scripts/herdr_delegate.py discover
  ```

## 2. Brief & Launch
Write a focused prompt using `<SKILL_DIR>/worker-brief.md` (`Worker Brief` for edits; `Read-Only Explorer Brief` for research) to `/tmp/herdr-delegate/<slug>.prompt.md`. Include `Owns`, `Checks`, `Reply file: /tmp/herdr-delegate/<slug>.md`, and `hc send <hc_terminal_id>` when `hc_terminal_id` is present.

Launch interactively (`--read-only` for research; `--no-inline-prompt` if the CLI needs `hc wait` + `hc send`; `--on <machine>` for remote):
```sh
python3 -I <SKILL_DIR>/scripts/herdr_delegate.py launch \
  --name <slug> --cwd <repo> \
  --agent <agent> --model <model> \
  --prompt-file /tmp/herdr-delegate/<slug>.prompt.md \
  --reply-file /tmp/herdr-delegate/<slug>.md
```
(When driven by `plan-tasks`, pass `--tier <tier>` or `--role explorer --read-only` instead of `--agent`/`--model`.)

## 3. Wait, Verify, Follow-up, Clean Up
1. **Wait reactively — one `hc wait` per tool call, never sleep or poll:**
   - Inside Herdr (`hc_terminal_id` set): `hc wait --children all`. (`opencode mini` does not emit OSC 7501 status updates; the brief's `hc send <hc_terminal_id>` wakes `hc wait` immediately with `reason: "message"` and `from: <addr>`.)
   - Outside Herdr (`hc_terminal_id` is null): `hc wait <terminal>`; if `opencode mini` (`status: null`) times out, inspect `<reply_file>` or `hc read --lines 40 <terminal>`.
   - End the tool call whenever `hc wait` returns `reason: "message"` or `"timeout"`, inspect, and wait again if workers remain active.
2. **Verify & follow up:** read `<reply_file>`, check `git diff`, and run/verify checks. Allow 1 targeted `hc send <terminal> "<error + fix request>"` + `hc wait` on failure before escalating.
3. **Clean up accepted workers:** `hc kill <terminal> && hc rm <terminal>`.

## 4. Safety Rules
- Never let workers or explorers start subagents or `hc` children.
- If `hc` reports `blocked`, run `hc read --lines 40 <terminal>` and ask the user — never bypass with `hc send --force`.
- Only `kill`/`rm` terminals created for this delegation (`hc ls` shows all live user terminals).
