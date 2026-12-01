# Plan: lessons from "LLM routing explained"

Status: implemented on master, not yet committed (base d8e498d); verified: 196 unit tests OK (193 baseline + 3 new), ruff clean, git status differs from baseline only by the two owned files, `-k routes` runs 3 tests OK; NOT tested live (live check and 2026-12-15 checkpoint are for the person)

Source: https://maxdswain.com/notes/llm-routing-explained/ (read with WebFetch on 2026-12-01; not blocked).

## Article takeaways
- Two kinds of routing. **Inference load balancing** picks which engine serves a request: random, least-load, Power of Two Choices, capacity-weighted, sticky sessions, and KV-cache-aware routing with throughput prediction. **Model routing** picks which model handles a task.
- Model routing saves money because a cheaper or specialized model is often good enough. Spotify cut Claude Code token use by about 90% by sending simple requests to cheaper models.
- Routing works best when enforced centrally, through a gateway. Left to themselves, people pick the strongest general model. The article's router is rule-based: a keyword check plus a task classifier (vLLM Semantic Router), with a configured default when no rule matches or when scores are close.
- Sticky and cache-aware routing reuses the cached prefix of agentic and multi-turn work.
- The article gives no method for judging routing quality. It measures only throughput and latency.

## Mapping to this repo
| Article idea | Where the repo already does it (evidence) | Decision |
|---|---|---|
| Rule-based model router with a default | `skills/plan-tasks/SKILL.md` lines 18-33: the tier table (cheap=Haiku … xstrong=Fable), effort scoring, "cheapest tier that fits"; `skills/plan-review/SKILL.md` and `skills/qa-roaster/SKILL.md` fix a tier and effort for each reviewer | No change |
| Cascade / escalate on failure | `skills/plan-tasks/SKILL.md` line 49: "Escalate a task (effort first, then tier) only when its check fails"; line 33: `xstrong` only after `strong` at `xhigh` fell short | No change |
| Routing by phase | `.claude/settings.json`: `"model": "opusplan"` (Opus while planning, Sonnet while executing), `effortLevel: low`, and `modelSettings` effort per model | No change |
| Gateway default for sub-agents | `.zshrc` `openrouter()` sets `CLAUDE_CODE_SUBAGENT_MODEL` and maps opus to glm and sonnet/haiku to minimax, so cheap and mid collapse to one model there. Plain `claude` sets no sub-agent default, so an `Agent` call without `model` inherits the parent's model | No change until there is data (see the Alternatives section) |
| "People default to the strongest model" (is the routing rule followed?) | `.claude/hooks/skill_usage.py` `bump_agent` counts `Agent` calls by `subagent_type` only. `skills/.agent-usage.json` shows general-purpose 74, Explore 39 and web-fetch 8, with no model or effort recorded. Nothing shows whether calls pass `model` or fall back to inherit | **Task 1**: record model and effort for each agent call |
| Feedback loop on routing quality | `skills/plan-tasks/SKILL.md` §6: "Log any row whose effort was wrong in `docs/tasks/lessons.md`" | No change |
| Keyword or classifier routing to specialists | Skill descriptions with TRIGGER lines route to specialist skills, and `tools/skill_eval.py` measures their recall (`docs/tasks/lessons.md` line 26) | No change |
| Sticky sessions / KV-cache reuse | `skills/plan-tasks/SKILL.md` line 51: findings "go back to the task's worker once" (the same worker, so its context is reused) | No change |
| Load balancing (P2C, capacity weights, throughput prediction) | No self-hosted engines. All calls go to hosted APIs | Not applicable |

Terms: `opusplan` is a Claude Code model setting (Opus while planning, Sonnet while executing). `effortLevel` and `modelSettings` are keys in `.claude/settings.json` (default effort, and effort per model). `openrouter()` is a shell function in `.zshrc` that starts Claude Code through the OpenRouter gateway. `CLAUDE_CODE_SUBAGENT_MODEL` is an environment variable that sets the model for sub-agents. Tiers: cheap = Haiku, mid = Sonnet, strong = Opus, xstrong = Fable; `xhigh` is the effort level above `high`. `plan-tasks` §6 is its "Feedback" section. The `routes` keys use the `Agent` tool's model names (`haiku`, `sonnet`, `opus`), not tier names.

## Scope
- Repo: dotfiles. Branch: master (the current branch).
- Files touched: `.claude/hooks/skill_usage.py` (the agent counter) and `tests/test_skill_usage.py`.
- Not touched: skills, settings, `.zshrc`, and the live data in `skills/.agent-usage.json`.
- Change: each entry in `.agent-usage.json` also gets a `routes` map counting `"<model>/<effort>"` keys. Model and effort are normalised separately: an absent key, `null` or `""` is recorded as `inherit`; a non-string value is recorded as `other`. A string that fails `NAME_RE` (`^[A-Za-z0-9][A-Za-z0-9_-]*$`, `skill_usage.py` line 37) is recorded as `other`. Example: `{"general-purpose": {"uses": 3, "routes": {"inherit/inherit": 2, "haiku/low": 1}, ...}}`. Existing keys keep their shape. Interface: `extract_agent` is unchanged; `bump_agent(sdir: Path, name: str, tool_input: dict | None = None)` gains an optional `tool_input`, and `record_payload` passes it `payload["tool_input"]` (always a dict there, because `extract_agent` returns a name only for a dict). A call to `bump_agent(sdir, name)` with no `tool_input` records `inherit/inherit`.

## Task Table
| task | effort | model | owns | depends on | group | check |
|---|---|---|---|---|---|---|
| 1. Count `routes` (`model/effort`) for each agent type in `bump_agent`, and pass `tool_input` from `record_payload` | low | cheap | Modify `.claude/hooks/skill_usage.py`; Modify `tests/test_skill_usage.py` | - | A | `python3 -m unittest -k routes tests.test_skill_usage` prints `Ran 3 tests` and `OK`, run from the repository root |
| 2. Verify (read-only): run every check and every Verification command, and report pass/fail with evidence for each line | low | cheap | none (read-only) | 1 | B | every line of Verification passes |

## Tests
- Task 1, added to `AgentRecordTests` in `tests/test_skill_usage.py`:
  - `test_agent_routes_counted`: a call with `model: "haiku", effort: "low"` and a call with neither give `routes == {"haiku/low": 1, "inherit/inherit": 1}`, and `uses == 2`.
  - `test_agent_routes_bad_value`: `model: "../x"` is counted as `other/inherit` (`routes == {"other/inherit": 1}`); `model: ""` with `effort: 5` is counted as `inherit/other`; `uses` is still incremented for each call.
  - `test_agent_routes_legacy_entry`: an existing entry that has only `uses`, `last_used` and `first_seen` gains `routes`, and `uses` increases by 1.
  - Existing tests `test_agent_call_counted_separately` and `test_agent_bad_input_ignored` still pass unchanged.
- Task 2: n/a: read-only verify task.

## Verification
Owner: task 2. Run every command from the repository root; they need `python3` and `uvx` (for `ruff`) on PATH. Task 2 returns its pass/fail report as its final message to the orchestrating session.
- V1 `python3 -m unittest discover -s tests` shows `OK` (baseline on 2026-12-01: `Ran 193 tests`, `OK`).
- V2 `uvx ruff check .claude/hooks/skill_usage.py tests/test_skill_usage.py` shows `All checks passed!` (baseline passes).
- V3 `git status --porcelain` after the task differs from the baseline (`git status --porcelain` taken by the worker before its first edit) only by ` M .claude/hooks/skill_usage.py` and ` M tests/test_skill_usage.py`. `skills/.agent-usage.json` stays untracked and unedited.
- V4 `python3 -m unittest -k routes tests.test_skill_usage` prints `Ran 3 tests` and `OK` (task 1's check).

## Todo
- [x] Pre-check (orchestrator, before task 1): search past transcripts for an `Agent` call whose input has `model` or `effort`, for example `rg -l '"subagent_type"' ~/.claude/projects | head -3`, then read one tool_use input. If neither key ever appears, stop and re-plan (task 1 would only ever record `inherit/inherit`).
- [x] Task 1: routes counter and tests
- [x] Task 2: verify
- [ ] Live check (person): `~/.claude/hooks` should be a symlink to this repo's `.claude/hooks` (check: `readlink ~/.claude/hooks` prints that path). Start one sub-agent with `model: haiku, effort: low`, then run `python3 -c "import json;print(json.load(open('skills/.agent-usage.json')))"` and look for `"haiku/low"`. This closes the `[UNVERIFIED]` tag below.
- [ ] Decision checkpoint (person, about 2 weeks after merge, ~2026-12-15): read `inherit/*` as an upper bound on calls that chose no model (it also counts types whose definition fixes a model, and the parent model is not recorded, so under `opusplan` it may be Opus or Sonnet). If `inherit/*` is more than half of the `general-purpose` routes, the person decides whether to open a follow-up plan for a sub-agent default (Alternative A); this is a prompt for judgment, not an automatic trigger. Otherwise close the plan with no further change.

## Alternatives considered
- **A. Set `CLAUDE_CODE_SUBAGENT_MODEL` (for example sonnet) in the `env` of `.claude/settings.json` now, as a gateway default.** Rejected for now. There is no data on how many calls inherit the parent's model, and `opusplan` already runs execution on Sonnet. A blind default could downgrade hard ad-hoc research agents. Task 1's data decides this at the checkpoint.
- **B. A PreToolUse hook that blocks `Agent` calls without `model` (enforcement at the gateway).** Rejected. It would block built-in Explore and web-fetch calls and every ad-hoc call, which adds friction on every session. The article's reason for a gateway (people pick the strongest model) is already handled by the explicit tier rules in plan-tasks, plan-review and qa-roaster.
- **C. A learned or semantic classifier that picks the tier.** Rejected. There are no labeled outcomes to train or judge it on, and the article offers no way to evaluate one. The `lessons.md` effort log is the existing feedback loop.
- **D. Say "retry with the `SendMessage` tool (it continues an already-spawned sub-agent) to the same worker" in plan-tasks, for cache reuse.** Rejected. Line 51 already sends findings back to the same worker, and `lessons.md` has no evidence that retries cost much.
- **E. Change nothing.** Rejected. Without the model and effort per call there is no way to know whether the routing rules are followed, which is the article's main warning, and the fix is a few lines in an existing counter.

## Non-goals
- No change to the tier map, the effort rules or any skill text.
- No load-balancing work: there are no self-hosted engines.
- No dashboards or reports. Reading the JSON is enough for the checkpoint.
- No recording of the parent model: `inherit` stays ambiguous, and the checkpoint reads it as an upper bound.

## Risks
- `[UNVERIFIED]` The `tool_input` of an `Agent` call, as delivered in the PostToolUse hook payload (sent after the tool call finishes), carries `model` and `effort` when the caller passes them. Check: the pre-check and live-check items in Todo. If it does not, `routes` only ever shows `inherit/inherit`. That is harmless, but the checkpoint decision would not be possible.- The hook runs async with a 5 s timeout and writes under the shared lock (`skill_usage.py` `update`). The change adds no new lock or file, so the concurrency risk is unchanged.
- Model ids that contain `/` or `.` (for example OpenRouter ids) fail `NAME_RE` and are recorded as `other`. This is acceptable because the `Agent` `model` parameter takes tier names.

## Rollback
`git revert <task 1 commit>`. The extra `routes` keys left in `skills/.agent-usage.json` are ignored by the old code, because `bump_agent` reads only `uses`, `last_used` and `first_seen`. The person can also delete them by hand.

## As built (deviations)
- The helper is `route_part(value: object) -> str` in `.claude/hooks/skill_usage.py`.
- Plan-review round 2 (report: `/run/user/1000/plan-review/llm-routing-lessons/round-2.md`) left 7 Majors unresolved. All are wording or process gaps: the pre-check is not a Task Table row; `effort` may not be an Agent parameter (the pre-check showed it appears); `SendMessage` is undefined in Terms; the V3 baseline owner is unassigned; the live-check symlink remediation is missing; code-description claims are undescribed; and the `bad_value` expected dict is not specified.
- The `[UNVERIFIED]` hook-payload tag stays open until the live check.
