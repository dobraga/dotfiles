# Plan: skill trigger evals, versioning, and agents → skills

Source: Anthropic talk "Don't build agents, build skills" (transcript: yt CEvIs9y1uog). Points 7–8: treat skills like software (evals, versioning, dependencies).

## Current state
- `skills/` (31 skills, symlinked to `~/.claude/skills`), `agents/` (5 persona agents, symlinked to `~/.claude/agents`).
- `.claude/hooks/skill_usage.py`: usage counting, report/prune/restore/pin/doctor. `skills/.usage.json` has `uses`, `last_used` only.
- No trigger evals, no version field, no dependency declaration, no agent usage counting.

## Part A — Trigger evals (does the skill fire when it should, and only then)
Design: `skills/<name>/evals/triggers.jsonl`, one case per line: `{"prompt": "...", "should_trigger": true|false}` (5–10 per skill: positives, near-miss negatives).
Runner `tools/skill_eval.py`: for each case run `claude -p` headless with only skills loaded, `--output-format stream-json`, detect a `Skill` tool_use for the skill name. Report precision/recall per skill, fail under threshold. Parallel, cheap model tier, `--max-turns 1`.
- Scope v1: Claude Code only (AGY later).
- Seed cases from real usage: mine session transcripts for prompts that did/did not invoke a skill (`record` hook already knows invocations).
- Output feeds `skill_usage.py report` (a "trigger score" column) and `doctor` (warn on skills with no evals or score < threshold).
- Description rewrites are driven by failing cases (the loop: fail → edit `description` → rerun).

## Part B — Versioning (dropped) + dependencies
Decision: no `version` field. Git already is the lineage for a single-user repo; MAJOR.MINOR + stamps + drift were redundant (implemented, then removed).
Kept: `requires: [skill, mcp:server]` frontmatter validated by `skill_requires.py`, surfaced as a doctor `requires` check.
Eval results carry the short commit hash of the skill (`.evals.json`, gitignored) so a score maps to a skill revision.

## Part C — Agents: kill or convert?
Rule: **expertise → skill; isolation/parallelism/tool restriction/model tier → subagent.**

| agent | verdict | why |
|---|---|---|
| data-analyst | convert to skill | pure persona/procedure, no isolation need |
| ds-ml | convert to skill | overlaps `ds-roast`, `prd-ml`, `python-tests` |
| mlops | convert to skill | same |
| report-writer | merge into `ml-report` / `md-to-pdf` | overlap |
| qa-roaster | keep as agent (move checklist to a skill it loads) | read-only tool restriction + fresh context is the point; overlaps `code-review`, `ds-roast` |

Prerequisite (measure before killing): add agent usage counting (extend `record` hook to `Agent` tool_use `subagent_type`) and look at 2 weeks of data. Convert only unused-or-overlapping ones; archive via the existing `.trash` mechanism so `restore` works.
Caveat: bodies were skimmed, not diffed against the existing skills; the task below includes the diff.
Pivot 2026-11-30: qa-roaster became a skill that dispatches a read-only Explore subagent (keeps isolation without a persona agent).

## Tasks
| # | task | files | effort |
|---|---|---|---|
| 1 | Agent usage counting in `record` + tests | `.claude/hooks/skill_usage.py`, `tests/test_skill_usage.py` | S |
| 2 | Eval case format + runner `skill_eval.py` + tests (mock `claude -p`) | `tools/skill_eval.py`, `tests/test_skill_eval.py` | M |
| 3 | Seed evals for 5 most-used skills; fix failing descriptions | `skills/*/evals/`, SKILL.md descriptions | M |
| 4 | `requires` check (version dropped) + doctor check + skill-evolve step | `skill_requires.py`, `skill_doctor.py`, `skills/skill-evolve/SKILL.md`, tests | S |
| 5 | Report integration (trigger score, version columns) | `skill_usage.py` | S |
| 6 | Agent→skill diff + conversion after data from #1 | `agents/`, `skills/` | M |

Order: 1 (start the clock) ∥ 2 → 3, 4 → 5; 6 after ~2 weeks of #1 data.

## Open questions
- Eval cost: headless runs per case; acceptable to run on demand only (not in hooks)?
- AGY parity for evals now or later?

## Checklist
- [x] 1 Agent usage counting (`.agent-usage.json`, hook matcher `Skill|Agent`)
- [x] 2 Eval runner (`tools/skill_eval.py`; live run on `commit` passed)
- [x] 3 Seed evals (5 skills, `triggers.jsonl` gitignored) + description fixes (obsidian-cli "daily note" case still misses; open)
- [x] 4 `requires` check + doctor `requires` (version field dropped: git is the lineage)
- [x] 5 Report integration (`skill_usage.py report --evals`; scores in `skills/.evals.json` written by `skill_eval.py`, with commit hash)
- [x] 6 Agents -> skills (docs/tasks/plan-agents-to-skills.md)
