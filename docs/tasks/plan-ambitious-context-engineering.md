# Ambitious Context Engineering for Dotfiles Skills and Rules

Status: checks pass (V1, V2, V3, V4, V5, V6, V7, V8, V9, owns) on 2026-12-22; validated by checks only, NOT tested live.

## Goal
Make core skills and Python rules leaner, evidence-driven, and higher-altitude: split bloated skills into progressive references, replace persona roleplay with concrete checks, support rich references and outside-judge rubrics in plans, sharpen pre-planning ambition, and document durable outcome-loop workflows.

## Approach
Apply five independent, reversible documentation upgrades across existing skills and Python rules while leaving all unrelated dirty and untracked workspace files untouched.

- **Progressive disclosure over monolithic skills:** Split the two largest ML skills into concise entrypoints plus on-demand reference files, instead of trimming them in place, so checklists and examples stay available without bloating every invocation.
- **Concrete instruments over persona roleplay:** Replace theatrical roast persona copy with executable data, skew, and calibration checks, rather than softening the tone alone, so findings rest on verifiable evidence.
- **Greenfield defaults over global Python bans:** Frame Python rules as defaults for new code while matching surrounding repo idiom on edits, instead of universal prohibitions, to stop fighting existing codebases.
- **Guidance-only outcome loops:** Document durable fetch-act-judge-gate workflow patterns in the task scheduler skill without creating live scheduled jobs, honoring the user's explicit scope limit.
- **Preserve trigger descriptions where unchanged:** Keep existing skill descriptions intact except where persona copy is removed, avoiding unnecessary trigger drift across unrelated skills.

## Steps
- T1 Split ML PRD skill into lean entrypoint and three reference files
- T2 Split DS roast skill and replace persona copy with concrete checks
- T3 Tighten Python rules and add obsolete-rule pruning to skill evolution
- T4 Add ambition sharpener to grill-me, analytics pointer, and outcome-loop patterns
- T5 Add rich references and outside-judge rubrics to planning and plan review

## Tests
- V1 Confirms the ML PRD entrypoint stays compact and links all three created reference files
- V2 Confirms the DS roast entrypoint drops persona copy, adds concrete checks, and links both references
- V3 Confirms QA roaster keeps read-only scope and adds concrete verification instruments
- V4 Confirms Python rules drop rigid examples and overbroad bans while skill-evolve adds unhobble pruning
- V5 Confirms grill-me includes Altitude, Depth, and Range, data-analyst adds the pointer, and herdr-tasks documents outcome loops
- V6 Confirms planning and plan-review docs specify rich references and outside-judge rubrics
- V7 Confirms touched skills have zero missing skill dependencies
- V8 Confirms plan-verification and archiving unit tests pass unchanged
- V9 Confirms this plan passes structural linting
- Manual: Exercise one planning session with a rich reference and one DS review on a real repo to confirm clarity in live use

## Risks
- Unarchived open plans in the tasks folder also reference planning, review, and skill-evolve files; merging those later may need minor line-level reconciliation.
- Removing persona wording from the DS roast description could slightly shift trigger phrasing; no trigger eval suite exists for it yet.

# Spec

Terms: `herdr-tasks` = background workflow scheduler and Tasks panel (`dg-tasks` mod); `verify_plan.py` = plan linter and verification script at `skills/plan-tasks/verify_plan.py`; `skill_requires.py` = frontmatter `requires:` validator at `.claude/hooks/skill_requires.py`; `skill_eval.py` = trigger evaluation runner at `tools/skill_eval.py`; `PEP 723` = inline script metadata block (`# /// script`); `unhobble` = removing obsolete model workarounds, defensive boilerplate, and over-constrained rules from active skills/rules; `taste rubric` = 3–5 observable quality criteria graded by an outside judge/verifier rather than the implementing worker.

## Scope
- **Repo:** `/home/dobraga/src/dotfiles`
- **Branch:** `master`
- **Untouched dirty/untracked files (explicitly out of scope):** `.zshrc`, `.claude/hooks/notify.log.2026-12-05`, `.claude/hooks/perm-probe.py`, `tests/test_planner_bench.py`, `docs/tasks/plan-planner-benchmark.md`, `docs/tasks/plan-planner-benchmark.spec.md`, `docs/tasks/plan-planner-benchmark-hard.md`, `docs/tasks/plan-planner-benchmark-hard.spec.md`, `skills/.agent-usage.json`.
- **Touched files (18 total: 13 modified, 5 created):**
  - `skills/prd-ml/SKILL.md:1-399` (`behaviour change: yes` — split to ≤120-line entrypoint + `grill-me` pointer; frontmatter `description` preserved)
  - `skills/prd-ml/references/questions.md` (Create)
  - `skills/prd-ml/references/prd-template.md` (Create)
  - `skills/prd-ml/references/example-prd.md` (Create)
  - `skills/ds-roast/SKILL.md:1-324` (`behaviour change: yes` — split to ≤120-line entrypoint, update `description` to drop persona copy, replace persona/tone boilerplate with concrete verification instruments)
  - `skills/ds-roast/references/review-checklist.md` (Create)
  - `skills/ds-roast/references/report-template.md` (Create)
  - `skills/qa-roaster/agents/roaster.md:1-10` (`behaviour change: yes` — insert concise `## Verification instruments` block; `skills/qa-roaster/SKILL.md` unchanged)
  - `rules/python.md:1-72` (`behaviour change: yes` — frame greenfield defaults vs. repo-idiom edits, drop `# BAD`/`# GOOD` and overbroad bans)
  - `skills/skill-evolve/SKILL.md:79-89` (`behaviour change: yes` — add `## 6b. Unhobble: prune obsolete rules` audit step; frontmatter `description` preserved)
  - `skills/grill-me/SKILL.md:1-10` (`behaviour change: yes` — integrate Altitude, 4-question Depth, and Range without roleplay; keep ≤45 lines; frontmatter `description` preserved)
  - `skills/data-analyst/SKILL.md:10-15` (`behaviour change: no` — add 1-line pointer to rawest primary data and `grill-me` for ambiguous framing; frontmatter `description` preserved)
  - `skills/herdr-tasks/SKILL.md:60-65` (`behaviour change: no` — add `## Outcome-loop patterns` guidance section; no live workflow creation; frontmatter `description` preserved)
  - `skills/plan-tasks/agents/planner.md:44-66` (`behaviour change: yes` — add optional rich references and taste rubrics with outside judge/verifier under `## Plan rules`)
  - `skills/plan-tasks/SKILL.md:40-48` (`behaviour change: yes` — note in `## 4. Execute` that workers follow cited rich references and never self-grade a taste rubric)
  - `skills/plan-review/agents/comprehension.md:28-34` (`behaviour change: yes` — extend check 3 to flag prose-only UI/behavioral specs missing a concrete reference or observable rubric)
  - `skills/plan-review/agents/implementation-readiness.md:25-36` (`behaviour change: yes` — extend check 7 to verify cited rich reference paths exist and taste rubrics name an outside judge/verifier)
  - `skills/plan-review/agents/zoom-out.md:25-33` (`behaviour change: yes` — extend check 6 to flag walls of prose where a rich reference or outside-judge rubric would prevent rework)
- **Prerequisites:** `HEAD` `b4a6461` (2026-12-22); `git status --short` clean for all 13 modified paths and absent for all 5 created paths; tools `python3`, `/home/dobraga/.local/bin/uv` (`pytest`); overlapping open plans in `docs/tasks/` (none for `prd-ml`, `ds-roast`, `grill-me`, `herdr-tasks`): active/unmarked drafts `plan-agents-to-skills` (pins `rules/python.md`, `skills/qa-roaster/agents/roaster.md`, `skills/data-analyst/SKILL.md`), `plan-agy-learning-loop` (pins one line in `skills/skill-evolve/SKILL.md`), `plan-planner-benchmark-hard` (untracked draft; references `skills/plan-tasks/SKILL.md`, `skills/plan-tasks/agents/planner.md`); implemented-awaiting-manual-checks unarchived plans touching `skills/plan-tasks/` or `skills/plan-review/`: `plan-consultant-effort-ladder`, `plan-gate-plan-format`, `plan-goldfish-review`, `plan-llm-routing-lessons`, `plan-plan-review-feedback`, `plan-plan-review-lens-tier`, `plan-plan-review-slim`, `plan-plan-spec-split`, `plan-plan-tasks-advisor`, `plan-plan-tasks-agents`, `plan-plan-tasks-analyst`, `plan-plan-tasks-improvements`, `plan-plan-tasks-slim`, `plan-planner-benchmark` (untracked), `plan-single-plan-file`, `plan-skills-slim-tokens`.

## Task Table

| task | effort | model | owns | depends on | group | check |
|---|---|---|---|---|---|---|
| T1 Split `prd-ml` into lean entrypoint + references and add `grill-me` pointer | medium | mid | Modify `skills/prd-ml/SKILL.md`, Create `skills/prd-ml/references/questions.md`, Create `skills/prd-ml/references/prd-template.md`, Create `skills/prd-ml/references/example-prd.md` | — | 1 | V1, V7 |
| T2 Split `ds-roast` into lean entrypoint + references, swap persona for concrete instruments, and add verification instruments to `qa-roaster` | medium | mid | Modify `skills/ds-roast/SKILL.md`, Create `skills/ds-roast/references/review-checklist.md`, Create `skills/ds-roast/references/report-template.md`, Modify `skills/qa-roaster/agents/roaster.md` | — | 1 | V2, V3, V7 |
| T3 Tighten `rules/python.md` and add unhobble audit step to `skill-evolve` | low | cheap | Modify `rules/python.md`, Modify `skills/skill-evolve/SKILL.md` | — | 1 | V4, V7 |
| T4 Add Altitude/Depth/Range to `grill-me`, pointer to `data-analyst`, and outcome-loop patterns to `herdr-tasks` | medium | mid | Modify `skills/grill-me/SKILL.md`, Modify `skills/data-analyst/SKILL.md`, Modify `skills/herdr-tasks/SKILL.md` | — | 1 | V5, V7 |
| T5 Add rich references and outside-judge taste rubrics to `plan-tasks` and `plan-review` | medium | mid | Modify `skills/plan-tasks/agents/planner.md`, Modify `skills/plan-tasks/SKILL.md`, Modify `skills/plan-review/agents/comprehension.md`, Modify `skills/plan-review/agents/implementation-readiness.md`, Modify `skills/plan-review/agents/zoom-out.md` | — | 1 | V6, V7, V8, V9 |
| T6 Verify and close: run verify_plan.py | low | cheap | Modify `docs/tasks/plan-ambitious-context-engineering.md` | T1, T2, T3, T4, T5 | 2 | `python3 -I /home/dobraga/src/dotfiles/skills/plan-tasks/verify_plan.py docs/tasks/plan-ambitious-context-engineering.md` exits 0 or 1 (run by the session; read-only except the plan, its spec and their archive/ paths) |

## Checks

```verify
V1: python3 -I -c 'from pathlib import Path; s = Path("skills/prd-ml/SKILL.md").read_text(); assert len(s.splitlines()) <= 120, len(s.splitlines()); refs = ["references/questions.md", "references/prd-template.md", "references/example-prd.md"]; assert all(r in s and (Path("skills/prd-ml") / r).is_file() for r in refs); assert "grill-me" in s'
V2: python3 -I -c 'from pathlib import Path; s = Path("skills/ds-roast/SKILL.md").read_text(); assert len(s.splitlines()) <= 120, len(s.splitlines()); assert "**Persona**" not in s and "Hall of Shame" not in s and "pure roast mode" not in s; refs = ["references/review-checklist.md", "references/report-template.md"]; assert all(r in s and (Path("skills/ds-roast") / r).is_file() for r in refs); low = s.lower(); assert all(k in low for k in ["leakage", "skew", "calibration"])'
V3: python3 -I -c 'from pathlib import Path; s = Path("skills/qa-roaster/agents/roaster.md").read_text(); assert "Verification instruments" in s and "read-only" in s.lower() and "NO FINDINGS" in s'
V4: python3 -I -c 'from pathlib import Path; p = Path("rules/python.md").read_text(); assert len(p.splitlines()) <= 45, len(p.splitlines()); assert "# BAD" not in p and "# GOOD" not in p and "os.path` is forbidden" not in p; assert all(k in p for k in ["greenfield", "uv", "pydantic", "pathlib", "logging", "# /// script"]); e = Path("skills/skill-evolve/SKILL.md").read_text(); assert "## 6b. Unhobble" in e and "rules/" in e'
V5: python3 -I -c 'from pathlib import Path; g = Path("skills/grill-me/SKILL.md").read_text(); assert len(g.splitlines()) <= 45, len(g.splitlines()); assert all(k in g for k in ["Altitude", "Depth", "Range", "outside judge"]); d = Path("skills/data-analyst/SKILL.md").read_text(); assert "grill-me" in d; h = Path("skills/herdr-tasks/SKILL.md").read_text(); assert "## Outcome-loop patterns" in h and "{{steps." in h and "condition" in h'
V6: python3 -I -c 'from pathlib import Path; pl = Path("skills/plan-tasks/agents/planner.md").read_text(); sk = Path("skills/plan-tasks/SKILL.md").read_text(); c = Path("skills/plan-review/agents/comprehension.md").read_text(); ir = Path("skills/plan-review/agents/implementation-readiness.md").read_text(); zo = Path("skills/plan-review/agents/zoom-out.md").read_text(); assert "Rich references" in pl and "Taste rubrics" in pl and "outside judge" in pl; assert "rich reference" in sk.lower() and "rubric" in sk.lower(); assert "reference" in c.lower() and "rubric" in c.lower(); assert "outside judge" in ir.lower() and "rubric" in ir.lower(); assert "reference" in zo.lower() and "rubric" in zo.lower()'
V7: python3 -I -c 'import json, subprocess, sys; r = subprocess.run([sys.executable, "-I", ".claude/hooks/skill_requires.py", "--json"], capture_output=True, text=True); touched = {"prd-ml", "ds-roast", "skill-evolve", "qa-roaster", "plan-tasks", "plan-review", "grill-me", "data-analyst", "herdr-tasks"}; bad = [x for x in json.loads(r.stdout) if x["skill"] in touched]; assert not bad, bad'
V8: /home/dobraga/.local/bin/uv run --with pytest pytest -q tests/test_verify_plan.py tests/test_archive_plan.py
V9: python3 -I /home/dobraga/src/dotfiles/skills/plan-tasks/verify_plan.py --lint docs/tasks/plan-ambitious-context-engineering.md
```

## Decisions
1. **Split `prd-ml` and `ds-roast` into ≤120-line entrypoints + `references/`** (mirroring `skills/data-analyst/SKILL.md`, 64 lines with `references/`): keeps always-loaded context lean while preserving full checklists and templates on demand.
2. **Preserve `description` frontmatter on all skills except `ds-roast`**: `ds-roast` currently embeds persona copy (`No feelings attached — pure roast mode`) in `description` (`skills/ds-roast/SKILL.md:3`). Updating only `ds-roast` avoids unnecessary trigger churn on skills that have `evals/triggers.jsonl` (`data-analyst`, `herdr-tasks`, `plan-tasks`, `plan-review`, `qa-roaster`, `skill-evolve`). `ds-roast` has no `evals/triggers.jsonl` (verified 2026-12-22 via `ls skills/*/evals/triggers.jsonl`), so `tools/skill_eval.py` is not run; if any worker alters a skill with `evals/triggers.jsonl`, it must run `python3 -I tools/skill_eval.py <name>`.
3. **`qa-roaster` minimal edit**: reading `skills/qa-roaster/SKILL.md` (40 lines) and `skills/qa-roaster/agents/roaster.md` (61 lines) confirmed zero theatrical persona framing. We leave `SKILL.md` untouched and add only a 4-line `## Verification instruments` block in `agents/roaster.md`.
4. **Scoped `skill_requires.py` check (V7)**: `python3 -I .claude/hooks/skill_requires.py` currently exits 1 due to an unrelated pre-existing issue (`weekly-recap: requires unknown skill brain-ask`, observed 2026-12-22). V7 parses `--json` output and asserts zero issues across all 9 touched skills.
5. **Scoped pytest check (V8)**: `tests/test_verify_plan.py` and `tests/test_archive_plan.py` pass 43/43 (observed 2026-12-22). `tests/test_plan_tasks_routing.py` and `tests/test_plan_review_config.py` each have 1 pre-existing unrelated failure on `opencode` capability rejection (`test_save_routing_warnings_and_capability_rejection` and `test_opencode_and_agy_optional_effort_and_capability_rejection`); we do not touch routing/config scripts, so V8 runs the two passing plan-format/archive suites.
6. **All 5 implementation tasks run in Group 1 in parallel**: their `owns` sets are strictly disjoint and no task's check reads another task's output.

## Alternatives considered
- **Delete `prd-ml` and `ds-roast` checklists instead of splitting to `references/`:** Rejected because the domain checklists (temporal leakage, MLOps gates, PRD sections) remain high-value when needed; progressive disclosure removes token overhead on load without losing reference depth.
- **Create a live scheduled Herdr workflow to demonstrate Improvement 5:** Rejected because the user explicitly requested guidance-only updates to `skills/herdr-tasks/SKILL.md` and no live scheduled workflow creation.
- **Add a new `evals/triggers.jsonl` for `ds-roast` and `grill-me`:** Rejected as out of scope (YAGNI) and because `tools/skill_eval.py` runs headless `claude -p` calls across multiple runs per case; frontmatter and content assertions cover this plan.

## Non-goals
- Editing or cleaning up any unrelated dirty/untracked files (`.zshrc`, `.claude/hooks/*`, `tests/test_planner_bench.py`, `docs/tasks/plan-planner-benchmark*`, `skills/.agent-usage.json`).
- Fixing the pre-existing `weekly-recap` missing `brain-ask` require or the pre-existing `opencode` routing/config pytest failures.
- Creating or modifying any live `~/.config/herdr-app/data/tasks/tasks.json` workflow or schedule.
- Modifying `skills/plan-tasks/verify_plan.py` or `skills/plan-review/SKILL.md` code/orchestration logic.

## Risks
- **Line-level overlap with unarchived plans:** `plan-agy-learning-loop` and `plan-planner-benchmark-hard` (plus older unarchived `plan-plan-tasks-*` / `plan-plan-review-*` plans) reference some of the same markdown files. Mitigation: edits are additive or cleanly sectioned; reconcile if any of those drafts is later executed.
- **`ds-roast` trigger sensitivity:** Removing `pure roast mode` from `skills/ds-roast/SKILL.md:3` could narrow informal trigger matches. Mitigation: keep `roast` in the skill `name` and keep core ML/leakage/MLOps review terms in `description`.

## Rollback
All changes are plain Markdown files under `skills/` and `rules/` on `master`. Roll back with `git checkout -- skills/ rules/` and remove the 5 newly created files under `skills/prd-ml/references/` and `skills/ds-roast/references/`.

## Context
- `skills/prd-ml/SKILL.md:1-399` — 399 lines, 14,228 bytes (`wc -lc`, 2026-12-22); sections: `The Job` (:12), `Step 1: Identify Project Type` (:24), `Step 2: Clarifying Questions` (:38-137), `Step 3: PRD Structure` (:138-297), `Writing for Implementers` (:298-309), `Example PRD (Excerpt)` (:310-384), `Checklist` (:385-399).
- `skills/ds-roast/SKILL.md:1-324` — 324 lines, 27,481 bytes (`wc -lc`, 2026-12-22); persona lines at :3, :8, :10; `Hall of Shame` at :235-238; `Tone Rules` at :318-324; checklists at :58-234; reference checklist/action plan/verdict at :241-315.
- `skills/qa-roaster/SKILL.md:1-40` (40 lines) and `skills/qa-roaster/agents/roaster.md:1-61` (61 lines) — functional read-only reviewer framing only, no theatrical persona.
- `rules/python.md:1-72` — 72 lines, 2,033 bytes (`wc -lc`, 2026-12-22); `# BAD` (:44) and `# GOOD` (:53) examples; global bans at :18-26 (`os.path` forbidden, no `typing` imports, never hardcoded constants).
- `skills/skill-evolve/SKILL.md:1-96` — 96 lines (`wc -lc`, 2026-12-22); `## 6. Stale skills` (:79-81) and `## 7. Consolidate` (:83-88) cover unused/stale skills only, not obsolete rules inside active skills/rules.
- `skills/grill-me/SKILL.md:1-10` — 10 lines (`wc -lc`, 2026-12-22); relentless one-at-a-time decision-tree interview.
- `skills/data-analyst/SKILL.md:1-64` — 64 lines (`wc -lc`, 2026-12-22); `## Principles` (:10-14) and `## References (load only when needed)` (:16-21).
- `skills/herdr-tasks/SKILL.md:1-80` — 80 lines (`wc -lc`, 2026-12-22); `## Workflows` (:46-60) documents `command`, `prompt`, `task`, `approval`, `alert`, `condition`, `branch`, `{{steps.<id>.<field>}}`, `$HERDR_<ID>_<FIELD>`; `## Schedules` (:62-64).
- `skills/plan-tasks/agents/planner.md:44-66` (69 lines), `skills/plan-tasks/SKILL.md:40-48` (50 lines), `skills/plan-review/agents/comprehension.md:28-34` (34 lines), `skills/plan-review/agents/implementation-readiness.md:25-36` (36 lines), `skills/plan-review/agents/zoom-out.md:25-33` (33 lines) — currently mention `Tests` and `verify` checks, with no mention of rich references, mockups, or taste rubrics/outside judges.

## Task detail

### T1: Split `skills/prd-ml` into lean entrypoint + references
- Move `skills/prd-ml/SKILL.md:38-137` (Universal + 4 project-type question banks) into `skills/prd-ml/references/questions.md`.
- Move `skills/prd-ml/SKILL.md:138-309` and `:385-399` (15-section PRD Structure, Writing for Implementers, Checklist) into `skills/prd-ml/references/prd-template.md`, trimming defensive boilerplate while keeping all concrete ML/MLOps section headings and output paths.
- Move `skills/prd-ml/SKILL.md:310-384` (Automated Clinical Note Tagging example) into `skills/prd-ml/references/example-prd.md`.
- Rewrite `skills/prd-ml/SKILL.md` to ≤120 lines:
  - Keep exact frontmatter (`name: prd-ml`, unchanged `description`).
  - Keep `## The Job` (with exact output paths `docs/prd/[feature-name]/prd.md` and `docs/prd/[feature-name]/tasks.md`, and "Do NOT start implementing").
  - Keep `## Step 1: Identify Project Type` (compact 5-row list/table).
  - Add concise `## Step 2: Clarify & Sharpen` pointing to `references/questions.md` and adding a 1-line pointer to `grill-me` when problem framing, ambition, or success criteria are still open (Altitude / Depth / Range).
  - Add `## References (load only when needed)` linking `references/questions.md`, `references/prd-template.md`, and `references/example-prd.md`.

### T2: Split `skills/ds-roast`, swap persona for concrete instruments, and update `qa-roaster`
- Move `skills/ds-roast/SKILL.md:58-234` (Critical, Modeling, MLOps, Code Quality anti-pattern checklists) into `skills/ds-roast/references/review-checklist.md`.
- Move `skills/ds-roast/SKILL.md:241-315` (Reference Checklist, Prioritized Action Plan, Verdict) into `skills/ds-roast/references/report-template.md`, stripping theatrical copy ("No diplomatic language", "No gold stars").
- Rewrite `skills/ds-roast/SKILL.md` to ≤120 lines:
  - Update frontmatter `description` to remove `"No feelings attached — pure roast mode."` while keeping ML/DS/MLOps review triggers (`leakage`, `modeling issues`, `train/inference skew`, `calibration`, `MLOps`).
  - Remove lines 8–10 (`You are a ruthlessly honest...`, `**Persona**: ...`), `### 💀 The Hall of Shame`, and `## Tone Rules`.
  - Add `## Concrete Verification Instruments` requiring programmatic/evidence-backed checks whenever code, SQL, data, or model artifacts are accessible:
    1. **Leakage & lag overlap**: trace SQL `GROUP BY`/windows and pandas/polars `groupby`/`rolling`/`shift` against prediction timestamp and target horizon; where data/SQL is accessible, run a read-only check verifying `max(feature_ts) < prediction_ts <= target_ts`.
    2. **Train-vs-inference skew**: diff preprocessing/feature transforms between training and serving paths (or verify a single serialized pipeline artifact).
    3. **Held-out metric & calibration**: verify reported metrics come from an untouched held-out/temporal split, compare against a simple baseline, and verify calibration (Brier/ECE/reliability) for probabilistic outputs or cite its absence at `file:line`.
    4. **Reproducibility & tests**: check lockfiles, global seeds, and transform/pipeline tests directly in repo files.
  - Keep required finding fields (`Location`, `Problem`, `Consequence`, `Fix`), `## References (load only when needed)` linking `references/review-checklist.md` and `references/report-template.md`, and concise reporting flow (Reconnaissance -> Instruments -> Findings -> Checklist/Action Plan/Verdict).
- In `skills/qa-roaster/agents/roaster.md`, insert a concise 4-line `## Verification instruments` section right after line 5 instructing the read-only reviewer to ground findings in concrete read-only tool checks (e.g., `rg` for `shell=True`/`eval`/`pickle`/secrets, Dockerfile/CI/K8s config inspection, existing test/linter output) rather than speculation. Do not modify `skills/qa-roaster/SKILL.md`.

### T3: Tighten `rules/python.md` and add unhobble step to `skills/skill-evolve/SKILL.md`
- Rewrite `rules/python.md` to ≤45 lines:
  - Update frontmatter `description` to: `Python code standards. Apply as defaults on greenfield code; on edits to existing codebases, match surrounding repo idiom.`
  - Add a 2-line `## Scope` section (greenfield defaults vs. match surrounding repo idiom on edits).
  - Keep `## File Structure (Intent-First)` (entry point / public API first, private `_helpers` at bottom).
  - Replace the rigid `## Rules` table with a concise `## Defaults` list keeping genuine tastes: `uv` (`uv run`), `pathlib.Path` over `os.path`, `logging` over `print()`, modern built-in typing (`list[str]`, `str | None`; import from `typing` only for constructs not in builtins such as `Protocol`/`TypedDict`/`Annotated`), `pydantic` at data boundaries and `pydantic-settings` for config/env, and PEP 723 (`# /// script`) for standalone scripts with dependencies.
  - Remove `# BAD` / `# GOOD` (lines 41–72) and overbroad global bans (`os.path` is forbidden, no `typing` imports, never hardcoded constants, mandatory `__main__` guard, mandatory helper extraction for inline comments).
- In `skills/skill-evolve/SKILL.md`, insert `## 6b. Unhobble: prune obsolete rules` right after `## 6. Stale skills` (after line 81):
  - Audit active skills and `rules/*.md` (not only unused skills) for legacy model workarounds, defensive boilerplate, overbroad bans conflicting with repo idioms, and duplicated always-loaded rules.
  - Flag entrypoints past ~120 lines for splitting into `references/<topic>.md`.
  - Propose exact deletions or splits as diffs and apply only with the user's yes.
  - Keep frontmatter `description` unchanged.

### T4: Sharpen `grill-me`, add `data-analyst` pointer, and add outcome-loop patterns to `herdr-tasks`
- Update `skills/grill-me/SKILL.md` (≤45 lines, keeping frontmatter `name` and `description` unchanged):
  - Keep the existing one-at-a-time interview, recommended answer per question, and "explore the codebase instead" rule.
  - Add three concise pre-planning sharpening lenses:
    - **Altitude**: shift noun -> verb (recurring capability/outcome, not just a one-off artifact) and probe the goal beyond the stated goal.
    - **Depth** (4-question prompt): (1) what a top practitioner would do differently; (2) the rawest primary material/data to work from; (3) specific expert methods or concrete tools/instruments; (4) an objective outside judge/verifier to prove success.
    - **Range**: borrow concrete methods from adjacent disciplines and run an adversarial failure-mode pass without theatrical persona roleplay.
- In `skills/data-analyst/SKILL.md`, add one bullet under `## Principles` (after line 11): prefer rawest primary tables/events over pre-aggregated summaries, and use `grill-me` when the underlying business question or ambition is ambiguous. Keep `description` unchanged.
- In `skills/herdr-tasks/SKILL.md`, add `## Outcome-loop patterns` right before `## Schedules` (around line 61), guidance-only (~15–20 lines):
  - Frame recurring workflows around durable outcomes (verb-level loops) rather than passive reminders.
  - Show a compact 4-step pattern using valid primitives (`command` -> `prompt` -> `command`/`prompt` outside judge -> `condition` + `branch` to `alert` (`warn`) or `approval`):
    1. `fetch` (`command`): pull raw primary data (git diff, metrics, logs, test output) — never ask a prompt to guess.
    2. `act` (`prompt`, `read-only` or `worktree`): analyze or prepare a candidate change using `{{steps.fetch.stdout}}`.
    3. `judge` (`command` verifier/test or separate read-only `prompt` judge): evaluate against an objective check/rubric (using `$HERDR_ACT_RESPONSE` or `{{steps.act.response}}`).
    4. `gate` (`condition` + `branch`): on failure/warning, emit `alert` (`warn`) or stop at `approval` before any external/mutating step.
  - Keep `description` unchanged and touch no live tasks store.

### T5: Add rich references and outside-judge taste rubrics to `plan-tasks` and `plan-review`
- In `skills/plan-tasks/agents/planner.md` (under `## Plan rules`, after line 63):
  - Add `- **Rich references** (optional, in spec `Task detail` or `Context`): when prose alone is ambiguous (UI/herdr-app layout, bug repros, API contracts, complex output), cite concrete artifacts — an executable test or reproducer, reference code (`path:start-end`), or a self-contained HTML mockup — instead of walls of markdown prose.`
  - Add `- **Taste rubrics** (optional, for judgment-heavy deliverables such as UI, UX, or writing): include 3–5 observable criteria and name an outside judge/verifier (automated script, visual/DOM check, or independent read-only reviewer); never let the implementing worker self-grade.`
- In `skills/plan-tasks/SKILL.md` (`## 4. Execute`, line 44):
  - Extend the worker-reading sentence to note that workers follow any cited rich references (reproducers, reference code, HTML mockups) and never self-grade a taste rubric assigned to an outside judge/verifier. Keep `description` unchanged.
- In `skills/plan-review/agents/comprehension.md` (check 3, line 31):
  - Extend check 3 to note that UI/visual or complex behavioral specs relying only on prose where a rich reference (reproducer, reference code, HTML mockup) or observable rubric is needed are a Major (or Nit if minor).
- In `skills/plan-review/agents/implementation-readiness.md` (check 7, line 32):
  - Extend check 7 to verify that any cited rich reference path exists (`test -e`) and any taste rubric names an outside judge/verifier rather than worker self-grading; otherwise Major.
- In `skills/plan-review/agents/zoom-out.md` (check 6, line 31):
  - Extend check 6 to also flag prose-heavy specs where a rich reference (executable test, reference code, HTML mockup) or outside-judge taste rubric would prevent rework.

## Tests
- **T1:** Happy path: V1 confirms `skills/prd-ml/SKILL.md` is ≤120 lines, links all 3 created reference files, and includes the `grill-me` pointer. Edge case: V7 confirms frontmatter parses cleanly with zero missing `requires:`.
- **T2:** Happy path: V2 confirms `skills/ds-roast/SKILL.md` is ≤120 lines, includes concrete leakage/skew/calibration instruments, links both created references, and drops persona/Hall of Shame/pure roast copy; V3 confirms `skills/qa-roaster/agents/roaster.md` adds `Verification instruments` while preserving read-only and `NO FINDINGS`. Edge case: V7 confirms `ds-roast` and `qa-roaster` frontmatter parses cleanly.
- **T3:** Happy path: V4 confirms `rules/python.md` is ≤45 lines, frames greenfield vs. edits, preserves `uv`/`pydantic`/`pathlib`/`logging`/`# /// script`, and removes `# BAD`/`# GOOD` and `os.path` ban; confirms `skills/skill-evolve/SKILL.md` adds `## 6b. Unhobble` covering `rules/`. Edge case: V7 confirms `skill-evolve` frontmatter has zero missing `requires:`.
- **T4:** Happy path: V5 confirms `skills/grill-me/SKILL.md` is ≤45 lines with Altitude/Depth/Range/outside judge, `skills/data-analyst/SKILL.md` references `grill-me`, and `skills/herdr-tasks/SKILL.md` adds `## Outcome-loop patterns` using `{{steps.` and `condition`. Edge case: V7 confirms all three skills have zero missing `requires:`.
- **T5:** Happy path: V6 confirms all 5 planning/review files include rich references and outside-judge taste rubrics; V8 runs `tests/test_verify_plan.py` and `tests/test_archive_plan.py` (43 tests); V9 runs `verify_plan.py --lint` on this plan. Edge case: V7 confirms `plan-tasks` and `plan-review` have zero missing `requires:`.

## Manual steps
- Run one live `/grill-me` -> `/plan-tasks` cycle on a UI or non-trivial feature to verify the Altitude/Depth/Range sharpener and rich-reference/rubric guidance in practice.
- Run `/ds-roast` on a real ML repo to confirm the concrete verification instruments run smoothly and surface evidence-backed findings.

## Todo
- [x] T1 Split `prd-ml` into lean entrypoint and three reference files (V1, V7)
- [x] T2 Split `ds-roast`, swap persona for concrete instruments, and add verification instruments to `qa-roaster` (V2, V3, V7)
- [x] T3 Tighten `rules/python.md` and add unhobble audit step to `skill-evolve` (V4, V7)
- [x] T4 Add Altitude/Depth/Range to `grill-me`, pointer to `data-analyst`, and outcome-loop patterns to `herdr-tasks` (V5, V7)
- [x] T5 Add rich references and outside-judge taste rubrics to `plan-tasks` and `plan-review` (V6, V7, V8, V9)
- [ ] Manual: Exercise one live planning session with a rich reference and one DS review on a real repo

## As built
No deviations.
Planner: gemini-4-neon-medium, N/A tokens, explorers 6, follow-ups 0, consult 0, plan-review 0/0/0

## Baseline
```text
b4a646161e6f28802c0fd0b394600ce073112c89
 M .zshrc
?? .claude/hooks/notify.log.2026-12-05
?? .claude/hooks/perm-probe.py
?? docs/tasks/plan-ambitious-context-engineering.md
?? docs/tasks/plan-planner-benchmark-hard.md
?? docs/tasks/plan-planner-benchmark-hard.spec.md
?? docs/tasks/plan-planner-benchmark.md
?? docs/tasks/plan-planner-benchmark.spec.md
?? skills/.agent-usage.json
?? tests/test_planner_bench.py
```
