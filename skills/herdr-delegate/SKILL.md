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
- **Driven by `plan-tasks` / `plan-review` / `herdr-advisor`:** use their wrapper scripts (`plan_tasks.py launch --tier <row.model>`, `plan_review.py launch-round`, `herdr_advisor.py consult`), which resolve saved profiles and call this shared engine.
- **Ad-hoc direct delegation (no target specified yet):** run discovery to list live agents, models, and supported efforts, then ask the user which agent/model to run this task on:
  ```sh
  python3 -I <SKILL_DIR>/scripts/herdr_delegate.py discover
  ```

## 2. Brief & Launch
For `plan-tasks` tasks, build the prompt deterministically (0 LLM tokens) with `<SKILL_DIR>/../plan-tasks/scripts/plan_tasks.py slice-task <plan> <T-id> --out /tmp/herdr-delegate/<slug>-<id>.prompt.md`.
Otherwise write a focused prompt using `<SKILL_DIR>/worker-brief.md` (`Worker Brief` for edits; `Read-Only Explorer Brief` for research) to `/tmp/herdr-delegate/<slug>.prompt.md`. Include `Owns`, `Checks`, `Reply file: /tmp/herdr-delegate/<slug>.md`, and `hc send <hc_terminal_id>` when `hc_terminal_id` is present.

Launch interactively (`--read-only` for research; `--no-inline-prompt` if the CLI needs `hc wait` + `hc send`; `--on <machine>` for remote):
```sh
python3 -I <SKILL_DIR>/scripts/herdr_delegate.py launch \
  --name <slug> --cwd <repo> \
  --agent <agent> --model <model> --effort <effort> \
  --prompt-file /tmp/herdr-delegate/<slug>.prompt.md \
  --reply-file /tmp/herdr-delegate/<slug>.md
```
(When driven by `plan-tasks`, call `plan_tasks.py launch --tier <tier>` or `--role explorer --read-only` instead of `--agent`/`--model`.)

## 3. Wait, Verify, Follow-up, Clean Up
1. **Wait reactively — one `hc wait` per tool call, never sleep or poll:**
   - Inside Herdr (`hc_terminal_id` set): `hc wait --children all`. (`opencode mini` does not emit OSC 7501 status updates; the brief's `hc send <hc_terminal_id>` wakes `hc wait` immediately with `reason: "message"` and `from: <addr>`.)
   - Outside Herdr (`hc_terminal_id` is null): `hc wait <terminal>`; if `opencode mini` (`status: null`) times out, inspect `<reply_file>` or `hc read --lines 40 <terminal>`.
   - End the tool call whenever `hc wait` returns `reason: "message"` or `"timeout"`, inspect, and wait again if workers remain active.
2. **Collect, verify & follow up:** run one command to inspect `blocked` status, read `<reply_file>` (falling back to `hc read --lines 200 <terminal>`), and clean up finished terminals (`exit 3` if any terminal is `blocked` — inspect its output and ask the user):
   ```sh
   python3 -I <SKILL_DIR>/scripts/herdr_delegate.py collect <terminal...>
   ```
   Check `git diff` and verify checks; allow 1 targeted `hc send <terminal> "<error + fix request>"` + `hc wait` on failure (pass `--keep` on `collect` if keeping a terminal for follow-up).
3. **Clean up leftovers / orphans:** `collect` cleans up finished terminals automatically; sweep any abandoned terminals with `python3 -I <SKILL_DIR>/scripts/herdr_delegate.py cleanup --prefix <prefix>`.

## 4. Safety Rules
- Never let workers or explorers start subagents or `hc` children.
- If `hc` reports `blocked`, run `hc read --lines 40 <terminal>` and ask the user — never bypass with `hc send --force`.
- Only `kill`/`rm` terminals created for this delegation (`hc ls` shows all live user terminals).
