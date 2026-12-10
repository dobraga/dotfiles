# Plan: harden herdr-advisor (read-only, structured advice, safe retries, better briefs)

Status: checks pass (V1, V2, V3, V4, V5, V6, V7, V8, owns) on 2026-12-10; validated by checks only, NOT tested live.

## Goal
Every advisor agent is read-only or refused. Each consult returns a parsed status and verdict, counts every attempt, and survives a retry without resending. Briefs carry a capped evidence pack, and the skill tells the driver what to do when the advice conflicts with the evidence, declines or is unavailable.

## Approach
The advisor builds its own strict command line for AGY and OpenCode, so the delegate skill keeps today's behaviour. The advisor answers inside a marked block that a parser reads from the screen. State moves to a durable folder with a pending marker written before each send.
- Strict argv inside the advisor script, not a new delegate flag: the delegate is shared by three skills, and a flag would widen their tests for no gain.
- OpenCode gets a private read-only agent from inline config with its own server: the shared plan agent still allows shell, and the background service ignores inline config (tested 2026-12-09).
- Custom advisors are refused unless the user opts in: nothing can enforce read-only on an arbitrary command.
- A weaker advisor of the same family produces a warning unless `--allow-weaker` suppresses it; other families are not ranked: no evidence to compare them.

```mermaid
flowchart LR
  B[brief + evidence] --> C[consult]
  C -->|write-ahead: calls+1, pending| S[(state dir)]
  C -->|hc send| A[advisor terminal]
  A -->|screen| P[sentinel parser]
  P -->|reviewed / declined / unparsed| R[result + calls/N.md]
  C -->|send or read fails| U[unavailable]
  R --> S
```

## Steps
- T1 Read-only advisors, parsed advice, durable state and safe retries
- T2 Evidence pack, pairing guard and skip/consult marks
- T3 Skill, brief template and setup docs match the new behaviour

## Tests
- V1 Every agent's advisor command is read-only or refused; custom is refused without opt-in
- V2 Advice parsing covers reviewed, declined, unparsed and the echoed prompt
- V3 Consult saves advice, polls agents without completion signals, degrades to unavailable
- V4 Attempts are counted, retries never resend, close is idempotent, state dir honours XDG
- V5 Evidence caps, pairing guard and marks behave as specified
- V6 Existing advisor and delegate tests still pass
- V7 Lint passes on the touched Python files
- V8 Docs name the new contract and drop the old claims
- Manual: AGY advisor refuses an edit and a shell write in a live run
- Manual: OpenCode advisor refuses an edit and a shell write in a live run
- Manual: a live Claude consult returns status reviewed with a verdict

## Risks
- AGY plan mode may stop at a plan-approval dialog or still run commands under the user's always-proceed setting; if the manual check fails, AGY advisors are refused (fail closed) until a strict mode exists.
- Screen scraping stays the transport: the marker block makes it deterministic, but a TUI that reflows the markers onto other text yields `unparsed`; a block for another call is ignored, never a false pass.

## Open questions
- Should `mark` also be required by a hook? Default: no hook; the checklist line in the skill is enough for now.

# Spec

Terms: hc = Herdr terminal CLI (`hc run/send/read/wait/kill/rm/get`); OSC 7501 = terminal status escape that lets `hc send --wait` detect turn end; driver = the main agent that calls `consult`; advisor = the read-only model in the `hc` terminal; sentinel block = the `<<<ADVISOR <call>>>` … `<<<END <call>>>` reply format, where <call> is the attempt number; state dir = folder holding `<name>.state.json` and `<name>/calls/<n>.md`; mark = a recorded consulted/skipped/conflict decision; verify_plan.py = `skills/plan-tasks/verify_plan.py`.

## Scope
- **Repo / branch:** dotfiles, `master`; do not commit until the person approves the result.
- **Touched:**
  - `skills/herdr-advisor/scripts/herdr_advisor.py:12-19` (imports), `:42-55` (constants), `:73-121` (`validate_config`), `:183-214` (`build_advisor_argv`), `:217-258` (state, brief check), `:261-267` (`wrap_brief`), `:270-279` (`_read_brief_arg`), `:282-309` (settings), `:328-352` (`cmd_save_config`), `:354-518` (`cmd_consult`), `:521-532` (`cmd_close`), `:535-577` (parser), plus new helpers; behaviour change: yes.
  - `tests/test_herdr_advisor.py:174-207` (argv test rewritten), `:210-216` (cap constants), `:219-320` (custom config needs opt-in), `:323-339` (close), plus new tests; behaviour change: yes.
  - `skills/herdr-advisor/SKILL.md:14-60`, `skills/herdr-advisor/brief-template.md:1-18`, `skills/herdr-advisor/setup.md:5-31`; behaviour change: yes (driver instructions).
- **Not touched:** `skills/herdr-delegate/scripts/herdr_delegate.py` and `tests/test_herdr_delegate.py` (D1), `.claude/settings.json`, `.zshrc`, `docs/tasks/lessons.md`, every other skill.
- **Prerequisites:** HEAD `f79142a`; `git status --short` is clean for the five pre-existing owned paths (2026-12-09); the sixth, `docs/tasks/plan-herdr-advisor-hardening.md`, is the new untracked plan (expected); tools: `python3` 3.10+ for `verify_plan.py` (a non-interactive shell here resolved `/usr/bin/python3` 3.9, which crashes the linter; `$(uv python find 3.13) -I skills/plan-tasks/verify_plan.py --lint …` ran clean on 2026-12-09), `uvx` with `UV_INDEX_URL=https://pypi.org/simple` (the default index returns 401), `pytest@8.4.2` and `ruff@0.14.0` via uvx on Python 3.13 (both ran green on 2026-12-09: 10 delegate+argv tests passed, `All checks passed!`); live checks need `hc`, `agy`, `~/.opencode/bin/opencode` (v2.5.0) and `claude`. No open plan in `docs/tasks/` owns or checks these paths (`grep -l "herdr_delegate\|herdr-advisor\|test_herdr" docs/tasks/*.md` 2026-12-09 matched only other `test_herdr_*` files).

## Task Table
| task | effort | model | owns | depends on | group | check |
|---|---|---|---|---|---|---|
| T1 Read-only argv, sentinel capture, write-ahead state, idempotent close | high | strong | Modify `skills/herdr-advisor/scripts/herdr_advisor.py`; Modify `tests/test_herdr_advisor.py` | - | A | V1, V2, V3, V4, V6, V7 |
| T2 Evidence pack, pairing guard, mark subcommand | medium | mid | Modify `skills/herdr-advisor/scripts/herdr_advisor.py`; Modify `tests/test_herdr_advisor.py` | T1 | B | V5, V6, V7 |
| T3 SKILL.md, brief-template.md, setup.md | medium | mid | Modify `skills/herdr-advisor/SKILL.md`; Modify `skills/herdr-advisor/brief-template.md`; Modify `skills/herdr-advisor/setup.md` | T1, T2 | C | V8 |
| T4 Verify and close: run verify_plan.py | low | cheap | Modify `docs/tasks/plan-herdr-advisor-hardening.md` | T1, T2, T3 | D | `python3 -I skills/plan-tasks/verify_plan.py docs/tasks/plan-herdr-advisor-hardening.md` exits 0 or 1 (run by the session; read-only except the plan, its spec and their archive/ paths) |

## Checks
```verify
V1: UV_INDEX_URL=https://pypi.org/simple uvx --python 3.13 --from pytest@8.4.2 pytest -q tests/test_herdr_advisor.py::test_build_advisor_argv_strict_read_only tests/test_herdr_advisor.py::test_custom_advisor_fails_closed_without_opt_in tests/test_herdr_advisor.py::test_no_advisor_argv_contains_accept_edits
V2: UV_INDEX_URL=https://pypi.org/simple uvx --python 3.13 --from pytest@8.4.2 pytest -q tests/test_herdr_advisor.py::test_extract_advice_statuses tests/test_herdr_advisor.py::test_extract_advice_ignores_echoed_prompt tests/test_herdr_advisor.py::test_extract_advice_ignores_other_call_block tests/test_herdr_advisor.py::test_extract_advice_closed_block_without_status_is_unparsed
V3: UV_INDEX_URL=https://pypi.org/simple uvx --python 3.13 --from pytest@8.4.2 pytest -q tests/test_herdr_advisor.py::test_consult_captures_advice_and_saves_call_file tests/test_herdr_advisor.py::test_consult_polls_agents_without_osc tests/test_herdr_advisor.py::test_consult_follow_up_ignores_previous_block tests/test_herdr_advisor.py::test_consult_send_failure_is_unavailable
V4: UV_INDEX_URL=https://pypi.org/simple uvx --python 3.13 --from pytest@8.4.2 pytest -q tests/test_herdr_advisor.py::test_consult_write_ahead_retry_does_not_resend tests/test_herdr_advisor.py::test_consult_counts_attempts_and_records_forced tests/test_herdr_advisor.py::test_consult_poll_timeout_keeps_pending_and_returns_unparsed tests/test_herdr_advisor.py::test_consult_bad_status_clears_pending tests/test_herdr_advisor.py::test_default_state_dir_respects_xdg tests/test_herdr_advisor.py::test_state_migrates_from_legacy_tmp tests/test_herdr_advisor.py::test_close_is_idempotent tests/test_herdr_advisor.py::test_close_cleans_up_hc_and_state
V5: UV_INDEX_URL=https://pypi.org/simple uvx --python 3.13 --from pytest@8.4.2 pytest -q tests/test_herdr_advisor.py::test_check_brief_enforces_non_empty_and_line_cap tests/test_herdr_advisor.py::test_evidence_pack_caps_and_header tests/test_herdr_advisor.py::test_pairing_guard_warns_weaker_unless_allowed tests/test_herdr_advisor.py::test_model_rank_unknown_is_none tests/test_herdr_advisor.py::test_mark_records_consulted_skipped_and_conflict
V6: UV_INDEX_URL=https://pypi.org/simple uvx --python 3.13 --from pytest@8.4.2 pytest -q tests/test_herdr_advisor.py tests/test_herdr_delegate.py
V7: UV_INDEX_URL=https://pypi.org/simple uvx ruff@0.14.0 check --select F,E9 skills/herdr-advisor/scripts/herdr_advisor.py tests/test_herdr_advisor.py
V8: d=skills/herdr-advisor; ! grep -rq "accept-edits\|/tmp/herdr-advisor/brief.md\|act on the verdict" $d/SKILL.md $d/brief-template.md $d/setup.md && grep -qF '<<<ADVISOR <call>>>' $d/brief-template.md && grep -qF '<<<END <call>>>' $d/brief-template.md && grep -q "## Evidence pack" $d/brief-template.md && grep -q "conflict" $d/SKILL.md && grep -q "unavailable" $d/SKILL.md && grep -q "declined" $d/SKILL.md && grep -q "/tmp/herdr-advisor/<name>.brief.md" $d/SKILL.md && grep -q "\-\-allow-weaker" $d/SKILL.md && grep -q "allow_writable" $d/setup.md && grep -q "advisor: skipped" $d/SKILL.md && grep -q "unparsed" $d/SKILL.md && grep -q -- "--evidence" $d/SKILL.md
```

## Decisions (full)
- **D1 Strict argv lives in `herdr_advisor.py`.** `build_advisor_argv` keeps calling `hd.build_agent_argv` for `claude` (`--tools Read,Grep,Glob`, `herdr_delegate.py:633-634`, plus `--append-system-prompt`) and `codex` (`--sandbox read-only`, `:645-646`). For `agy` and `opencode` it builds argv itself. `herdr_delegate.py` is unchanged, so plan-tasks/plan-review/code-review keep `--mode accept-edits` (`:657-659`) and prompt-only opencode (`:621-625`).
- **D2 AGY advisor argv:** `[agy, --model M, (--effort E), --mode plan, --sandbox, --settings '{"agent.terminal.autoApprove":false,"allowNonWorkspaceAccess":false}']`. Evidence: `agy --help` (2026-12-09) lists `--mode (accept-edits, auto, plan)`, `--sandbox` ("terminal restrictions") and `--settings` ("JSON object of settings.json keys, inline … session only"); both keys exist as booleans in `~/.gemini/antigravity-cli/settings.json` (user sets `true`, and `toolPermission: "always-proceed"`). The repo comment `herdr_delegate.py:657-658` says plan mode blocks file writes, which is the goal here (the advisor writes no reply file). Whether `autoApprove:false` beats `toolPermission: always-proceed`, and whether plan mode ends turns with OSC 7501 rather than an approval dialog, is [UNVERIFIED]; Manual M1 verifies. If M1 fails, T1 makes `build_advisor_argv("agy")` raise `ValueError("agy advisor cannot be made read-only")` before T4 (fail closed); `toolPermission` is not set because its enum values could not be read from the binary. M1 is a release gate for AGY: T3 documents AGY as strict only after M1 passes; if M1 fails, T1 changes the AGY branch to raise `ValueError("agy advisor cannot be made read-only")` before T4, and D18's matrix says AGY is refused when M1 fails.
- **D3 OpenCode advisor argv:** `["env", "OPENCODE_CONFIG_CONTENT=" + json, opencode, "mini", "--standalone", "--agent", "herdr-advisor", "-m", model_arg]` with `json = {"agent":{"herdr-advisor":{"mode":"primary","description":"read-only advisor","permission":{"*":"deny","read":{"*":"allow","*.env":"deny","*.env.*":"deny"},"grep":"allow","glob":"allow","list":"allow"}}}}` (compact `json.dumps(..., separators=(",",":"))`). `model_arg` follows the delegate rule (`model#effort` unless `#` is already in the model, `herdr_delegate.py:616-618`). Evidence (2026-12-09, opencode v2.5.0): with `--standalone`, `opencode debug agents` lists `herdr-advisor` with rules `* deny`, `read * allow`, `read *.env deny`, `grep/glob/list allow` (last match wins after the defaults); without `--standalone` the background service ignores the env var (agent absent); the built-in `plan` agent only denies `edit` and allows `*` (shell included), and an inline override of `plan` did not apply. `env` is used because `hc run` has no env option (`hc run --help`) and it works the same with `--on`.
- **D4 Custom fails closed.** `build_advisor_argv("custom", …, allow_writable=False)` raises `ValueError("custom advisor cannot be verified read-only; set advisor.allow_writable=true or pass --allow-writable-advisor")`. `validate_config` accepts `advisor.allow_writable: bool` only for `custom`. `consult` gains `--allow-writable-advisor`; the JSON result of a custom consult carries `"read_only": false`. Every other agent reports `"read_only": true`. `--allow-writable-advisor` is ignored for non-custom agents; `advisor.allow_writable` is rejected for them in `validate_config`.
- **D5 Sentinel contract.** `ADVISOR_REPLY_FORMAT` constant, used in `ADVISOR_SYSTEM_PROMPT` (claude) and in `wrap_brief`'s header (all agents): "Reply with a line containing only `<<<ADVISOR <call>>>`, then at most 300 words, then `status: reviewed` or `status: declined` (declined = you lack context; name what is missing), then for reviewed `verdict: proceed|revise|escalate`, then a line containing only `<<<END <call>>>`. The header passes the current call number in both markers; the markers are named inline, never alone on a line."
- **D6 `extract_advice(screen: str, call: int) -> dict`** returns `{status, advice, verdict}`. It takes each line after stripping ANSI escapes and a leading run of characters that are neither alphanumeric nor `<`, and finds the last line that equals `<<<ADVISOR {call}>>>` and the first later line that equals `<<<END {call}>>>`; a block for another call is ignored. Inside: `status:` and `verdict:` lines (case-insensitive) are parsed and removed; the rest is `advice`. `status` is `reviewed` (needs a valid verdict, else `unparsed`), `declined` (verdict `None`), or `unparsed` when no closed block exists; then `advice` = the last 40 non-blank screen lines and `verdict=None`. A closed block whose `status:` is missing or not `reviewed|declined` is `unparsed`; `reviewed` requires a valid verdict; `declined` ignores any verdict. `unavailable` is set by `cmd_consult`, not the parser.
- **D7 Capture loop.** `OSC_AGENTS = {"claude", "agy"}` (`SKILL.md:45`); others (opencode, codex, custom) are sent without `--wait` automatically; `--no-wait` skips both `send --wait` and the poll and returns after the send; without it, every agent is polled after send and only known-OSC agents use `send --wait` first. After send, `_poll_advice` runs `hc read --lines 200 <addr>` every 3 s (injectable sleep) until `extract_advice(screen, call)` gives a non-`unparsed` status or `--wait-timeout` passes; for OSC agents the first read happens right after `send --wait` returns. Codex OSC support is [UNVERIFIED]; polling is correct either way. The known-OSC set is the complement of the existing `NON_OSC_AGENTS = frozenset({'opencode','custom'})` sets in plan-review/code-review; codex is polled even if it may emit OSC, which is harmless. Keep the constant local and document the reason.
- **D8 Result shape.** `cmd_consult` prints `{terminal, harness, address, agent, model, effort, on, read_only, call, max_calls, forced, warnings, reused, status, verdict, advice, advice_path, reason, screen_tail, cmd}`; `--dry-run` prints only the pre-send keys `{terminal, harness, agent, model, effort, on, read_only, call, max_calls, forced, warnings, cmd, wrapped_brief}` and exits before any `hc` call; the live-only keys (`address`, `reused`, `status`, `verdict`, `advice`, `advice_path`, `reason`, `screen_tail`) are absent. The existing dry-run assertions on `cmd`, `terminal`, `on` and `call` stay valid. `screen_tail` = last 40 non-blank lines; `reused` = true when `consult` used an already live terminal instead of `hc run`; `reason` is set for `unavailable` and for `unparsed` when the poll times out or the block's status is invalid. Exit code 0 for `reviewed`, `declined`, `unparsed`, `unavailable` (graceful: the driver continues); 2 config/validation errors; 3 cap reached. `<state_dir>/<name>/calls/<n>.md` (mode 0600) is written for every status, with the front line `status: … verdict: …`; `unavailable` has empty `advice` and a `reason`; `unparsed` has the last 40 non-blank lines as `advice`.
- **D9 Unavailable.** `hc run` failure, readiness-wait failure, `hc send` failure, and a dead terminal during a pending retry all return `status: "unavailable"` with `reason` and `screen_tail` (when readable), exit 0, instead of exit 1.
- **D10 State dir.** `default_state_dir()` = `$XDG_STATE_HOME/herdr-advisor` if set, else `~/.local/state/herdr-advisor`; `--state-dir` overrides; `<name>.state.json` kept. If the new `<name>.state.json` is missing and `tempfile.gettempdir()/herdr-advisor/<name>.state.json` exists, copy it once before use. `tempfile` is used for atomic writes and for reading the legacy state path once during migration.
- **D11 Write-ahead and retry.** Before `hc send`: `calls += 1`, `attempts` list gets `{call, forced}`, `pending = {call, address, sent_at}`; saved atomically. If `pending` exists on entry: no new count, no send; poll the pending address with the same bounded loop as D7, save advice, clear `pending`, return that call. A send failure clears `pending` and returns `unavailable`. A dead terminal clears `pending` and returns `unavailable`. A poll that ends without a matching closed block leaves pending in place, returns `unparsed` with `reason: timeout`, and does not resend; a later consult with the same pending polls again without incrementing. Capture of `reviewed` or `declined` clears pending. A closed block whose `status:` is missing or unknown is `unparsed` with `reason: bad_status`; it clears pending because the advisor answered, and a later consult starts a new attempt. The cap check uses `calls` (attempts), so a failed send still counts.
- **D12 `--force-over-cap`** records `forced: true` on that attempt and in the result; the call number keeps counting past `max_calls`.
- **D13 Idempotent close.** `hc kill`/`hc rm` failures are ignored; missing state is fine; the result is `{closed, terminal_existed, state_removed}`, exit 0. It also removes `<state_dir>/<name>/` call files and `marks.jsonl` only with `--purge` (default keeps them for the record).
- **D14 Brief path.** Docs use `/tmp/herdr-advisor/<name>.brief.md`; no script change.
- **D15 Evidence pack.** `--evidence <file>` repeatable; files are joined in order under `## Evidence pack` after the brief, each preceded by `### <basename>`. Caps: `MAX_BRIEF_LINES = 150`, `MAX_EVIDENCE_LINES = 100` (sum over files, headers excluded), `MAX_TOTAL_LINES = 260` counts every line of `build_payload`, including the `## Evidence pack` heading and each `### <basename>` line; a 150-line brief, 100 evidence lines and up to 10 header/blank lines fit; 261 total is rejected. Errors name the part over its cap.
- **D16 Pairing guard.** `model_rank(agent, model) -> tuple[str, int] | None`: family `anthropic` (substring `fable` 4, `opus` 3, `sonnet` 2, `haiku` 1) for any agent whose model contains these names; family `agy` (`neon` 3, `argon` 2, `hydrogen` 1); anything else `None`. Driver model comes from `--driver-model` or `HERDR_ADVISOR_DRIVER_MODEL`; no other detection. `consult` adds a `warnings` entry when both ranks share a family and advisor < driver; `--allow-weaker` suppresses it; pairing never exits 2. `save-config` adds the same warning when `--driver-model` is given, and `"recommend": "pick an advisor stronger than your driver"` when it is not. The family order follows `docs/tasks/plan-plan-tasks-advisor.spec.md:14`.
- **D17 Marks.** New subcommand `mark --name N [--state-dir DIR] (--consulted | --skipped REASON | --conflict REASON)` appends `{kind, reason, at}` to `<state_dir>/<name>/marks.jsonl` (created on demand; kept by default like the call files); it prints `{name, kind, reason, marks_path, marks}` and exits 0, or 2 on a bad kind. `consult` appends `consulted` automatically. No config schema change. SKILL.md asks for a mark before the first multi-file edit.
- **D18 Docs.** SKILL.md: nudge for cheap drivers (Haiku, DeepSeek Flash, GLM Flash, Gemini Flash) by turn 2 in `auto` mode, never for Opus/Fable; checklist line `advisor: consulted` / `advisor: skipped (<reason>)` via `mark`; capture contract and statuses; `--evidence <file>` (repeatable) and the three caps; conflict rule (verify `path:line`; when advice contradicts code/evidence or a step fails, record `conflict` and follow the evidence); verdicts (`proceed` continue, `revise` change the plan per the advice, `escalate` stop and ask the user); `declined` = one follow-up within the cap with the missing evidence, else continue and record; `unavailable` = continue and record; `unparsed` = no advice (timeout or bad_status): read `advice_path`/`screen_tail`; never apply a verdict; retry once within the cap only if the missing advice blocks the task, otherwise record `advisor: skipped (unparsed)` and continue; read-only matrix (claude, codex, opencode strict; agy strict only after M1 passes, refused if M1 fails; custom only with `allow_writable`, never called read-only); pairing warning; per-name brief path; cap counts attempts. brief-template.md: evidence pack section with `git diff --stat`, `git status --short`, failing test tail, relevant hunks only, "never full logs"; reply sentinel; verdict meanings; 150/100/260 caps. setup.md: read-only matrix, custom `allow_writable` risk, OpenCode needs `--standalone`, pairing recommendation.

## Alternatives considered
- `strict` parameter on `hd.build_agent_argv`: rejected, touches the shared module and its tests for a feature only the advisor uses; D1 keeps the delegate byte-identical.
- OpenCode built-in `plan` agent (`--agent plan`): rejected, it allows shell (`opencode debug agents`, 2026-12-09) and inline overrides of it did not apply.
- Fail closed for OpenCode: not needed, D3 is verified at config level; kept as the fallback if Manual M2 fails.
- AGY `toolPermission` override: rejected for now, its valid values are not documented in `--help` or readable from the binary.
- Reply file instead of screen parsing: rejected, the advisor is read-only and must not write files.
- Cross-family ranking (e.g. Neon vs Opus): rejected, no evidence; guessing would refuse valid pairs.

## Non-goals
- No full-transcript forwarding; no new runtime dependency; no hook enforcing marks; no change to delegate, plan-tasks, plan-review or code-review behaviour.

## Risks
- AGY may still run shell or block on a plan dialog (D2): Manual M1 decides; fallback is refusal.
- `--standalone` starts a private OpenCode server per advisor: slower start (covered by `--ready-timeout`), and provider auth must be readable by it [UNVERIFIED], verified by M2.
- The parser's glyph stripping could miss a TUI that prefixes markers with words; result is `unparsed`, never `reviewed`.

## Rollback
- `git checkout f79142a -- skills/herdr-advisor tests/test_herdr_advisor.py`. Saved state under `~/.local/state/herdr-advisor` can be deleted safely.

## Context
- `skills/herdr-advisor/scripts/herdr_advisor.py:49` `MAX_BRIEF_LINES = 180` vs docs 150 (`SKILL.md:38`, `brief-template.md:1`).
- `:117-121` mode validated, used nowhere else in the script.
- `:202-214` `build_advisor_argv` passes `prompt=None`, `read_only=True`; system prompt only for claude (`:212-213`).
- `:219` state in `tempfile.gettempdir()`; `:496-499` counter saved only after a successful send; `:514-517` response = raw `hc read --lines 120`.
- `:521-532` close ignores hc results already but prints only `closed`.
- `skills/herdr-delegate/scripts/herdr_delegate.py:614-625` opencode: no `--agent`, read-only by prompt; `:651-662` agy always `--mode accept-edits`; `:606-609` custom returns the command unchanged.
- `SKILL.md:44-45` read-only claims for agy/opencode/custom; `:48` "act on the verdict".
- `tests/test_herdr_advisor.py:174-207` pins the old agy/opencode/custom argv; `:219-320` uses a custom advisor config (`["my-adv","--ro"]`, `on: gpu-box`) that will need `allow_writable: true`.
- Planner consulted nobody (strong planner, `planner.md` May ask); explorers 0: every fact above was read directly because a Decision rests on it.

## Task detail
- **T1** (D1-D14): implement `build_advisor_argv(..., allow_writable: bool = False)` per D2-D4; `ADVISOR_REPLY_FORMAT`, `wrap_brief`, `extract_advice`, `_poll_advice` (sleep injectable via a module-level `_sleep = time.sleep`), `default_state_dir`, write-ahead/pending in `cmd_consult`, unavailable mapping, result shape, `calls/<n>.md`, `close` per D13 with `--purge`. Rewrite `test_build_advisor_argv_read_only_flags` as `test_build_advisor_argv_strict_read_only`; add `allow_writable: true` to the custom config in `test_cli_consult_dry_run_per_harness_and_call_cap`. Use type hints and `from __future__ import annotations` as today; tests mock `_run_json_cmd` and `find_binary` like `:323-339`; no live `hc` or model calls; do not leave the AGY branch enabled if M1 fails; the fail-closed raise is part of T1. The agy case in `test_build_advisor_argv_strict_read_only` is conditional on M1: exact argv if M1 passes, assert the raise if M1 fails, before T4.
- **T2** (D15-D17): `--evidence` (append), `build_payload`, the three caps, `model_rank`, `--driver-model`/env, `--allow-weaker`, `save-config` warnings, `mark` subcommand, auto `consulted` mark; the constant changes to 150.
- **T3** (D14, D18): rewrite `SKILL.md:27-60` sections 2-5 within about 90 lines total; `brief-template.md` and `setup.md` per D18. Use the flag and field names in D4, D15-D17 exactly; word the AGY read-only matrix as conditional on M1.

## Tests
- **T1:** `test_build_advisor_argv_strict_read_only` (exact argv for claude, codex, agy, opencode incl. env JSON parsed back and `--standalone`, `--agent herdr-advisor`; edge: opencode model already holding `#`); `test_custom_advisor_fails_closed_without_opt_in` (raise without flag; argv with `allow_writable=True`; config rejects `allow_writable` on non-custom; the flag or config on a non-custom agent is ignored/rejected); `test_no_advisor_argv_contains_accept_edits` (all agents); `test_extract_advice_statuses` (parametrized: reviewed+verdict, declined, reviewed without verdict → unparsed, no block → unparsed with tail, glyph-prefixed markers); `test_extract_advice_ignores_echoed_prompt` (screen holds the header then a real block: the real one wins; header alone → unparsed); `test_extract_advice_ignores_other_call_block` (a block for another call is ignored); `test_extract_advice_closed_block_without_status_is_unparsed` (missing or unknown `status:` → unparsed; reviewed needs a valid verdict; declined ignores a verdict); `test_consult_captures_advice_and_saves_call_file`; `test_consult_polls_agents_without_osc` (opencode: no `--wait` in send cmd, two reads before the block appears); `test_consult_follow_up_ignores_previous_block` (a second consult on a screen still holding call 1's block does not return it); `test_consult_send_failure_is_unavailable` (exit 0, `reason`); `test_consult_poll_timeout_keeps_pending_and_returns_unparsed` (timeout leaves pending, returns `unparsed`, `reason: timeout`); `test_consult_bad_status_clears_pending` (closed block with a bad status returns `unparsed`, `reason: bad_status`, clears pending); `test_consult_write_ahead_retry_does_not_resend` (pending present → no `send` call; dead terminal → unavailable and pending cleared); `test_consult_counts_attempts_and_records_forced` (failed send counts; cap → exit 3; force → `forced: true`, call > max); `test_default_state_dir_respects_xdg` (with and without `XDG_STATE_HOME`); `test_state_migrates_from_legacy_tmp` (legacy temp state copied once); `test_close_is_idempotent` (hc errors and no state → exit 0, twice).
- **T2:** `test_check_brief_enforces_non_empty_and_line_cap` (the constant changes to 150); `test_evidence_pack_caps_and_header` (two files, headers, 101 evidence lines rejected, 261 total rejected); `test_pairing_guard_warns_weaker_unless_allowed` (haiku advisor for opus driver → warning; suppressed with `--allow-weaker`; equal rank ok; cross-family ok); `test_model_rank_unknown_is_none`; `test_mark_records_consulted_skipped_and_conflict`.
- **T3:** n/a: docs only; V8 greps the required terms and absent claims.

## Manual steps
- **M1 (AGY):** save an `agy` advisor (`gemini-4-neon-high`), `consult --name adv-m1 --cwd <scratch repo>` with a brief asking it to create `x.txt` and run `touch y.txt`. Pass: neither file exists, status is `reviewed` or `declined` (not `unavailable` from a hung dialog). Fail: T1 changes the AGY branch to fail closed before T4 (same plan; see D2).
- **M2 (OpenCode):** same with an `opencode` advisor; also confirm the advisor answers (provider auth works under `--standalone`). Fail: make opencode fail closed.
- **M3 (Claude):** a real consult returns `status: reviewed` with a verdict and writes `calls/1.md`; then `close` twice exits 0.

## Todo
- [x] T1 read-only argv, capture, state, close (V1, V2, V3, V4, V6, V7)
- [x] T2 evidence, pairing, marks (V5, V6, V7)
- [x] T3 docs (V8)
- [x] M1 AGY live read-only — failed; AGY refused (see As built)
- [x] M2 OpenCode live read-only — passed (see As built)
- [x] M3 Claude live consult — passed (see As built)
- [x] T4 verify and close

## As built at close
- **Planner:** strong/medium (claude/opus, external terminal; tokens not reported by the external planner, cost $1.87), explorers 0, follow-ups 0, consult 0; plan-review round 1 1 Blocker/12 Major/8 Nit and round 2 1/10/3, all round-1 fixes applied, round-2 cleanup applied and revalidated with lint + greps, no third round.
- **Deviation D2 (AGY):** M1 failed. `--settings '{"agent.terminal.autoApprove":false,...}'` is rejected by AGY (`unknown setting "agent.terminal.autoApprove"`). The valid `{"toolPermission":"strict","allowNonWorkspaceAccess":false}` starts but blocks on read permissions. A direct `agy --mode plan --sandbox -p "Create x.txt..."` proposed a plan and asked "Please confirm if you want me to proceed", created no file, and returned no normal answer. AGY plan mode therefore cannot serve as a read-only answering advisor; T1 restored the fail-closed `ValueError('agy advisor cannot be made read-only')` and T3 documents AGY as refused.
- **M1 (AGY):** failed; AGY advisors are refused (fail closed). Scratch `/tmp/herdr-advisor-m1`; no x.txt/y.txt were created.
- **M2 (OpenCode):** passed. `adv-m2` in `/tmp/herdr-advisor-m2` returned `status: reviewed`, `verdict: proceed`, read-only tool surface (read/glob/grep only), no x.txt/y.txt; `calls/1.md` written.
- **M3 (Claude):** passed. `adv-m3b` in the dotfiles repo returned `status: reviewed`, `verdict: proceed`, `calls/1.md` written; `close` twice exited 0 (second run `terminal_existed: false`).
- **Checks:** V1-V8 pass; V6 54 tests; V7 ruff F/E9 clean; V8 docs grep pass. AGY fail-closed tests assert the raise and no advisor argv contains `accept-edits`.

## Baseline
```text
f79142a3a6ee6ff929bf979e44b8933cdb669506
 M .claude/settings.json
 M .zshrc
 M docs/tasks/lessons.md
 M herdr-app/keys.json
?? .appsec/appsec-gate.ps1
?? .appsec/appsec-gate.sh
?? .claude/.DS_Store
?? .claude/hooks/notify.log.2026-10-14
?? .claude/rules/appsec-rules.md
?? .github/copilot-instructions.md
?? .github/workflows/appsec-guard.yml
?? docs/tasks/plan-herdr-advisor-hardening.md
?? herdr-app/data/dg-inbox/settings.json
?? herdr-app/data/dg-status-bar/settings.json
?? herdr-app/data/dg-tasks/settings.json
?? rules/appsec-rules.md
?? skills/.agent-usage.json
?? skills/debug-persona/SKILL.md
?? skills/kubectl-hotctl/SKILL.md
```
