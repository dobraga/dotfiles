# Plan: persona agents -> skills

## Goal
Apply the lesson "prefer skills over agents for structured workflows" (claude-mem obs #25968; talk "stop rebuilding agents, start building skills", https://www.youtube.com/watch?v=CEvIs9y1uog). A skill is a folder: a short `SKILL.md` (procedure + trigger description) plus reference files and scripts it loads only when needed. The five persona agents in `agents/` (linked at `~/.claude/agents` and `~/.gemini/agents`) become skills or merge into existing skills. Then `agents/` is deleted, so no agent and skill pair triggers twice.

| agent | outcome | where |
|---|---|---|
| data-analyst | new skill | `skills/data-analyst/` |
| ds-ml | new skill | `skills/ds-ml/` |
| mlops | new skill | `skills/mlops/` |
| report-writer | **merged** into `ml-report` (adds a Markdown -> PDF output rendered by `md-to-pdf`); no new skill | `skills/ml-report/SKILL.md` |
| qa-roaster | new skill that dispatches one fresh read-only `Explore` subagent | `skills/qa-roaster/` |

This closes item 6 ("Agents -> skills") of `docs/tasks/plan-skill-evals-versioning.md`.

## Scope
- Repo `/home/dobraga/src/dotfiles`, new branch `feat/agents-to-skills` from `master`, created in the **main checkout**, not in a worktree (see Risks R1).
- Touched: `agents/**` (deleted), `skills/{data-analyst,ds-ml,mlops,qa-roaster}/**` (new), `skills/ml-report/SKILL.md`, `readme.md`, `install_dotfiles.sh`, `.claude/workflow_example.md`, `docs/tasks/plan-test-herdr-files.md`, `docs/tasks/plan-skill-evals-versioning.md` (archived).
- **Not touched, never staged:** the edits that were already uncommitted when planning started: `skills/bitbucket/SKILL.md`, `skills/readme/SKILL.md`, `.claude/hooks/notify.log.2026-11-24` (deleted), `.claude/hooks/notify.log.2026-11-26`, `skills/.agent-usage.json` (live hook data, rewritten during the session).

## Findings (investigation, 2026-11-30)
**Install/linking.** `install_dotfiles.sh:124` links `skills`, `agents` and `rules` to both `~/.claude/<name>` and `~/.gemini/<name>` (`link_path`, `ln -sfn`). `AGENTS_DIR` (line 9) is defined but never used. Doctor check `skills-links` passes: both skills links resolve to the repo `skills/` [VERIFIED: `skill_doctor.py` run]. A new skill folder goes live in Claude Code and AGY the moment it is written to the working tree, with no install step.

**Validation of skills:**
- Trigger evals: `tools/skill_eval.py <name>...` reads `skills/<name>/evals/triggers.jsonl` (`{"prompt", "should_trigger"}` per line). It runs each prompt with `claude -p --tools Skill --model haiku` in a temp cwd, 3 runs per case (majority vote). It fails (exit 1) when precision or recall is under 0.8, and merges the scores into `skills/.evals.json`. `triggers.jsonl` is **gitignored** (`.gitignore:16`, a decision in plan-skill-evals-versioning), so the cases below are written down in this plan to make them reproducible.
- Doctor: `.claude/hooks/skill_doctor.py` (exit 1 on any `fail`). It has a `requires` check that calls `.claude/hooks/skill_requires.py`: a `requires: [a, b]` line in SKILL.md frontmatter must name existing skill dirs (`mcp:` entries are skipped). It has no "skill without evals" check. Baseline: all 9 checks PASS, exit 0; `skill_requires.py` exit 0 [VERIFIED].
- Unit tests: `python3 -m unittest discover -s tests -p 'test_skill_*.py'` gives `Ran 171 tests ... OK` [VERIFIED]. pytest is not installed for `python3`.
- Usage: `skill_usage.py record` counts `Agent` `subagent_type` uses in `skills/.agent-usage.json`. Counting started 2026-11-30 15:27Z. The only uses so far are `general-purpose` (7) and `web-fetch` (1); no persona agent has been used [VERIFIED]. That plan wanted about 2 weeks of data first. The user asked for the conversion now, on design grounds, so this plan does not wait (git keeps the agents).

**References to the old agents** (`git grep`, excluding `docs/tasks/archive` and `graphify-out`):
- `.claude/workflow_example.md:2-6`: "data-analyst agent ... report-writer agent".
- `readme.md:39` (`agents/` in the symlink list), `readme.md:78-79` (`agents/` bullet).
- `install_dotfiles.sh:9` (`AGENTS_DIR`), `:124` (`agents` in the loop). Lines 284-285 only remove stray project-level symlinks; keep them.
- `docs/tasks/plan-test-herdr-files.md:12,21,28,50` use `agents/ds-ml.md` and the `agents/` folder as manual test fixtures.
- `docs/tasks/plan-skill-evals-versioning.md` Part C verdicts and item 6.
- The agents cross-reference each other (`ds-ml` -> data-analyst, `report-writer` -> both). They also point to `.claude/agents/reference/*.md` and `.claude/rules/python.md`, paths relative to the project. Those do not resolve outside this repo, which is a bug the conversion fixes.
- No references in: `AGENTS.md`, `.claude/settings.json`, `herdr-app/`, `skills/plan-tasks` (its model tiers name no agents), `ds-roast`, `ml-report`, `md-to-pdf`, `ml-results-readme`, `prd-ml` [VERIFIED by grep].
- `tests/test_skill_usage.py:96-98` uses `"qa-roaster"` only as an arbitrary `subagent_type` string: **no change**.

**report-writer overlap.** It overlaps almost entirely with two existing skills:
- `ml-report` already owns "write up results / executive summary / dataset overview / model comparison / recommendations" (as HTML or slides).
- `md-to-pdf` owns Markdown -> PDF, and explicitly forbids `pandoc`, which report-writer prescribes.
- `ml-results-readme` is a different artifact (an experiment-track README); no overlap beyond honesty rules.
- Unique to report-writer: the "Limitations & Risks" section, the writing principles, the list of inputs to collect (notebooks, `reports/*_summary.md`, MLflow summaries, eval CSVs) and the Markdown-first PDF output.

Decision: **merge into `ml-report`** as a third output, "Markdown -> PDF". A separate skill would compete with `ml-report` on every "write up results" prompt, and its pandoc step would contradict `md-to-pdf`. Out of scope, seen while reading: `ml-report` step 5 calls an `impeccable` skill that does not exist in `skills/`.

**qa-roaster pattern.** Copied from `feat/plan-review` (PR #4, still OPEN, not merged):
- `skills/plan-review/SKILL.md` holds the procedure: guard, verbatim launch prompt, failed-reviewer rule, Isolation section.
- `skills/plan-review/agents/<lens>.md` holds the reviewer role.
- The reviewer is launched with `subagent_type: "Explore"`. Probed 2026-11-30 on that branch: Explore gets neither the conversation nor CLAUDE.md/AGENTS.md, and it read a 400-line file through to the end.

**This plan copies the pattern and does not depend on PR #4.** No file of plan-review is linked, required or needed. If PR #4 merges, changes or is dropped, qa-roaster is unaffected.

## Design
Shared rules for the four new skills:
- Frontmatter: `name: <dir name>` (line 2), `description:` in the repo style (what it does + `TRIGGER when ...` + a "Not for X (use Y)" clause naming the nearest sibling skill), and optional `requires: [..]` on one line.
- Keep the agent's substance. Drop persona framing ("You are a senior ..."), `model:` and `tools:`. SKILL.md is the procedure, at most 150 lines. Long material lives in `references/` and is linked as a relative Markdown link (`[plotting](references/plotting.md)`), so it loads only when needed and resolves under both `~/.claude/skills` and `~/.gemini/skills`.
- Python rules: point to `~/.claude/rules/python.md` (AGY: `~/.gemini/rules/python.md`), not `.claude/rules/python.md`.
- **Long runs:** data-analyst, ds-ml and mlops each end with a short "Long runs" section. Work that spans several notebooks or long executions (full notebook sequence with `nbconvert --execute`, an Optuna search, image builds or load tests) runs in one `general-purpose` subagent: Claude `Agent`, tier `mid`; AGY `invoke_subagent`. The prompt is `Read <SKILL_DIR>/SKILL.md and follow it. Task: <task>. Project root: <root>. Return the paths you wrote and the key numbers.` `general-purpose` receives AGENTS.md and CLAUDE.md, so it follows the repo rules (probe result from plan-review).
- References are moved with `git mv` (history kept, one home per fact). Files used by both data-analyst and ds-ml (`plotting.md`, `polars.md`) live in `skills/data-analyst/references/`. ds-ml links them as `../data-analyst/references/<f>.md` and declares `requires: [data-analyst]`, so the doctor `requires` check flags a rename.

Reference file mapping:

| from | to |
|---|---|
| `agents/reference/business-metrics.md` | `skills/data-analyst/references/business-metrics.md` |
| `agents/reference/ab-testing.md` | `skills/data-analyst/references/ab-testing.md` |
| `agents/reference/plotting.md` | `skills/data-analyst/references/plotting.md` |
| `agents/reference/polars.md` | `skills/data-analyst/references/polars.md` |
| `agents/reference/feature-engineering.md` | `skills/ds-ml/references/feature-engineering.md` |
| `agents/reference/modelling.md` | `skills/ds-ml/references/modelling.md` |
| `agents/reference/temporal-split.md` | `skills/ds-ml/references/temporal-split.md` |
| `agents/reference/snippet/eval_preprocessed_classifier.py` | `skills/ds-ml/references/eval_preprocessed_classifier.py` (moved unchanged) |

Per skill:
- **data-analyst**: question-first analysis, the pre-modeling checks (schema, temporal coverage per month, duplicate keys, nulls, row counts), the iterative drill-down triggers and loop, SQL style, notebook rules (`notebooks/`, execute with `nbconvert`, no `print`, final `reports/<analysis>_summary.md` with base64 figures). Metrics, A/B testing, plotting and Polars detail are links. The "Product-Minded"/"Storytelling" principles appear in both the agent body and `business-metrics.md`; keep one copy, in the reference.
- **ds-ml**: artifact decision table (EDA -> "use the data-analyst skill first"), standard notebook sequence 02-05, notebook-first rule, notebook standards, complexity ladder, the "sklearn Pipeline + feature-engine only" hard rule, the `eval_set` wrapper link, methodology, evaluation checklist. Not for reviews (`ds-roast`) or PRDs (`prd-ml`).
- **mlops**: responsibilities, production principles, tooling preferences, Docker practices, deployment checklist. Not for PRDs (`prd-ml`) or security/infra review (`qa-roaster`).
- **qa-roaster**: `SKILL.md`, copying plan-review's section shape:
  - Inputs: target, default = the current branch diff against the merge-base with the default branch plus uncommitted changes, or the paths/PR the user names. Repo root and skill dir.
  - 0 Guard: with no subagent tool, print `qa-roaster not run: a same-context review is not a fresh review` and stop.
  - 1 Launch: one reviewer, `subagent_type: "Explore"`, tier `mid`, effort `medium` (the agent ran on Sonnet). The prompt is verbatim, nothing else added: `You are a fresh, read-only QA reviewer with no conversation history; do not ask questions. Read <SKILL_DIR>/agents/roaster.md and follow it exactly. Target: <TARGET>. Repository root: <REPO_ROOT> (read and search it; read every changed file in full; never edit or write files, never run commands that change files). Return your report as your final message.`
  - 2 Failed reviewer: an error, a timeout, or a reply with neither findings nor `NO FINDINGS`. Retry once, then report `not run`, never "no findings".
  - 3 Output: relay the report sorted by severity. Fix nothing unless the user asks.
  - Scope: ML methodology goes to `ds-roast`; a plain correctness review of a diff goes to the built-in `/code-review`.
  - Isolation: restate the plan-review probe result as text, without linking to the unmerged file. AGY isolation is `[UNVERIFIED]`.

  `agents/roaster.md` is the qa-roaster body without persona: review scope, OWASP list, infra checklist, code red flags, reporting format (severity / location / issue / exploit scenario / recommendation), the "be specific" example, read-only rule, `NO FINDINGS` rule. One lens only: the old agent had one, and splitting into several lenses is a non-goal.
- **ml-report** (merge):
  - Add output 3, "Markdown -> PDF": write `reports/report.md` in report-writer's 5 sections (Executive Summary, Data Overview, Model Results, Limitations & Risks, Recommendations), then render with `uv run ~/.claude/skills/md-to-pdf/md_to_pdf.py reports/report.md`, never pandoc.
  - Add a short "Writing" list (lead with conclusions, tables for numbers, quantify, one claim per paragraph, methodology to an appendix, business language in the summary). It applies to all outputs.
  - Extend step 1's inputs with `reports/*_summary.md` from data-analyst/ds-ml, MLflow run summaries and eval CSVs.
  - Description gains "PDF report / final report". `requires: [md-to-pdf]`.
  - HTML templates unchanged.

## Task Table

`task | effort (low/med/high) | model (cheap/mid/strong/xstrong) | owns (files) | depends on | group | check`

| task | effort | model | owns | depends on | group | check |
|---|---|---|---|---|---|---|
| T1 data-analyst skill + evals (cases E1) | med | mid | Create `skills/data-analyst/SKILL.md`, `skills/data-analyst/evals/triggers.jsonl`; Delete `agents/reference/{business-metrics,ab-testing,plotting,polars}.md` -> Create `skills/data-analyst/references/{same}.md` (git mv) | - | A | `cd ~/src/dotfiles && python3 tools/skill_eval.py data-analyst && [ "$(sed -n 2p skills/data-analyst/SKILL.md)" = "name: data-analyst" ] && [ $(wc -l < skills/data-analyst/SKILL.md) -le 150 ] && grep -qi 'temporal coverage' skills/data-analyst/SKILL.md && grep -qi 'general-purpose' skills/data-analyst/SKILL.md && ! grep -rn -e '\.claude/agents' -e '[^/]\.claude/rules' skills/data-analyst && test ! -e agents/reference/plotting.md` exits 0 |
| T2 ds-ml skill + evals (cases E2) | med | mid | Create `skills/ds-ml/SKILL.md`, `skills/ds-ml/evals/triggers.jsonl`; Delete `agents/reference/{feature-engineering,modelling,temporal-split}.md`, `agents/reference/snippet/eval_preprocessed_classifier.py` -> Create `skills/ds-ml/references/{same}` (git mv) | - | A | `cd ~/src/dotfiles && python3 tools/skill_eval.py ds-ml && [ "$(sed -n 2p skills/ds-ml/SKILL.md)" = "name: ds-ml" ] && [ $(wc -l < skills/ds-ml/SKILL.md) -le 150 ] && grep -q 'requires: \[data-analyst\]' skills/ds-ml/SKILL.md && grep -q 'EvalPreprocessedClassifier' skills/ds-ml/SKILL.md && grep -qi 'evaluation checklist' skills/ds-ml/SKILL.md && ! grep -rn -e '\.claude/agents' -e '[^/]\.claude/rules' skills/ds-ml && test -f skills/ds-ml/references/eval_preprocessed_classifier.py` exits 0 |
| T3 mlops skill + evals (cases E3) | low | mid | Create `skills/mlops/SKILL.md`, `skills/mlops/evals/triggers.jsonl` | - | A | `cd ~/src/dotfiles && python3 tools/skill_eval.py mlops && [ "$(sed -n 2p skills/mlops/SKILL.md)" = "name: mlops" ] && grep -qi 'deployment checklist' skills/mlops/SKILL.md && ! grep -rn '[^/]\.claude/rules' skills/mlops` exits 0 |
| T4 qa-roaster skill (Explore dispatch) + evals (cases E4) | high | mid | Create `skills/qa-roaster/SKILL.md`, `skills/qa-roaster/agents/roaster.md`, `skills/qa-roaster/evals/triggers.jsonl` | - | A | `cd ~/src/dotfiles && python3 tools/skill_eval.py qa-roaster && [ "$(sed -n 2p skills/qa-roaster/SKILL.md)" = "name: qa-roaster" ] && grep -q 'subagent_type: "Explore"' skills/qa-roaster/SKILL.md && grep -q 'agents/roaster.md' skills/qa-roaster/SKILL.md && grep -q 'not run' skills/qa-roaster/SKILL.md && grep -q 'NO FINDINGS' skills/qa-roaster/agents/roaster.md && grep -q 'OWASP' skills/qa-roaster/agents/roaster.md && ! grep -rn 'plan-review/' skills/qa-roaster` exits 0 |
| T5 merge report-writer into ml-report + evals (cases E5) | med | mid | Modify `skills/ml-report/SKILL.md`; Create `skills/ml-report/evals/triggers.jsonl` | - | A | `cd ~/src/dotfiles && python3 tools/skill_eval.py ml-report md-to-pdf && grep -q 'requires: \[md-to-pdf\]' skills/ml-report/SKILL.md && grep -q 'Limitations & Risks' skills/ml-report/SKILL.md && grep -q 'md_to_pdf.py' skills/ml-report/SKILL.md && ! grep -qi 'pandoc' skills/ml-report/SKILL.md && git diff --quiet -- skills/ml-report/templates` exits 0 |
| T6 update references to agents | low | cheap | Modify `readme.md`, `install_dotfiles.sh`, `.claude/workflow_example.md`, `docs/tasks/plan-test-herdr-files.md` | - | A | `cd ~/src/dotfiles && bash -n install_dotfiles.sh && ! grep -n -e AGENTS_DIR -e 'for name in skills agents' install_dotfiles.sh && ! grep -nE '\bagents/' readme.md docs/tasks/plan-test-herdr-files.md && ! grep -nE ' agent ' .claude/workflow_example.md` exits 0 |
| T7 delete `agents/`, close and archive plan-skill-evals-versioning | low | cheap | Delete `agents/data-analyst.md`, `agents/ds-ml.md`, `agents/mlops.md`, `agents/qa-roaster.md`, `agents/report-writer.md`; Delete `docs/tasks/plan-skill-evals-versioning.md` -> Create `docs/tasks/archive/2026-11-skill-evals-versioning.md` (git mv, then edit) | T1-T6 | B | `cd ~/src/dotfiles && test ! -e agents && test ! -e docs/tasks/plan-skill-evals-versioning.md && test -f docs/tasks/archive/2026-11-skill-evals-versioning.md && ! grep -q '^- \[ \]' docs/tasks/archive/2026-11-skill-evals-versioning.md && grep -q 'plan-agents-to-skills' docs/tasks/archive/2026-11-skill-evals-versioning.md` exits 0 |
| T8 verify (read-only) | low | cheap | none | T7 | C | every task check T1-T7 and every Verification command V1-V9 pass; report pass/fail with output per line; send failures to the owning task |

Effort scoring:
- T1, T2: med. Rewrites of 6-8K bodies with 4 file moves each, plus trigger descriptions with close siblings (ds-ml vs data-analyst vs ds-roast); verified by evals.
- T3: low. Short body, no references; mid instead of cheap because the description must not collide with `prd-ml`/`qa-roaster`.
- T4: high. A new dispatch pattern, a verbatim prompt that must stay exact, a collision with the built-in `code-review`/`security-review`, and the live behaviour cannot be checked headless.
- T5: med. Edits a 7.7K skill used by others and has a three-way trigger overlap (`md-to-pdf`, `ml-results-readme`).
- T6, T7: low. Mechanical, checked by grep.
- Escalate (effort first, then tier) only when a check fails.

Worker rules:
- Eval failure loop: on a failing case, edit only the `description` and rerun. At most 2 rewrites per skill. If it still fails, report the failing prompts to the orchestrator and do not tune the cases to pass (no overfitting).
- No commits by workers. Only `git mv`, `git rm` and file edits inside `owns`.
- T7 runs `git mv` first and edits the archived copy afterwards (`docs/tasks/plan-*.md` edits fire the revu hook in a main session; subagents are skipped anyway). In the archived copy: tick item 6 as `- [x] 6 Agents -> skills (docs/tasks/plan-agents-to-skills.md)`, and add one line under Part C: "Pivot 2026-11-30: qa-roaster became a skill that dispatches a read-only Explore subagent (keeps isolation without a persona agent)". The item 3 note about the open obsidian-cli case stays as written.
- Eval caveat (found during execution): `claude -p --tools Skill` still exposes MCP tools; for prompts that point at something existing ("this events table", "my pipeline") Haiku may call a search tool (claude-mem smart_search) instead of the Skill tool. Fix in the skill description: "Invoke this skill first, before any search or file lookup, even when the user points at an existing table, file or dataset".

## Eval cases (`skills/<name>/evals/triggers.jsonl`, gitignored, local)
Positives (`true`) and near-miss negatives (`false`). Write exactly these. A worker may add cases, never remove them.

**E1 data-analyst**
- true: "do an EDA on data/orders.parquet before we model churn"
- true: "compute D7 retention by signup cohort from this events table"
- true: "our A/B test on checkout finished, is the lift significant?"
- true: "write a SQL query for weekly funnel conversion from visit to purchase"
- false: "train a LightGBM churn model on these features"
- false: "review my ML pipeline for data leakage"
- false: "make a slide deck of these model results"
- false: "set up a new python project with uv"

**E2 ds-ml**
- true: "build a baseline churn classifier on the cleaned dataset"
- true: "add feature-engine preprocessing to my sklearn pipeline"
- true: "tune my XGBoost model's hyperparameters with Optuna"
- true: "set up time-based cross-validation for this entity by date data"
- false: "profile this dataset: nulls, duplicates and date coverage"
- false: "roast my ML project"
- false: "serve this model behind a FastAPI endpoint in Docker"
- false: "write a PRD for a churn model"

**E3 mlops**
- true: "deploy this trained model as an API with BentoML"
- true: "add drift monitoring with Evidently to the churn model"
- true: "write a multi-stage Dockerfile for the model serving service"
- true: "set up an MLflow model registry and a Prefect retraining pipeline"
- false: "write a PRD for an MLOps pipeline"
- false: "train a gradient boosting model on this data"
- false: "roast my Dockerfile and k8s manifests for security issues"
- false: "convert report.md to pdf"

**E4 qa-roaster**
- true: "roast this branch: find bugs and security holes before I merge"
- true: "QA my Terraform and Kubernetes manifests for misconfigurations"
- true: "roast the code in src/api for injection and auth problems"
- false: "roast my ML training notebook for leakage"
- false: "write pytest tests for this module"
- false: "write a commit message for the staged changes"
- false: "fix the failing test in tests/test_api.py"

**E5 ml-report** (and rerun the existing `md-to-pdf` cases as a regression check)
- true: "write up the model results as an HTML report"
- true: "make a slide deck of these experiment results"
- true: "turn the EDA and model summaries into an executive PDF report"
- true: "create the final report for this churn project with limitations and recommendations"
- false: "convert report.md to a PDF"
- false: "update the results README for the extractor experiments"
- false: "do an EDA on this dataset"

## Tests
- No Python code changes, so no new unit tests. The existing suite must stay green (V4).
- Trigger evals are the tests for the skills (E1-E5 + md-to-pdf regression).
- `eval_preprocessed_classifier.py` is moved unchanged (no edit, so the format/lint hooks do not rewrite it).

## Verification
Run from `/home/dobraga/src/dotfiles`, on the branch, after T7. Owner of every line: T8.
- V1 `python3 tools/skill_eval.py data-analyst ds-ml mlops qa-roaster ml-report md-to-pdf` exits 0.
- V2 `python3 .claude/hooks/skill_requires.py` exits 0 with no output.
- V3 `python3 .claude/hooks/skill_doctor.py` exits 0 and prints `PASS requires`.
- V4 `python3 -m unittest discover -s tests -p 'test_skill_*.py'` ends with `OK` (baseline 171 tests).
- V5 relative links resolve, printing nothing and exiting 0: `python3 -c "import re,sys,pathlib as p; bad=[f'{s}: {l}' for s in sys.argv[1:] for l in re.findall(r'\]\(([^)#\s]+)\)', p.Path(s).read_text()) if not l.startswith(('http','mailto','data:')) and not any(c in l for c in '<{') and not (p.Path(s).parent/l).exists()]; print(*bad, sep='\n'); sys.exit(bool(bad))" $(find skills/data-analyst skills/ds-ml skills/mlops skills/qa-roaster skills/ml-report -name '*.md')`
- V6 frontmatter names match dirs, printing nothing: `for d in data-analyst ds-ml mlops qa-roaster ml-report; do [ "$(sed -n 2p skills/$d/SKILL.md)" = "name: $d" ] || echo "BAD $d"; done`
- V7 no stale references, printing nothing: `git grep --untracked -nE '\.claude/agents/|agents/reference|(data-analyst|ds-ml|mlops|qa-roaster|report-writer) agent' -- . ':!docs/tasks/archive' ':!docs/tasks/plan-agents-to-skills.md' ':!graphify-out'`
- V8 `test ! -e agents && bash -n install_dotfiles.sh` exits 0.
- V9 unrelated files are untouched: `git diff --cached --name-only` lists none of `skills/bitbucket/SKILL.md`, `skills/readme/SKILL.md`, `.claude/hooks/notify.log.2026-11-24`, `.claude/hooks/notify.log.2026-11-26`, `skills/.agent-usage.json`. And `git diff -- skills/bitbucket/SKILL.md skills/readme/SKILL.md | sha256sum` equals the hash saved at Setup.

## Setup (orchestrator, before group A)
1. In `/home/dobraga/src/dotfiles` (main checkout): `git switch -c feat/agents-to-skills`. The unrelated uncommitted edits carry over unstaged.
2. Save the baseline: `git diff -- skills/bitbucket/SKILL.md skills/readme/SKILL.md | sha256sum > "${XDG_RUNTIME_DIR:-/tmp}/agents-to-skills.baseline"`.
3. Commit this plan file alone (AGENTS.md: the spec is committed before code), once the user approves.

## Alternatives considered
- **Keep the persona agents (status quo).** Rejected: each spawn loads the full persona with no progressive disclosure. The expertise cannot be used inline in the main session, and the reference paths (`.claude/agents/reference`) break outside this repo.
- **Keep agents as thin wrappers that load the new skills.** Rejected: two entry points trigger on the same prompts, which is the duplicate the user wants gone.
- **report-writer as its own skill.** Rejected: it competes with `ml-report` on "write up results" prompts, and its pandoc step contradicts `md-to-pdf`.
- **Keep qa-roaster as an agent** (verdict in plan-skill-evals-versioning Part C). Rejected (pivot): `Explore` already gives a fresh, read-only context with no Edit/Write tools, so the isolation survives while the procedure becomes a skill, like plan-review.
- **Depend on plan-review (link its Isolation section).** Rejected: PR #4 is open; a link to an unmerged file would dangle on master.
- **A shared `ds-references` skill for plotting/polars.** Rejected: it would be a skill that triggers on nothing. `requires:` + a relative link cover the sharing.
- **Copies of plotting.md/polars.md in both skills.** Rejected: two homes drift.

## Non-goals
- Renaming the skills (names stay `data-analyst`, `ds-ml`, `mlops`, `qa-roaster` to keep the vocabulary).
- Splitting qa-roaster into several lenses; changing `ml-report` HTML/slide templates; fixing `ml-report`'s reference to the missing `impeccable` skill.
- A doctor check for skills without evals; AGY trigger evals; tracking `triggers.jsonl` in git (see Q1).
- Changing `rules/python.md`, `ds-roast`, `md-to-pdf`, `ml-results-readme`, `prd-ml`.
- Removing `~/.claude/agents` / `~/.gemini/agents` symlinks from the home dir (manual step for the user, see Manual checks).

## Risks
- **R1 Evals test the live link, not the branch.** `claude -p` loads skills from `~/.claude/skills`, which points at this main checkout. Executing in a git worktree would evaluate master's skills. Mitigation: execute in the main checkout (Setup 1). Side effect: half-written skills are visible to other open sessions during execution.
- **R2 Trigger collisions:** data-analyst/ds-ml/ds-roast/prd-ml/ml-report/md-to-pdf, and qa-roaster vs the built-in `code-review`/`security-review`. Mitigation: "Not for X (use Y)" clauses + near-miss negatives in E1-E5. `md-to-pdf` is rerun as a regression check.
- **R3 Eval noise and cost.** Haiku is non-deterministic; 3-run majority. About 40 cases x 3 runs is about 120 headless haiku calls, plus reruns. Max 2 description rewrites per skill, then escalate.
- **R4 Parallel `.evals.json` writes** from group A can drop each other's scores (read-modify-write). It is only a score cache; V1 reruns everything.
- **R5 Explore may skim.** Its built-in description says it "reads excerpts". Mitigation: the verbatim prompt and `roaster.md` both say to read every changed file in full. The plan-review probe saw a full 400-line read; the live check M2 confirms findings cite file:line.
- **R6 Lost substance.** Mitigation: per-task greps for key sections (temporal coverage, evaluation checklist, `EvalPreprocessedClassifier`, deployment checklist, OWASP, Limitations & Risks). The agents stay in git history.
- **R7 Dangling `~/.claude/agents` and `~/.gemini/agents` symlinks** after `agents/` is deleted. Assumed harmless `[ACK]`; empirical test: M5.

## Assumptions
- `[VERIFIED]` skills/agents/rules links, doctor baseline, unit-test baseline, the gitignored evals, the reference list, the agent-usage data (commands in Findings, run 2026-11-30).
- `[VERIFIED on feat/plan-review, not re-probed]` `Explore` is isolated from the conversation and from CLAUDE.md/AGENTS.md; `general-purpose` gets AGENTS.md/CLAUDE.md.
- `[UNVERIFIED]` Claude Code does not load `skills/<name>/agents/*.md` as subagent definitions (only `~/.claude/agents` and project `.claude/agents`). Check: M2, `/agents` lists no `roaster`.
- `[UNVERIFIED]` AGY `invoke_subagent` isolation and read-only behaviour for qa-roaster. Check: M4.
- `[UNVERIFIED]` AGY reads anything from `~/.gemini/agents`. Check: M4 (AGY starts cleanly with the link removed).
- `[ACK]` dangling agents symlinks are harmless. Test: M5.

## Open questions (defaults apply if the user does not answer)
- **Q1** Eval cases stay gitignored (decision in plan-skill-evals-versioning), so this plan is their durable record. Keep that, or start tracking `skills/*/evals/triggers.jsonl`? Default: keep ignored.
- **Q2** Drop the `agents/` mechanism entirely (remove it from `install_dotfiles.sh` and the readme; future subagent prompts live inside skills, as in qa-roaster), or keep an empty `agents/` for future true subagents? Default: drop.
- **Q3** The old qa-roaster said "use proactively after code changes". As a skill that spawns a subagent, triggering on every change is costly and overlaps `/code-review`. Default: trigger only on roast/QA/infra/security-review wording, not proactively.

## Rollback
`git revert` the PR commit (or `git restore --source=master -- agents skills/ml-report readme.md install_dotfiles.sh .claude/workflow_example.md docs/tasks`, then `git clean` the four new skill dirs). The `agents` symlinks in `$HOME` still point at the repo, so a restored `agents/` is live again at once.

## Todo
- [ ] Setup 1-3 (branch in main checkout, baseline hash, plan committed after approval)
- [ ] T1 data-analyst skill + refs moved + E1 passes
- [ ] T2 ds-ml skill + refs moved + E2 passes
- [ ] T3 mlops skill + E3 passes
- [ ] T4 qa-roaster skill + `agents/roaster.md` + E4 passes
- [ ] T5 ml-report merge + E5 and md-to-pdf regression pass
- [ ] T6 readme, install script, workflow example, herdr test plan updated
- [ ] T7 `agents/` deleted; plan-skill-evals-versioning ticked and archived
- [ ] T8 verify: T1-T7 checks + V1-V9 all pass, evidence per line
- [ ] Manual checks M1-M5 handed to the user
- [ ] After merge: move this plan to `docs/tasks/archive/2026-11-agents-to-skills.md`

## NOT tested live
Validated by checks, trigger evals (headless, Skill tool only) and unit tests only, **NOT tested live**. Manual checks for the user:
- **M1** New Claude Code session in a DS project, "do an EDA on <file>". The `data-analyst` skill loads; `references/*.md` are read only when needed; a notebook lands in `notebooks/` and a summary in `reports/`.
- **M2** On a scratch branch with a planted bug (`subprocess.run(user_input, shell=True)`), ask "roast this branch". Expect exactly one `Explore` subagent; the report cites file:line with severity; `git status` is unchanged afterwards; `/agents` lists no persona agents and no `roaster`.
- **M3** "Turn the EDA and model summaries into a PDF report". `ml-report` writes `reports/report.md` with Limitations & Risks and renders it via `md_to_pdf.py`, not pandoc.
- **M4** In AGY: the four skills are listed; qa-roaster runs through `invoke_subagent` and edits nothing; AGY starts without errors.
- **M5** After merge, `ls -l ~/.claude/agents ~/.gemini/agents` shows dangling links. Claude Code and AGY start without errors. Then, if Q2 = drop: `rm ~/.claude/agents ~/.gemini/agents` (symlinks only).
