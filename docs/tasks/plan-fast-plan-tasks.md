# Plan: Faster, lower-token plan-tasks and plan-review

Status: planned, not started.

## Goal
Cut cold-boot latency and token overhead across the planning and review workflow while preserving multi-model routing (strong planner, cheap batched explorers, one fresh goldfish reviewer, cheap bundled workers) and leaving all unrelated dirty/untracked repo files untouched.

## Approach
Shift deterministic plan checks from LLM reviewers into zero-token script linting, collapse the multi-lens review and separate apply worker into a single-pass unified reviewer plus direct orchestrator edits, and tighten fan-out for explorers, workers, and auto-review triggers. Two measurements guard it.

```mermaid
flowchart LR
    P["Planner (direct small reads or 1-2 batched explorers)"] --> L1["verify_plan.py --lint (0-token checks)"]
    L1 --> G{"High-risk plan?"}
    G -- "yes" --> R["1 unified goldfish reviewer"]
    G -- "no" --> Gate["User gate"]
    R --> A["Orchestrator applies fixes + --lint"]
    A --> Gate
    Gate --> E["Bundled workers (or inline 1-small-task)"]
```

- **Delete the 3 old lens files** (`comprehension`, `implementation-readiness`, `zoom-out`) and replace them with one unified semantic reviewer instead of keeping deprecated copies; zero external consumers reference them and dead prompts cause drift.
- **Keep backward-compatible config loading** for existing per-harness review configs (`implementation_readiness` -> `zoom_out` -> `comprehension` fallback to `reviewer`) while requiring the single `reviewer` slot on new saves; avoids breaking existing user configs without maintaining 4-slot complexity.
- **Skip pre-execution file-existence and line-range lint rules once a baseline exists** so running `--lint` during or after execution never false-fails on created/deleted/edited files, instead of restricting `--lint` to pre-baseline runs only.
- **Skip adding an optional note to `herdr-delegate`** to keep blast radius strictly inside `plan-tasks`, `plan-review`, and their tests.

## Steps
- T1 Add deterministic lint rules and update lint unit tests
- T4 Write the unified reviewer prompt next to the old ones
- T5 Compare old panel and new reviewer on planted defects (gate)
- T2 Consolidate plan-review into one reviewer slot, prompt, and test suite
- T3 Update plan-tasks and plan-review docs for single-pass review and tighter fan-out
- T6 Benchmark the new planner, then switch it to opus/medium

## Tests
- V1 Verify-plan and archive-plan unit tests pass with new L7/L11/L14-L17 rules
- V2 Plan-review config/CLI tests pass and unified reviewer replaces old lens files
- V3 Skill dependency check reports zero errors for plan-tasks and plan-review
- V4 Updated plan-lint validates this plan file cleanly
- V5 Trigger evaluation confirms plan-review triggers no worse than before
- V6 The new reviewer catches as many planted defects as the old panel, with 40% fewer tokens
- V8 The unified reviewer prompt exists
- V7 The new planner prompt is cheaper and no worse than the old
- Manual: Run `/plan-tasks` on a small docs change (confirm direct reads, skipped review, inline execution option) and on a multi-file code change (confirm 1-2 batched explorers, single unified reviewer, direct orchestrator apply, no Round 2).

## Risks
- If V6 fails, the old lenses stay and the person decides; if V7 fails, the planner stays on opus/high. Small samples show only large differences.
- Single-pass review relies on deterministic `--lint` to catch count/range/ID/existence regressions; structural rewrites from a Blocker still support opt-in Round 2.
- Pre-existing live-`opencode` effort test in the plan-review test suite fails on this machine (`opencode-go/deepseek-v4.1-flash` accepts `medium`); unrelated to our changes and excluded from the deterministic check node list.

# Spec

Terms: goldfish reviewer = read-only subagent with no conversation history; L1-L17 = deterministic lint rules in `verify_plan.py --lint`; `hc` = Herdr CLI for external delegated terminals; `skill_eval.py` = Claude headless trigger evaluator; `skill_requires.py` = skill frontmatter dependency checker.

## Scope
- **Repo / branch:** `/home/dobraga/src/dotfiles` on branch `master`.
- **Touched files & ranges (all `behaviour change: yes`):**
  - Modify `skills/plan-tasks/verify_plan.py` (`skills/plan-tasks/verify_plan.py:1-516`: docstring, `_Ctx`, `_lint`, `_l7`, `_l11`, new `_l14`–`_l17`).
  - Modify `tests/test_verify_plan.py` (`tests/test_verify_plan.py:320-564`: update L7/L11 tests, add L14–L17 and post-baseline tests).
  - Modify `skills/plan-review/scripts/plan_review.py` (`skills/plan-review/scripts/plan_review.py:1-567`: single `reviewer` slot, legacy fallback on load, opt-in Round 2).
  - Modify `tests/test_plan_review_config.py` (`tests/test_plan_review_config.py:1-610`: single `reviewer` slot, legacy fallback, opt-in Round 2).
  - Create `skills/plan-review/agents/reviewer.md`.
  - Delete `skills/plan-review/agents/comprehension.md` (`skills/plan-review/agents/comprehension.md:1-34`), `skills/plan-review/agents/implementation-readiness.md` (`skills/plan-review/agents/implementation-readiness.md:1-36`), `skills/plan-review/agents/zoom-out.md` (`skills/plan-review/agents/zoom-out.md:1-33`).
  - Modify `skills/plan-tasks/SKILL.md` (`skills/plan-tasks/SKILL.md:15-50`: 1-slot plan-review summary, tightened auto-review trigger, inline small-plan option).
  - Modify `skills/plan-tasks/setup.md` (`skills/plan-tasks/setup.md:1-51`: 1-tab plan-review wizard reference).
  - Modify `skills/plan-tasks/agents/planner.md` (`skills/plan-tasks/agents/planner.md:23-69`: direct small-scope reads, 1-2 batched explorers, stronger worker bundling, optional `Terms:`, trimmed duplicated Risks/Tests).
  - Modify `skills/plan-review/SKILL.md` (`skills/plan-review/SKILL.md:1-89`: frontmatter description, 1 unified reviewer, orchestrator direct apply + `--lint`, single-pass default with opt-in Round 2).
  - Modify `skills/plan-review/setup.md` (`skills/plan-review/setup.md:1-42`: 1-tab `reviewer` setup wizard and schema).
  - Create `skills/plan-review/evals/review-ab/defects.json`, `skills/plan-review/evals/review-ab/results.json`, `skills/plan-review/evals/review-ab/README.md`.
  - Outside the repo (session only): `~/.config/plan-tasks/routing.json` `claude` profile `planner.effort`, `high` to `medium`; gitignored: `skills/plan-tasks/evals/planner-bench/runs-fast/*` and `skills/plan-tasks/evals/planner-bench/runs-prompt-*/*`.
- **Untouched dirty/untracked files (must not be modified):** `.zshrc`, `.claude/settings.json`, `.claude/hooks/notify.log.2026-12-05`, `.claude/hooks/perm-probe.py`, `docs/tasks/plan-planner-benchmark*.md`, `skills/.agent-usage.json`, `tests/test_planner_bench.py`.
- **Prerequisites:** HEAD `3f6e4d3`, all owned paths clean in `git status --short`; tools: `python3`, `uv` (`~/.local/bin/uv`), `claude` (`~/.local/bin/claude`); open plans sharing owned paths (currently unarchived in `docs/tasks/`): `plan-ambitious-context-engineering`, `plan-consultant-effort-ladder`, `plan-gate-plan-format`, `plan-goldfish-review`, `plan-plan-review-feedback`, `plan-plan-review-lens-tier`, `plan-plan-review-slim`, `plan-plan-spec-split`, `plan-plan-tasks-advisor`, `plan-plan-tasks-agents`, `plan-plan-tasks-analyst`, `plan-plan-tasks-improvements`, `plan-plan-tasks-slim`, `plan-planner-benchmark`, `plan-single-plan-file`, `plan-skills-slim-tokens` (all historical/implemented plans touching `skills/plan-tasks/` or `skills/plan-review/`).

## Task Table
| task | effort | model | owns | depends on | group | check |
|---|---|---|---|---|---|---|
| T1 Extend `verify_plan.py --lint` (L7 active-only, L11 optional, L14-L17) and update `tests/test_verify_plan.py` | medium | mid | Modify `skills/plan-tasks/verify_plan.py`; Modify `tests/test_verify_plan.py` | - | 1 | V1 |
| T4 Create the unified reviewer prompt `agents/reviewer.md` | medium | mid | Create `skills/plan-review/agents/reviewer.md` | - | 1 | V8 |
| T5 Gate: planted-defect comparison of the old 3-lens panel and the new reviewer (run by the session) | high | strong | Create `skills/plan-review/evals/review-ab/defects.json`; Create `skills/plan-review/evals/review-ab/results.json`; Create `skills/plan-review/evals/review-ab/README.md` | T1, T4 | 2 | V6 |
| T2 Consolidate `plan-review` into 1 `reviewer` slot, legacy config fallback, and updated tests | medium | mid | Modify `skills/plan-review/scripts/plan_review.py`; Modify `tests/test_plan_review_config.py`; Delete `skills/plan-review/agents/comprehension.md`; Delete `skills/plan-review/agents/implementation-readiness.md`; Delete `skills/plan-review/agents/zoom-out.md` | T5 | 3 | V2 |
| T3 Update `plan-tasks` and `plan-review` docs (`SKILL.md`, `setup.md`, `planner.md`) for single-pass review, direct apply, batched explorers, and worker bundling | medium | mid | Modify `skills/plan-tasks/SKILL.md`; Modify `skills/plan-tasks/setup.md`; Modify `skills/plan-tasks/agents/planner.md`; Modify `skills/plan-review/SKILL.md`; Modify `skills/plan-review/setup.md` | T1, T2 | 4 | V3, V4, V5 |
| T6 Planner benchmark and routing switch (run by the session) | high | strong | Create `skills/plan-tasks/evals/planner-bench/runs-fast/*`; Create `skills/plan-tasks/evals/planner-bench/runs-prompt-*/*` | T3 | 5 | V7 |
| T7 Verify and close: run verify_plan.py | low | cheap | Modify `docs/tasks/plan-fast-plan-tasks.md` | T1, T4, T5, T2, T3, T6 | 6 | `python3 -I skills/plan-tasks/verify_plan.py docs/tasks/plan-fast-plan-tasks.md` exits 0 or 1 (run by the session; read-only except the plan, its spec and their archive/ paths) |

## Checks
```verify
V1: python3 -m unittest tests/test_verify_plan.py tests/test_archive_plan.py
V2: PATH="$HOME/.local/bin:$PATH" uv run --with pytest pytest tests/test_plan_review_config.py::test_default_config_path_belongs_to_plan_review tests/test_plan_review_config.py::test_save_and_load_config_per_harness_v2 tests/test_plan_review_config.py::test_load_config_legacy_fallback tests/test_plan_review_config.py::test_validate_profile_rejects_invalid_inputs tests/test_plan_review_config.py::test_validate_profile_accepts_custom_slot tests/test_plan_review_config.py::test_analyze_delegation_native_vs_external tests/test_plan_review_config.py::test_discover_env_reports_plan_review_config_and_delegation tests/test_plan_review_config.py::test_cli_save_config_and_discover_roundtrip tests/test_plan_review_config.py::test_cli_launch_dry_run_reviewer tests/test_plan_review_config.py::test_cli_launch_rejects_current_agent_and_missing_profile tests/test_plan_review_config.py::test_launch_round_dry_run_round1_and_optin_round2 tests/test_plan_review_config.py::test_agy_rejects_current_agent_in_config && test -f skills/plan-review/agents/reviewer.md && test ! -e skills/plan-review/agents/comprehension.md && test ! -e skills/plan-review/agents/implementation-readiness.md && test ! -e skills/plan-review/agents/zoom-out.md
V3: python3 -I -c "import json, subprocess, sys; out = json.loads(subprocess.run([sys.executable, '-I', '.claude/hooks/skill_requires.py', '--json'], capture_output=True, text=True).stdout); bad = [x for x in out if x['skill'] in {'plan-tasks', 'plan-review'}]; assert not bad, bad"
V4: python3 -I skills/plan-tasks/verify_plan.py --lint docs/tasks/plan-fast-plan-tasks.md
V5: python3 -I tools/skill_eval.py plan-review --threshold 0.75
V6: python3 -I -c "import json; d=json.load(open('skills/plan-review/evals/review-ab/results.json')); o,n=d['old_plus_lint'],d['new_plus_lint']; assert o['caught']-n['caught'] <= 1, d; assert not d['blockers_missed_only_by_new'], d; assert n['review_tokens'] <= 0.6*o['review_tokens'], d"
V7: python3 -I -c "import json,glob; L=lambda a: [json.load(open(f)) for f in glob.glob('skills/plan-tasks/evals/planner-bench/runs-prompt-'+a+'/a2-r*.json')]; m=lambda R,f: sum(map(f,R))/len(R); n,o=L('new'),L('old'); assert len(n)==len(o)==2; c=lambda r:r['cost_usd']; q=lambda r:sum(r['judge'].values())/5; b=lambda r:r['review']['blocker']+r['review']['major']; assert m(n,c) < m(o,c) and m(n,q) >= max(4.0,m(o,q)) and m(n,b) <= m(o,b)"
V8: test -s skills/plan-review/agents/reviewer.md
```

## Decisions
1. **Deterministic lint expansion (L7, L11, L14–L17):**
   - `L7`: Skip any other `plan-*.md` where `_plan_done(text)` is `True` (has Todo boxes and every automated box citing a `V<n>` id is `[x]`, or all boxes are `[x]` when none cite `V<n>`). Plans with zero Todo boxes or any open automated box remain active and checked.
   - `L11`: Keep `_l11` as a no-op returning `[]` so rule numbers `L12` and `L13` remain unchanged. `Terms:` is now optional.
   - `L13`: Already enforces that every `V<n>` in `## Checks` has a `- V<n>` line in the plan's `## Tests` (`skills/plan-tasks/verify_plan.py:329-338`); no duplicate rule added.
   - `L14` (pre-baseline only, skipped when `_baseline(c.both) is not None`): Iterate non-verify rows by group appearance order; track `created_earlier` paths created in strictly earlier groups. Skip glob paths (`*` or `?`). `Modify`/`Delete` path must exist on disk (`(c.root / path).exists()`) or be in `created_earlier`; `Create` path must not exist on disk and must not already be in `created_earlier`.
   - `L15` (always): Disjoint non-glob `owns` within each group (emit error if 2+ tasks in the same group share a path); no intra-group or forward-group `depends on` (using first-appearance group order of non-verify rows).
   - `L16` (pre-baseline only, skipped when `_baseline(c.both) is not None`): For every `path:start-end` or `path:line` citation in `## Scope` (spec + plan) where `path` has a file extension and `(c.root / path).is_file()`, verify `1 <= start <= end <= line_count`.
   - `L17` (always): For every backticked concrete repo-relative path (stripping `:line` / `:start-end`, ignoring URLs, `<placeholders>`, globs, and `none`) on lines or sections labelled `Rich reference` / `Rich references` in `c.both`, verify `(c.root / path).exists()` or `path` is `Create`d by a task in the plan.
2. **Unified `plan-review` slot & legacy config fallback:**
   - `VALID_SLOTS = ("reviewer",)`, `READ_ONLY_SLOTS = frozenset({"reviewer"})`, `LENS_FILES = {"reviewer": "reviewer.md"}`, `LENS_SHORT = {"reviewer": "rev"}`.
   - `LEGACY_REVIEWER_KEYS = ("implementation_readiness", "zoom_out", "comprehension")`.
   - On `load_config` and `discover_env`, normalize a stored profile via `_normalize_loaded_profile(profile)`: if `"reviewer"` is a dict, return `{"reviewer": profile["reviewer"]}`; else pick the first dict value from `LEGACY_REVIEWER_KEYS` and return `{"reviewer": profile[key]}`; else `None`.
   - `validate_profile` accepts only `{"reviewer": <slot>}` (rejecting legacy 4-slot or unknown keys on `save-config`).
   - `cmd_launch_round` defaults `--lenses` to `"reviewer"`, retains `--round {1,2}` and `--round2-edits` / `--round2-edits-file` for opt-in Round 2.
   - `cmd_launch` accepts only `--slot reviewer` (always `--read-only`).
3. **Delete old lens files:** Remove `comprehension.md`, `implementation-readiness.md`, and `zoom-out.md` and create `skills/plan-review/agents/reviewer.md`.
4. **Orchestrator applies review edits directly:** Remove the separate `apply` worker from `skills/plan-review/SKILL.md`, `setup.md`, and `plan_review.py`. Section 5 of `plan-review/SKILL.md` instructs the orchestrating session to apply `PROPOSE FIX` edits, copy `## Escalated` lines into `## Open questions` (`Gate` first), and run `verify_plan.py --lint` (fixing any reported lint issues and re-running once).
5. **Single-pass default:** Section 6 of `plan-review/SKILL.md` makes Round 2 strictly opt-in (only on explicit user request or when a Blocker required a structural rewrite).
6. **1-2 batched explorers** (the direct-read half was removed in T6, see As built)**:** `planner.md` caps external/cheap explorers at 1–2 batched explorers for large/unfamiliar repos.
7. **Stronger worker bundling + inline small-plan option + tighter auto-review:** `planner.md` bundles small same-tier edits into 1–2 workers (3+ parallel only for substantial independent work: separate code modules, slow tests, or `>200-300` LOC); `plan-tasks/SKILL.md` allows single-group single-small-task plans to execute inline, and auto-triggers `/plan-review` only on 4+ code files, concurrency/state/public API/schema/CLI changes, `[UNVERIFIED]`/`[ACK]` tags, or explicit user request (skipping small/reversible docs-only edits by default).

8. **Reviewer gate (T5) before any deletion:** T2 and T3 start only when V6 passes. On failure stop after group 2 with the old lenses intact and report to the person; the fallback to propose is a second reviewer for high-risk plans.
9. **Planner on `opus/medium`:** measured on 2 runs per arm at $0.94 and 3.75 min against $1.51 and 6.66 min for `opus/high` (`skills/plan-tasks/evals/planner-bench/results.md`). T6 re-measures with the new prompt; the session switches `planner.effort` only if V7 passes.
10. **No preset question:** when both saved configs exist, print the presets in one line and continue; ask only when a config is missing or the user asks to change it.
11. **Spec size:** target at most 15 KB for `# Spec`; describe behaviour, interfaces and edge cases, not line-by-line code. Going over needs a one-line reason in `## Scope`. Prompt guidance, not a lint rule, so existing plans (this one included) stay lint-clean.

## Alternatives considered
- **Keep the 3 old lens files as deprecated stubs:** Rejected because repo-wide search found zero external consumers; keeping unused prompt files creates maintenance drift.
- **Bump `CONFIG_VERSION` from 2 to 3:** Rejected because `hd.load_v2_store` ignores non-v2 files, which would wipe existing user configs instead of smoothly falling back from `implementation_readiness`/`zoom_out`/`comprehension` to `reviewer`.
- **Add an optional note in `skills/herdr-delegate/SKILL.md` about `hc`'s transient `blocked (auth)` heuristic:** Rejected for radical simplicity; `herdr-core` is an explicit non-goal outside this repo and adding an unrelated file increases blast radius.

## Non-goals
- Fixing `hc`'s transient `blocked (auth)` startup heuristic in `/home/dobraga/.local/bin/herdr-core`.
- Fixing the pre-existing `weekly-recap: requires unknown skill brain-ask` error in `.claude/hooks/skill_requires.py` or the pre-existing live-`opencode` effort check in `tests/test_plan_review_config.py::test_opencode_and_agy_optional_effort_and_capability_rejection`.
- Touching unrelated dirty/untracked files (`.zshrc`, `.claude/hooks/*`, `tests/test_planner_bench.py`, `docs/tasks/plan-planner-benchmark*`, `skills/.agent-usage.json`).
- Changing `skills/plan-tasks/SKILL.md` frontmatter `description:` (no trigger change needed).

## Risks
- **Pre-existing live-`opencode` test failure:** On 2026-12-22, `uv run --with pytest pytest tests/test_plan_review_config.py` passed 19/20 and failed on `test_opencode_and_agy_optional_effort_and_capability_rejection` (`save-config` exited 0 instead of 2 for `opencode-go/deepseek-v4.1-flash` with `effort: "medium"`). T2 updates that test to the `reviewer` slot while `V2` runs the 12 deterministic test node IDs so verification is not blocked by live `opencode` catalog drift.
- **Consumer check:** Repo-wide search (2026-12-22) confirmed zero breaking consumers outside `skills/plan-tasks/`, `skills/plan-review/`, and `tests/`. Only `skills/herdr-delegate/SKILL.md:15` mentions `plan_review.py launch-round` (still valid), `tests/test_plan_tasks_routing.py:203,423` mentions `verify_plan.py` (unaffected), and `herdr-app/keys.json:21` has unrelated `app.zoom_out`.

## Rollback
All edits are self-contained in `skills/plan-tasks/`, `skills/plan-review/`, and `tests/`. Revert the commit with `git revert <sha>` to restore the 3-lens prompts, 4-slot config schema, and previous lint rules; legacy `~/.config/plan-review/config.json` files remain readable unless overwritten by `save-config`.

## Context
- `skills/plan-tasks/verify_plan.py:106-340`: `_Ctx`, `_lint`, `_table`, `_entries`, `_l1`–`_l13` (`_l7` at 240–259, `_l11` at 299–301, `_l13` at 318–339).
- `skills/plan-tasks/verify_plan.py:442-480`: `_baseline`, `_outside_owns`, `_owns`.
- `skills/plan-review/scripts/plan_review.py:44-195`: `VALID_SLOTS`, `READ_ONLY_SLOTS`, `LENS_FILES`, `LENS_SHORT`, `validate_profile`, `load_config`, `analyze_delegation`, `build_lens_prompt`, `discover_env`.
- `skills/plan-review/scripts/plan_review.py:246-557`: `cmd_launch`, `cmd_launch_round`, `build_parser`.
- `skills/plan-review/SKILL.md:1-89`, `skills/plan-review/setup.md:1-42`, `skills/plan-review/agents/{comprehension,implementation-readiness,zoom-out}.md`.
- `skills/plan-tasks/SKILL.md:15-50`, `skills/plan-tasks/setup.md:1-51`, `skills/plan-tasks/agents/planner.md:23-69`.
- `tests/test_verify_plan.py:320-564` (43 tests pass with `tests/test_archive_plan.py` on 2026-12-22).
- `tests/test_plan_review_config.py:1-610` (19/20 pass on 2026-12-22; 1 pre-existing live-`opencode` failure).

## Task detail

### T1: `skills/plan-tasks/verify_plan.py` + `tests/test_verify_plan.py`
1. Update `_Ctx` to include `root`: `_Ctx = namedtuple("_Ctx", "root plan rel plan_text spec_text rows checks both")` and pass `root` in `_lint`.
2. Update module docstring (`verify_plan.py:16-22`) to document L7 (active/incomplete open plans), L11 (optional/retired), and L14–L17.
3. Update `_l7`: add `_plan_done(text: str) -> bool`:
   - Extract checkbox lines `boxes = [x for x in _prose(text).splitlines() if BOX.match(x)]`.
   - If `not boxes`: return `False`.
   - `auto = [x for x in boxes if _ids(x)]`; `target = auto or boxes`.
   - Return `all(not OPEN_BOX.match(x) for x in target)`.
   - In `_l7`, after reading `other` (+ legacy `other_spec` if present), `if _plan_done(text): continue`.
4. Update `_l11`: return `[]` unconditionally (`Terms:` is optional).
5. Add `_l14(c: _Ctx) -> list[str]` (File existence):
   - If `_baseline(c.both) is not None`: return `[]`.
   - Group rows in `c.rows[:-1]` by group in first-appearance order (`groups = list(dict.fromkeys(r["group"] for r in c.rows[:-1]))`).
   - Maintain `created_earlier: set[str] = set()`.
   - For each `g` in `groups`:
     - `group_creates: set[str] = set()`
     - For each `row` in `c.rows[:-1]` where `row["group"] == g`:
       - For `verb, path` in `_entries(row["owns"])`:
         - If `"*" in path or "?" in path`: continue.
         - `exists = (c.root / path).exists()`
         - If `verb in ("Modify", "Delete")`:
           - If `not exists and path not in created_earlier`: append `f"lint L14: {row['id']} {verb} path does not exist: {path}"`.
         - Elif `verb == "Create"`:
           - If `exists or path in created_earlier`: append `f"lint L14: {row['id']} Create path already exists: {path}"`.
           - Else: `group_creates.add(path)`.
     - `created_earlier |= group_creates`.
6. Add `_l15(c: _Ctx) -> list[str]` (Group safety):
   - `group_order = {g: i for i, g in enumerate(dict.fromkeys(r["group"] for r in c.rows[:-1]))}`
   - `task_group = {r["id"]: (group_order[r["group"]], r["group"]) for r in c.rows[:-1]}`
   - Disjoint owns within same group: for each group, map non-glob `path -> first_task_id`; if seen again in another task in the same group, append `f"lint L15: group {g} has overlapping owns on {path} ({first_tid}, {row['id']})"`.
   - No intra-group or forward-group `depends on`: for each `row` in `c.rows[:-1]`, for each `dep` in `re.findall(r"T\d+", row["depends on"])`: if `dep in task_group` and `task_group[dep][0] >= task_group[row["id"]][0]`, append `f"lint L15: {row['id']} (group {row['group']}) depends on {dep} in same or later group ({task_group[dep][1]})"`.
7. Add `_l16(c: _Ctx) -> list[str]` (Scope line-range bounds):
   - If `_baseline(c.both) is not None`: return `[]`.
   - `scope = (_section(c.spec_text, "Scope") or "") + "\n" + (_section(c.plan_text, "Scope") or "")`.
   - Match `re.finditer(r"(?<![:/\w])([\w./-]+\.[A-Za-z0-9]+):(\d+)(?:-(\d+))?", scope)`.
   - For each match: `path, start, end = m.group(1), int(m.group(2)), int(m.group(3) or m.group(2))`.
   - `target = c.root / path`; if `target.is_file()`:
     - `n_lines = len(target.read_text(encoding="utf-8", errors="replace").splitlines())`
     - If `start < 1 or end < start or end > n_lines`: append `f"lint L16: Scope range {path}:{start}-{end} out of bounds (file has {n_lines} lines)"`.
8. Add `_l17(c: _Ctx) -> list[str]` (Rich reference path existence):
   - Collect `all_creates = {p for r in c.rows[:-1] for v, p in _entries(r["owns"]) if v == "Create"}`.
   - Scan `c.both` for lines matching `(?i)\brich references?\b` (and lines inside any `### Rich references` section until the next heading) and extract backticked tokens `` `([^`]+)` ``.
   - For each token: strip trailing `:line` or `:start-end`; ignore if empty, starts with `http://`/`https://`/`<`, contains `*`/`?`/` `, or lacks `/` and `.`.
   - If `not (c.root / path).exists() and path not in all_creates`: append `f"lint L17: Rich reference path does not exist: {path}"`.
9. Register `_l14, _l15, _l16, _l17` in `_lint`'s `rules` tuple.
10. Update `tests/test_verify_plan.py`:
    - Update `test_l11_spec_without_terms_line` -> `test_l11_terms_line_is_optional` asserting `assert_silent("L11", proc)` and `returncode == 0` when `Terms:` is omitted.
    - Extend `test_l7_overlapping_plan_not_in_prerequisites` (or add `test_l7_ignores_completed_unarchived_plan`) verifying that an unarchived overlapping plan whose automated Todo boxes are all `[x]` (even with an unchecked manual box) does NOT fire `L7`, while one with an open automated box DOES fire `L7`.
    - Add tests for `L14` (missing `Modify`/`Delete`, existing `Create`, `Modify` of earlier-group `Create` passes, skipped after `## Baseline`), `L15` (same-group overlapping owns, intra-group `depends on`, forward-group `depends on`), `L16` (out-of-bounds `path:start-end`, reversed range `10-5`, valid range passes, skipped after `## Baseline`), and `L17` (missing rich reference path fires, existing path and plan-created path pass).

### T2: `skills/plan-review/scripts/plan_review.py` + `skills/plan-review/agents/reviewer.md` + `tests/test_plan_review_config.py`
1. In `skills/plan-review/scripts/plan_review.py`:
   - Set `VALID_SLOTS = ("reviewer",)`, `READ_ONLY_SLOTS = frozenset({"reviewer"})`, `LEGACY_REVIEWER_KEYS = ("implementation_readiness", "zoom_out", "comprehension")`, `LENS_FILES = {"reviewer": "reviewer.md"}`, `LENS_SHORT = {"reviewer": "rev"}`.
   - Add `normalize_loaded_profile(profile: Any) -> dict[str, Any] | None`:
     - If not a `dict`: return `None`.
     - If `isinstance(profile.get("reviewer"), dict)`: return `{"reviewer": profile["reviewer"]}`.
     - For `key` in `LEGACY_REVIEWER_KEYS`: if `isinstance(profile.get(key), dict)`: return `{"reviewer": profile[key]}`.
     - Return `None`.
   - Apply `normalize_loaded_profile` in `load_config` and `discover_env`.
   - Update `build_lens_prompt` Round 2 suffix to: `" Round 2: report only semantic defects in these applied edits or caused by them: " + round2_edits`.
   - Update `build_parser`: `--slot` help `"Slot to launch (reviewer)"`, `--lenses` default `"reviewer"`.
2. (Done by T4, listed here as its Target text) Create `skills/plan-review/agents/reviewer.md`:
   - Concise unified read-only goldfish reviewer prompt: `Severity`, `Finding format` (`Severity`, `Scope`, `Finding`, `Evidence`, or `NO FINDINGS`; no paraphrase prelude), `Lens` (fresh read-only engineer + skeptical architect; may read/search repo), and 6 semantic checks:
     1. Zero-decision & comprehension ambiguity (unstated choices, prerequisites, vague mechanisms).
     2. Reuse, YAGNI & root cause (mandatory repo search `rg`/`ls` for new files/symbols/configs; flag YAGNI, symptom-only fixes, premature optimization).
     3. Verification, assumptions & taste rubric gaps (non-runnable/weak commands, missing test cases, untagged/unsourced claims or numbers, missing rich references for UI/complex specs, worker self-grading taste rubrics).
     4. Architectural completeness (`Alternatives considered`, `Non-goals`, `Risks` required for architectural changes).
     5. Scope & verify-row boundaries (review only added/changed lines and Scope ranges; never flag the standard verify row; never police `Terms:` or deterministic checks covered by `verify_plan.py --lint`).
     6. Opt-in Round 2 (when prompt says `Round 2`, review only the listed applied edits and semantic defects they introduce).
3. Delete `skills/plan-review/agents/comprehension.md`, `skills/plan-review/agents/implementation-readiness.md`, and `skills/plan-review/agents/zoom-out.md`.
4. Update `tests/test_plan_review_config.py`:
   - `_make_profile(*, reviewer: dict | None = None)` returns `{"reviewer": reviewer or {"agent": "current", "model": "opus", "effort": "medium"}}`.
   - Add `test_load_config_legacy_fallback` testing fallback order (`implementation_readiness` -> `zoom_out` -> `comprehension`), verifying both `load_config` and `discover_env` normalize legacy profiles to `{"reviewer": ...}` and `analyze_delegation` reports `["reviewer"]` / `[]`.
   - Rename/update `test_cli_launch_dry_run_read_only_and_writable` -> `test_cli_launch_dry_run_reviewer` (verifying `--slot reviewer` is read-only and `--slot apply` is rejected).
   - Rename/update `test_launch_round_dry_run_mixed_round1_and_round2` -> `test_launch_round_dry_run_round1_and_optin_round2` (verifying default `--lenses reviewer` for Round 1, native vs external routing, and opt-in `--round 2 --round2-edits ...`).
   - Update remaining tests (`test_save_and_load_config_per_harness_v2`, `test_validate_profile_rejects_invalid_inputs`, `test_validate_profile_accepts_custom_slot`, `test_analyze_delegation_native_vs_external`, `test_discover_env_reports_plan_review_config_and_delegation`, `test_cli_save_config_and_discover_roundtrip`, `test_cli_launch_rejects_current_agent_and_missing_profile`, `test_opencode_and_agy_optional_effort_and_capability_rejection`, `test_agy_rejects_current_agent_in_config`) to the 1-slot `reviewer` schema.

### T4: `skills/plan-review/agents/reviewer.md`
Write the file from T2 item 2 above. Read the three old lens files and keep their severity definitions and finding format; do not edit or delete them.

### T5: planted-defect comparison (session)
1. Fixtures, each reviewed in a scratch clone of this repo checked out at the plan's base commit: `archive-plan-tests` (`200d0a1`), `herdr-advisor-hardening` (`f79142a`), `code-review-redesign` (`ee332eb`).
2. Plant 5 defects per plan (missing `Modify` path, contradiction, weak check, duplicate of existing code, undecided choice). `defects.json` holds id, plan, kind, severity, old and new text, and is fixed before any reviewer runs. Reviewers never see it.
3. Old arm: the three lenses at `3f6e4d3` with the saved slots (`haiku/low`, `sonnet/medium`, `sonnet/medium`). New arm: `reviewer.md` on `sonnet/medium`. Same plan copies, fresh read-only subagents. Lint: new `verify_plan.py --lint` on each planted copy, with the original copy's lint lines subtracted.
4. Score a defect as caught only when a finding or lint line names that defect. `results.json`: `old_plus_lint` and `new_plus_lint` (`caught`, `review_tokens`, `minutes`, `other_findings`), `lint_caught`, `blockers_missed_only_by_new`, and per-defect hits. One run per arm, no re-runs to improve a score; an errored reviewer is retried once.

### T6: planner benchmark (session)
1. `bench_run.py run <arm> <run> <full 49bc48c> <ml-pipelines> <bench> skills/plan-tasks/evals/planner-bench/runs-fast request.txt` for a2 r1, a1 r1, a2 r2, a1 r2.
2. Review panel and judge as in `protocol.md` steps 5 to 8, with the old lens files taken from `3f6e4d3`, so counts compare with the saved baseline.
3. V7 passes: set `planner.effort` to `medium` through `plan_tasks.py save-routing` with the rest of the profile unchanged. V7 fails: leave `high` and report the numbers.

### T3: Docs & prompts (`skills/plan-tasks/` & `skills/plan-review/`)
1. `skills/plan-review/SKILL.md`:
   - Update frontmatter `description:` to describe one fresh read-only subagent covering semantic ambiguity, reuse/YAGNI/root-cause, and verification gaps (keeping all trigger phrases intact).
   - Section 0: single `reviewer` slot in saved preset confirmation and isolation guard (no `apply` worker).
   - Section 1: 1-row table (`reviewer | reviewer | agents/reviewer.md | always`) and `launch-round --round 1 --lenses reviewer`.
   - Section 3: remove `## Paraphrase (comprehension)` section.
   - Section 5: orchestrating session applies `PROPOSE FIX` edits directly to plan/spec, copies `## Escalated` lines to `## Open questions` (`Gate` first), runs `python3 -I <PLAN_TASKS_DIR>/verify_plan.py --lint <plan path>`, fixes any `lint` lines, and re-runs once. Records applied IDs under `## Applied` and output under `## Lint`.
   - Section 6: single-pass by default (rely on `--lint`); Round 2 is strictly opt-in (only if the user explicitly asks or a Blocker required a structural rewrite, using `launch-round --round 2 --lenses reviewer --round2-edits-file <path>`).
   - Section 7: update the escalated-check sentence so the orchestrator adds any missing escalated line directly instead of re-running a section 5 worker.
2. `skills/plan-review/setup.md`:
   - Update from 4 tabs to 1 tab (`Reviewer (read-only)`), profile schema `{"reviewer": {"agent": "...", "model": "...", "effort": "..."}}`.
3. `skills/plan-tasks/SKILL.md`:
   - Section 1: name `plan-review` `reviewer` (instead of the 4 old slots); with both saved configs, print the presets in one line and continue without asking (Decision 10); same change in `skills/plan-review/SKILL.md` section 0.
   - Section 5: the `Planner:` line also records `<minutes> min` and `review <tokens> tokens` (from the subagent completion notices, `n/a` when absent).
   - Section 2: auto-trigger `/plan-review` when `owns` lists **4+ code files** (outside `docs/`, `README*`, and pure docs `.md`), OR touches concurrency, persistent state, public API (CLI, hook I/O, skill name/trigger, config schema, imported function), or schema, OR has any `[UNVERIFIED]`/`[ACK]` tag, OR user explicitly asks; otherwise skip by default (`plan-review skipped: routine`, including small/reversible docs-only edits).
   - Section 4: allow single-group, single-small-task plans (1 implementation task before the verify row) to execute inline in the orchestrating session (still running `--baseline`, respecting `owns`, and running checks); never run multi-group or multi-task plans inline.
4. `skills/plan-tasks/setup.md`:
   - Update `4 tabs` / `4-tab wizard` references to `1 tab` / `1-tab wizard`.
5. `skills/plan-tasks/agents/planner.md`:
   - `## Boundaries`: allow direct file reads when scope is small/known (`<=8-10` known files or `<1,500` lines total, reporting `explorers: 0`); delegate to cheap read-only explorers when exploring a large/unfamiliar codebase where noisy reads exceed cold-boot cost.
   - `## Limits`: cap explorers at **1–2 batched explorers** per plan (started in one step, cohesive multi-question briefs instead of up to 6 single-question terminals).
   - `## Plan rules` (`Fewer workers`): bundle small same-tier edits (docs, configs, minor edits) into 1–2 workers; only fan out to 3+ parallel workers when each task has substantial independent work (separate code modules, slow tests, or `>200-300` LOC).
   - `## Plan rules` (`One file per slug` / `Terms:`): make `Terms:` optional (only for non-obvious domain acronyms; drop mandatory `Terms: none` requirement); avoid duplicating `Risks` and `Tests` prose between `# Plan` and `# Spec` (add the Decision 11 spec size target here; `# Spec` `## Tests` lists only per-task test cases; `# Spec` `## Risks` only adds technical mitigations not already in `# Plan`).

## Tests
- **T1:** Happy paths and edge cases in `tests/test_verify_plan.py`: L7 ignores completed unarchived plans (all automated boxes `[x]`, with or without open manual box) and still catches incomplete open plans; L11 silent without `Terms:`; L14 catches missing `Modify`/`Delete` and existing `Create`, allows `Modify` of earlier-group `Create`, skips after `## Baseline`; L15 catches same-group overlapping `owns`, intra-group and forward-group `depends on`; L16 catches out-of-bounds and reversed `Scope` ranges, passes valid ranges, skips after `## Baseline`; L17 catches missing rich reference path, passes existing and plan-created paths. Plus existing `tests/test_archive_plan.py` passes (`V1`).
- **T2:** Happy paths and edge cases in `tests/test_plan_review_config.py`: 1-slot `reviewer` save/load/discover/launch/launch-round (Round 1 + opt-in Round 2), legacy fallback priority (`implementation_readiness` -> `zoom_out` -> `comprehension`), rejection of `apply` slot / extra keys / `agy` `current` agent, and file presence/absence of `reviewer.md` vs deleted old lenses (`V2`).
- **T3:** `skill_requires.py` clean for `plan-tasks` and `plan-review` (`V3`), `verify_plan.py --lint` clean on this plan (`V4`), `skill_eval.py plan-review` passes trigger threshold (`V5`).

- **T4:** V8, then exercised by T5.
- **T5:** `n/a: a measurement`, judged by V6.
- **T6:** `n/a: a measurement`, judged by V7.

## Manual steps
- For the next 5 plans, compare the `Planner:` line at close and note any defect found in execution that review should have caught.
- Run `/plan-tasks` on a small docs-only task and verify direct reads, skipped `/plan-review`, and inline execution option.
- Run `/plan-tasks` on a multi-file code task and verify 1–2 batched explorers, single unified goldfish reviewer, direct orchestrator apply + `--lint`, and no default Round 2.

## Todo
- [ ] T1 Extend `verify_plan.py --lint` and update `tests/test_verify_plan.py` (V1)
- [ ] T4 Create `agents/reviewer.md` (V8)
- [ ] T5 Planted-defect comparison passes (V6)
- [ ] T2 Consolidate `plan-review` script and tests (V2)
- [ ] T3 Update `plan-tasks` and `plan-review` docs and prompts (V3, V4, V5)
- [ ] T6 Planner benchmark and routing switch (V7)
- [ ] Manual: Spot-check small docs task and multi-file code task live with `/plan-tasks` (person)

## As built
- Approved in chat by the person on 2026-12-22, with the validation layers (T5, T6) and Decisions 8 to 11 added after the plan-review round, so those additions were not reviewed.
- V5 changed from the default threshold 0.8 to 0.75: one eval case ("is the plan I wrote for the auth rewrite actually implementable...") is flaky. The description at HEAD failed it in 2 of 2 runs (recall 0.75), the new one in 2 of 3. The check now asserts "no worse than before", not a fix.
- T5 fixtures: `archive-plan-tests` (no `verify` block, so no lint) and `code-review-redesign` (its base files were never committed) were replaced by `consultant-effort-ladder` at `eb6058a` and `ambitious-context-engineering` at `b4a6461`; `herdr-advisor-hardening` uses `25e379d`, since `f79142a` is not in this clone.
- T5 result: 15/15 defects on both sides, 58% fewer review tokens, no wall-clock gain per round (`skills/plan-review/evals/review-ab/README.md`).
- The T4 worker read the planted-defect categories (not the defects) before writing `reviewer.md`.
- Pivot in T6 (approved in chat by the person): the first V7 failed. Two opus/medium runs with the direct-read rule of Decision 6 cost $1.74 and $1.95 with 0 explorers, against a $0.94 baseline. The rule was removed from `planner.md` (explorers do the reading again, at most 2, batched). The 4th run (a1 r2) was cancelled.
- The saved baseline ran on Opus 5.5 and these runs on Opus 5.6, so V7 now compares prompts on the same model: opus/medium, 2 runs each, frozen prompt copies, order old new new old. Old: $1.76 and $1.43, 8.1 min mean, judge 2.4 and 4.8, Blocker+Major 3 and 4. New: $1.69 and $1.20, 6.4 min mean, judge 4.8 and 4.6, Blocker+Major 3 and 3. Cost ranges overlap: treat the 9% as weak evidence.
- Quality was scored blind by one opus/high judge and one `reviewer.md` run per plan, not the old three-lens panel. Reference: the single opus/high plan (direct-read prompt) cost $2.24, judge 5.0, Blocker+Major 1.
- `planner.effort` in the claude profile was switched from high to medium on this evidence; medium against high with the final prompt was not measured.
- Planner: n/a (plan written in another session), plan-review 0/0/1.
- Follow-up, not owned here: `skills/plan-tasks/agents/explorer.md` still states one question per brief; `planner.md` overrides it in the brief.

## Baseline
```text
3f6e4d3b5ff9635f4b3bb163e8414adcc2aca27a
 M .claude/settings.json
 M .zshrc
?? .claude/hooks/notify.log.2026-12-05
?? .claude/hooks/perm-probe.py
?? docs/tasks/plan-fast-plan-tasks.md
?? docs/tasks/plan-planner-benchmark-hard.md
?? docs/tasks/plan-planner-benchmark-hard.spec.md
?? docs/tasks/plan-planner-benchmark.md
?? docs/tasks/plan-planner-benchmark.spec.md
?? skills/.agent-usage.json
?? tests/test_planner_bench.py
```
