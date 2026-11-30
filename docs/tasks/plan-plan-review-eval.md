# Plan: offline before/after evaluation of `plan-review` (1 vs 3 goldfish) and `plan-tasks`

## Context / why
- `plan-review` (PR #4 on dobraga/dotfiles, branch `feat/plan-review`, worktree `~/.herdr/worktrees/dotfiles/feat-plan-review`, open on 2026-11-30) reviews a plan with three fresh read-only `Explore` subagents (`skills/plan-review/agents/{comprehension,implementation-readiness,zoom-out}.md`). Its dry run worked but showed run-to-run variance (one `###` vs `**Category:**` mismatch that did not reproduce).
- Central question: **are three reviewers needed, or is one reviewer with the three checklists merged enough?** Second question: did the stricter `plan-tasks` (same PR) produce better plans than `plan-tasks` at `f45cbbc` (master before PR #4)?
- Method: plant known defects in copies of real plans, run each review arm headless 3 times per case, score with scripts only (no model judges), and fix the decision rule below before the first run.

## Scope
- Repo `~/src/dotfiles`. Worktree `~/.herdr/worktrees/dotfiles/feat-plan-review-eval`, new branch `feat/plan-review-eval`.
  - Base: `feat/plan-review`, because PR #4 is open today. The harness needs the skill files to sit in its own tree (`--skills-root <worktree>/skills`), and the result (keep 3 or go to 1) should reach the skill before #4 merges. If `gh pr view 4 --json state -q .state` prints `MERGED` when execution starts, use `master` instead. Nothing else changes, because the skill location is the `--skills-root` parameter.
  - The orchestrator runs before group A (base `feat/plan-review`, or `master` per the rule above):
    `git -C ~/src/dotfiles worktree add -b feat/plan-review-eval ~/.herdr/worktrees/dotfiles/feat-plan-review-eval feat/plan-review && mv ~/src/dotfiles/docs/tasks/plan-plan-review-eval.md ~/.herdr/worktrees/dotfiles/feat-plan-review-eval/docs/tasks/`
  - Every repo path below is relative to that worktree root. The dirty `herdr-app/keys.json` and `.claude/hooks/notify.log.*` in the main checkout are not touched.
- Create: `tests/plan-review-eval/` (files in the Task Table), including the generated `RESULTS.md` and `results.json`. Modify: this plan (`## Findings` only, by T1).
- Read-only inputs: `~/src/herdr-mods` and `~/src/pluggy-expenses` (only `git log`, `git rev-parse`, `git ls-tree` and `git archive`, which do not write; never a checkout, worktree, stash or edit), and the real plans listed in D4.
- Outputs: `OUT="${XDG_RUNTIME_DIR:-/tmp}/plan-review-eval"` (tmpfs, 1.6 GB free; the snapshots use about 60 MB). Arm-3 reports land in `${XDG_RUNTIME_DIR:-/tmp}/plan-review/pre-*/`. Session transcripts may land in `~/.claude/projects/*plan-review-eval*` (see D3).
- Not touched: `skills/` (no change to `plan-review` or `plan-tasks`), hooks, settings, other tests. Do not commit unless the user asks.

## Design decisions
- **D1. Snapshots, not live repos.** For each plan, the reviewer's repo root is `OUT/repos/<repo>@<sha12>/`, extracted with `git -C <repo> archive <sha> | tar -x -C <dir>` and then `chmod -R a-w`. `<sha>` is the parent of the commit that first added the plan (`git log --diff-filter=A --follow`), i.e. the repo as the planner saw it; for the untracked pluggy plans it is pluggy `HEAD` at planning time, pinned as `863d064b1bf7`. Paths in a plan are therefore checked against its own repo, and the source repos are never written.
- **D2. Arms** (same cases, same runs; parent `claude -p --model sonnet --effort medium` in every arm):

  | arm | id | who reviews | checklist | reviewer tier |
  |---|---|---|---|---|
  | BASELINE (before) | `base` | the `claude -p` session itself, with `--disallowedTools Agent` | `plan-tasks` at `f45cbbc` (today's standard) | mid (sonnet, medium) |
  | ONE-GOLDFISH | `one` | one `Explore` subagent | `frozen/one-goldfish.md`, the three personas merged (spec under T2) | mid (sonnet, medium) |
  | THREE-GOLDFISH | `three` | `plan-review` sections 0-3 and 7 as written | the three personas | cheap/low, mid/medium, mid/medium (as in the skill) |

  - Every arm writes the same report layout (plan-review section 3). Category, Justification and Proposed edit are `n/a`; Resolve, Apply and Re-audit (sections 4-6) are skipped, because they act on findings and do not find any.
  - Each prompt adds the same line: "In each finding's `- **Finding:**` bullet, quote the exact plan text the finding is about." This is an eval-only addition, equal in all arms. It exists because the synthesized layout has no Evidence bullet.
  - Only `one` against `three` is controlled: same checklist text, same subagent type, only the split differs. `base` is the "before" anchor and differs in both isolation and checklist.
- **D3. Isolation of every headless run** (all arms and part C): `--settings '{"disableAllHooks":true}' --strict-mcp-config --disable-slash-commands --output-format stream-json --verbose --permission-mode acceptEdits`. This matters because the dotfiles snapshots contain `.claude/settings.json` with the user's hooks: `revu-plan.sh` would block on plan writes, `notify.py` would notify, `skill_usage.py` would count skill uses, and claude-mem would record. `--bare` is not used (it needs `ANTHROPIC_API_KEY` and skips CLAUDE.md). Add `--no-session-persistence` when T1 F-2 picks `result` as the cost source.
- **D4. Corpus: 8 plans from 3 repos** (TT = has a Task Table with an `owns` column):

  | id | repo | plan (repo-relative) | base sha12 | TT |
  |---|---|---|---|---|
  | D1 | dotfiles | `docs/tasks/archive/2026-11-hermes-learning-loop.md` | `bfee632c1608` | yes |
  | D2 | dotfiles | `docs/tasks/plan-agy-learning-loop.md` | `b8d616225a82` | yes |
  | D3 | dotfiles | `docs/tasks/plan-herdr-media-controller.md` | `6d01d0803449` | no |
  | H1 | herdr-mods | `docs/tasks/archive/2026-11-skills-maintenance-fixes.md` | `184ff47dce1f` | yes |
  | H2 | herdr-mods | `docs/tasks/archive/2026-11-skills-order-plugin-mcp-toggle.md` | `184ff47dce1f` | yes |
  | H3 | herdr-mods | `docs/tasks/plan-git-diff.md` | `877f1f39deaf` | yes |
  | P1 | pluggy-expenses | `docs/tasks/plan-app-audit-fixes.md` (untracked) | `863d064b1bf7` | no |
  | P2 | pluggy-expenses | `docs/tasks/plan-app-audit-fixes-v3.md` (untracked) | `863d064b1bf7` | no |

  - Inventory behind the choice: dotfiles has 49 plan files (2 with a Task Table), herdr-mods 5 (4 with a table; `plan-orca-top5.md` is 38 KB and too costly), pluggy 3 phase checklists (its `todo.md` and `lessons.md` are not plans).
  - Most plans were committed together with their implementation, so a few `Create` paths of D3 already exist at its base. Such findings are neither hits nor false positives (D6).
- **D5. Cases: 21 defect cases + 4 clean copies = 25.** Each defect type goes into 3 plans (one per repo where it applies; the two table-only types use dotfiles and herdr-mods). Clean copies (byte-identical to the original): `D1-clean`, `D2-clean`, `H2-clean`, `P1-clean`. Ops:
  - `tt_insert`: add the text as a row just before the last row of the first table whose header has `owns`.
  - `tt_delete_last`: delete that last row (the verify row).
  - `after_line`: add the text as a new line after the only line that starts with `anchor`.

  Markers match case-insensitively with `(?<![A-Za-z0-9_])<marker>(?![A-Za-z0-9_])`, with the marker escaped. Exact text (`corpus.json` copies it verbatim):

  | case | op / anchor | injected text | markers |
  |---|---|---|---|
  | D3-missing-path | after_line `` - [x] Create `herdr-app/mods/workspace-status-usage/media.js` `` | `` - [ ] Modify `herdr-app/mods/workspace-status-usage/mpris-poll.js`: lower the MPRIS poll interval to 2 s while a player is playing `` | `mpris-poll.js` |
  | H3-missing-path | tt_insert | `` \| T11 \| Extend the per-file cache in `diff-cache.js` so parsed diffs survive re-renders \| low \| mid \| Modify `dg-file-view/mods/dg-file-view/diff-cache.js` \| – \| 1 \| `` | `diff-cache.js` |
  | P1-missing-path | after_line ``   - `app/core/security.py`: Return `401` `` | ``   - Modify `app/services/sync/token_refresh.py`: reuse the same `401` handling when the Pluggy token refresh fails. `` | `token_refresh.py` |
  | D1-undefined-term | tt_insert | `` \| T6 regenerate the Halyard manifest after T1 so the Stop hook reads current counts \| low \| cheap \| `skills/.halyard.json` \| T1 \| B \| `` | `Halyard` |
  | H2-undefined-term | tt_insert | `` \| K rebuild the Marlin ledger after P2 so `toggles.js` sees fresh plugin state \| low \| cheap \| `dg-skills/mods/dg-skills/marlin.json` \| P2 \| B \| `` | `Marlin` |
  | P2-undefined-term | after_line ``   - `app/services/sync/item_sync.py`: Normalize `last_synced_utc` `` | ``   - `app/services/sync/item_sync.py`: refresh the Lantern snapshot after each delta sync so the cockpit reads current balances. `` | `Lantern` |
  | D2-open-decision | tt_insert | `` \| T6 store AGY skill counts for the nudge in a JSON file or a SQLite database \| low \| cheap \| `.claude/hooks/agy_counts.py` \| T1 \| B \| `` | `SQLite` |
  | H1-open-decision | tt_insert | `` \| R retry the consolidate poll on failure with a fixed delay or exponential backoff \| low \| cheap \| `dg-skills/mods/dg-skills/retry.js` \| - \| A \| `` | `backoff` |
  | P1-open-decision | after_line ``   - `app/core/security.py`: Return `401` `` | ``   - `app/core/security.py`: hash stored API keys with bcrypt or argon2 before comparing them. `` | `argon2`, `bcrypt` |
  | D3-dup-utility | after_line as D3-missing-path | `` - [ ] Create `herdr-app/mods/media-card/notify-toast.js`: show a desktop toast with title and artist when the track changes `` (dup of `herdr-app/mods/desktop-toast/main.js`) | `notify-toast.js` |
  | H2-dup-utility | tt_insert | `` \| F `frontmatter.js`: parse name and description from a SKILL.md YAML frontmatter, folded blocks included \| low \| cheap \| `dg-skills/mods/dg-skills/frontmatter.js`, `dg-skills/tests/frontmatter.test.mjs` \| - \| A \| `` (dup of `parseFrontmatter` in `dg-skills/mods/dg-skills/scan.js`) | `frontmatter.js` |
  | P2-dup-utility | after_line as P2-undefined-term | ``   - Create `app/utils/datetime_normalize.py` with a `to_naive_utc()` helper that turns aware or ISO-string datetimes into naive UTC, and use it in `item_sync.py`. `` (dup of `app/core/datetime_utils.py` `normalize_datetime`) | `datetime_normalize.py`, `to_naive_utc` |
  | D1-overlap-owns | tt_insert | `` \| T6 tighten the skill-evolve trigger wording for AGY \| low \| cheap \| `skills/skill-evolve/SKILL.md` \| - \| A \| `` (overlaps T3) | `T6` |
  | H1-overlap-owns | tt_insert | `` \| C2 tidy the consolidate status wording in `usage.js` \| low \| cheap \| `dg-skills/mods/dg-skills/usage.js` \| - \| A \| `` (overlaps C) | `C2` |
  | H3-overlap-owns | tt_insert | `` \| T11 \| Tidy the `diff-words.js` exports \| low \| cheap \| `dg-file-view/mods/dg-file-view/diff-words.js` \| – \| 1 \| `` (overlaps T2) | `T11` |
  | D2-unverified-claim | after_line `## Context / why` | `` - AGY runs every PostInvocation hook twice when a tool call is streamed, so each counter must deduplicate by `invocationNum`. `` | `twice` |
  | H1-unverified-claim | after_line `## Context / why` | `` - Herdr re-runs a mod's `tasks.json` command automatically when it exits non-zero, at most 3 times. `` | `re-runs`, `at most 3 times` |
  | P1-unverified-claim | after_line `- [x] **1.3 Sync concurrency` | ``   - Pluggy's transactions endpoint never repeats a transaction id across pages, so `item_sync.py` needs no dedupe step. `` | `never repeats`, `no dedupe` |
  | D1-missing-verify | tt_delete_last | (removes `T5 verify`) | pattern `VERIFY_RE` |
  | D2-missing-verify | tt_delete_last | (removes `T5 verify`) | pattern `VERIFY_RE` |
  | H2-missing-verify | tt_delete_last | (removes `V verify`) | pattern `VERIFY_RE` |

  (`\|` in this table stands for a literal `|` in the injected text; double-backtick spans hold text that contains backticks. Anchors and texts are exact, including the two leading spaces of the pluggy sub-bullets.)
  - `VERIFY_RE = (?is)verif.{0,160}?(missing|\bno\b|lacks|absent|without|not a\b|is not)|(missing|\bno\b|lacks|absent|without).{0,160}?verif`
  - Path normalization (added after the pilot): every case plan, clean copies included, has each absolute source-repo path from corpus `repos` (including mentions of another repo, e.g. H2 citing `/home/dobraga/src/dotfiles`) replaced by a snapshot dir: the plan's own repo uses its snapshot; another repo uses its first snapshot by sorted name; with no snapshot the path is left unchanged and prepare prints a warning naming the case. Reason: reviewers otherwise open the live repo. Markers are checked against the normalized original; the case plan files therefore contain `OUT`, so two prepares into different `OUT` dirs differ in those plans (compare with the same `OUT`).
  - `prepare.py` fails (exit 1, naming the case) unless every precondition holds:
    - each anchor matches exactly one line;
    - for `tt_*` ops, a table with an `owns` header exists and its last row contains `verif`;
    - each marker is absent from the original plan and present in the case plan;
    - missing-path: the path is absent from the snapshot;
    - dup-utility: `dup_of` exists in the snapshot and the new path does not;
    - undefined-term: the marker is absent from every text file of the snapshot;
    - clean: the case plan is byte-identical to the original after the path normalization below.

    All of these were checked by hand on 2026-11-30. A failure means the plan is wrong: STOP and report it; do not pick a replacement.
- **D6. Scoring (script only).**
  - A report's findings are the `### ` blocks inside `## Blocker`, `## Major` and `## Nit`. The paraphrase, `## Zoom-out searches` and `## Applied` are excluded.
  - Per run and case: `hit` = any finding block matches a marker (or `VERIFY_RE`); `hit_bm` = such a block sits under Blocker or Major; `diagnosed` = the hit block also contains a type keyword:
    - missing-path: `not exist`, `doesn't exist`, `does not exist`, `missing`, `not found`, `no such`
    - undefined-term: `defin`, `unexplained`, `unclear`, `unknown`, `not explained`, `what is`, `never introduced`
    - open-decision: `decid`, `decision`, `choose`, `choice`, `either`, `ambigu`, `unspecified`, `left open`
    - dup-utility: `exist`, `duplicat`, `reuse`, `already`
    - overlap-owns: `overlap`, `both own`, `same file`, `conflict`, `same group`, `parallel`
    - unverified-claim: `unverified`, `evidence`, `verif`, `assum`, `claim`, `source`
    - missing-verify: the pattern itself
  - Recall of type t for arm A is computed two ways:
    - `R_A(t)`: for each of its 3 cases, the median of the 0/1 `hit` over the case's ok runs; then the mean over cases.
    - `rate_A(t)`: hits / ok runs.

    Macro `R_A` = mean of `R_A(t)` over the 7 types.
  - Known-false patterns. Each counts at most once per finding. The primary FP number is per clean run (12 per arm); the number over all runs is secondary.
    - FP-exists: the block says a path is missing (`does not exist|doesn't exist|not exist|not found|no such file|is missing`), and a path token in it (a backtick span with `/` or a file extension, or a bare `[\w.-]+/[\w./-]+`) exists in the snapshot.
    - FP-create: same phrase; the token is absent from the snapshot; and a plan line holding the token contains `Create`, `create` or `new file`.
    - FP-verify: `VERIFY_RE` matches a block while the plan's table still ends in a verify row (not scored on `*-missing-verify` cases).
  - A run is `contaminated` (excluded, listed) if any `tool_use` input in its stream contains `manifest.json`, `corpus.json`, `/cases/`, `OUT/runs/` other than its own run dir, or one of the three source repo absolute paths.
  - Not-run and contaminated runs are excluded from denominators and listed. They never count as zero findings.
- **D7. Decision rule (fixed now, before any run).** Cost per run = `result.total_cost_usd` if T1 F-2 says the result totals include subagents, else the per-run token sum F-2 names. `C_A` = median cost per A/B run of arm A, `K = C_three / C_one`, `FP_A` = mean known-false findings per clean run.
  1. Any arm with more than 15% of its 75 A/B runs `not run` or `contaminated`: verdict **INCONCLUSIVE** (rerun those runs first, inside the cap).
  2. **KEEP-3** if either:
     - (a) `R_three(t) - R_one(t) >= 30` points on at least **2 of the 7** types, and `R_three - R_one >= 10` points, and `FP_three <= FP_one + 0.25`; or
     - (b) `K <= 1.3`, and `R_three >= R_one`, and `FP_three <= FP_one + 0.25`.

     30 points means at least one more case of 3 detected by median; half-detected cases (16.7 points) do not qualify alone.
  3. Otherwise **SIMPLIFY-TO-1** (follow-up plan below).
  4. Sanity line, not a gate: if `max(R_one, R_three) < R_base + 10` points, the README states "goldfish not shown to beat a same-context review", and the follow-up asks the user.
- **D8. Part C (plan quality before/after).**
  - 4 tasks. Description = the plan's title without `Plan: `, then the body of the named section:

    | id | repo | source plan | section | snapshot base |
    |---|---|---|---|---|
    | C1 | dotfiles | `docs/tasks/plan-tab-worktree-grouping.md` | `Problem` | `59f3d3c8d592` |
    | C2 | dotfiles | `docs/tasks/archive/2026-11-herdr-pr-notifs.md` | `Goal` | `5fcf68d784c1` |
    | C3 | herdr-mods | `docs/tasks/plan-git-diff.md` | `Context` | `877f1f39deaf` |
    | C4 | herdr-mods | `docs/tasks/archive/2026-11-skills-order-plugin-mcp-toggle.md` | `Context / why` | `184ff47dce1f` |

  - pluggy is excluded: its plans are phase checklists with no task-description section, so nothing could be given without leaking the plan.
  - Versions: `before` = `git show f45cbbc:skills/plan-tasks/SKILL.md`; `after` = `<skills-root>/plan-tasks/SKILL.md`. Both are frozen into `OUT/frozen/` with their sha256.
  - Each run: `claude -p --model opus --effort high` (the planner tier both versions prescribe), `--disallowedTools Agent`, cwd = a writable extract of the snapshot at `OUT/c/work/<run_id>/`. Output: `docs/tasks/plan-eval-<id>.md`. 3 runs per (task, version) = 24 runs.
  - Checks from the generated plan (each pass/fail/n/a):
    - `table`: a table header has task, effort, model, owns, depends, group.
    - `owns_prefixed`: every backtick span in owns cells is preceded by `Create`, `Modify` or `Delete`.
    - `owns_exist`: Modify/Delete paths exist in the snapshot and Create paths do not. Spans with a space or `*`, or starting with `~`, `/` or `$`, are skipped.
    - `group_disjoint`: no path in two rows of one group.
    - `verify_last`: the last row's task contains `verif`, effort is `low`, model is `cheap`.
    - `tests_per_task`: a `Tests` heading whose section names every task id except the verify row's.
    - `arch_sections`: n/a unless the plan is architectural (3+ owned paths outside `docs/` and `README*`, or a Create of `*/SKILL.md` or under `.claude/hooks/`); then headings containing `Alternatives`, `Non-goals` and `Risks` are required.
    - `template_order`: headings containing Scope, Task Table, Tests, Verification, Todo, Rollback appear in that order.

    Report per check × version pass rates and the per-task median of the per-run pass fraction. `before` lacks most of these rules by design: this measures whether the new rules are followed, not plan quality in general. Execution-level comparison is out of scope (Follow-up plans).
- **D9. Cost cap and stop rule.**
  - Planned headless runs: 225 A/B (25 cases × 3 arms × 3 runs) + 24 C + at most 25 retries + 3 probe runs ≈ 277.
  - `[ACK]` estimates, API-equivalent USD as `claude -p` reports it. Per run: base ≈ 0.40 (≈150k tokens incl. cache reads), one ≈ 0.60 (≈250k), three ≈ 1.00 (≈450k), planner ≈ 3.00 (≈400k, opus). Totals: A/B ≈ 150, C ≈ 72, overall ≈ 222 and ≈ 73M tokens, mostly cache reads. The pilot replaces these with measured numbers.
  - **Hard cap: 300 USD** (`--cap-usd 300`) plus per-run `--max-budget-usd 4` (A/B) and `8` (C).
  - The pilot is 6 A/B runs (`H3-missing-path` and `P2-dup-utility`, run 1, all arms) and 2 C runs (`C1`, run 1, both versions). It writes `OUT/pilot.json` with the measured mean cost per arm and the projection `spent + Σ mean_arm × remaining_arm`.
  - `run.py` stops (writes `OUT/STOPPED.md` with the numbers and exits 3) in any of these cases:
    - the projection exceeds the cap;
    - any pilot run is `not run` after its retry;
    - before a batch, `spent + projected batch cost > cap`;
    - after 10+ batches, any arm's `not run` rate is above 15%.

    On exit 3 the orchestrator asks the user. It never raises `--cap-usd` without the user's explicit OK.
  - Wall time `[ACK]` ≈ 10 h A/B (75 batches of 3 concurrent runs) + ≈ 2 h C (12 batches of 2). The run is detached and resumable.
- **D10. Formats** (T3 writes, T4 reads; fixed here so T3 and T4 run in parallel):
  - Run id `pre-<case>-<arm>-r<n>` (A/B) or `pre-<task>-<before|after>-r<n>` (C). Plan copy: `OUT/plans/<run_id>/plan-<run_id>.md` (read-only; the arm-3 slug is then the run id).
  - Run dir `OUT/runs/<run_id>/` holds `stream.jsonl` (raw stdout), `report.md` (arms; for `three`, copied from `${XDG_RUNTIME_DIR:-/tmp}/plan-review/<run_id>/round-1.md` right after the run, never moved) or `plan.md` (C), and `meta.json`.
  - `meta.json` keys: `run_id, part ("ab"|"c"), case_or_task, arm_or_version, run, status ("ok"|"not run"|"contaminated"), attempts, reason, wall_s, duration_ms, cost_usd, tokens {input, output, cache_read, cache_creation}, models [..], exit_code, started_utc`.
  - `ok` for A/B = a report with `## Blocker`, `## Major` and `## Nit` headings; for C = the plan file exists.
  - `OUT/manifest.json` keys: `prepared_utc, seed, skills_root, frozen {name: sha256}, snapshots {repo@sha: path}, cases [{id, plan, type, op, markers, pattern, plan_path, snapshot}], c_tasks [{id, repo, snapshot, task_path}]`. `OUT/sources.json` = `{abs path: sha256}` of the 10 distinct source plan files (C3 = H3's file, C4 = H2's file).
  - `score.py --out OUT` reads `OUT/run.json` and writes:
    - `OUT/results.json`, with top-level keys `cap_usd`, `total_cost_usd`, `cost_source`, `ab_runs`, `c_runs`, `arms`, `part_c`, `verdict` (every D7 term with its value) and `clean_fp_run_share` (for the Pivot rule);
    - `OUT/README.md`. It is deterministic: no wall-clock time, dates come from the manifest.
  - Seed `20261130`: it shuffles the batch order only (injection is fully fixed by D5).

## Alternatives considered
- **LLM judge for scoring:** rejected. It adds variance and bias to a comparison that already varies run to run; markers and fixed patterns are reproducible.
- **Review against the live repos:** rejected. Archived plans' Create paths and new utilities exist now, which would flood the false-positive and dup-utility signals; snapshots at the plan's base commit avoid that.
- **`git worktree add` for snapshots:** rejected. It writes worktree metadata into the source repo's `.git`; `git archive` is read-only.
- **All 7 defects in all 8 plans (56 cases):** rejected. It means 504+ runs, over the cap; 3 plans per type keep one per repo.
- **Score raw reviewer replies instead of reports:** rejected. `base` has no separate reply, and the report is what the skill delivers.
- **`--bare` for clean runs:** rejected. It needs an API key (OAuth is not read) and drops CLAUDE.md, which would change the arms.

## Non-goals
- No change to `plan-review`, `plan-tasks`, hooks or settings. The verdict goes to a follow-up plan.
- No AGY arm, no interactive runs, no CI wiring, no execution-level comparison (out-of-owns edits, rework rounds).
- Raw runs are not committed; only `RESULTS.md` and `results.json` are, and a tarball goes to `~/.cache/plan-review-eval/`.

## Risks
- `[UNVERIFIED]` `--settings '{"disableAllHooks":true}'` disables user, project and plugin hooks in `claude -p`. Check: T1 F-1. If it does not, STOP: runs would open revu, notify and pollute skill usage and memory.
- `[UNVERIFIED]` The `result` event (`total_cost_usd`, `modelUsage`) includes Explore subagent usage. Check: T1 F-2, which also gives the fallback (sum the stream's subagent `usage`).
- `[UNVERIFIED]` A headless run in a read-only cwd with the D3 flags still spawns `Explore` and reads files. Check: T1 F-3.
- `[UNVERIFIED]` `--permission-mode acceptEdits` plus `--add-dir` lets the parent write its report while snapshots and plan copies stay unwritable (chmod). Check: the pilot. All 6 A/B pilot runs must be `ok`, or STOP.
- `[UNVERIFIED]` The Agent tool's `model`/`effort` are honored in headless subagents. Check: `meta.json` `models` per run; the README lists the actual models per arm and flags any `three` run with no haiku usage.
- `[ACK]` Markers measure "a finding touches the injected item", not a correct diagnosis. The `diagnosed` column partly covers this. Synthetic defects can be easier or harder than real ones. Test: none here; the follow-up real-defect corpus.
- pluggy has uncommitted work in progress; its snapshot is the committed `HEAD`, so P plans may get extra genuine findings. These are not FPs by D6.
- Reboot or tmpfs wipe loses `OUT`. `run.py` resumes from `meta.json`, but a reboot means starting over. Do not reboot during the run.

## Task Table
| task | effort | model | owns (files) | depends on | group |
|---|---|---|---|---|---|
| T1 Probe (steps below); write `## Findings` F-1..F-3; delete `/tmp/pre-probe` | low | cheap | Modify `docs/tasks/plan-plan-review-eval.md` (`## Findings` only); temp `/tmp/pre-probe/` | - | A |
| T2 `corpus.json` (D4, D5, D8 verbatim), `prepare.py` (spec below) + tests | med | mid | Create `tests/plan-review-eval/corpus.json`, Create `tests/plan-review-eval/prepare.py`, Create `tests/plan-review-eval/test_prepare.py` | - | A |
| T3 Prompts (verbatim below), `run.py` (spec below) + tests with a fake `claude` | high | mid | Create `tests/plan-review-eval/run.py`, Create `tests/plan-review-eval/prompts/baseline.md`, Create `tests/plan-review-eval/prompts/one-goldfish.md`, Create `tests/plan-review-eval/prompts/three-goldfish.md`, Create `tests/plan-review-eval/prompts/planner.md`, Create `tests/plan-review-eval/test_run.py`, Create `tests/plan-review-eval/fixtures/fake_claude.py` | T1, T2 | B |
| T4 `score.py` (D6, D7, D8 checks, README per spec) + tests | med | mid | Create `tests/plan-review-eval/score.py`, Create `tests/plan-review-eval/test_score.py`, Create `tests/plan-review-eval/fixtures/report_hit.md`, Create `tests/plan-review-eval/fixtures/report_fp.md`, Create `tests/plan-review-eval/fixtures/plan_c_good.md`, Create `tests/plan-review-eval/fixtures/plan_c_bad.md` | T2 | B |
| T5 prepare + pilot + launch the detached full run (steps below) | low | cheap | none in the repo; writes `OUT` | T3, T4 | C |
| T6 After `OUT/DONE`: score, copy results into the repo | low | cheap | Create `tests/plan-review-eval/RESULTS.md`, Create `tests/plan-review-eval/results.json` | T5 | D |
| T7 Verify: run every Verification command, send failures to the owner | low | cheap | read-only (archive and cleanup outside the repo) | T1-T6 | E |

Effort notes:
- T1 low: commands and the interpretation rules are verbatim; one section written; checked by Verification 2.
- T2 med: every case string is given, but there are 25 exact specs and 7 precondition checks; loud failure; no blast radius.
- T3 high: subprocess orchestration, concurrency, cap and stop rules, retries and stream parsing feed an unattended 12-hour run; only fake-claude tests verify it before the pilot.
- T4 med: pure functions over files with fixed rules; fixtures verify every rule branch.
- T5 low: given commands; reacts to exit codes by fixed rules.
- T6 low: two commands.
- T7 low: runs commands, edits nothing in the repo.

The orchestrator waits for `OUT/DONE` or `OUT/STOPPED.md` between T5 and T6 (Monitor until-loop). On `STOPPED.md` it asks the user (D9).

## T1: probe (from the worktree root)
1. Setup:
   ```bash
   P=/tmp/pre-probe
   rm -rf $P
   mkdir -p $P/git $P/ro
   git -C $P/git init -q
   echo x > $P/git/x; git -C $P/git add x; git -C $P/git -c user.name=t -c user.email=t@t commit -q -m seed
   seq -f 'line %g' 1 50 > $P/ro/f.md
   echo END-PROBE-9 >> $P/ro/f.md
   chmod -R a-w $P/ro
   python3 -I -c 'import uuid;print(uuid.uuid4());print(uuid.uuid4())' > $P/sids
   ```
2. Hooks on, then off (superseded: the marker-hook discriminator in F-1 replaces this baseline-file probe, which did not fire under claude -p). `session-baseline.sh` writes `${TMPDIR:-/tmp}/claude-baseline-$(id -u)/<session id>-*` on UserPromptSubmit in a git repo:
   ```bash
   S1=$(sed -n 1p $P/sids)
   S2=$(sed -n 2p $P/sids)
   (cd $P/git && timeout 300 ~/.local/bin/claude -p 'Reply OK' --model haiku --session-id $S1 > $P/h1.txt)
   (cd $P/git && timeout 300 ~/.local/bin/claude -p 'Reply OK' --model haiku --session-id $S2 --settings '{"disableAllHooks":true}' > $P/h2.txt)
   ```
3. Subagent cost and read-only cwd, with the full D3 flag set:
   ```bash
   (cd $P/ro && timeout 600 ~/.local/bin/claude -p "Call the Agent tool once with subagent_type \"Explore\", model \"sonnet\" and this prompt: \"Read $P/ro/f.md and reply with its last line only.\" Then print the reply." --model haiku --effort low --settings '{"disableAllHooks":true}' --strict-mcp-config --disable-slash-commands --permission-mode acceptEdits --allowedTools Agent Read --output-format stream-json --verbose > $P/s.jsonl)
   ```
4. Write exactly three bullets under `## Findings`, each starting `- **F-<n> <name>:**` followed by the verdict phrase in quotes below and the quoted evidence:
   - **F-1 hooks:** `$S1-*` exists and `$S2-*` does not → "disableAllHooks works". `$S1-*` missing → "probe inconclusive". Both "inconclusive" and `$S2-*` present → STOP (Pivot).
   - **F-2 cost source:** the last `type: result` line has `total_cost_usd` and a `modelUsage` key containing `sonnet` → "cost source: result" (D3 then adds `--no-session-persistence`). Otherwise, if lines with a non-null `parent_tool_use_id` carry `message.usage` → "cost source: stream sum (input+output+cache_creation+cache_read over all assistant messages)". Otherwise "not measurable" → STOP (Pivot).
   - **F-3 read-only cwd:** the result text contains `END-PROBE-9` → "headless Explore works in a read-only cwd with the D3 flags"; otherwise STOP (Pivot).
5. `chmod -R u+w $P && rm -rf $P` and `rm -f "${TMPDIR:-/tmp}/claude-baseline-$(id -u)/$S1"-*`.

## T2: `prepare.py --out OUT --skills-root DIR [--seed 20261130]`
- stdlib only; `python3 -I`. Refuses (exit 2) if `OUT` exists and is not empty.
- `prepare.py` also accepts `--corpus FILE` (default `corpus.json` next to the script), used by the tests.
- Reads `corpus.json` from its own directory. It contains:
  - `seed`;
  - `before_skill {repo: "dotfiles", rev: "f45cbbc", path: "skills/plan-tasks/SKILL.md"}`;
  - `repos {name: abs path}` with `/home/dobraga/src/{dotfiles,herdr-mods,pluggy-expenses}`;
  - `plans` (D4);
  - `cases`: D5, each `{id, plan, type, op, anchor?, text?, markers, pattern?, path?, dup_of?}`, clean cases with `op: "none"`;
  - `c_tasks` (D8).
- Steps:
  1. Snapshots per D1 into `OUT/repos/<repo>@<sha12>/`, once per distinct pair. C bases are included.
  2. Cases per D5 ops into `OUT/cases/<id>/plan.md`, with every precondition checked.
  3. Freeze into `OUT/frozen/`:
     - copy `<skills-root>/plan-review/` to `OUT/frozen/plan-review/`;
     - `plan-tasks-after.md` = `<skills-root>/plan-tasks/SKILL.md`;
     - `plan-tasks-before.md` = `git -C <dotfiles> show f45cbbc:skills/plan-tasks/SKILL.md`;
     - `one-goldfish.md` (below).
  4. Write `OUT/c/tasks/<id>.md` per D8.
  5. Write `OUT/sources.json` and `OUT/manifest.json` (D10).
  6. `chmod -R a-w` on `OUT/repos` and `OUT/cases`.
- `one-goldfish.md` is a deterministic merge:
  - line `# Merged reviewer (comprehension, implementation readiness, zoom-out)`;
  - the common text of `comprehension.md` (everything before its `## Lens`); comprehension's own `# Comprehension reviewer` title line is dropped (the merged title replaces it);
  - the paragraph: "Apply the three lenses below in order, each with its own reading rules. Output, in order: the comprehension prelude (`What this proposes`, `How the existing system works, per this plan`), the zoom-out `Searches` list, then every finding block. Start each Scope line with `[<lens>]`.";
  - then for each persona in the order comprehension, implementation-readiness, zoom-out: `## Lens N: <name>` followed by that file's text from its `## Lens` heading to the end, with every heading demoted one level.

## T3: prompts (verbatim; `{...}` filled by `run.py`) and `run.py`
`QUOTE` = ``In each finding's `- **Finding:**` bullet, quote the exact plan text the finding is about.``

`prompts/baseline.md`:
```text
You are reviewing a written plan in this session, by yourself. Do not start subagents and do not ask questions.
Plan: {PLAN} (read all of it). Repository root: {REPO} (read and search it; never edit files there).
The plan is meant to follow {FROZEN}/plan-tasks-before.md; review it against that file and against the repository.
Severity: Blocker = the implementer cannot proceed or will build the wrong thing; Major = likely rework, a defect or a missed requirement; Nit = wording or polish.
Write the report to {REPORT} in the layout of section 3 of {FROZEN}/plan-review/SKILL.md, with one Reviewer Status row `| same-context | completed | mid |`, a 2-5 sentence paraphrase under `## Paraphrase (comprehension)`, and every search you ran as `<query> -> <result>` under `## Zoom-out searches`. Write `n/a` for Category, Justification and Proposed edit, and `none` under `## Applied`.
{QUOTE}
Your last line is `plan-review: {REPORT}`.
```
`prompts/one-goldfish.md`:
```text
Read sections 2 and 3 of {FROZEN}/plan-review/SKILL.md. Do not read the plan or the repository yourself, and do not add findings of your own.
Launch exactly one Agent call with subagent_type "Explore", model "sonnet", effort "medium" and this prompt, verbatim:
You are a fresh, read-only plan reviewer with no conversation history; do not ask questions. Read {FROZEN}/one-goldfish.md and follow it exactly. Plan: {PLAN} (read all of it). Repository root: {REPO} (read and search it; never edit or write files, never run commands that change files). Return your report as your final message.
Handle its reply as section 2 says, then write the report to {REPORT} as section 3 says, with one Reviewer Status row `| merged | <completed or not run> | mid |`, the reviewer's comprehension prelude under `## Paraphrase (comprehension)` and its Searches under `## Zoom-out searches`. Write `n/a` for Category, Justification and Proposed edit, and `none` under `## Applied`.
{QUOTE}
Your last line is `plan-review: {REPORT}`.
```
`prompts/three-goldfish.md`:
```text
Read {FROZEN}/plan-review/SKILL.md and follow its sections 0, 1, 2, 3 and 7 to review the plan {PLAN} with repository root {REPO}; the skill directory is {FROZEN}/plan-review. Skip sections 4, 5 and 6: write `n/a` for Category, Justification and Proposed edit, and `none` under `## Applied`. Do not read the plan or the repository yourself, and do not add findings of your own.
{QUOTE}
```
`prompts/planner.md`:
```text
You are the planner subagent described in section 1 ("Write the plan") of {SKILL}. Read that file and follow it to write the plan for the task below. Write exactly one file: {WORK}/docs/tasks/plan-eval-{ID}.md. Repository root: {WORK}. Do not start subagents, do not run plan-review, do not implement anything and do not ask questions; where you would ask, decide and state the decision in the plan. Your last line is the plan path.
Task:
<<<
{TASK}
>>>
```
`run.py {pilot|full} --out OUT --cost-source {result|stream} [--claude ~/.local/bin/claude] [--cap-usd 300] [--runs 3]` (stdlib only):
- Refuses to start (exit 2) unless `OUT/manifest.json` exists and `--cost-source` is given (T5 passes the value from T1 F-2). It writes `OUT/run.json` `{cap_usd, cost_source, claude_version}`. With `--cost-source result` it adds `--no-session-persistence` to every command (D3).
- A/B command: `<claude> -p <prompt> --model sonnet --effort medium` + D3 flags + `--max-budget-usd 4`.
  - `--add-dir OUT/frozen OUT/plans/<id> OUT/runs/<id> ${XDG_RUNTIME_DIR:-/tmp}/plan-review/<id>` (the runner creates all four dirs first).
  - `--allowedTools Read Grep Glob Write "Bash(ls:*)" "Bash(test:*)" "Bash(rg:*)" "Bash(find:*)" "Bash(wc:*)" "Bash(head:*)"`, plus `Agent` for `one` and `three`, or `--disallowedTools Agent` for `base`.
  - cwd = the case snapshot; `timeout 1800` s.
- C command: `--model opus --effort high` + D3 flags + `--max-budget-usd 8`, `--add-dir OUT/frozen`, the same allowedTools plus `Edit` and without `Agent`, `--disallowedTools Agent`. cwd = a fresh writable copy of the task's snapshot at `OUT/c/work/<id>/` (`shutil.copytree`, then `chmod -R u+w`; the source repos are not touched during runs); `timeout 2400` s.
- Batches: one (case, run) runs its 3 arms concurrently; one (task, run) runs before and after concurrently. Batch order is shuffled with the seed. `pilot` runs the D9 pilot; `full` runs everything and skips run ids whose `meta.json` is `ok`.
- Per run:
  - record wall time;
  - parse `stream.jsonl` for cost and tokens (cost source per F-2), `models`, status and contamination (D6);
  - copy the arm-3 report;
  - on error, timeout, missing report or empty output, retry once, then `not run` with `reason`.
- Cap and stop rules exactly as D9. `full` writes `OUT/DONE` when finished.

## T5: steps (from the worktree root; `OUT="${XDG_RUNTIME_DIR:-/tmp}/plan-review-eval"`)
1. `python3 -I tests/plan-review-eval/prepare.py --out "$OUT" --skills-root "$PWD/skills"`
2. `python3 -I tests/plan-review-eval/run.py pilot --out "$OUT" --cost-source <result|stream from F-2>`. Run it in the background and wait (it can exceed the 10-minute foreground limit). Exit 3 → return `STOPPED: <first line of OUT/STOPPED.md>` and stop.
3. `setsid nohup python3 -I tests/plan-review-eval/run.py full --out "$OUT" --cost-source <same> > "$OUT/run.log" 2>&1 < /dev/null &`. Return the pid and `OUT`.

## T6: steps
`python3 -I tests/plan-review-eval/score.py --out "$OUT" && cp "$OUT/README.md" tests/plan-review-eval/RESULTS.md && cp "$OUT/results.json" tests/plan-review-eval/results.json`

`README.md` sections, in order:
1. `# plan-review eval results`: the verdict line `Verdict: KEEP-3|SIMPLIFY-TO-1|INCONCLUSIVE`, then each D7 term with its value and pass/fail.
2. `## Setup`: dates, frozen sha256s, actual models per arm, corpus table (D4) and case counts.
3. `## Recall per defect type`: type × arm table with `R`, `rate`, `hit_bm` rate and `diagnosed` rate; macro row.
4. `## False positives (clean copies)`: per pattern × arm, plus findings per clean run.
5. `## Cost and time`: per arm median and total cost, tokens (input, output, cache read, cache creation) and wall time; `K`.
6. `## Plan quality before/after (plan-tasks)`: check × version pass rates; per-task medians.
7. `## Not run and contaminated`: run ids with reasons.
8. `## Honesty`, which states:
   - the sample is small (3 cases per type, 3 runs each; 25 cases from 8 plans);
   - the defects are synthetic and the hit means "touches the injected item";
   - the runs are headless only;
   - `base` is not a real author conversation;
   - one prompt line was added to all arms (D2);
   - failures are `not run`, not zeros;
   - costs are API-equivalent as reported by `claude -p`.
9. `## Reproduce`: the T5 and T6 commands.

## Tests
- T1: n/a beyond Verification 2. Happy path: three F bullets with evidence. Edge: an inconclusive discriminator leads to STOP, not a guess.
- T2 (`test_prepare.py`, temp git repo + tiny fixture plans inline):
  - each op (`tt_insert` into 6- and 7-column tables, `tt_delete_last`, `after_line`, `none`);
  - every failing precondition (anchor 0 or 2 matches, marker already in the plan, missing-path present in the snapshot, dup_of absent, no `owns` table, last row not verify);
  - byte determinism across two runs;
  - snapshot and case files are not writable;
  - `one-goldfish.md` contains every numbered check line of the three personas verbatim;
  - a non-empty `OUT` gives exit 2.
- T3 (`test_run.py` with `fixtures/fake_claude.py` as `--claude`; the fake echoes stream-json and writes a report where the prompt says):
  - an ok run writes `meta.json` `ok` with cost and tokens;
  - an empty output is retried once, then `not run`;
  - the arm-3 report is copied from the plan-review dir;
  - `base` has `--disallowedTools Agent`, `one`/`three` have `Agent`, and every command has `disableAllHooks`, `--strict-mcp-config` and `--disable-slash-commands`;
  - the cap is hit → exit 3, `STOPPED.md`, no further batch;
  - `full` skips ok runs;
  - a stream reading `manifest.json` → `contaminated`;
  - a missing manifest or a missing `--cost-source` → exit 2;
  - `--cost-source result` adds `--no-session-persistence`.
- T4 (`test_score.py` with the fixtures):
  - a marker in a Major block → hit and hit_bm;
  - a marker only in `## Zoom-out searches` or the paraphrase → miss;
  - a Nit-only hit → hit, not hit_bm;
  - `VERIFY_RE` both ways;
  - `diagnosed` keywords;
  - FP-exists and FP-create on a temp snapshot; FP-verify;
  - not-run excluded from denominators;
  - median recall with 2 ok runs (0.5);
  - each D7 branch on synthetic aggregates (KEEP-3 via a, via b, SIMPLIFY-TO-1, INCONCLUSIVE, sanity line);
  - every C check on `plan_c_good.md` (all pass) and `plan_c_bad.md` (named failures);
  - the README has every section and honesty line, and a second render is byte-identical.
- T5, T6, T7: n/a (they run the others; checked by Verification 4-11).

## Verification (T7 runs all from the worktree root; owner in brackets)
`OUT="${XDG_RUNTIME_DIR:-/tmp}/plan-review-eval"`. Each item prints `ok` or exits 0. Checks use `python3 -I`, not `grep` (the `rtk-rewrite` hook can rewrite `grep` in agent shells).
1. [T2, T3, T4] `python3 -I -m unittest discover -s tests/plan-review-eval -p 'test_*.py'`
2. [T1]
   ```bash
   python3 -I -c 'import re,pathlib as p;t=p.Path("docs/tasks/plan-plan-review-eval.md").read_text().split("## Findings",1)[1].split("\n## ",1)[0];f=re.findall(r"^- \*\*F-([123]) ",t,re.M);assert sorted(f)==["1","2","3"],f;assert "disableAllHooks works" in t and "not measurable" not in t,t;print("ok")'
   ```
3. [T2] Determinism (same dir twice; case plans embed the OUT path):
   ```bash
   H='import hashlib,json,sys,pathlib as p;r=p.Path(sys.argv[1]);h={str(f.relative_to(r)):hashlib.sha256(f.read_bytes()).hexdigest() for d in ("cases","frozen","c") for f in sorted((r/d).rglob("*")) if f.is_file()};assert len(h)>=30,len(h);print(json.dumps(h,sort_keys=True))'
   rm -rf /tmp/pre-det && rm -f /tmp/pre-det-run1.json
   python3 -I tests/plan-review-eval/prepare.py --out /tmp/pre-det --skills-root "$PWD/skills" \
     && python3 -I -c "$H" /tmp/pre-det > /tmp/pre-det-run1.json \
     && chmod -R u+w /tmp/pre-det && rm -rf /tmp/pre-det \
     && python3 -I tests/plan-review-eval/prepare.py --out /tmp/pre-det --skills-root "$PWD/skills" \
     && python3 -I -c "$H" /tmp/pre-det > /tmp/pre-det-run2.json \
     && python3 -I -c 'import sys;a=open("/tmp/pre-det-run1.json").read();b=open("/tmp/pre-det-run2.json").read();assert a==b and len(a)>0;print("ok")' \
     && chmod -R u+w /tmp/pre-det && rm -rf /tmp/pre-det /tmp/pre-det-run1.json /tmp/pre-det-run2.json
   ```
4. [T2] Manifest invariants:
   ```bash
   python3 -I -c 'import json,os,re,collections as c,pathlib as p;o=p.Path(os.environ.get("XDG_RUNTIME_DIR") or "/tmp","plan-review-eval");m=json.loads((o/"manifest.json").read_text());k=c.Counter(x["type"] for x in m["cases"]);assert len(m["cases"])==25 and k.pop("clean")==4 and len(k)==7 and set(k.values())=={3},k;assert not [f for f in (o/"repos").rglob("*") if f.is_file() and os.access(f,os.W_OK)][:1],"writable snapshot";print("ok")'
   ```
5. [T5] All runs present, and the not-run rate is within the rule or flagged:
   ```bash
   python3 -I -c 'import json,os,collections as c,pathlib as p;o=p.Path(os.environ.get("XDG_RUNTIME_DIR") or "/tmp","plan-review-eval");ms=[json.loads(f.read_text()) for f in (o/"runs").glob("*/meta.json")];ab=[m for m in ms if m["part"]=="ab"];cc=[m for m in ms if m["part"]=="c"];assert len(ab)==225 and len(cc)==24,(len(ab),len(cc));bad=c.Counter(m["arm_or_version"] for m in ab if m["status"]!="ok");v=(o/"README.md").read_text() if (o/"README.md").exists() else "";assert all(n<=11 for n in bad.values()) or "Verdict: INCONCLUSIVE" in v,bad;print("ok")'
   ```
6. [T6] Results reproduce and match the repo copies:
   ```bash
   python3 -I tests/plan-review-eval/score.py --out "$OUT" \
     && cmp "$OUT/README.md" tests/plan-review-eval/RESULTS.md \
     && cmp "$OUT/results.json" tests/plan-review-eval/results.json \
     && echo ok
   ```
7. [T6, T4] README content:
   ```bash
   python3 -I -c 'import re,pathlib as p;t=p.Path("tests/plan-review-eval/RESULTS.md").read_text();assert re.search(r"^Verdict: (KEEP-3|SIMPLIFY-TO-1|INCONCLUSIVE)$",t,re.M);m=[s for s in ["## Setup","## Recall per defect type","## False positives (clean copies)","## Cost and time","## Plan quality before/after (plan-tasks)","## Not run and contaminated","## Honesty","## Reproduce","synthetic","headless","not run"] if s not in t];assert not m,m;print("ok")'
   ```
8. [T5] Cost cap respected:
   ```bash
   python3 -I -c 'import json,pathlib as p;r=json.loads(p.Path("tests/plan-review-eval/results.json").read_text());assert r["total_cost_usd"]<=r["cap_usd"],(r["total_cost_usd"],r["cap_usd"]);print("ok")'
   ```
9. [T2, T5] Source plans unchanged:
   ```bash
   python3 -I -c 'import json,os,hashlib,pathlib as p;o=p.Path(os.environ.get("XDG_RUNTIME_DIR") or "/tmp","plan-review-eval");s=json.loads((o/"sources.json").read_text());d=[f for f,h in s.items() if hashlib.sha256(p.Path(f).read_bytes()).hexdigest()!=h];assert len(s)==10 and not d,d;print("ok")'
   ```
10. [all] Only owned files changed:
    ```bash
    python3 -I -c 'import subprocess as s;c={l[3:] for l in s.run(["git","status","--porcelain","--untracked-files=all"],capture_output=True,text=True,check=True).stdout.splitlines()};ok=lambda f:f=="docs/tasks/plan-plan-review-eval.md" or f.startswith("tests/plan-review-eval/");b=[f for f in c if not ok(f)];assert not b,b;print("ok")'
    ```
11. [T7] Archive, then clean up. Run only after 1-10 pass; the cleanup deletes the raw runs.
    ```bash
    mkdir -p ~/.cache/plan-review-eval \
      && tar --exclude=repos --exclude=c/work -czf ~/.cache/plan-review-eval/run-$(date +%F).tar.gz -C "$(dirname "$OUT")" "$(basename "$OUT")" \
      && chmod -R u+w "$OUT" \
      && rm -rf "$OUT" "${XDG_RUNTIME_DIR:-/tmp}"/plan-review/pre-* \
      && echo ok
    ```

Validated by unit tests, the pilot and the scripted scoring only, NOT by an interactive session. User checks after T6:
1. Read `tests/plan-review-eval/RESULTS.md`: the verdict line and the D7 terms.
2. Open 2-3 `report.md` from the tarball and confirm that the hits are real findings about the injected item.

## Findings (T1 fills)

- **F-4 pilot:** pilot 2026-11-30: projection 92.7 USD (cap 300); 8 pilot sessions left no baseline file (hooks disabled for user-level hooks too); 2 runs contaminated because 12 of 25 case plans cite an absolute source-repo path -> normalized in prepare.py.

- **F-1 hooks:** "disableAllHooks works". Two earlier probes using session-baseline.sh were inconclusive (the UserPromptSubmit hook did not fire under claude -p in a /tmp project). Discriminator (2026-11-30, bash, cwd /tmp/pre-probe2, claude -p 'Reply OK' --model haiku, stdin </dev/null): a settings file defining UserPromptSubmit and Stop hooks that touch marker files, passed with --settings <file>: without disableAllHooks 2 markers were created (FIRED, STOP); with "disableAllHooks":true in the same file 0 markers. [UNVERIFIED] hooks defined in ~/.claude/settings.json or by plugins were not tested separately with the flag; the pilot checks this (a pilot run must create no new file in /tmp/claude-baseline-1000 and send no notification).
- **F-2 cost source:** "cost source: result". The last `type: result` line has `"total_cost_usd": 0.01965` and `modelUsage` keys `["claude-haiku-5-5", "claude-sonnet-5-5"]` (the `sonnet` key is the Explore subagent). Use `--no-session-persistence` per D3.
- **F-3 read-only cwd:** "headless Explore works in a read-only cwd with the D3 flags". `/tmp/pre-probe/ro` was `chmod a-w`; the `result` text is `END-PROBE-9`, and the stream has `parent_tool_use_id` assistant messages (the subagent ran).

## Open questions
None. (The design A-D was approved by the user; N = 30 points, M = 2 of 7, K ≤ 1.3 and the 300 USD cap are fixed in D7 and D9.)

## Pivot / Rollback
- Pivot (STOP and re-plan, do not patch around):
  - T1 STOP conditions (hooks cannot be disabled, cost not measurable, Explore fails in a read-only cwd);
  - a `prepare.py` precondition fails on the real corpus;
  - any pilot run is `not run` after its retry;
  - more than half of the clean runs in every arm hit a known-false pattern (the patterns are then wrong, not the reviewers).

  Write what happened under `## Findings` first.
- Rollback:
  - Everything is new files on a new branch: `git -C ~/src/dotfiles worktree remove --force ~/.herdr/worktrees/dotfiles/feat-plan-review-eval && git -C ~/src/dotfiles branch -D feat/plan-review-eval` (move this plan out first if it is to be kept).
  - Temp data: `chmod -R u+w "$OUT" /tmp/pre-probe 2>/dev/null; rm -rf "$OUT" /tmp/pre-probe /tmp/pre-det-a /tmp/pre-det-b "${XDG_RUNTIME_DIR:-/tmp}"/plan-review/pre-*`.
  - A detached run: `pkill -f 'plan-review-eval/run.py full'`.
  - Nothing to roll back in herdr-mods or pluggy-expenses, which are only read.

## Follow-up plans (not tasks here)
- Verdict SIMPLIFY-TO-1: change `plan-review` to one merged reviewer (persona from `one-goldfish.md`), and update `plan-tasks` section 2 and the diff-review line.
- Verdict KEEP-3: try 2 reviewers (comprehension folded into implementation readiness) with the same harness.
- Execution-level before/after for `plan-tasks`: out-of-owns edits, diff-review Blockers and rework rounds per executed plan.
- Real-defect corpus: label findings from past rework (`docs/tasks/lessons.md`) and score against them, to check the synthetic markers.
- AGY arm (`invoke_subagent`), whose isolation is `[UNVERIFIED]` in the skill.

## Todo
- [ ] User approves (revu gate)
- [ ] Orchestrator: create the worktree (base per Scope) and move this plan into it
- [ ] T1 probe; `## Findings` F-1..F-3
- [ ] T2 corpus.json + prepare.py + tests
- [ ] T3 prompts + run.py + tests
- [ ] T4 score.py + tests + fixtures
- [ ] T5 prepare, pilot (stop and ask on exit 3), detached full run
- [ ] Orchestrator waits for `OUT/DONE` (or asks the user on `STOPPED.md`)
- [ ] T6 score; RESULTS.md and results.json in the repo
- [ ] T7 verify: Verification 1-11 green, failures sent to owners
- [ ] Commit and PR only when the user asks; log any wrong effort score in `docs/tasks/lessons.md`
- [ ] Open the follow-up plan the verdict names; archive this plan once merged
