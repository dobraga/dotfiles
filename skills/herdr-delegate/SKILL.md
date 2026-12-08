---
name: herdr-delegate
description: >-
  Delegate tasks or execute Task Table plans across different coding agents and models (e.g. plan in AGY or Claude,
  execute simpler tasks in OpenCode with DeepSeek/GLM) using Herdr (`hc`) interactive terminals, with configurable
  routing asked at the start. TRIGGER when the user asks to delegate work to another agent or model via Herdr or
  OpenCode (e.g. "delegate to opencode", "run simple tasks on deepseek", "use herdr-delegate", "plan here and delegate
  to opencode").
---

# Herdr Cross-Agent Delegation

Run from **any** agent or harness (Claude Code, AGY, OpenCode, Codex, or shell) and delegate to **any** other agent/model — locally or on remote machines (`--on <machine>`) — via persistent interactive `hc` terminals. Workers stay watchable and steerable in Herdr (`hc attach`, `hc send`, `hc read`) and never run headless one-shot print modes.

## 1. Configure Routing (always ask at the start)

Run discovery first (no assumptions):
```sh
python3 -I <SKILL_DIR>/scripts/herdr_delegate.py discover
```
`<SKILL_DIR>` is this file's directory. Inspect `current_harness`, `all_harnesses`, `saved_routing`, `needs_delegate`, `external_slots`, `hc_available`, `hc_terminal_id`, `hc_machines`, and `agents` (including live `opencode.models` and `agy.models`).

Profiles are stored **per harness** (`agy`, `claude`, `opencode`, `codex`, `default`) in `~/.config/herdr-delegate/routing.json` (`version: 2`). Pass `--harness <name>` only to override auto-detection.

- **If `saved_routing` exists for `current_harness`:** ask the user (using your question tool if available, otherwise directly in chat):
  - Keep saved `[<current_harness>]` preset (naming `planner`, `explorer`, `workers`, and whether `herdr-delegate` is active — recommended), or `Change routing`.
- **If `saved_routing` is null, or user picks Change:** **never bundle roles into one combo question** — ask **one separate question per slot**, batched into as few multi-question (tabbed) tool calls as your question tool allows (all 5 tabs in one call if supported; if capped at 4 tabs per call like Claude Code's AskUserQuestion, send 4 tabs then the 5th — never 1-per-turn), populating concrete choices directly from live `discover` results (`current`, `opencode.models`, `agy.models`, `claude`, `codex`, `custom`, plus optional `"on": "<machine>"`):
  1. **Planner** (`current` with tier/effort, or external agent/model).
  2. **Explorer (read-only research)** (`current` or external; if omitted, defaults to `workers.cheap`).
  3. **Worker `cheap`** (basic tasks).
  4. **Worker `mid`** (medium tasks).
  5. **Worker `strong`** (complex tasks / escalation).
- Persist the active harness's profile immediately (never write secrets):
  ```sh
  python3 -I <SKILL_DIR>/scripts/herdr_delegate.py save-routing '<json>'
  ```
  - If the user asked for setup only, report the saved profile (`needs_delegate`/`external_slots`) and **stop**.
  - If `needs_delegate` is `false` (all slots are `"current"`), everything stays native; slots listed in `external_slots` run via `hc` while `"current"` slots remain native.
  Schema (one profile per harness):
  ```json
  {
    "planner": {"agent": "current", "tier": "strong", "effort": "high"},
    "explorer": {"agent": "opencode", "model": "opencode-go/deepseek-v4.1-flash"},
    "workers": {
      "cheap": {"agent": "opencode", "model": "opencode-go/deepseek-v4.1-flash"},
      "mid": {"agent": "current", "tier": "mid"},
      "strong": {"agent": "current", "tier": "strong"}
    }
  }
  ```

## 2. Choose Mode: Direct vs Plan

### A. Direct Mode (1–2 steps, or single delegated task)
1. Write a focused prompt following `<SKILL_DIR>/worker-brief.md` to `/tmp/herdr-delegate/<slug>.prompt.md` (include `Owns`, `Checks`, `Reply file: /tmp/herdr-delegate/<slug>.md`, and `hc send <hc_terminal_id>` if `hc_terminal_id` is set).
2. Launch interactively (add `--read-only` for read-only tasks, or `--no-inline-prompt` if the target CLI needs `hc wait` + `hc send`):
   ```sh
   python3 -I <SKILL_DIR>/scripts/herdr_delegate.py launch \
     --name <slug> --cwd <repo> --tier <cheap|mid|strong> \
     --prompt-file /tmp/herdr-delegate/<slug>.prompt.md \
     --reply-file /tmp/herdr-delegate/<slug>.md
   ```
3. Wait reactively — **one `hc wait` per tool call, never sleep or poll**:
   - Inside Herdr (`hc_terminal_id` present): `hc wait --children all`. (`opencode mini` does not emit OSC 7501 status updates, so the brief's `hc send <hc_terminal_id>` notification is what wakes `hc wait` immediately with `reason: "message"`.)
   - Outside Herdr (`hc_terminal_id` is null): `hc wait <terminal>`; if it returns `reason: "timeout"` for `opencode mini` (`status: null`), check `<reply_file>` or `hc read --lines 40 <terminal>`.
   If `hc wait` returns `reason: message` or `timeout`, end the tool call, inspect, and start another wait if work is still running.
4. Read `<reply_file>`, inspect `git diff`, and confirm checks passed.
   - On failure: send 1 targeted fix request via `hc send <terminal> "<error and what to fix>"`, then `hc wait`.
   - If still failing: escalate to the next tier (or finish in `current`), and record the lesson in `docs/tasks/lessons.md`.
5. Clean up accepted worker: `hc kill <terminal> && hc rm <terminal>`.

### B. Plan Mode (3+ steps, or an existing `docs/tasks/plan-<slug>.md`)
1. **Plan (with cheap read-only exploration to save tokens):**
   - If no plan exists yet:
     - **Step 1a — Explore via read-only workers:** Instead of reading the whole repo in the strong planner, fan out up to 4–6 narrow read-only explorers (using the `Read-Only Explorer Brief` in `<SKILL_DIR>/worker-brief.md`) on the `explorer` slot (or `cheap` fallback):
       ```sh
       python3 -I <SKILL_DIR>/scripts/herdr_delegate.py launch \
         --role explorer --read-only --name <slug>-exp-1 --cwd <repo> \
         --prompt-file /tmp/herdr-delegate/<slug>-exp-1.prompt.md \
         --reply-file /tmp/herdr-delegate/<slug>-exp-1.md
       ```
       Wait with `hc wait --children all` (collecting each `from` on `reason: "message"`), read the concise `path:line` reply files, and clean up explorer terminals (`hc kill` + `hc rm`). Verify critical paths directly if needed.
     - **Step 1b — Write & lint the plan:** Draft `docs/tasks/plan-<slug>.md` with the configured `planner` (`current` or launched via `--role planner`), following `/plan-tasks` single-file `# Spec` + Task Table + ```` ```verify ```` rules, routing basic tasks to `cheap` and complex ones to `mid`/`strong`. Lint it:
       ```sh
       python3 -I <SKILL_DIR>/../plan-tasks/verify_plan.py --lint docs/tasks/plan-<slug>.md
       ```
2. **Gate:** Report the plan's `realpath`, Goal, Steps, Tests, Risks, and any Open questions. Wait for the user's explicit approval in chat before launching workers.
3. **Baseline & Parse:** Once approved, record baseline and parse groups:
   ```sh
   python3 -I <SKILL_DIR>/../plan-tasks/verify_plan.py --baseline docs/tasks/plan-<slug>.md
   python3 -I <SKILL_DIR>/scripts/herdr_delegate.py parse-plan docs/tasks/plan-<slug>.md
   ```
4. **Execute group by group** in `depends_on` order:
   - For each task in the group:
     - If its mapped tier resolves to `current`, execute it in the current session.
     - Otherwise, write a brief from `<SKILL_DIR>/worker-brief.md` containing **only** that task's detail, `owns`, cited context lines, tests, and `V<n>` commands, and launch with `herdr_delegate.py launch --name <slug>-t<n> --cwd <repo> --tier <row.tier> --task-id <row.id> ...`.
   - Wait for all launched workers in the group with `hc wait --children all` (or `hc wait <t>` per terminal if outside Herdr). Each time `hc wait` returns `reason: "message"`, mark that `from` terminal done/blocked, end the tool call, and re-run `hc wait --children all` until every launched worker in the group has reported.
   - Verify each task's reply file and `V<n>` checks. Allow 1 `hc send` follow-up on a failure before escalating tier and logging to `docs/tasks/lessons.md`.
   - Clean up accepted workers (`hc kill <t> && hc rm <t>`) before moving to the next group.
5. **Close:** From the orchestrating session (never a worker), run:
   ```sh
   python3 -I <SKILL_DIR>/../plan-tasks/verify_plan.py docs/tasks/plan-<slug>.md
   ```

## 3. Herdr Safety Rules
- **No recursive delegation:** workers and explorers must never start subagents or `hc` children.
- **Permission / `blocked` status:** if `hc get` or `hc wait` reports `blocked`, run `hc read --lines 40 <t>` and ask the user — never bypass with `hc send --force`.
- **Clean up only yours:** `hc ls` shows all live user terminals; only `kill`/`rm` terminals created by this delegation.
- **Remote machines:** pass `--on <machine>` (or set `"on": "<machine>"` in `routing.json`) when delegating to a remote space.
