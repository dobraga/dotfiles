# Plan: learning-loop nudge + skill lifecycle (ideas from hermes-agent)

## Context / why
- `/skill-evolve` only runs when someone remembers it. Transcripts show 8 typed `/skill-evolve` runs and 1 Skill-tool run in about 30 days, while the Post-Mortem rule in `AGENTS.md` asks for one after every corrected task.
- `skills/` has 29 tracked skills and no usage data, so nothing tells us which skills are dead weight. Each one adds trigger text to every session.
- hermes-agent (read-only source, never run) solves both problems:
  - **Review cadence.** `agent/review_signals.py` and `agent_init.py` count tool iterations since the last skill review (`skills.creation_nudge_interval`, default 10) and user turns since the last memory review (`memory.nudge_interval`, default 10). When a counter is due, a background review starts with `_SKILL_REVIEW_PROMPT`.
  - **Lifecycle curator.** `tools/skill_usage.py` and `agent/curator.py` keep usage in a side file (`skills/.usage.json`, not frontmatter). Skills go active -> stale (14 d) -> archived (30 d) and are moved, never deleted. Pinned skills are exempt. A never-used skill keeps a grace period because its clock starts at first sight. A tar backup and a dry-run come before any change.
- We take the deterministic parts and leave out the LLM ones. We do not copy the auto-run, the "be ACTIVE" push, or LLM consolidation.

## Scope
- Repo `~/src/dotfiles`, branch `master`. Do not commit unless asked. Leave the unrelated dirty `herdr-app/keys.json` alone.
- New: `.claude/hooks/skill_usage.py`, `.claude/hooks/skill-nudge.py`, `tests/test_skill_usage.py`, `tests/test_skill_nudge.py`, `skills/.pinned`.
- Edited: `.claude/settings.json` (3 hook entries), `.gitignore` (1 line), `skills/skill-evolve/SKILL.md`.
- Claude Code only. `install_dotfiles.sh` needs no change: it already runs `chmod +x .claude/hooks/*` and symlinks `hooks/` and `skills/`.

## Non-goals
- Automatic review runs or automatic archiving. The user triggers both.
- LLM merging or consolidation of skills. Edits to frontmatter.
- Antigravity hooks. AGY has no Skill tool and is a follow-up if wanted. Until then, AGY-only skills must be pinned.
- A tar snapshot step: git plus move-to-trash already cover recovery (see D4). A rollback CLI.
- A statusline or Herdr gauge for `lessons.md`.

## Design decisions
**D1. Usage source: hooks, not transcripts.** The transcripts in `~/.claude/projects/*.jsonl` do record usage:
- a `tool_use` block with `name:"Skill"` and `input.skill`;
- a user message containing `<command-name>/x</command-name>` for typed commands.

Scanning them is fast, but they are an undocumented internal format. They are also cleaned up after `cleanupPeriodDays` (the oldest file is 2026-10-29, so about 30 days). That equals the archive window, so a lower setting would wrongly archive skills. The hooks use documented payloads (`tool_name` and `tool_input` on PostToolUse, `prompt` on UserPromptSubmit) and persist past cleanup. One script, `skill_usage.py record`, serves both hooks:
- PostToolUse, matcher `Skill`, counts `tool_input.skill`;
- UserPromptSubmit counts the first token of a `/name` prompt.

It counts only names that have a `skills/<name>/SKILL.md`, so plugin skills such as `claude-mem:do` are ignored. Built-in commands such as `/clear` and `/model` fall out for the same reason.

**D2. `skills/.usage.json`** (gitignored, per machine) is shaped `{name: {uses, last_used, first_seen}}`. Writes are atomic (tmp file plus `os.replace`) under `fcntl.flock`, and any error fails open: the hook exits 0 silently.

**D3. Lifecycle is computed, not stored.**
- The anchor is `last_used`, or else `first_seen`. `first_seen` is set the first time `report` or `prune` sees the skill.
- A skill is stale at 14 d past its anchor and an archive candidate at 30 d. Both thresholds are overridable by env.
- A never-used skill gets its grace period from `first_seen`. After install, nothing can archive for 30 days.
- Pins come from tracked `skills/.pinned`, one name per line. The default list is `skill-evolve`, `plan-tasks`, `revu` (named in AGENTS.md or hooks) and `browser-harness` (rewritten by the installer).
- Dot dirs and `synced/` are skipped.

**D4. Archive = move, dry-run by default.**
- `skill_usage.py prune` only prints candidates.
- `prune --apply [names...]` moves each candidate to `skills/.trash/<UTC-ts>/<name>/` and prints the `mv` that restores it.
- `skills/.trash/` already exists and is gitignored. Claude Code does not load skills from it (a trashed `emr-data-notice` is there and not listed).
- Tracked skills stay in git history, so a tar backup would be a third copy.

**D5. Nudge = Stop hook `skill-nudge.py`, no state in the model.** The hook reads its own `transcript_path`, a documented field. It starts after the last review, meaning the last Skill call with `skill-evolve` or the last typed `/skill-evolve`. From there it counts:
- the main thread's `tool_use` blocks (not subagent ones);
- human prompts that match a correction regex. The regex is seeded from the hermes signal list ("stop doing", "too verbose", "don't", "I said", "remember this", "from now on") plus PT ("não faça", "pare de", "errado", "já falei", "de novo", "a partir de agora").

The hook prints `{"systemMessage": "..."}`, shown to the **user only**. It never blocks and never adds a model turn. A per-session file under `${XDG_RUNTIME_DIR:-/tmp}/claude-skill-nudge-$UID/` stores the counts at the last nudge, so the hook does not nag on every Stop. `stop_hook_active=true`, `SKILL_NUDGE=0` or any error makes it exit 0 silently.

**D6. skill-evolve edits.** These come from diffing our skill against `_SKILL_REVIEW_PROMPT`, `_LESSON_LAYER_BLOCK` and `_DO_NOT_CAPTURE_BLOCK`. We keep "it proposes; the user decides" and we reject "be ACTIVE" and "a pass that does nothing is a miss": "nothing to save" stays a normal outcome. Exact edits for T3:
1. *When to run*: add the line "The Stop hook `skill-nudge.py` suggests a run after many tool calls or a correction; it never runs it." Add two bullets:
   - "the user corrected style, format or verbosity ('stop doing X', 'too long'): the lesson goes into the skill for that kind of task, not only memory";
   - "a skill loaded this session was wrong, missing a step or outdated."
2. *Step 1*: add "List the skills loaded this session (Skill calls, `/name` commands): they are the first place to look."
3. *Step 2 table*: split the row "A preference of the user or a fact about them -> Memory" into two rows:
   - "A preference about how a kind of task is done -> **Edit that skill** (order below)";
   - "A fact about the user, or a preference across all work -> Memory".
4. *Step 2*: add the order for skill changes (take the first that fits):
   1. edit a skill loaded this session;
   2. edit an existing broader skill covering that kind of task (a step, a pitfall, a wider trigger);
   3. add a topical `references/<topic>.md` to it, with a one-line pointer in SKILL.md, never one file per session;
   4. a new skill named for the kind of task, never for today's task (no PR number, error string or "fix-X").
5. *Step 3 rules*: add four rules:
   - "**Fix in place**: edit the sentence that misled; never append 'UPDATE:' below it";
   - "**Re-read before you diff**: open the skill file fresh, the copy in context may be stale";
   - "**Attach a pitfall to the step it affects**";
   - "**Do not repeat always-loaded context** (AGENTS.md, tool descriptions)."
6. *Guardrails*: add "Do not capture setup failures (missing binary, credentials: capture the fix in a setup skill instead), claims that a tool 'does not work', transient errors fixed by a retry, or the dead ends of a session that never found a working method." Extend the "second sign" rule with: "...unless the user said it is a rule ('always', 'from now on', 'sempre', 'nunca')".
7. New *step 6, Stale skills*: "Run `~/.claude/hooks/skill_usage.py report`. List stale and archive-due skills. Archive only with the user's yes (`prune --apply <name>`)."
8. *lessons.md gauge* (only if Q5 = yes): add to step 2's lessons line "Report `lessons.md: N/40 lines`. Past 40, merge or promote lessons (to a skill, a hook or an AGENTS.md line) before adding one." This is hermes's capped memory with a visible gauge, done as one line with no tooling.

Budget: SKILL.md grows by at most about 220 words (857 words now). If it grows more, trim the older wording.

## Open questions (recommended answer first)
1. **How the nudge is delivered.** *Rec: `systemMessage` to the user only.* The alternative is a Stop block (exit 2 / `reason`), which makes the model suggest it: it costs a turn and risks the model running the review itself.
2. **Thresholds.** *Rec:*
   - nudge at 40 or more tool calls since the last review, or at a correction phrase with 10 or more tool calls;
   - re-nudge every further 40 calls or on a new correction;
   - all values set by env.

   hermes's 10 is per model iteration, too noisy for Claude Code tool calls.
3. **Usage source** (D1). *Rec: hooks, with no transcript backfill.* The clock starts at install, so nothing archives for 30 days. The alternative is a one-time `--backfill` from transcripts (about 20 more lines).
4. **Where pins live.** *Rec: tracked `skills/.pinned`*, versioned and shared across machines. The alternative is a `pinned` field in the gitignored `.usage.json`.
5. **lessons.md cap** (edit 8). *Rec: yes, the one-line 40-line soft cap in skill-evolve.* The alternative is to leave it out: today's file is 25 lines and 4.8 KB.

## Task Table
| task | effort | model | owns (files) | depends on | group |
|---|---|---|---|---|---|
| T1 `skill_usage.py` (`record` / `report` / `prune [--apply]`, D1-D4) + unit tests on a temp `SKILLS_DIR` + `.pinned` + gitignore `skills/.usage.json` | med | mid | `.claude/hooks/skill_usage.py`, `tests/test_skill_usage.py`, `skills/.pinned`, `.gitignore` | - | A |
| T2 `skill-nudge.py` Stop hook (D5) + unit tests on fixture JSONL transcripts | med | mid | `.claude/hooks/skill-nudge.py`, `tests/test_skill_nudge.py` | - | A |
| T3 skill-evolve edits 1-7 (+8 if Q5 = yes) exactly as in D6 | low | mid | `skills/skill-evolve/SKILL.md` | - | A |
| T4 wire hooks in settings: PostToolUse `Skill` and UserPromptSubmit -> `~/.claude/hooks/skill_usage.py record`; Stop -> `~/.claude/hooks/skill-nudge.py`; timeout 5 each; leave the orca/revu entries untouched | med | cheap | `.claude/settings.json` | T1, T2 | B |
| T5 verify: run every Verification command, send failures to the owner | low | cheap | read-only | T1-T4 | C |

## Verification (T5 runs all; owner in brackets)
- `cd ~/src/dotfiles && python3 -m unittest discover -s tests -p 'test_skill_*.py'` [T1, T2]
  - T1's tests cover: record from both payload shapes, unknown and plugin names ignored, the stale and archive math, never-used grace, pins, dry-run moving nothing, `--apply` moving to `.trash/<ts>/`.
  - T2's tests cover: the boundary at the last skill-evolve run, the threshold, the correction regex in EN and PT, no repeat nudge, fail-open on a bad transcript.
- `python3 -m unittest discover -s tests` (existing notify/agy tests still pass) [T4]
- `uvx ruff check .claude/hooks/skill_usage.py .claude/hooks/skill-nudge.py` [T1, T2]
- `~/.claude/hooks/skill_usage.py report && ~/.claude/hooks/skill_usage.py prune && git status --short skills/` shows only `.pinned` and the SKILL.md edit (the dry-run moved nothing) [T1]
- `jq -e '[.hooks.PostToolUse[], .hooks.UserPromptSubmit[], .hooks.Stop[]] | map(.hooks[].command) | map(select(test("skill_usage.py record|skill-nudge.py"))) | length == 3' .claude/settings.json` [T4]
- `printf '{"session_id":"t","transcript_path":"/nonexistent","stop_hook_active":false}' | .claude/hooks/skill-nudge.py; echo rc=$?` prints `rc=0` and no output [T2]
- `wc -w skills/skill-evolve/SKILL.md` is ≤ 1080, and `grep -c 'Do not capture\|Fix in place\|skill_usage.py report' skills/skill-evolve/SKILL.md` is ≥ 3 [T3]
- `git status --short` lists only the files owned above, plus the pre-existing `herdr-app/keys.json` [whichever task owns the stray file]

Hooks are validated by tests only, NOT tested live. Manual steps for the user:
1. In a new session, run `/commit` (or any skill), then `jq . ~/.claude/skills/.usage.json`.
2. Type a correction ("não faça isso") after 10 or more tool calls and check that a `skill-evolve:` system message appears and the model does not act on it.
3. Run `/skill-evolve` and check that the counters reset.

## Todo
- [x] User answers Q1-Q5, then approves (revu approved round 1; recommended answers used)
- [x] T1 skill_usage.py + tests + .pinned + .gitignore (+ `skills/.usage.lock` ignored)
- [x] T2 skill-nudge.py + tests
- [x] T3 skill-evolve edits
- [x] T4 settings.json wiring
- [x] T5 verify: all Verification commands green (the stray `notify.log.*` files in git status are runtime output, not ours)
- [ ] User does the live checks; log any wrong effort score in `docs/tasks/lessons.md`
- [ ] Archive this plan to `docs/tasks/archive/2026-12-hermes-learning-loop.md` once merged

## Rollback
- Drop the 3 hook entries (or `git checkout .claude/settings.json`).
- `git checkout skills/skill-evolve/SKILL.md .gitignore`.
- Delete the two scripts, their tests and `skills/.pinned`.
- `.usage.json` and the nudge state files are runtime data and safe to delete.
- Bring an archived skill back with the printed `mv skills/.trash/<ts>/<name> skills/<name>`, or `git checkout -- skills/<name>`.
