# Redesign code-review with herdr-delegate v2 routing and Impact x Probability matrix

Status: checks pass (V1, V2, V3, owns) on 2026-12-09; validated by checks only, NOT tested live.

## Goal
Route code-review stages via per-harness v2 config and a setup wizard, and score every confirmed defect on evidenced 1–10 Impact and Frequency scales in a prioritized risk matrix.

## Approach
Add a thin routing wrapper beside diff prep for per-harness v2 profiles, live capability probing, native or external terminal launches, reactive waits, and cleanup. Upgrade prompts with contract-domain checks, discriminating witnesses, causal chains, bounded test checks, and 1–10 Impact and Frequency calibration while keeping unknown obligations unscored.

```mermaid
flowchart LR
    P["Prepare Diff Bundles"] --> D["Discover Profile and Route"]
    D --> R["Stage 1 Reviewer (Native or Terminal)"]
    R --> FC["Stage 2 Fact-Checker (Diff-Only)"]
    FC --> OUT["Risk Matrix, Findings, Unverified Obligations, Manual Review"]
```

- **Separate wrapper vs expanding prep script:** Add a sibling routing script and keep diff prep focused on git/PR diffs and bundles; avoids mixing parsing with terminal orchestration and matches sibling review skills.
- **Two configurable slots vs single slot:** Configure `reviewer` and `fact_checker` separately so Stage 2 can run on cheap external models when native subagents lack cheap tiers; one slot forfeits those savings.
- **Evidenced 1–10 Impact × Frequency + unscored unknown obligations vs weighted health score:** Score only evidenced defects on 1–10 anchors and isolate unresolved contract questions; avoids deduction-point theater and low-severity guesswork.

## Steps
- T1 Add per-harness config wrapper, batch stage launcher, and wrapper unit tests
- T2 Emit bundle test-file metadata and manifest file during deterministic prep
- T3 Update skill workflow, setup wizard, reviewer, and fact-checker prompts

## Tests
- V1 Config persistence, capability validation, dry-run stage launches, and wrapper tests pass
- V2 Diff preparation, manifest persistence, and test-file metadata bundle tests pass
- V3 Wrapper CLI smoke checks and full related skill test suites pass
- Manual: Run setup wizard and execute a sample workspace code review

## Risks
- Non-OSC external terminals rely on reply-file transport and collect cleanup rather than native returns; mitigated by dry-run tested transport footers and bounded retry/cleanup rules.
- Witness and 1–10 evidence requirements increase prompt density; mitigated by banning smell-only defects and separating unresolved contract questions.

## Open questions
None. (Settled at gate: Q1 = Option A — 2×2 quadrants with I≥6/F≥6 cutoffs, sorted Immediate then Guard I≥8 then remaining by I×F desc; Q2 = Option A — Stage 2 preserves Stage 1 1–10 scores untouched; Default = Yes — emit `<changed_test_files>` metadata while keeping test diffs excluded by default.)

# Spec
Terms: herdr-delegate = shared engine at `skills/herdr-delegate/scripts/herdr_delegate.py` managing discovery, v2 stores, `hc` launches, and cleanup; hc = Herdr terminal orchestrator CLI; v2 store = JSON file with `"version": 2` and `"profiles": {<harness>: ...}` saved with mode `0600`; OSC 7501 = terminal status signaling emitted by native/Claude/AGY harnesses; NON_OSC_AGENTS = agents (`opencode`, `custom`) lacking OSC 7501 status updates that append reply-file + `hc send` transport instructions; Contract Domain = distinction between caller preconditions, permitted inputs, and callee validation duties; Discriminating Witness = one permitted input/call sequence comparing base vs changed behavior (`executed` or `predicted`) that distinguishes the defect from competing causes; Bounded Quick Test Check = Stage 1 check on production logic changes for Coverage Illusion, Mock Abuse, or Test Obscurity without double-counting; Needs Manual Review = unscored human-verification checklist for critical paths, heavy churn, behavior changes, or unverified callers; Unverified Obligations = unscored section holding contract ambiguities that cannot be resolved from inspected files; Coverage Illusion = changed/added production behavior in <review_files> that would escape existing or listed <changed_test_files> assertions; Mock Abuse = changed test (--include-tests) whose mocks verify setup/wiring while bypassing contract assertion; Test Obscurity = changed test (--include-tests) whose setup hides what fails; double-counting = emitting a separate missing-test finding on code already covered by a behavioral ### F<n> defect.

## Scope
- **Repo:** `/Users/douglas.braga/src/dotfiles`
- **Branch:** `master`
- **Touched files & changed ranges:**
  - `skills/code-review/scripts/code_review.py` — Create (new thin-wrapper CLI); `behaviour change: yes`
  - `skills/code-review/setup.md` — Create (new 2-tab setup wizard); `behaviour change: yes`
  - `tests/test_code_review_config.py` — Create (new pytest suite for config + launch); `behaviour change: yes`
  - `skills/code-review/scripts/prepare_review.py:810-860,924-976` — Modify (`_write_bundle` optional `excluded_tests` metadata tag; `main` passes excluded tests and writes `out_dir/manifest.json`); `behaviour change: yes`
  - `tests/test_code_review_prep.py:233-243,321-354` — Modify (add bundle `<changed_test_files>` and `manifest.json` assertions); `behaviour change: yes`
  - `skills/code-review/SKILL.md:1-81` — Modify (replace static guard/subagent wiring with `discover`/`setup.md`/`launch-stage`/`collect` routing and Risk Matrix + Unverified Obligations output format); `behaviour change: yes`
  - `skills/code-review/agents/reviewer.md:1-46` — Modify (add Contract Domain, Discriminating Witness + Causal Chain, 1–10 Impact/Frequency calibration anchors, Bounded Quick Test Check, and updated Stage 1 output); `behaviour change: yes`
  - `skills/code-review/agents/fact-checker.md:1-32` — Modify (add Ground D out-of-domain/precondition guard, preserve `Unverified Obligations`, and apply Gate Q2 score rule); `behaviour change: yes`
- **Prerequisites:**
  - `HEAD`: `ee332eb`
  - `git status --short` for owned paths:
    - `A  skills/code-review/SKILL.md`
    - `A  skills/code-review/agents/fact-checker.md`
    - `A  skills/code-review/agents/reviewer.md`
    - `A  skills/code-review/scripts/prepare_review.py`
    - `?? tests/test_code_review_prep.py`
    - absent: `skills/code-review/scripts/code_review.py`, `skills/code-review/setup.md`, `tests/test_code_review_config.py`, `docs/tasks/plan-code-review-redesign.md`
  - Tools needed by checks: `python3` (`/usr/bin/python3` 3.9.6 for skill scripts; `/opt/homebrew/bin/python3` 3.14.7 for `verify_plan.py`), `uvx` (`/Users/douglas.braga/.local/bin/uvx`) with offline-cached `pytest@9.2.0` and `ruff@0.17.6`, `git`, and `hc` (`/Users/douglas.braga/.local/bin/hc`, unit/CLI checks use dry-run/monkeypatch).
  - Open plans in `docs/tasks/` naming owned paths: `none`.

## Task Table
| task | effort (low/medium/high/xhigh) | model (cheap/mid/strong/xstrong) | owns (files) | depends on | group | check |
|---|---|---|---|---|---|---|
| T1 Add code_review.py v2 config/launch wrapper and pytest suite | medium | mid | Create `skills/code-review/scripts/code_review.py`, Create `tests/test_code_review_config.py` | - | 1 | V1 |
| T2 Emit changed_test_files metadata and manifest.json in prepare_review.py | low | cheap | Modify `skills/code-review/scripts/prepare_review.py`, Modify `tests/test_code_review_prep.py` | - | 1 | V2 |
| T3 Write setup.md and update SKILL.md, reviewer.md, and fact-checker.md | medium | mid | Create `skills/code-review/setup.md`, Modify `skills/code-review/SKILL.md`, Modify `skills/code-review/agents/reviewer.md`, Modify `skills/code-review/agents/fact-checker.md` | T1, T2 | 2 | V3 |
| T4 Verify and close: run verify_plan.py | low | cheap | Modify `docs/tasks/plan-code-review-redesign.md` | T1, T2, T3 | 3 | `python3 -I /Users/douglas.braga/.gemini/skills/plan-tasks/verify_plan.py docs/tasks/plan-code-review-redesign.md` exits 0 or 1 (run by the session; read-only except the plan, its spec and their archive/ paths) |

## Checks
```verify
V1: uvx --offline pytest@9.2.0 tests/test_code_review_config.py::test_default_config_path_belongs_to_code_review tests/test_code_review_config.py::test_save_and_load_config_per_harness_v2 tests/test_code_review_config.py::test_validate_profile_rejects_invalid_inputs tests/test_code_review_config.py::test_validate_profile_accepts_custom_slot tests/test_code_review_config.py::test_analyze_delegation_native_vs_external tests/test_code_review_config.py::test_discover_env_fast_path_and_with_models tests/test_code_review_config.py::test_cli_save_config_agy_rejects_current tests/test_code_review_config.py::test_launch_stage_review_and_fact_check_routing && uvx --offline ruff@0.17.6 check --select E,F,W --ignore E501 skills/code-review/scripts/code_review.py tests/test_code_review_config.py
V2: uvx --offline pytest@9.2.0 tests/test_code_review_prep.py::ParseUnifiedDiffTest::test_parses_statuses_paths_and_accurate_churn tests/test_code_review_prep.py::ExclusionsAndTriggersTest::test_exclusions_and_include_tests tests/test_code_review_prep.py::ExclusionsAndTriggersTest::test_manual_review_triggers tests/test_code_review_prep.py::GroupingAndBundleTest::test_grouping_modes tests/test_code_review_prep.py::GroupingAndBundleTest::test_bundle_includes_other_changed_files tests/test_code_review_prep.py::GroupingAndBundleTest::test_bundle_includes_changed_test_files_metadata tests/test_code_review_prep.py::GitCliIntegrationTest::test_unborn_workspace_and_gitignore tests/test_code_review_prep.py::GitCliIntegrationTest::test_workspace_range_commit_diff_file_and_rules tests/test_code_review_prep.py::BitbucketDiffCliTest::test_bb_diff_help && uvx --offline ruff@0.17.6 check --select F,E9 skills/code-review/scripts/prepare_review.py
V3: python3 -I skills/code-review/scripts/code_review.py --help >/dev/null && python3 -I skills/code-review/scripts/prepare_review.py --help >/dev/null && uvx --offline pytest@9.2.0 tests/test_code_review_prep.py tests/test_code_review_config.py tests/test_plan_review_config.py tests/test_herdr_delegate.py tests/test_herdr_advisor.py
```

## Decisions
- **D1 Wrapper separation (`code_review.py` + unchanged `herdr_delegate.py`):** Place all config, validation, and delegation CLI logic in `skills/code-review/scripts/code_review.py`, dynamically importing `skills/herdr-delegate/scripts/herdr_delegate.py` via `_load_herdr_delegate()`, leaving `prepare_review.py` focused on git/PR diffs and `herdr_delegate.py` untouched. Matches `plan_review.py` and `herdr_advisor.py` directly.
- **D2 Two-slot v2 profile schema (`~/.config/code-review/config.json`):** Store `"version": 2` with `"profiles": {<harness>: {"reviewer": <slot>, "fact_checker": <slot>}}`, overrideable via `--config` or `CODE_REVIEW_CONFIG`. Both slots are in `READ_ONLY_SLOTS` and validated with `hd._validate_slot` and `hd.validate_slots_capabilities`. Solves the AGY Stage 2 bottleneck where `SKILL.md:61` previously banned `flash`/`flash_lite` and forced Stage 2 onto heavy orchestrator models.
- **D3 Batch `launch-stage` & deterministic `manifest.json`:** `prepare_review.py` writes `out_dir/manifest.json` whenever `groups` is non-empty, and `code_review.py launch-stage` supports `--stage review` (reading `--manifest`) and `--stage fact-check` (reading `--manifest` + `--candidates-dir` containing `group-<id>.md` files). Each stage returns `{stage, harness, native, external}` so mixed configs run native `"current"` slots concurrently with external `--read-only` `hc` terminals (`--role worker --task-id <slot>`), using `<=32`-char terminal names (`cr-<tag>-r-g<id>` / `cr-<tag>-fc-g<id>` matching `hd.HC_NAME_RE`) and `NON_OSC_AGENTS` reply-file + `hc send` footers.
- **D4 2-tab setup wizard (`skills/code-review/setup.md`):** Follow `skills/plan-review/setup.md` rules verbatim: probe live models/efforts via `code_review.py discover --with-models` when `models_probed` is `false`, never bundle slots into one question, present `reviewer` and `fact_checker` as 2 tabs in a single multi-question tool call, omit `effort` when `opencode` `model_efforts` is empty, persist via `save-config`, and stop immediately on setup-only requests.
- **D5 Evidenced 1–10 Impact × Frequency calibration & Risk Matrix:** Every confirmed defect (`### F<n>`) must carry explicit integer `Impact (1–10)` and `Frequency (1–10)` scores anchored strictly to inspected behavior and caller reach:
  - `Impact` bands: `9–10` irreversible data corruption/loss, auth/authz bypass, RCE/secret exposure; `7–8` core flow breakage, unhandled request/job crash, broken cross-file contract; `4–6` degraded behavior, recoverable error, bounded perf regression; `1–3` narrow edge defect with minor concrete consequence.
  - `Frequency` bands: `9–10` unconditional on every call or default path; `7–8` standard user/API path; `4–6` specific branch, config flag, or plausible boundary; `1–3` rare race, multi-condition corner, or unverified reach (`1–2` cap whenever caller reach is unknown within the 6-lookup cap, paired with an `unverified-callers` bullet in `## Needs Manual Review`).
  - Summary matrix cutoffs & layout (Gate Q1, settled Option A): define High Impact = I≥6 (6–10) and High Frequency = F≥6 (6–10), yielding quadrants Immediate (I≥6, F≥6), Guard (I≥6, F≤5), Quick Win (I≤5, F≥6), and Defer (I≤5, F≤5). Render table columns `F# | File:Line | Origin | Impact | Frequency | I×F | Quadrant | Title` sorted by tier (`Immediate`, then `Guard` with `I≥8`, then remaining `Guard`, `Quick Win`, `Defer`), then `I×F` desc, `Impact` desc, `Frequency` desc.
- **D6 `brooks-lint` precision rules without bloat:** Adopt four high-signal rules in `reviewer.md` and `fact-checker.md`: (1) **Evidence Before Scoring & Contract Domain**: record caller preconditions vs callee obligations and `Origin: introduced|worsened|pre-existing`, and put unknown obligations into `## Unverified Obligations` outside scored Findings; (2) **Discriminating Witness + Causal Chain**: require `Witness` (permitted input/call sequence + base-vs-changed outcome labeled `executed` or `predicted`) and `Symptom -> Consequence -> Remedy`, banning smell-only findings; (3) **Evidence-bound calibration** (D5); (4) **Bounded Quick Test Check**: `prepare_review.py` emits `<changed_test_files>` path+churn metadata in bundles, and Stage 1 skips docs/config/generated-only groups while checking changed prod/test pairs for Coverage Illusion, Mock Abuse, or Test Obscurity without double-counting the root cause.
- **D7 Stage 2 Fact-Checker preservation & Ground D:** Keep Stage 2 diff-only (`Strict Isolation Rule`) and default-`APPROVE` (`Asymmetric Cost Rule`), add **Ground D — Out-of-domain / precondition mismatch** (drop only if `<BUNDLE_PATH>` explicitly states/enforces a precondition excluding the Stage 1 witness), and preserve `## Unverified Obligations` untouched. Score handling follows Gate Q2 (settled Option A: never alter Stage 1 scores).

## Alternatives considered
- **Fold routing into `prepare_review.py`:** Rejected because `prepare_review.py` is stdlib-only deterministic git/diff tooling (`--mode`, `--from`, `--commit`, `--gh-pr`, `--diff-file`) and keeping `code_review.py` separate mirrors `plan_review.py` and `herdr_advisor.py`.
- **Use `--role explorer` instead of `--role worker --read-only` in `code_review.py launch-stage`:** Rejected because `plan_review.py:290-306` already established `--role worker --task-id <slot> --read-only` so `herdr-delegate.task` labels clearly identify `reviewer` vs `fact_checker`.
- **Replace `## Needs Manual Review` with scored findings:** Rejected because deterministic triggers (`critical-path`, `heavy-churn`, `excluded-too-large`) and `unverified-callers` signal human verification checkpoints, not proven defects; assigning 1–10 bug scores to healthy auth files creates false-positive fatigue.
- **Port `brooks-lint` 100-point numeric health-score ledger:** Rejected under Radical Simplicity (`AGENTS.md`); raw 1–10 Impact × Frequency per finding gives direct manual triage without deduction-point theater.

## Non-goals
- Editing `skills/herdr-delegate/scripts/herdr_delegate.py`, `skills/plan-review/`, or `skills/plan-tasks/`.
- Auditing the entire repository test suite (`--include-tests` remains opt-in; default bundles only add `<changed_test_files>` metadata).
- Adding auto-fix or writable worker slots (`code-review` remains strictly read-only).

## Risks
- **R1 Concurrent run terminal-name collision in `hc`:** Two concurrent `code-review` invocations on the same repo could collide on static names like `cr-g1`. Mitigation: derive a 4–6 char run tag from `manifest["run_dir"]` basename / timestamp-pid so `cr-<tag>-r-g<id>` stays `<=32` chars and unique across runs.
- **R2 Staged working-tree state (`A ` on `skills/code-review/*`):** An unintended `git checkout` or `git reset` during worker execution would erase staged skill files. Mitigation: document `A ` files in `Prerequisites:` and forbid git state-mutating commands in worker briefs.
- **R3 `NON_OSC_AGENTS` (`opencode`, `custom`) waiting outside OSC 7501:** `opencode mini` stays open after writing `<reply_file>`. Mitigation: reuse `plan_review.py`'s `NON_OSC_AGENTS` transport instruction (`Write your report to <reply_file>...; then notify: hc send <parent_hc_id>`) and `herdr_delegate.py collect` cleanup.

## Rollback
- Because `skills/code-review/*` are newly staged (`A `) and `tests/test_code_review_prep.py` is untracked (`??`) at baseline `ee332eb`, revert implementation changes with `git diff` inspection against pre-edit copies or delete newly created files (`code_review.py`, `setup.md`, `test_code_review_config.py`) and restore pre-edit content of `SKILL.md`, `reviewer.md`, `fact-checker.md`, `prepare_review.py`, and `test_code_review_prep.py` without running `git reset`.

## Context
- `skills/code-review/SKILL.md:20-81`: Current two-stage workflow, static Claude `Explore`/AGY `invoke_subagent` wiring (`Never use Model: "flash"`), Stage 1/2 prompts, `CRITICAL->LOW` sort, `## Needs Manual Review`, and coverage footer.
- `skills/code-review/agents/reviewer.md:8-46`: 6-lookup cap, `+`-lines-only rule, `### F1` format (`Severity/File/Snippet/Issue/Impact/Fix`), `NO FINDINGS`, and `## Needs Manual Review` schema.
- `skills/code-review/agents/fact-checker.md:6-32`: Strict diff-only isolation, Asymmetric Cost Rule (default `APPROVE`), Grounds A/B/C, and `APPROVED:` / `DROPPED:` format.
- `skills/code-review/scripts/prepare_review.py:501-507,810-860,926-976`: Excludes test files (`reason == "test"`) unless `--include-tests`; `_write_bundle` writes `<other_changed_files>`, `<repo_rules>`, `<review_files>`; `main` prints JSON manifest (`run_dir`, `groups`, `manual_review_triggers`, `excluded_files`) to stdout.
- `skills/herdr-delegate/scripts/herdr_delegate.py:23-41,143-245,417-445,495-575,714-872,1092-1156`: Exports `CONFIG_VERSION`, `VALID_ROLES`, `HC_NAME_RE`, `load_v2_store`, `load_v2_profile`, `save_v2_profile`, `_validate_slot`, `validate_slots_capabilities`, `discover_capabilities`, `collect_terminals`, `cleanup_terminals`, and `main`.
- `skills/plan-review/scripts/plan_review.py:42-470`: Canonical v2 wrapper pattern (`_load_herdr_delegate`, `validate_profile`, `analyze_delegation`, `NON_OSC_AGENTS`, `discover_env`, `cmd_save_config`, `cmd_launch`, `cmd_launch_round`).
- `skills/plan-review/setup.md:1-41` and `skills/herdr-advisor/setup.md:1-31`: Canonical setup wizard format (fast-path `discover` vs `--with-models`, per-agent effort rules, multi-tab single question call, `save-config`, setup-only stop).
- `tests/test_plan_review_config.py:12-150` and `tests/test_herdr_advisor.py:14-100`: `sys.path.insert(0, str(SCRIPTS))` import style, `0o600` mode check, non-v2 ignore check, `monkeypatch.setattr(..., "find_binary", ...)` discovery mocking.
- `install_dotfiles.sh:67-71`: Symlinks `skills/` directly into `~/.gemini/skills` and `~/.claude/skills` (verified live on disk).
- External reference `hyhmrright/brooks-lint` (`skills/_shared/common.md`, `skills/brooks-review/pr-review-guide.md`, inspected via researcher):
  - Evidence Before Scoring (`common.md`): separate observations from actionable defects needing governing obligation + consequence; keep unknown obligations outside Findings and unscored.
  - Contract Domain (`common.md`): distinguish caller preconditions from callee obligations; bar out-of-domain counterexamples and unstated domain bounds.
  - Discriminating Witness (`pr-review-guide.md` Step 1): base-vs-changed witness distinguishing `introduced`, `worsened`, and `pre-existing`, plus 3-part `Obligation` / `Trace` / `Repair check`.
  - Evidence-bound calibration (`common.md`): diagnostic signals are not automatic scores; use lowest supported tier when impact/exposure evidence is missing.
  - Bounded Quick Test Check (`pr-review-guide.md` Step 7): skip on docs/config/generated changes; report only `Coverage Illusion`, `Mock Abuse`, or `Test Obscurity` without double-counting.

## Task detail

### T1 — `skills/code-review/scripts/code_review.py` & `tests/test_code_review_config.py`
Implement `code_review.py` (Python 3.9+ runtime compatible: keep `from __future__ import annotations`, no `isinstance(..., X | Y)` or 3.10+ stdlib features) mirroring `skills/plan-review/scripts/plan_review.py`:
- Constants:
  - `DEFAULT_CONFIG_PATH = Path.home() / ".config" / "code-review" / "config.json"`
  - `CONFIG_VERSION = 2`
  - `VALID_SLOTS = ("reviewer", "fact_checker")`
  - `READ_ONLY_SLOTS = frozenset({"reviewer", "fact_checker"})`
  - `NON_OSC_AGENTS = frozenset({"opencode", "custom"})`
- Core functions:
  - `_load_herdr_delegate()` -> loads `skills/herdr-delegate/scripts/herdr_delegate.py` into `hd`.
  - `resolve_config_path(cli_config: str | None = None) -> Path` (checks `cli_config`, then `CODE_REVIEW_CONFIG` env var, else `DEFAULT_CONFIG_PATH`).
  - validate_profile(profile: Any, *, harness: str | None = None) -> dict[str, Any] (requires exact keys VALID_SLOTS, forwards harness=harness to hd._validate_slot).
  - load_config_store(config_path), load_config(config_path, harness), save_config(profile, config_path, harness) -> normalized via validate_profile(profile, harness=harness), analyze_delegation(profile), profile_warnings(profile). cmd_save_config also passes harness=harness to hd.validate_slots_capabilities.
  - `short_terminal_name(run_tag: str, stage: str, group_id: int | str) -> str`: formats `cr-<run_tag>-<r|fc>-g<group_id>` (using the 6-char sha1 `run_tag`, staying `<=32` chars and matching `hd.HC_NAME_RE`).
  - `build_reviewer_prompt(bundle_path, repo_root, *, skill_dir, context=None, pr_context=None)`: uses `context` when given, else derives a 1-line summary from `pr_context` (`title`/`url`), else `"none"`; renders verbatim Stage 1 template adding `"never run git checkout/reset or edit/write files"` (R2).
  - `build_fact_checker_prompt(bundle_path, candidates_text, *, skill_dir)`: renders verbatim Stage 2 template passing only `bundle_path` and extracted `### F...` blocks.
  - `discover_env(config_path, harness=None, *, include_models=None)` returning the same payload keys as `plan_review.discover_env`.
- CLI subcommands (`build_parser()` with global `--config PATH` and `--harness NAME` free-form harness override matching `plan_review.py`):
  - `discover [--with-models | --no-models]`
  - `save-config <json_input>` (supports `-` for stdin)
  - `launch-stage --stage {review,fact-check} --manifest PATH [--context TEXT] [--candidates-dir DIR] [--prompt-dir DIR] [--dry-run]`:
    - `--prompt-dir` defaults to `Path(tempfile.gettempdir()) / "herdr-delegate"` (matching `herdr_delegate.py collect --reply-dir`). Reads manifest JSON (`run_dir`, `repo_root`, `groups`, optional `pr_context`) and derives 6-char `run_tag = hashlib.sha1(Path(manifest["run_dir"]).name.encode()).hexdigest()[:6]`.
    - For `fact-check`, inspects `<candidates_dir>/group-<id>.md`: if absent (for `NO FINDINGS` / `not run` groups) or containing no `^### F\d+\b` block, skips the group cleanly without error; otherwise extracts only the `### F...` blocks (stopping before `## Unverified Obligations` / `## Needs Manual Review`).
    - Returns JSON `{stage, harness, native, external}` (exit 0, or 1 if any external launch failed). `native` items contain `{stage, slot, group_id, bundle_path, agent: "current", model, effort, prompt}`; `external` items match `plan_review.py launch-round` (`{slot, group_id, bundle_path, terminal, reply_file, prompt_file, cmd, agent, model, effort}`, plus `address` on live launches and omitted under `--dry-run`) with `--read-only --role worker --task-id <slot>` and `NON_OSC_AGENTS` transport footer.

### T2 — `skills/code-review/scripts/prepare_review.py` & `tests/test_code_review_prep.py`
- In `_write_bundle` (`prepare_review.py:810-860`), add optional `excluded_tests: list[FileDiff] | None = None` parameter at the end so all existing callers stay compatible. When `excluded_tests` is non-empty, emit `<changed_test_files>` right after `<other_changed_files>` listing `- <fd.path> (+<fd.insertions>/-<fd.deletions>, <fd.status>)`.
- In `main` (`prepare_review.py:926-975`), collect `excluded_tests = [fd for fd, reason in excluded if reason == "test"]`, pass `excluded_tests=excluded_tests` to `_write_bundle`, and write `(out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")` whenever `groups` is non-empty.
- Add `test_bundle_includes_changed_test_files_metadata` in `GroupingAndBundleTest` (`tests/test_code_review_prep.py`) and assert `manifest.json` exists in `out_range` inside `test_workspace_range_commit_diff_file_and_rules`.

### T3 — `setup.md`, `SKILL.md`, `agents/reviewer.md`, `agents/fact-checker.md`
- **`skills/code-review/setup.md`**: 2-tab setup wizard (`Reviewer (Stage 1, read-only)`, `Fact-checker (Stage 2, read-only, diff-only)`) following `skills/plan-review/setup.md` rules verbatim (`--with-models`, per-agent effort rules, single multi-question tool call, `save-config`, setup-only stop).
- **`skills/code-review/SKILL.md`**:
  - ## 0. Routing & Guard: run code_review.py discover, confirm saved preset or run setup.md, and verify isolation for both slots (agent == "current" requires native subagent tool and is forbidden on agy; agent != "current" requires hc_available == true).
  - `## 1. Prepare`: run `prepare_review.py` (which writes `<run_dir>/manifest.json`).
  - ## 2. Stage 1 — Review & ## 3. Stage 2 — Fact-Check: call `code_review.py launch-stage --stage review --manifest <run_dir>/manifest.json`; launch `native` slots via native subagent tools (Claude `Agent` `Explore`) passing `model`+`effort` and wait/collect `external` slots via `hc wait` + `herdr_delegate.py collect`. Extract only `### F...` defect blocks (discarding `NO FINDINGS`, `## Unverified Obligations`, and `## Needs Manual Review`) into `<candidates_dir>/group-<id>.md`, then run `launch-stage --stage fact-check --manifest <run_dir>/manifest.json --candidates-dir <candidates_dir>` (retry once + `hc kill && hc rm` cleanup on failed external terminals).
  - ## 4. Output: merge surviving findings into `### Risk Matrix` (settled Gate Q1 Option A cutoffs `I≥6`/`F≥6` and tier sort) + detailed `### F<n>` blocks + merged `## Unverified Obligations` (bullet schema `- <file:line> [<reason>] — <unknown obligation or contract ambiguity; contrasting outcomes>`; omit if empty) + merged `## Needs Manual Review` (omit if empty) + 1-line coverage footer (+ `not run:` line).
- **`skills/code-review/agents/reviewer.md`**:
  - Keep 6-lookup cap, `+`-lines-only rule, `<repo_rules>`, `NO FINDINGS`, and `## Needs Manual Review`.
  - Replace `reviewer.md:22`'s `sorted by severity (CRITICAL first)` with `sorted by Risk Matrix priority (Immediate, Guard I≥8, remaining Guard, Quick Win, Defer; tie-break I×F desc, Impact desc, Frequency desc)` and replace `### F1` schema fields (`Severity/Issue/Impact/Fix`) with: `Impact: <1-10>`, `Frequency: <1-10>`, `Origin: introduced|worsened|pre-existing`, `File: <path>:<line>`, `Snippet: \`...\``, `Symptom: <concrete defect>`, `Witness: <permitted input/call sequence -> base vs changed outcome (executed|predicted)>`, `Consequence: <evidenced runtime/security/data burden matching Impact/Frequency anchors; cap Frequency at 1-2 if reach unverified>`, `Remedy: <concise fix direction>`.
  - Add `## Unverified Obligations` section to `reviewer.md` (emitted even on `NO FINDINGS`, omitted only if empty; bullet format `- <file:line> [<reason>] — <unknown obligation or contract ambiguity; contrasting outcomes>`; allowed `<reason>` tags: `ambiguous-contract`, `out-of-domain-input`, `unknown-precondition`, `unverified-invariant`).
  - Bounded Quick Test Check (skip for docs/config/generated-only groups): when `--include-tests` is active, check changed tests in `<review_files>` for `Mock Abuse` / `Test Obscurity`; when tests are excluded (default), use `<changed_test_files>` plus at most 1 lookup to report `Coverage Illusion` anchored to the production `File: <prod_path>:<line>` inside `<review_files>` (never file against excluded test paths, and never double-count code already flagged by a behavioral `### F<n>`).
- **`skills/code-review/agents/fact-checker.md`**:
  - Keep Strict Isolation, Asymmetric Cost (default `APPROVE`), Grounds A/B/C, and `Needs Manual Review` exclusion.
  - Add: `Unverified Obligations` exclusion, **Ground D — Out-of-domain / precondition mismatch** (bundle explicitly states/enforces caller precondition excluding the witness), and settled Gate Q2 Option A score-handling rule (`never modify Stage 1's 1–10 scores`).

## Tests
- **T1 (`tests/test_code_review_config.py`):**
  - `test_default_config_path_belongs_to_code_review`
  - `test_save_and_load_config_per_harness_v2` (0o600 permissions, multi-harness isolation, non-v2 file ignored)
  - `test_validate_profile_rejects_invalid_inputs` (parametrized: non-dict, missing slot, extra slot, missing model, missing effort on `current`/`claude`/`codex`, bad effort/agent, invalid custom cmd)
  - `test_validate_profile_accepts_custom_slot`
  - `test_analyze_delegation_native_vs_external`
  - `test_discover_env_fast_path_and_with_models` (monkeypatched binaries + opencode model probing)
  - test_cli_save_config_agy_rejects_current (checks save-config persists non-agy v2 profiles and rejects agent: "current" when --harness agy)
  - `test_launch_stage_review_and_fact_check_routing` (native-only, external-only, mixed; checks `<=32`-char terminal names, `NON_OSC_AGENTS` transport footer, and `fact-check` skipping empty groups)
- **T2 (`tests/test_code_review_prep.py`):**
  - All 8 existing test methods plus `test_bundle_includes_changed_test_files_metadata` (verifies `<changed_test_files>` emitted when tests excluded, omitted when empty) and `manifest.json` existence check in `test_workspace_range_commit_diff_file_and_rules`.
- **T3 (CLI & regression cross-check):**
  - Run `--help` on both `code_review.py` and `prepare_review.py`, and run pytest across `test_code_review_prep.py`, `test_code_review_config.py`, `test_plan_review_config.py`, `test_herdr_delegate.py`, and `test_herdr_advisor.py`.

## Manual steps
- Run `/code-review` on a harness without `~/.config/code-review/config.json` to exercise the 2-tab `setup.md` wizard end-to-end and verify `save-config`.
- Run `/code-review` on a sample mixed workspace diff with an external `fact_checker` (e.g. `opencode`) and confirm the Risk Matrix, 1–10 scores, `Witness`, `Unverified Obligations`, `Needs Manual Review`, and `herdr_delegate.py collect` cleanup work live.

## Todo
- [x] Implement `code_review.py` thin wrapper and `test_code_review_config.py` (V1)
- [x] Emit `<changed_test_files>` metadata and `manifest.json` in `prepare_review.py` with prep tests (V2)
- [x] Create `setup.md` and update `SKILL.md`, `reviewer.md`, `fact-checker.md` (V3)
- [x] Live verify 2-tab setup wizard and mixed native/external workspace review

## As built
- T1/T2 ran in group 1 (herdr-delegate workers, `mid`/`cheap`) and T3 in group 2 (`mid`). No escalations and no check changes.
- Deviation: `Prerequisites` named HEAD `ee332eb`, but the baseline recorded `ecb382ad` (revu-removal commits landed between planning and execution). Owned paths were unchanged.
- Live smoke on a sample repo (`/tmp/cr-smoke-repo`): `discover --with-models` probed live opencode models; `prepare_review.py --mode workspace` wrote `manifest.json` and `<changed_test_files>`; `launch-stage --stage review` ran an external reviewer that returned the new `Impact`/`Frequency`/`Origin`/`Witness`/`## Unverified Obligations` schema; `launch-stage --stage fact-check` approved the defect with Grounds A-D and preserved the scores; `herdr_delegate.py collect` cleaned both terminals. The setup path (`discover --with-models` + 2-slot `save-config`) and a mixed `current`+external profile were exercised live.
- Planner: claude/opus/medium, tokens unknown, explorers 7, follow-ups 0, consult 0, plan-review 0/5/2 (round 2, all applied).

## Baseline
```text
ecb382ad1faaaed041126c03c882cc46ed02cfa9
 D .claude/hooks/revu-plan.sh
 M .claude/hooks/skill_requires.py
 M .claude/hooks/skill_usage.py
 M .claude/settings.json
 M .zshrc
 M docs/tasks/lessons.md
 M herdr-app/keys.json
 M install.ps1
 M install_dotfiles.sh
 M skills/.pinned
 M skills/bitbucket/SKILL.md
AM skills/code-review/SKILL.md
A  skills/code-review/agents/fact-checker.md
A  skills/code-review/agents/reviewer.md
A  skills/code-review/scripts/prepare_review.py
 M skills/jira/SKILL.md
 M skills/plan-review/SKILL.md
 D skills/revu/SKILL.md
 M tests/test_agy_hooks.py
 M tests/test_skill_requires.py
 M tests/test_skill_usage.py
 D tools/revu/bin/revu
 D tools/revu/scripts/merge-configs.ts
 D tools/revu/src/cli.ts
 D tools/revu/src/diff.ts
 D tools/revu/src/format.ts
 D tools/revu/src/hooks/agy.ts
 D tools/revu/src/hooks/claude.ts
 D tools/revu/src/mcp.ts
 D tools/revu/src/proxy.ts
 D tools/revu/src/runner.ts
 D tools/revu/src/server.ts
 D tools/revu/src/session.ts
 D tools/revu/src/types.ts
 D tools/revu/src/ui/app.js
 D tools/revu/src/ui/diff-view.js
 D tools/revu/src/ui/highlight.js
 D tools/revu/src/ui/index.html
 D tools/revu/src/ui/live-view.js
 D tools/revu/src/ui/markdown-view.js
 D tools/revu/src/ui/overlay.js
 D tools/revu/src/ui/style.css
 D tools/revu/src/ui/vendor/marked.min.js
 D tools/revu/test/diff.test.ts
 D tools/revu/test/highlight.test.ts
 D tools/revu/test/hooks.test.ts
 D tools/revu/test/mcp.test.ts
 D tools/revu/test/server.test.ts
 D tools/revu/test/session.test.ts
?? .appsec/appsec-gate.ps1
?? .appsec/appsec-gate.sh
?? .claude/.DS_Store
?? .claude/hooks/notify.log.2026-10-14
?? .claude/rules/appsec-rules.md
?? .github/copilot-instructions.md
?? .github/workflows/appsec-guard.yml
?? docs/tasks/plan-code-review-redesign.md
?? herdr-app/data/dg-inbox/settings.json
?? herdr-app/data/dg-status-bar/settings.json
?? herdr-app/data/dg-tasks/settings.json
?? rules/appsec-rules.md
?? skills/.agent-usage.json
?? skills/debug-persona/SKILL.md
?? skills/kubectl-hotctl/SKILL.md
?? tests/test_code_review_prep.py
```
