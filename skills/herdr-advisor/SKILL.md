---
name: herdr-advisor
description: >-
  Cross-agent read-only strategic advisor via Herdr (`hc`), inspired by Claude Code's `/advisor` and `plan-tasks`'s
  consultant ladder. Lets a fast or low-cost main driver (e.g. OpenCode DeepSeek/GLM, AGY Hydrogen, Claude Haiku)
  consult a stronger read-only model (e.g. Claude Opus) at key decision points with a compact brief,
  persistent terminal reuse, and a strict call cap. TRIGGER when the user asks to enable or use a cross-agent
  advisor, consult Opus from OpenCode or another agent, or mentions "herdr-advisor", "advisor via herdr", or
  "consult stronger model".
---

# Herdr Cross-Agent Advisor

Run from **any** driver harness (OpenCode, AGY, Claude Code, Codex, or shell) and consult **any** stronger read-only advisor (`claude`, `opencode`, `codex`, or `custom`, locally or remotely via `--on <machine>`; `agy` advisors are refused in this release) over `hc` only at high-leverage moments.

## 1. Configure at the Start

Run discovery first:
```sh
python3 -I <SKILL_DIR>/scripts/herdr_advisor.py discover
```
`<SKILL_DIR>` is this file's directory.

- **If `saved_config` exists for `current_harness` (and the user did not ask to redo setup):** ask 1 question (keep the saved `[<current_harness>]` preset — e.g. `Keep saved [opencode] (claude/opus high, max 3 calls, auto)`, recommended — or `Change`).
- **If `saved_config` is null, user picks `Change`, or asks to run/redo setup:** read `<SKILL_DIR>/setup.md` and follow it.

## 2. When to Consult (`auto` mode)

Consult **only** on:
1. **Architecture / commitment:** before committing to a public API, schema, concurrency design, or close trade-off.
2. **Stuck / recurring failure:** after 2 failed attempts on the same bug or test failure.
3. **Pre-finish sanity check:** before declaring a 3+ file change complete (send `git diff --stat` + key risks).

Never consult for routine edits, formatting, or simple file lookups.

**Cheap-driver nudge:** when the driver is a cheap model (Claude Haiku, OpenCode DeepSeek Flash, GLM Flash, or Gemini Flash), consult by turn 2 in `auto` mode as soon as one of the triggers appears — do not wait for the pre-finish check. Never nudge an Opus or Fable driver.

## 3. How to Consult

1. Write a compact brief (`<=150` lines) following `<SKILL_DIR>/brief-template.md` to `/tmp/herdr-advisor/<name>.brief.md`; `<name>` is the advisor name, so two advisors never share a file.
2. Attach evidence with `--evidence <file>` (repeatable, joined in order). Caps: 150 brief lines, 100 evidence lines in total, 260 lines for the whole payload; the script rejects the part that overflows by name, so distill instead of raising the cap.
3. Call `consult`:
   ```sh
   python3 -I <SKILL_DIR>/scripts/herdr_advisor.py consult \
     --name advisor-<slug> --cwd <repo> \
     --brief-file /tmp/herdr-advisor/advisor-<slug>.brief.md \
     --evidence /tmp/herdr-advisor/advisor-<slug>.diffstat.txt \
     [--driver-model "<driver model>"] [--allow-weaker]
   ```
   - Call 1 launches the advisor (read-only per the matrix in section 5), waits for readiness, sends the brief and captures the reply. Follow-up calls with the same `--name` reuse that live terminal via `hc send`, keeping context cached without resending history.
   - The cap counts attempts: a failed send still costs one. `exit 3` means the cap is reached — ask the user before `--force-over-cap`.
   - `--driver-model` (or `HERDR_ADVISOR_DRIVER_MODEL`) enables the pairing guard: an advisor ranking below the driver in the same model family adds a `warnings` entry. Pass `--allow-weaker` only when the user accepts the pairing.
4. Read the result. The advisor answers inside a `<<<ADVISOR <call>>>` … `<<<END <call>>>` block; the script parses it and writes every attempt to `advice_path`. `status` is one of:
   - `reviewed` — follow the `verdict`: `proceed` continue with the plan; `revise` change the plan per the advice, then continue; `escalate` stop and ask the user.
   - `declined` — the advisor lacked context. Send at most one follow-up with the evidence it named (within the cap); otherwise continue and record `advisor: skipped (declined)`.
   - `unavailable` — `hc` could not run, send, or reach the terminal. Continue without advice and record `advisor: skipped (unavailable)`.
   - `unparsed` — no usable block (`reason: timeout` or `bad_status`). Read `advice_path` or `screen_tail`; never apply a verdict. Retry once within the cap only if the missing advice blocks the task; otherwise record `advisor: skipped (unparsed)` and continue.
   - Verify every cited `path:line` in the files before using it. When the advice contradicts the code or the evidence pack, or a step fails after you followed it, record a `conflict` and follow the evidence.
5. Record the decision with `mark` before the first multi-file edit:
   ```sh
   python3 -I <SKILL_DIR>/scripts/herdr_advisor.py mark --name advisor-<slug> --consulted
   python3 -I <SKILL_DIR>/scripts/herdr_advisor.py mark --name advisor-<slug> --skipped "<reason>"
   python3 -I <SKILL_DIR>/scripts/herdr_advisor.py mark --name advisor-<slug> --conflict "<reason>"
   ```
   `consult` already records `consulted`; `conflict` is for advice you did not follow because the code, the evidence, or a failed step contradicted it. Keep the checklist line in your output: `advisor: consulted` or `advisor: skipped (<reason>)`.

## 4. Close When Finished

Always clean up the advisor terminal when the task finishes:
```sh
python3 -I <SKILL_DIR>/scripts/herdr_advisor.py close --name advisor-<slug>
```
`close` is idempotent: a missing terminal or state is not an error, so run it twice if unsure. Call files and marks are kept unless you pass `--purge`.

## 5. Safety Rules

- Read-only matrix:
  - `claude`: `--tools Read,Grep,Glob` — strict.
  - `codex`: `--sandbox read-only` — strict.
  - `opencode`: private `herdr-advisor` agent with `*` denied (read/grep/glob/list allowed) under `--standalone` — strict.
  - `agy`: refused in this release. Plan mode stops at a plan-approval dialog ("Please confirm if you want me to proceed") and strict permissions block reads, so no strict answering mode exists; `build_advisor_argv('agy')` raises `agy advisor cannot be made read-only` (fail closed).
  - `custom`: arbitrary command, nothing can enforce read-only. `consult` refuses it unless `advisor.allow_writable: true` or `--allow-writable-advisor`, and it is never called read-only (`read_only: false`).
- Never ask the advisor to edit files or run mutating commands; a reply that only plans is correct.
- If `hc` reports `blocked` (e.g. a startup trust prompt or permission dialog), run `hc read --lines 40 <target>` and ask the user — never bypass with `hc send --force`.
- Only `close` terminals created for this task (`hc ls` lists all live user terminals).
