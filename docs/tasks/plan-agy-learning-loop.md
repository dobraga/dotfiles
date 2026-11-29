# Plan: skill-usage tracking + learning-loop nudge for Antigravity (agy)

## Context / why
- `plan-hermes-learning-loop.md` (commit b8d6162) added `skill_usage.py` (usage counting, report, prune) and `skill-nudge.py` (suggests `/skill-evolve`), both for Claude Code only. Its non-goals say: "AGY has no Skill tool ... Until then, AGY-only skills must be pinned."
- AGY loads the same `skills/` (`~/.gemini/skills` -> `dotfiles/skills`) and is used heavily (357 CLI transcripts, `/commit` typed 68 times). Skills that only AGY uses look unused to `report`, so `prune` would archive them after 30 days unless they are pinned.
- What we know before the probe (read-only sources, still to be confirmed with real payloads in T1):
  - **AGY's own hook docs** (`~/.gemini/antigravity-cli/builtin/skills/agy-customizations/docs/hooks.md`):
    - every payload carries `conversationId`, `transcriptPath`, `lastUserInput`, `hookEventName` and `cwd`;
    - the events are SessionStart, PreToolUse, PostToolUse, PreInvocation (`invocationNum`), PostInvocation and Stop;
    - Stop returns only `decision`/`reason`, and the `reason` reaches the model only when `decision` is `continue`;
    - `injectSteps[].systemMessage` with `metadata.user_markdown` and an empty `systemMessage` "shows markdown to the user that the model never reads". It is allowed on SessionStart, PreInvocation and PostInvocation;
    - the docs say: "Hooks run synchronously ... (no async execution)".
  - **Transcripts** (`~/.gemini/antigravity-cli/brain/<conv>/.system_generated/logs/transcript.jsonl`): one JSON step per line (`type`, `source`, `content`, `tool_calls[{name,args}]`). The `args` values are JSON-encoded strings. There is no skill tool:
    - the model reads a skill with `view_file` (`AbsolutePath`, sometimes `IsSkillFile:"true"`) or `read_file` (`Path`) on `~/.gemini/skills/<name>/SKILL.md`;
    - a typed `/name` inlines the skill into `USER_INPUT` (`<SKILL>The user has explicitly invoked the (name) skill`) with no file read.

## Scope
- Repo `~/src/dotfiles`, branch `master`. Do not commit unless asked. Leave the unrelated dirty `herdr-app/keys.json` and `.claude/hooks/notify.log.*` alone.
- Edited, in dual mode (Claude behaviour and its tests stay unchanged):
  - `.claude/hooks/skill_usage.py`, `.claude/hooks/skill-nudge.py` and their tests;
  - `.gemini/hooks.json` (one new named hook `skill-learning`);
  - `tests/test_agy_hooks.py` (the merge test's key set);
  - one line in `skills/skill-evolve/SKILL.md`.
- Generated: `~/.gemini/config/hooks.json`, through the existing `.gemini/merge_hooks.py`. No change to `install_dotfiles.sh`: its step at line 188 already merges, and `hooks/` is already symlinked.

## Non-goals
- No auto-run of `/skill-evolve` or of prune, and no Stop `decision:"continue"`. Never use `errorMessage` as a nudge.
- No new forked AGY scripts (`agy-skill-*.py`), no counting of builtin or project-local `.agents/skills`, no transcript backfill.
- No change to `skills/.pinned`. Pins keep covering AGY-only skills until AGY counting has run for 30 days (see the todo).

## Design decisions (frozen only after T1; each names the T1 finding it depends on)
**D1. Skill use on AGY = PostToolUse `view_file|read_file` + PreInvocation (F-a).**
- `skill_usage.py record` gains an AGY branch, detected from the payload keys (`conversationId`/`toolCall`/`hookEventName`) or a `--agy` flag. In AGY mode it always prints `{}`.
- It counts `<name>` only when `toolCall.args.AbsolutePath|Path` resolves (realpath, after JSON-unquoting) to `skills_dir()/<name>/SKILL.md`. This shuts out builtin and project-local skills. It skips the call if `error` is set.
- A typed `/name` is counted on PreInvocation when `invocationNum == 0`. The name is the first `/token` of `lastUserInput`, or the `invoked the (name) skill` pattern if `lastUserInput` arrives expanded.
- Claude's `extract_name` path stays as it is.

**D2. Nudge delivery = user-only `injectSteps`, never Stop (F-b).**
- `skill-nudge.py --agy` emits `{"injectSteps":[{"systemMessage":{"systemMessage":"","metadata":{"user_markdown":"skill-evolve: ..."}}}]}`.
- It runs on **PostInvocation** (branch P). Decision rule: if T1 shows that a PostInvocation injection is not rendered, or that it triggers an extra model call, use **branch S** instead: the Stop hook writes a pending marker into the existing state file, and the next PreInvocation flushes it. That is the same spool pattern as `agy-check-code.sh` -> `agy-flush-feedback.sh`.
- If neither branch is user-only, T3 is dropped and the nudge stays Claude-only (Q1).
- Claude keeps `{"systemMessage": ...}` on Stop. AGY mode never emits a top-level `systemMessage`; F-b records what AGY does with one.

**D3. Count from `transcriptPath`, not a PreToolUse state file (F-c).**
- Hooks are synchronous, so a `PreToolUse "*"` counter would spawn a process before every tool call (27k `run_command` calls in the transcripts). The transcript also gives the corrections and the skill-evolve boundary for free, and that trade-off was already accepted for Claude (hermes D5).
- `scan()` gains an AGY branch:
  - calls: count the `tool_calls` entries;
  - corrections: the existing `CORRECTION_RE` on the `<USER_REQUEST>` text of `USER_INPUT` steps only, never `ADDITIONAL_METADATA` (it holds skill bodies);
  - boundary: a `USER_INPUT` with `invoked the (skill-evolve) skill` or a leading `/skill-evolve`, or a `view_file`/`read_file` of `skill-evolve/SKILL.md`.
- Decision rule: if T1 finds `transcriptPath` missing, pointing somewhere else, or behind (the last step not yet written when the hook runs), switch to **branch C**:
  - a `PostToolUse "*"` entry `skill-nudge.py --agy count` bumps a counter in the same state file;
  - corrections come from `lastUserInput` at `invocationNum == 0`.

**D4. Async (F-d).** Recommended: assume none. Every new AGY handler exits early, with `timeout: 5`. If T1 shows that `"async": true` is honoured, it changes nothing: the hooks are already fast.

**D5. Wiring: a single named hook `skill-learning` in `.gemini/hooks.json`.**
- Disabling it with `"enabled": false` survives a merge. The thresholds are the same env vars as Claude.
- The merge never deletes keys (see Rollback).

## Open questions (recommended answer first)
1. **No user-only path in T1.** *Rec: ship counting only and leave the nudge Claude-only.* The alternatives (`errorMessage`, Stop `continue`) either show the nudge as an error or cost a model turn.
2. **Nudge count source.** *Rec: transcript (D3).* The alternative is branch C from day one: no undocumented format to parse, but one process per tool call.
3. **Count typed `/name` through a PreInvocation handler.** *Rec: yes.* `/commit` is AGY's most used skill and is never file-read. The cost is one early-exit Python start per model call.
4. **Thresholds.** *Rec: the same `SKILL_NUDGE_CALLS` (40) and `SKILL_NUDGE_CORRECTION_CALLS` (10) as Claude.* Separate `AGY_*` values would mean more knobs for no shown need.

## Task Table
| task | effort | model | owns (files) | depends on | group |
|---|---|---|---|---|---|
| T1 Probe real AGY payloads (steps below) and write `## Findings` F-a..F-f into this plan, marking the D1-D4 branch each decision rule picks. Remove every probe hook and temp file afterwards | high | mid | `docs/tasks/plan-agy-learning-loop.md` (Findings only); temp only: `$XDG_RUNTIME_DIR/agy-probe/`, the temporary `agy-probe` key in `~/.gemini/config/hooks.json` (backed up first, removed after) | - | A |
| T2 `skill_usage.py` AGY branch (D1) + tests: view_file/read_file paths (plain and JSON-quoted, via `~/.gemini/skills` symlink), builtin and `.agents/skills` ignored, `error` skipped, PreInvocation `/name` only at `invocationNum 0`, AGY prints `{}`, Claude tests unchanged | med | mid | `.claude/hooks/skill_usage.py`, `tests/test_skill_usage.py` | T1 | B |
| T3 `skill-nudge.py` AGY branch per the D2/D3 branches T1 picked + tests on a synthetic AGY transcript fixture: threshold, correction only inside `<USER_REQUEST>`, the 3 boundary forms, no repeat, fail-open prints `{}`. Skipped if Q1 applies | med | mid | `.claude/hooks/skill-nudge.py`, `tests/test_skill_nudge.py` | T1 | B |
| T4 Add `skill-learning` to `.gemini/hooks.json` (D5, the entries T1 picked, timeout 5); add it to the merge test's key set; change skill-evolve's "When to run" line to "the hook `skill-nudge.py` (Claude Stop, AGY PostInvocation)" and Step 1 to "Skill calls, `/name` commands, SKILL.md views"; run `python3 .gemini/merge_hooks.py .gemini/hooks.json ~/.gemini/config/hooks.json` | med | cheap | `.gemini/hooks.json`, `tests/test_agy_hooks.py`, `skills/skill-evolve/SKILL.md`, `~/.gemini/config/hooks.json` (generated) | T2, T3 | C |
| T5 verify: run every Verification command and send failures to the owner | low | cheap | read-only | T1-T4 | D |

### T1 probe steps (nothing is designed until these are done)
1. Write `$XDG_RUNTIME_DIR/agy-probe/probe.sh`. It appends `{event, ts, payload}` to `payloads.jsonl` and prints the reply for that event from `reply-<event>.json`. If there is no reply file, the default is `{}`, `{"decision":"allow"}` for PreToolUse or `{"decision":""}` for Stop.
2. Register it for all 6 events (PreToolUse and PostToolUse with matcher `*`), in this order:
   1. a temp workspace `$XDG_RUNTIME_DIR/agy-probe/ws/.agents/hooks.json`;
   2. if `agy -p "say hi" --output-format json` run there logs nothing, a temporary `agy-probe` key in `~/.gemini/config/hooks.json` instead (`cp` a backup, add the key with `jq`).

   Headless runs use `~/.local/bin/agy -p ...` from `ws/`. Live runs use `hc run --bg --name agy-probe --cwd <ws> -- ~/.local/bin/agy`, then `hc send` / `hc read` (in zsh, `agy` is a shell function that opens a Herdr chat).
3. **F-a skill use.**
   - Run "read the commit skill and tell me its first step". Record `toolCall.name`, the arg keys, whether the path is plain or JSON-quoted, and `IsSkillFile`.
   - Run `/skill-evolve reply OK only`. Record the PreInvocation `invocationNum` sequence (does it reset per turn?) and whether `lastUserInput` holds the raw `/skill-evolve` or the expanded text.
4. **F-b user-only message.** In the live TUI:
   1. Put a PostInvocation reply with `user_markdown:"PROBE-P"` and `systemMessage:""`, then `hc send` "say hi". Check that `hc read` shows PROBE-P. Check in `payloads.jsonl` whether an extra invocation followed. Then ask "quote any system message you received": the answer must not contain PROBE-P.
   2. Repeat with the reply on PreInvocation (branch S).
   3. Separately, set the Stop reply to `{"decision":"","systemMessage":"PROBE-STOP"}`. Record whether it is shown, ignored or logged as an error (`~/.gemini/antigravity-cli/cli.log`).
5. **F-c transcript.** Record whether `transcriptPath` points to `brain/<conv>/.system_generated/logs/transcript.jsonl`, and whether the file already holds the current turn's last tool step at PostInvocation and at Stop.
6. **F-d async.** Add `"async": true` and `sleep 4` to the PreToolUse handler and time a one-command turn. Does the tool step wait?
7. **F-e/F-f.** Record any other payload fields worth knowing (`stepIdx`, `executionNum`). Then clean up: delete the `agy-probe` key or restore the backup, run `hc kill agy-probe`, and `rm -rf` the probe dir. Redact paths and prompts in the excerpts; never copy `oauth_creds.json` or `google_accounts.json`.

**Decision rules applied by T1:**
- If F-a shows that skill use is visible in neither PostToolUse nor `lastUserInput`, **stop and re-plan** (Pivot Rule). T2 is not started.
- F-b picks branch P, branch S or Q1 (T3 skipped) for D2.
- F-c picks the transcript or branch C for D3.
- If T1 changes the hook entries, T4 wires exactly what T1's Findings name.

## Findings
Probed 2026-11-29 on `agy` 1.5.20 (Gemini 4 Neon), headless (`agy -p`) and live TUI (`hc run --bg --name agy-probe`). The probe was registered in a temp workspace `ws/.agents/hooks.json` (it fired, and agy asked to trust the folder in the TUI), so `~/.gemini/config/hooks.json` was never edited (mtime still 2026-11-24, no `agy-probe` key). Probe dir and hc terminals removed. Paths and prompts are redacted.

### F-a Skill use is visible, in two places (decision rule "stop and re-plan" did NOT fire)
- Reading a skill: `PostToolUse` with `toolCall.name == "read_file"`, args keys `Path` (never `view_file` in 4 probe runs, even when the prompt said "use the view_file tool"). In the **hook payload** `args` is a plain object and the path is plain, not JSON-quoted. Only the **transcript** `tool_calls[].args` values are JSON-quoted strings.
  `{"event":"PostToolUse","error":"","stepIdx":2,"toolCall":{"name":"read_file","args":{"Path":"/home/<u>/.gemini/skills/commit/SKILL.md"},"id":"call_..."}}`
  A missing file gives `"error":"file does not exist"` (empty string on success), so `error != ""` is the skip condition.
- History shows the model also uses `view_file` (`AbsolutePath`, sometimes `IsSkillFile`) and other tools (`replace`, `write`) on SKILL.md paths, and often relative or project-local forms (`skills/NAME/SKILL.md`, `.gemini/skills/NAME/SKILL.md`, `<project>/.agents/skills/...`, `builtin/skills/...`). Keep the matcher `view_file|read_file`, resolve relative paths against the payload `cwd`, then realpath-match `skills_dir()/<name>/SKILL.md`.
- Typed `/name` in the real TUI and in `-p`: `lastUserInput` is the **raw** text, never expanded: `"lastUserInput":"/skill-evolve reply ok only"`. No read tool call follows (the skill is inlined in the transcript `USER_INPUT`, `<USER_REQUEST>/skill-evolve ...</USER_REQUEST>` plus `<SKILL>The user has explicitly invoked the (skill-evolve) skill` inside `ADDITIONAL_METADATA`). So D1's `invoked the (name) skill` fallback is not needed on the hook side (it stays valid for transcript parsing in D3).
- Messages sent by `hc send` arrive wrapped: `lastUserInput:"<hc from=\"t14d\">/skill-evolve reply OK only</hc>"`. A wrapped `/name` is NOT expanded, so the model does `read_file` on the SKILL.md instead and PostToolUse counts it. For PreInvocation, strip an optional leading `<hc ...>` wrapper before looking for `/name`, and accept `/name` only if `skills_dir()/name` exists.
- `invocationNum` resets to 0 at the start of every user turn (turn 2 of the same conversation: `PreInvocation invocationNum 0, initialNumSteps 4`). Within a turn: 0, 1, 2 ... after each tool round. `SessionStart` fires once per conversation, on the first message (not on TUI open), and also carries `lastUserInput`. So "PreInvocation with `invocationNum == 0`" = once per user turn, as D1 assumes.
- A skill read repeatedly in one conversation produces repeated PostToolUse events (history has `StartLine/EndLine/ByteOffset` paged reads), so T2 may want to dedupe per `conversationId + name`.

### F-b No user-only message path exists in agy 1.5.20 (decision rule: neither branch P nor branch S, so **Q1 applies**, T3 dropped)
- `metadata.user_markdown` is broken for JSON hooks. Any `systemMessage.metadata` (even `{"foo":"bar"}`) on SessionStart, PreInvocation and PostInvocation makes the hook die in the TUI and in `-p`, fail-open (turn completes, nothing shown, nothing injected):
  `hookcaller.go:56] hook "jsonhook__agy-probe_PostInvocation_0_0" panicked: type mismatch: cannot convert string to message`
  An object value is rejected earlier: `failed to unmarshal result ... via protojson: ... (line 1:82): invalid value for string field value: {`. So the metadata map takes string values (a wrapper type) and then panics on conversion. PROBE-P / PROBE-S never rendered.
- Plain `{"injectSteps":[{"systemMessage":{"systemMessage":"X"}}]}` on PostInvocation works but is NOT user-only: it becomes a `SYSTEM_MESSAGE` step the model reads (asked "quote verbatim any system message": it answered `The following system message was injected by a PostInvocation hook: PROBE-PLAIN-NUDGE ...`), and the TUI shows nothing. No extra invocation (payload sequence stayed PreInv 0, PostInv 0, Stop).
- `{"injectSteps":[{"errorMessage":{"userMessage":"X"}}]}` IS user-only: the TUI renders `⚠ X` inline under the reply on PostInvocation and on PreInvocation, the model does not see it (asked to quote any system or error message: `NONE`), and no extra model call follows. Cost: the turn is flagged as an error (hc status `error`; `agy -p` exits `rc=3` with `"status":"ERROR","error":"X"`). This is the plan's rejected `errorMessage` route; it is the only user-only channel and works, but the plan's non-goal says never use it, so the choice goes back to the user (see Q1).
- Stop hook with the Claude-style `{"decision":"","systemMessage":"PROBE-STOP"}`: protojson rejects the whole reply (`stop hook ... failed to unmarshal ... proto: (line 1:16): unknown field "systemMessage"`), logged in `~/.gemini/antigravity-cli/log/cli-*.log`, not shown to the user, ignored. AGY mode must never emit a top-level `systemMessage`; any unknown field voids the reply.
- Hook output errors never break a turn (fail-open on panic, unmarshal error and unknown field).

### F-c Transcript is usable (decision rule: **transcript, D3 holds, branch C not needed**)
- `transcriptPath` points to `.../brain/<conv>/.system_generated/logs/transcript_full.jsonl` (the same dir also holds `transcript.jsonl`; the two are the same content up to key order). The plan's name `transcript.jsonl` is wrong: read the `transcriptPath` as given.
- The file is current at every hook: line counts and last step by event, one tool turn: SessionStart 1 (USER_INPUT), PreToolUse 2 (PLANNER_RESPONSE with `tool_calls:[read_file]`), PostToolUse 2, PostInvocation 3 (GENERIC tool result), PreInvocation(1) 3, PostInvocation(1) 4 (PLANNER_RESPONSE), Stop 4. The current turn's last tool call is already there at PostToolUse, and the final reply is there at PostInvocation and Stop.
- Transcript `args` values are JSON-quoted (`"Path":"\"/home/<u>/.gemini/skills/commit/SKILL.md\""`), unlike the hook payload; steps carry `step_index`, `type` (USER_INPUT, PLANNER_RESPONSE, GENERIC, SYSTEM_MESSAGE), `source`.

### F-d Async is not honoured (D4 holds, assume sync)
PreToolUse handler with `sleep 4`: PostToolUse arrived 4.03 s after PreToolUse with `"async": true` set, 4.03 s without it, 0.03 s with no sleep. The tool step waits either way. Keep every handler fast, `timeout: 5`.

### F-e Payload fields (all events carry `conversationId`, `cwd`, `hookEventName`, `lastUserInput`, `modelName`, `transcriptPath`; `workspacePaths` and `artifactDirectoryPath` present)
- SessionStart: common fields only. PreInvocation / PostInvocation: `invocationNum`, `initialNumSteps` (count of steps when the invocation started). PreToolUse / PostToolUse: `stepIdx`, `toolCall{id,name,args}`, PostToolUse also `error` (string, `""` on success; absent on PreToolUse). Stop: `continuationActive:false`, `error:""`, `executionNum:0`, `fullyIdle:true`, `terminationReason:"NO_TOOL_CALL"`.
- PostToolUse carries no tool output. `modelName` here is `gemini-4-neon-high`.

### F-f Other
- Workspace `.agents/hooks.json` is picked up alongside the global file; the TUI asks "Do you trust the contents of this project?" once per new folder.
- Each agy process writes its own `~/.gemini/antigravity-cli/log/cli-<ts>.log` (`cli.log` is a symlink to the newest). Hook errors are only there.
- Probe leftovers outside the probe dir: ~15 small conversations under `~/.gemini/antigravity-cli/brain/` (agy-owned data, left alone).

**Decision rules fired:** F-a no stop. F-b: neither P nor S is user-only, so Q1 applies and T3 is dropped unless the user explicitly accepts the `errorMessage` route. F-c: transcript (D3), not branch C. F-d: no change. **Changes for T2-T4:** (T2) hook args are plain objects, resolve relative paths against `cwd`, skip when `error != ""`, parse PreInvocation `/name` from raw `lastUserInput` after stripping an optional `<hc ...>` wrapper and require the skill dir to exist, optionally dedupe per conversation; (T3, only if Q1 is overridden) use `transcriptPath` as given, AGY mode emits only `{}` or `injectSteps`, never a top-level `systemMessage`, never `metadata`; the nudge would go through `errorMessage` (turn flagged as error); (T4) wire `skill-learning` with PostToolUse `view_file|read_file` and PreInvocation only, plus PostInvocation only if T3 is kept; update the skill-evolve "When to run" line only if T3 is kept.

## Verification (T5 runs all; owner in brackets)
- `cd ~/src/dotfiles && grep -q '^## Findings' docs/tasks/plan-agy-learning-loop.md && grep -c '^### F-' docs/tasks/plan-agy-learning-loop.md` is ≥ 4 [T1]
- `jq -e 'has("agy-probe") | not' ~/.gemini/config/hooks.json && test ! -e "$XDG_RUNTIME_DIR/agy-probe"` [T1]
- `python3 -m unittest discover -s tests -p 'test_skill_*.py'` [T2, T3]
- `python3 -m unittest discover -s tests` (the agy, notify and merge tests still pass) [T4]
- `uvx ruff check .claude/hooks/skill_usage.py .claude/hooks/skill-nudge.py` [T2, T3]
- AGY record smoke test: `d=$(mktemp -d); mkdir $d/demo; touch $d/demo/SKILL.md; printf '{"conversationId":"v","hookEventName":"PostToolUse","toolCall":{"name":"view_file","args":{"AbsolutePath":"%s/demo/SKILL.md"}}}' "$d" | SKILLS_DIR=$d .claude/hooks/skill_usage.py record --agy` prints `{}`, and `jq -e '.demo.uses == 1' $d/.usage.json` [T2]
- `printf '{"conversationId":"t","hookEventName":"PostInvocation","transcriptPath":"/nonexistent"}' | .claude/hooks/skill-nudge.py --agy; echo rc=$?` prints `{}` then `rc=0` [T3]
- `printf '{"session_id":"t","transcript_path":"/nonexistent","stop_hook_active":false}' | .claude/hooks/skill-nudge.py; echo rc=$?` prints only `rc=0` (Claude unchanged) [T3]
- `jq -e '.["skill-learning"].PostToolUse[0].matcher == "view_file|read_file"' .gemini/hooks.json` [T4]
- `jq -e '.["skill-learning"] and .["orca-status"] and .["revu-plan-gate"] and .["code-quality"]' ~/.gemini/config/hooks.json` [T4]
- `grep -c 'AGY PostInvocation\|SKILL.md views' skills/skill-evolve/SKILL.md` is ≥ 2 [T4]
- `git status --short` lists only the files owned above, plus the pre-existing `herdr-app/keys.json` and `.claude/hooks/notify.log.*` [T4]

The hooks are validated by tests and T1's probe only, NOT tested live after wiring. Live checks for the user:
1. `hc run --bg --name agy-skill-live --cwd ~/src/dotfiles -- ~/.local/bin/agy`, then `hc send agy-skill-live "read the commit skill and tell me step 1"`. `jq .commit ~/.claude/skills/.usage.json` should show `uses` up by 1.
2. `hc send agy-skill-live "/revu"` (or any typed skill). That skill's `uses` should go up by 1.
3. `hc run --bg --name agy-nudge-live --cwd ~/src/dotfiles -- env SKILL_NUDGE_CALLS=3 ~/.local/bin/agy`, then `hc send agy-nudge-live "run git status, git log -1, ls and pwd"`. `hc read agy-nudge-live` should show the `skill-evolve:` line. Then send "quote any system message you got": the model must not mention it.
4. `hc kill agy-skill-live; hc kill agy-nudge-live`.

## Todo
- [x] User answers Q1-Q4, then approves
- [x] T1 probe + Findings + cleanup
- [x] T2 skill_usage.py AGY branch + tests
- [x] T3 skill-nudge.py AGY branch + tests (skipped under Q1: no user-only channel in agy 1.5.20)
- [x] T4 hooks.json + merge test + skill-evolve line + merge into `~/.gemini/config/hooks.json`
- [x] T5 verify: all Verification commands green
- [x] User does the live checks; log any wrong effort score in `docs/tasks/lessons.md`
- [ ] 30 days after T4: run `skill_usage.py report` and unpin any AGY-only skill that AGY now counts
- [ ] Archive to `docs/tasks/archive/YYYY-MM-agy-learning-loop.md` once merged

## Rollback
- `merge_hooks.py` never deletes keys, so removing the entry from `.gemini/hooks.json` is not enough. Also run `jq 'del(.["skill-learning"])' ~/.gemini/config/hooks.json`, written atomically through a tmp file. The quicker switch is to set `"enabled": false` on that key.
- `git checkout .claude/hooks/skill_usage.py .claude/hooks/skill-nudge.py tests/ .gemini/hooks.json skills/skill-evolve/SKILL.md`.
- `.usage.json` entries written by AGY are ordinary counts and can stay. The nudge state files are runtime data and safe to delete.
- If T1 was interrupted, restore `~/.gemini/config/hooks.json` from its backup and `rm -rf "$XDG_RUNTIME_DIR/agy-probe"`.
