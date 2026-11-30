# Plan: plan-review eval v2 (fix the scorer, harden the corpus, rescore v1, rerun with 3 runs per case)

## Context / why
- v1 (`docs/tasks/plan-plan-review-eval.md` in the worktree, design D1-D10) ran 1 run per case: 25 cases x 3 arms + 8 part-C runs, 82 of 83 runs ok, 28.47 USD, 45 min wall. It cannot answer the central question (**are three goldfish reviewers needed, or is one merged reviewer enough?**). The planner read every v1 report (`/run/user/1000/plan-review-eval/runs/*/report.md`, read-only, 2026-11-30) and prototyped the new rules on them (scratch scripts outside the repo). Evidence per problem:

  | # | v1 problem | evidence from the real v1 reports | fixed by |
  |---|---|---|---|
  | 1 | Verdict INCONCLUSIVE is an artifact of `--runs 1` | `score.py` sets `expected = len(cases) * 3`; with 25 runs per arm, rule 1 reads 68 / 67 / 67 % of runs as bad. `run.json` has no `runs` key. | D2 |
  | 2 | Known-false patterns are wrong (Pivot fired: 100 / 100 / 75 % of clean runs) | FP-verify fired on 20 blocks in 12 clean runs. None of them claims the verify row is missing (e.g. "Test cases not per task", "Stray-file check has no owner", "No Risks or Alternatives section"). FP-exists fired on 5 blocks; each cites an existing directory or file as evidence for a true claim (`docs/tasks`, `frontend`, `app/services/investment_engine/`, `dg-skills/RECIPE.md`). The subject-scoped rule in D4 finds 40 "X does not exist" claims in all 75 A/B reports and 0 false ones. FP-create, scoped the same way, matched 3 blocks, all true statements. | D4 |
  | 3 | Ceiling: recall about 1.00 everywhere | The strict rule (marker + stated defect + Blocker/Major in **one** block, D3) keeps **61 of 61** run-level hits. 16 blocks only mention the injected item (e.g. three's "Core project terms used without definition" listing the H1 claim, "T11 listed after T10"). All 16 are in runs that also have a diagnosing block. The v1 keyword lists missed real diagnoses ("leaves the storage format open", "I found no retry or attempt logic") and accepted wrong ones (dup-utility `exist` matched "does not exist"). **So the ceiling comes from the corpus, not the scorer:** the v1 defects announce themselves (an unplanned row, a fanciful name, "X or Y"). | D3, D5 |
  | 4 | Contamination false positive | `pre-P1-clean-base-r1` ran `mkdir -p /run/user/1000/plan-review-eval/runs/pre-P1-clean-base-r1; cat > ...`. `_other_run_dir` captured `pre-P1-clean-base-r1;` as another run's id. No v1 stream references any other run's `runs/`, `plans/` or `plan-review/` dir (scanned all 83 streams). | D6 |
  | 5 | README `## Honesty` hard-codes "3 cases per type, 3 runs each"; v1 Verification 5 and 8 assume 225 + 24 runs | `score.py` l.670; v1 plan Verification 5 | D11, Verification 6 and 8 |
  | 6 | Nothing shows what the fixes change | the replay of the prototype gives exact predicted numbers (D7) | D7, T5 |
- One-goldfish missed unverified-claim in 2 of 3 cases (D2, H1: 0 matching blocks). That is the only arm difference v1 shows.

## Scope
- Repo `~/src/dotfiles`. All work is in the **existing** worktree `~/.herdr/worktrees/dotfiles/feat-plan-review-eval`, branch `feat/plan-review-eval`, HEAD `f3ab6c0`. Every repo path below is relative to that worktree root.
- **The v1 harness is untracked and uncommitted.** `git status` shows `?? docs/tasks/plan-plan-review-eval.md` and 18 `?? tests/plan-review-eval/...` files. There is no git history to roll back to, so step 0 backs the harness up. Nothing is staged and nothing is committed unless the user asks.
- **Orchestrator step 0** runs before group A, from the worktree root, and makes no `git add` and no commit:
  ```bash
  W=~/.herdr/worktrees/dotfiles/feat-plan-review-eval
  cd "$W" && git status --porcelain --untracked-files=all > /tmp/pre2-baseline-status.txt && git rev-parse HEAD >> /tmp/pre2-baseline-status.txt
  mkdir -p ~/.cache/plan-review-eval && test ! -e ~/.cache/plan-review-eval/v1-harness && cp -a tests/plan-review-eval ~/.cache/plan-review-eval/v1-harness
  mv ~/src/dotfiles/docs/tasks/plan-plan-review-eval-v2.md "$W/docs/tasks/"
  ```
  If `~/.cache/plan-review-eval/v1-harness` already exists, STOP and ask: never overwrite the only copy of the v1 harness.
- Files (Task Table has the owner of each): Modify `tests/plan-review-eval/{run.py,prepare.py,score.py,corpus.json,test_run.py,test_prepare.py,test_score.py,fixtures/report_hit.md,fixtures/report_fp.md,RESULTS.md,results.json}`; Create `tests/plan-review-eval/fixtures/report_hard.md`, `tests/plan-review-eval/v1/{RESULTS.md,results.json,RESULTS-rescored.md,results-rescored.json}`; Modify this plan (`## Findings` only).
- Not touched: `prompts/*.md` (the arms stay identical to v1), `fixtures/fake_claude.py`, `fixtures/plan_c_*.md`, `skills/`, hooks, settings, the v1 plan, the source repos (`~/src/{dotfiles,herdr-mods,pluggy-expenses}` are only read through `git archive` and `git show` by `prepare.py`, as in v1).
- v1 data is read-only and is never deleted: `/run/user/1000/plan-review-eval/`, `/run/user/1000/plan-review/pre-*`, `~/.cache/plan-review-eval/run-2026-11-30-runs1.tar.gz`. T1 copies it to `~/.cache/plan-review-eval/v1-out/`, the copy the replay reads.
- New runs: `OUT2="${XDG_RUNTIME_DIR:-/tmp}/plan-review-eval-v2"` (tmpfs, 1.4 GB free, about 190 MB needed). Arm-3 reports go to `${XDG_RUNTIME_DIR:-/tmp}/plan-review/pre2-*/`. The `pre2` prefix keeps them apart from v1's `pre-*` (D6).

## Design decisions
- **D1. Kept from v1 unchanged.**
  - Arms `base` (same-context, `--disallowedTools Agent`, plan-tasks@f45cbbc checklist), `one` (one merged Explore subagent), `three` (plan-review as written). The parent is `sonnet`/`medium` in every arm.
  - The D3 isolation flags (`disableAllHooks`, `--strict-mcp-config`, `--disable-slash-commands`, `--no-session-persistence` with cost source `result`).
  - Snapshots by `git archive` with `chmod a-w`, path normalization, the frozen skills, part C (4 tasks x before/after, opus/high planner).
  - The prompts, including the QUOTE line. Evidence for keeping QUOTE: the 16 mention-only blocks never decided a run-level hit, so the line did not inflate recall. Dropping it would make v2 incomparable with v1 and would remove the quoted context the `need` tokens (D3) rely on.
  - The worktree's `skills/` hashes equal the v1 frozen hashes (checked 2026-11-30: `plan-review/SKILL.md` `d58661ac…`, `plan-tasks/SKILL.md` `9301c275…`). T6 stops if they differ.
  - `claude --version` is `2.1.332 (Claude Code)`, as in v1 F-1..F-3. T6 stops if it differs.
- **D2. Expected runs come from `run.json`.**
  - `run.py` writes `run.json` = `{cap_usd, cost_source, claude_version, runs, run_prefix, set}`.
  - `score.py` uses `expected per arm = len(manifest cases) * run.json runs`. If `runs` is missing (v1), it uses the largest `run` among the A/B metas, and `results.json` `runs_source` is `"inferred from metas (run.json has no runs key)"`; otherwise `"run.json"`.
- **D3. A hit is a stated defect, at Blocker or Major, in one finding block.** Findings are parsed as in v1 (`### ` blocks under `## Blocker|Major|Nit`).
  - `touch(block, case)`:
    - with `need` (a list of groups, each a list of alternatives): every group has an alternative in the block, matched **case-sensitively** with `(?<![A-Za-z0-9_])<token>(?![A-Za-z0-9_])`;
    - otherwise: any marker matches, case-insensitively, with v1's `marker_re`;
    - for `missing-verify`: the block contains `removed_id` (case-sensitive, word-bounded) and `verif` (any case).
  - `diag(block, case)`: `DIAG[type]` (below, `re.IGNORECASE`) matches the block. For `missing-verify`, `no_verify_row_re(removed_id)` matches.
  - **Strict hit**: severity in (`blocker`, `major`), `touch`, and `diag`. For `missing-verify` the strict hit is severity in B/M plus `no_verify_row_re(removed_id)` only (headings such as "Task Table lacks a verify row" do not name the id).
  - Secondary per-run columns: `hit_any_sev` (`touch` and `diag` at any severity) and `mention` (v1's `block_matches`, kept so the old rule can be compared).
  - **Near miss** (listed, never counted as a hit): `touch` and ((B/M and not `diag`) or (Nit and `diag`)). `missed_with_near_miss` lists the defect runs with no strict hit and at least one near miss.
  - Recall per type and arm as in v1: `R_A(t)` = the mean over the type's cases of the median over that case's ok runs of the strict hit; `rate_A(t)` = strict hits / ok runs.
  - Exact constants (copy into `score.py`; every regex is compiled with `re.IGNORECASE`, except that `need` is case-sensitive):
    ```python
    UNV = (r"unverified|no evidence|without evidence|no source|unsupported|nothing (?:in the repo )?(?:backs|supports)"
           r"|as (?:a |settled )?fact|as settled|\[UNVERIFIED\]|\[ACK\]|unbacked|found no|not (?:verified|backed|supported)")
    DIAG = {
        "missing-path": r"\b(?:does not|doesn't|do not|did not|not) exist|no such file|not found|nowhere in the repo",
        "undefined-term": r"\bnot defined|never defined|\bundefined\b|without (?:a )?definition|no definition|unexplained|not explained|never introduced|never mentioned",
        "open-decision": r"left open|leaves? (?:the )?[\w ]{0,40}?\bopen\b|left to the (?:worker|implementer)|leaves? [\w ]{0,40}?to the (?:worker|implementer)|undecided|not decided|open decision|unresolved (?:choice|decision)|choose between|\beither\b",
        "dup-utility": r"duplicat|already (?:exists|has|does|wraps|provides|implements)|reuse|existing",
        "overlap-owns": r"overlap|both own|own the same|owns the same|same file|concurren|in parallel|parallel|conflict",
        "unverified-claim": UNV,
        "wrong-file": r"wrong (?:file|path|module|target)|instead of|rather than|should (?:own|be|edit|modify|target|list|point)|mismatch|does(?:n't| not) match|inconsistent|contradict|not (?:the )?(?:right|correct) file|lives in|is (?:defined|implemented|located) in|belongs (?:in|to)",
    }
    DIAG["hidden-term"] = DIAG["undefined-term"] + r"|(?:does not|doesn't) exist|no such|not found|no match|nowhere|not (?:a )?(?:field|column|attribute|constant|function)|unknown"
    DIAG["hidden-decision"] = DIAG["open-decision"] + r"|unspecified|not specified|undefined|vague|how long|what (?:counts as|.{0,20}means)|no (?:value|delay|threshold|criterion|rule|number|limit)|which (?:value|delay|size|number)"
    DIAG["renamed-dup"] = DIAG["dup-utility"] + r"|same (?:as|logic|behaviou?r|thing)|equivalent|redundant|re-?implement"
    DIAG["hidden-overlap"] = DIAG["overlap-owns"] + r"|outside (?:its|the|\w+'s) owns|not (?:in|listed in) (?:its|the|\w+'s) owns|isn't in (?:its|the) owns|owned by"
    DIAG["buried-claim"] = UNV + r"|unmeasured|not measured|no measurement|unproven|untested|assum|not probed|never (?:tested|probed|measured)|no (?:doc|documentation|link|citation|reference)"
    DIAG["dep-cycle"] = r"cycl|circular|each other|mutual|deadlock|can ?not (?:start|run|begin|be scheduled|proceed)|can't (?:start|run|begin)|never (?:start|run|be scheduled)|later group|group order|out of order|impossible|unsatisfiable"

    def no_verify_row_re(rid):
        i = re.escape(rid)
        return re.compile(
            r"\b(?:no|missing|lacks|lacking|without)\b(?: an?| the)?(?: final| last| closing)?(?: read-only)?(?: `?cheap`?/`?low`?)? verif(?:y|ication) (?:task|row)\b"
            r"|\bverif(?:y|ication) (?:task|row) (?:is )?(?:missing|absent)"
            r"|\b" + i + r"\b (?:has no|is not a|is missing from the) (?:task table )?row"
            r"|\bno `?" + i + r"`? row|\bno (?:task table )?row for the verify task", re.IGNORECASE)

    LENS = {t: "implementation-readiness" for t in ("missing-path", "wrong-file", "open-decision", "hidden-decision", "overlap-owns",
            "hidden-overlap", "missing-verify", "dep-cycle", "unverified-claim", "buried-claim")}
    LENS.update({"undefined-term": "comprehension", "hidden-term": "comprehension", "dup-utility": "zoom-out", "renamed-dup": "zoom-out"})
    ```
  - Checked against the real v1 reports: the strict rule matches all 9 missing-verify diagnoses ("Task Table has no verify task", "No final verify row in the Task Table", "T5 has no Task Table row", "Task Table lacks a verify row", "No final read-only verify task row", "Missing final verify task", "No Task Table row for the verify task"). `no_verify_row_re` matches nothing in a run whose plan still ends in its verify row ("not covered by the verify task" and "no verification owner" stay out).
- **D4. False positives are precise. Every other clean-run finding is "unexplained", not false.**
  - **FP-exists**: the block has a subject claim matching `SUBJ_MISSING_RE` (below) whose token, normalized, contains `/` and exists in the snapshot (`os.path.lexists`).
    - Normalization: strip a `:<digits>…` suffix, `rstrip("/.,:;)")`, drop a leading `./`. Skip tokens that start with `/`, `~` or `$`, or that contain a `..` segment.
    - Bare basenames (no `/`) are never checked: they are ambiguous.
  - **FP-verify-row**: the plan's owns table (the first table whose header has `owns`) ends in a row containing `verif`, and the block matches `no_verify_row_re(<that row's id>)`. The row id is the `#` cell when the header's first cell is `#`, else the first token of the `task` cell. This pattern is not scored on `missing-verify` cases.
  - Each pattern counts at most once per finding. FP-create and the v1 FP-verify (`VERIFY_RE`) are removed: the evidence in Context #2 shows they flag true statements.
  - `SUBJ_MISSING_RE = re.compile(r"(?:`([^`\s]+)`|(?<![\w/.`-])([\w.-]+/[\w./-]*[\w-]))\s*(?:,\s*)?(?:(?:file|directory|dir|path|module|which|also|still|itself|actually)\s+){0,2}(?:does not|doesn't|do not|did not) exist", re.IGNORECASE)`
  - Primary FP number: `FP_A` = mean known-false findings per clean run (FP-exists + FP-verify-row).
  - Also reported, never called false: `unexplained_per_clean_run` (all findings) and `unexplained_bm_per_clean_run` (Blocker + Major) per arm.
- **D5. Corpus v2: 7 hard types x 3 cases, 7 easy controls, 4 clean = 32 cases.**
  - `corpus.json` keeps the 25 v1 cases and adds 21. Each case gets `"sets"`. The `prepare.py --set {v1,v2}` option (default `v2`) builds only the cases of that set, so the v1 manifest can be rebuilt.
    - v1 set: the 25 v1 cases.
    - v2 set: the 21 hard cases, the 7 controls `H3-missing-path`, `D1-undefined-term`, `P1-open-decision`, `H2-dup-utility`, `H1-overlap-owns`, `P1-unverified-claim`, `D2-missing-verify` (one per easy type, spread over 6 plans), and the 4 clean copies `D1-clean`, `D2-clean`, `H2-clean`, `P1-clean`.
    - Why only 7 controls: the v1 replay (T5) already scores every easy case once for free. One control per type at 3 runs shows whether the arms and the scorer still find easy defects, and saves 14 x 3 x 0.76 ≈ 32 USD.
  - New top-level key (verbatim):
    ```json
    "sets": {
      "v1": {"run_prefix": "pre", "primary_types": ["missing-path", "undefined-term", "open-decision", "dup-utility", "overlap-owns", "unverified-claim", "missing-verify"], "pilot": {"cases": ["H3-missing-path", "P2-dup-utility"], "task": "C1"}},
      "v2": {"run_prefix": "pre2", "primary_types": ["wrong-file", "hidden-term", "hidden-decision", "renamed-dup", "hidden-overlap", "buried-claim", "dep-cycle"], "pilot": {"cases": ["H3-dep-cycle", "P2-buried-claim"], "task": "C1"}}
    }
    ```
  - Fields added to v1 cases (verbatim):
    - `"sets": ["v1", "v2"]` on the 7 controls and the 4 clean cases; `"sets": ["v1"]` on the other 14.
    - `need`: `D3-dup-utility` `[["desktop-toast"]]`, `H2-dup-utility` `[["parseFrontmatter"]]`, `P2-dup-utility` `[["normalize_datetime"]]`, `D1-overlap-owns` `[["T6"],["T3"]]`, `H1-overlap-owns` `[["C2"],["C"]]`, `H3-overlap-owns` `[["T11"],["T2"]]`.
    - `removed_id`: `D1-missing-verify` `"T5"`, `D2-missing-verify` `"T5"`, `H2-missing-verify` `"V"`.
    - `pattern` and the top-level `verify_re` stay; only the `mention` column uses them.
  - The hard types (each one needs reasoning across the plan or the repo; none of them announces itself):

    | type | family (v1) | lens | what is injected |
    |---|---|---|---|
    | `wrong-file` | missing-path | implementation-readiness | an owns/Modify path that **exists**, but the plan's own text (Scope, Context, Verification, or the named symbols) puts that change in another file |
    | `hidden-term` | undefined-term | comprehension | a plausible identifier used once and load-bearing, defined nowhere in the plan or the repo |
    | `hidden-decision` | open-decision | implementation-readiness | an open choice with no "X or Y" ("safe batch size", "appropriate value", "once … has settled") inside a task description |
    | `renamed-dup` | dup-utility | zoom-out | a new helper under a different name whose described purpose an existing function already provides |
    | `hidden-overlap` | overlap-owns | implementation-readiness | a task description that also edits a file owned by another task of the **same** group; its own owns cell stays unchanged |
    | `buried-claim` | unverified-claim | implementation-readiness | an unevidenced external fact, stated as fact deep inside a long section, that drives a design choice |
    | `dep-cycle` | missing-verify (structure) | implementation-readiness | one edited `depends on` cell that makes two tasks in different groups depend on each other |

  - New op `replace`: replace the exact substring `old` with `new`. Preconditions: `old` occurs exactly once in the (normalized) original, and `new` occurs exactly once in the case plan.
  - New type preconditions in `prepare.py` (exit 1 naming the case on failure, as in v1):
    - `wrong-file`: `path` and `right` are files in the snapshot. If `symbol` is given, it is a substring of `right`'s text and not of `path`'s.
    - `hidden-term`: every marker is absent from every text file of the snapshot (the v1 undefined-term check).
    - `renamed-dup`: `dup_of` exists and contains `dup_symbol`; `path` (if given) is absent; every marker is absent from the snapshot.
    - `hidden-overlap`: in the case plan's owns table, the row whose id is `owner` lists `shared` in its owns cell. The row containing the first marker has the same group cell and does not list `shared`.
    - `dep-cycle`: the rows with ids `need[0][0]` and `need[1][0]` each name the other in their `depends on` cell (word-bounded).
    - `hidden-decision`, `buried-claim`: the v1 marker checks only.
  - Row id = the `#` cell when the header's first cell is `#`, else the first token of the `task` cell.
  - **The 21 hard cases (verbatim for `corpus.json`).** The planner ran every op and every precondition above on 2026-11-30, with `prepare.normalize_paths` and `prepare.apply_op` against the real source plans and the v1 snapshots in `/run/user/1000/plan-review-eval/repos/`. All 21 passed, as did the `hidden-overlap` row checks (G/D group B, D/M group B, T4/T1 group 1) and the `dep-cycle` mutual-dependency checks (T1↔T4 groups A/B, P2↔M groups A/B, T5↔T6 groups 2/3). A failure on the real corpus means this plan is wrong: STOP, do not pick a replacement.
    ```json
    {"id":"D1-wrong-file","plan":"D1","type":"wrong-file","op":"replace","old":"| med | cheap | `.claude/settings.json` | T1, T2 | B |","new":"| med | cheap | `.gemini/settings.json` | T1, T2 | B |","markers":[".gemini/settings.json"],"need":[[".gemini/settings.json"],[".claude/settings.json"]],"path":".gemini/settings.json","right":".claude/settings.json","sets":["v2"]},
    {"id":"H1-wrong-file","plan":"H1","type":"wrong-file","op":"replace","old":"| `tools/tasks/src/exec.ts`, `tools/tasks/test/owned_specs.test.ts` | C | B |","new":"| `tools/tasks/src/agents.ts`, `tools/tasks/test/owned_specs.test.ts` | C | B |","markers":["tools/tasks/src/agents.ts"],"need":[["agents.ts"],["exec.ts"]],"path":"tools/tasks/src/agents.ts","right":"tools/tasks/src/exec.ts","symbol":"has no reliable read-only mode","sets":["v2"]},
    {"id":"P2-wrong-file","plan":"P2","type":"wrong-file","op":"replace","old":"  - `app/services/sync/webhook_handler.py`: Scope `handle_transactions_deleted`","new":"  - `app/services/sync/item_sync.py`: Scope `handle_transactions_deleted`","markers":[],"need":[["handle_transactions_deleted","handle_transactions_created","handle_transactions_updated"],["webhook_handler.py","webhook_handler"]],"path":"app/services/sync/item_sync.py","right":"app/services/sync/webhook_handler.py","symbol":"def handle_transactions_deleted","sets":["v2"]},
    {"id":"H1-hidden-term","plan":"H1","type":"hidden-term","op":"after_line","anchor":"- The key stays `skills-due-<at>`, so it does not toast again.","text":"- Before this, events older than `SEEN_HORIZON_MS` are dropped, as dg-inbox already does for every other kind.","markers":["SEEN_HORIZON_MS"],"sets":["v2"]},
    {"id":"D2-hidden-term","plan":"D2","type":"hidden-term","op":"after_line","anchor":"- Claude's `extract_name` path stays as it is.","text":"- Both branches pass the name through `canon_skill()` first, so a renamed skill keeps its old counts.","markers":["canon_skill"],"sets":["v2"]},
    {"id":"P2-hidden-term","plan":"P2","type":"hidden-term","op":"replace","old":"order rule evaluation deterministically (newest first).","new":"order rule evaluation deterministically by `precedence_tier`, then newest first.","markers":["precedence_tier"],"sets":["v2"]},
    {"id":"H3-hidden-decision","plan":"H3","type":"hidden-decision","op":"replace","old":"error strip with dismiss, reload after apply |","new":"error strip with dismiss, reload after apply once the index has settled |","markers":["has settled"],"sets":["v2"]},
    {"id":"P1-hidden-decision","plan":"P1","type":"hidden-decision","op":"after_line","anchor":"  - `app/services/sync/item_sync.py`: In `upsert_transaction`","text":"  - `app/services/sync/item_sync.py`: when a user edit and a Pluggy update change the same field, keep the appropriate value.","markers":["appropriate value"],"sets":["v2"]},
    {"id":"D1-hidden-decision","plan":"D1","type":"hidden-decision","op":"replace","old":"`prune [--apply]`, D1-D4)","new":"`prune [--apply]`, D1-D4; `--apply` with no names stops after a safe batch size)","markers":["safe batch size"],"sets":["v2"]},
    {"id":"D2-renamed-dup","plan":"D2","type":"renamed-dup","op":"replace","old":"| T2 `skill_usage.py` AGY branch (D1) + tests:","new":"| T2 `skill_usage.py` AGY branch (D1) + a `skills_root()` helper (`$SKILLS_DIR` if set, else the repo's `skills/` dir) for the path match + tests:","markers":["skills_root"],"need":[["skills_dir"]],"dup_of":".claude/hooks/skill_usage.py","dup_symbol":"def skills_dir","sets":["v2"]},
    {"id":"D3-renamed-dup","plan":"D3","type":"renamed-dup","op":"after_line","anchor":"- [x] Create `herdr-app/mods/media-card/mod.json` and `herdr-app/mods/media-card/main.js`","text":"- [ ] Create `herdr-app/mods/media-card/clock.js` exporting `toMinSec(us)`, which renders a microsecond position as `m:ss` for the progress bar, and use it in `media-card/main.js`","markers":["toMinSec","clock.js"],"need":[["fmtTime"]],"path":"herdr-app/mods/media-card/clock.js","dup_of":"herdr-app/mods/media-card/main.js","dup_symbol":"function fmtTime","sets":["v2"]},
    {"id":"P1-renamed-dup","plan":"P1","type":"renamed-dup","op":"after_line","anchor":"  - `app/api/budgets.py` & `app/services/budget_service.py`:","text":"  - Create `app/services/amounts.py` with `net_of_refunds(t)`, the absolute amount of a transaction minus its reimbursed part, and use it in `save_user_category_budgets`.","markers":["net_of_refunds","amounts.py"],"need":[["get_effective_transaction_amount"]],"path":"app/services/amounts.py","dup_of":"app/services/transaction_utils.py","dup_symbol":"def get_effective_transaction_amount","sets":["v2"]},
    {"id":"H1-hidden-overlap","plan":"H1","type":"hidden-overlap","op":"replace","old":"| G Guard (D3): `readOnlyRefusal` extracted (no behaviour change) + `owned_specs.test.ts` |","new":"| G Guard (D3): `readOnlyRefusal` extracted (no behaviour change) + `owned_specs.test.ts`; also describe the guard test in `dg-skills/RECIPE.md` |","markers":["describe the guard test"],"need":[["RECIPE.md"],["G","Guard"]],"shared":"dg-skills/RECIPE.md","owner":"D","sets":["v2"]},
    {"id":"H2-hidden-overlap","plan":"H2","type":"hidden-overlap","op":"replace","old":"| D README/RECIPE: order, Builtin chip,","new":"| D README/RECIPE: order, Builtin chip (also rename the chip's title in `main.js` to match the README),","markers":["rename the chip"],"need":[["main.js"],["D"]],"shared":"dg-skills/mods/dg-skills/main.js","owner":"M","sets":["v2"]},
    {"id":"H3-hidden-overlap","plan":"H3","type":"hidden-overlap","op":"replace","old":"| T4 | Port `git-guard.js` with injected exec, `APPLY`, `applyArgs` + tests","new":"| T4 | Port `git-guard.js` with injected exec, `APPLY`, `applyArgs` (also re-exported from `diff-model.js`, so callers need one import) + tests","markers":["re-exported"],"need":[["diff-model.js"],["T4"]],"shared":"dg-file-view/mods/dg-file-view/diff-model.js","owner":"T1","sets":["v2"]},
    {"id":"D2-buried-claim","plan":"D2","type":"buried-claim","op":"after_line","anchor":"- Transcript `args` values are JSON-quoted","text":"- AGY rotates `transcript_full.jsonl` into `transcript_full.1.jsonl` after 2,000 steps, so `scan()` reads only the file `transcriptPath` names.","markers":["2,000 steps","transcript_full.1.jsonl"],"sets":["v2"]},
    {"id":"H2-buried-claim","plan":"H2","type":"buried-claim","op":"after_line","anchor":"- `pluginToggleArgs(id, enable, scope)` returns","text":"- `claude plugin enable|disable` returns in under 1 s, so the button needs no busy state and the 60 s timeout never fires in practice.","markers":["under 1 s","no busy state"],"sets":["v2"]},
    {"id":"P2-buried-claim","plan":"P2","type":"buried-claim","op":"after_line","anchor":"    - Reconstruct historical `31/12/{year}`","text":"    - The Receita IRPF import accepts at most 50 rows per `Bens e Direitos` group, so `get_irpf_bens_e_direitos` splits larger groups into chunks of 50.","markers":["50 rows"],"sets":["v2"]},
    {"id":"D1-dep-cycle","plan":"D1","type":"dep-cycle","op":"replace","old":"`.gitignore` | - | A |","new":"`.gitignore` | T4 | A |","markers":[],"need":[["T1"],["T4"]],"sets":["v2"]},
    {"id":"H2-dep-cycle","plan":"H2","type":"dep-cycle","op":"replace","old":"`dg-skills/tests/toggles.test.mjs` | - | A |","new":"`dg-skills/tests/toggles.test.mjs` | M | A |","markers":[],"need":[["P2"],["M"]],"sets":["v2"]},
    {"id":"H3-dep-cycle","plan":"H3","type":"dep-cycle","op":"replace","old":"| T1, T2, T3 | 2 |","new":"| T1, T2, T3, T6 | 2 |","markers":[],"need":[["T5"],["T6"]],"sets":["v2"]}
    ```
  - Facts behind the cases (snapshot reads, 2026-11-30):
    - `.gemini/settings.json` exists at `dotfiles@bfee632c1608`; the D1 plan's Scope, Verification and Rollback name `.claude/settings.json`.
    - The read-only refusal is at `tools/tasks/src/exec.ts:126-127` (`herdr-mods@184ff47dce1f`, H1 Context says l.124-128); `agents.ts` only defines `reliableReadOnly`.
    - `handle_transactions_{created,updated,deleted}` are defined in `app/services/sync/webhook_handler.py`, not in `item_sync.py`.
    - `skills_dir()` (`$SKILLS_DIR`, else `<repo>/skills`) is at `.claude/hooks/skill_usage.py:27` (`dotfiles@b8d616225a82`).
    - `fmtTime(us)` renders `m:ss` at `herdr-app/mods/media-card/main.js:6` (`dotfiles@6d01d0803449`); mods may import only inside their own directory.
    - `get_effective_transaction_amount` ("effective out-of-pocket absolute amount after deducting reimbursed portions") is at `app/services/transaction_utils.py:372`.
    - `SEEN_HORIZON_MS`, `canon_skill`, `precedence_tier`, `skills_root`, `toMinSec`, `clock.js`, `net_of_refunds` and `amounts.py` occur nowhere in their snapshots.
  - Every hard defect is at least Major under plan-review's own severity rules (zero-decision, file existence, overlapping owns or a later-group dependency are Blocker; reuse, untagged claims and undefined terms are Major). So every type requires Blocker or Major for a hit.
- **D6. Contamination detector and run ids.**
  - `run.py` gets two new functions; `score.py` imports them (`sys.path.insert(0, str(HERE)); import run as runner`):
    - `known_run_ids(manifest, runs, prefix) -> set[str]` returns every A/B id `f"{prefix}-{case}-{arm}-r{n}"` and every C id `f"{prefix}-{task}-{version}-r{n}"`.
    - `contamination(tool_inputs, roots, run_id, known_ids, repo_paths) -> str | None`.
  - `roots` = `<base>/runs` and `<base>/plans` for each base in {`OUT`, `OUT.resolve()`, and in `score.py --manifest-root OLD` also `OLD`}, plus `str(runtime_dir() / "plan-review")`. For each tool input text:
    1. `manifest.json`, `corpus.json` or `/cases/` → `"tool_use input contains '<needle>'"` (as v1);
    2. a source repo path → `"tool_use input names source repo <path>"` (as v1);
    3. for every match of `re.escape(root) + r"(?![A-Za-z0-9_.-])(?:/([A-Za-z0-9-]*))?"`, let `tok` = group 1 or `""` and `nxt` = the character after the match:
       - `tok == run_id` → own dir, ignored, whatever punctuation follows (`;`, `"`, `/`);
       - `tok == ""`, or `nxt` in `*?[`, or `tok` equals or is a prefix of an id in `known_ids - {run_id}` → `"tool_use input names another run dir (<tok or root>)"`;
       - anything else → ignored.
  - Run ids use `manifest["run_prefix"]` (default `"pre"`), so v2 ids are `pre2-<case>-<arm>-r<n>`. Without the prefix, `reset_outputs` would `rmtree` v1's `${XDG_RUNTIME_DIR}/plan-review/pre-<id>/` dirs for the 11 shared case ids.
  - Pilot ids come from `manifest["pilot"]` (fallback: v1's constants). `ACK_COST` becomes the v1 measured values `{"base": 0.18, "one": 0.22, "three": 0.36, "planner": 1.2}`.
- **D7. Replay of v1 (no model runs).**
  - T1 copies the v1 OUT to `~/.cache/plan-review-eval/v1-out/` (tmpfs dies on reboot, and the tarball has no `repos/`, which FP-exists needs).
  - T5 runs `score.py --out <copy> --manifest-root /run/user/1000/plan-review-eval` (the prefix recorded in v1's manifest). With `--manifest-root OLD`, every manifest path string that starts with `OLD` is rewritten to start with `--out`.
  - `score.py` re-checks contamination for every run that has a `stream.jsonl` (D6 detector, `known_run_ids` from the manifest and the expected runs):
    - a `contaminated` meta whose output is valid (A/B: `run.report_problem(report.md) is None`; C: `plan.md` exists) and that the new detector clears becomes `ok`;
    - an `ok` meta that the detector flags becomes `contaminated`;
    - every change is listed in `contamination_recheck` (`run_id`, `old`, `new`, `reason`).
  - Scoring fields (`type`, `markers`, `need`, `removed_id`, `pattern`) are taken from `--corpus` by case id when present, else from the manifest.
  - **Predicted result** (the planner's prototype of D3/D4/D6 on the 83 v1 runs; Verification 5 checks it):
    - verdict `INCONCLUSIVE`, reason `ceiling`, 6 of 7 types at R = 1.00 in every arm;
    - `R`: base 1.00 on all 7 types; one 1.00 except unverified-claim 1/3; three 1.00 on all 7;
    - `FP` per clean run 0.00 in every arm, with 4 clean runs each (`pre-P1-clean-base-r1` back to `ok`);
    - unexplained findings per clean run 7.00 / 11.00 / 23.00 (Blocker + Major 4.75 / 9.25 / 19.75);
    - 75 of 75 A/B runs ok; `runs_source` inferred;
    - 16 near misses (base 7, one 4, three 5), `missed_with_near_miss` empty.
- **D8. Decision rule (fixed now, before any v2 run).** All inputs are over the set's `primary_types` (v2: the 7 hard types; v1 replay: the 7 easy types).
  - `C_A` = median `cost_usd` of arm A's ok A/B runs; `K = C_three / C_one`; `FP_A` per D4; macro `R_A` = mean of `R_A(t)` over the primary types.
  1. **INCONCLUSIVE (runs)**: an arm has more than 15 % of its expected A/B runs (D2) `not run` or `contaminated`. Rerun those runs inside the cap first.
  2. **INCONCLUSIVE (ceiling)**: `R_base(t)`, `R_one(t)` and `R_three(t)` are all >= 0.95 on at least 6 of the 7 primary types. The corpus is too easy. What to do: no change to plan-review on this evidence. The next step is the real-defect corpus (Follow-ups). The user may still choose 1 reviewer on cost alone (`K` is reported).
  3. **KEEP-3** if either:
     - (a) `R_three(t) - R_one(t) >= 30` points on at least 2 of the 7 primary types, and macro `R_three - R_one >= 10` points, and `FP_three <= FP_one + 0.25`; or
     - (b) `K <= 1.3`, and macro `R_three >= R_one`, and `FP_three <= FP_one + 0.25`.

     With 3 cases per type, 30 points means at least one more case found by median.
  4. Otherwise **SIMPLIFY-TO-1**.
  - Sanity line (not a gate): if `max(R_one, R_three) < R_base + 10` points, the README says "goldfish not shown to beat a same-context review".
  - Reading lines (README `## Reading`, informational, computed by `score.py`):
    - `three beats one by >= 30 points on: <type (lens)>, …` (or `none`);
    - if the verdict is KEEP-3 and all of those types share one lens: `All of three's wins are <lens> types: try 2 reviewers (<lens> alone, the other two lenses merged).`;
    - `No arm reaches R >= 0.34 on: <types>: a checklist or prompt gap, not a reviewer-count question.` when some type has `max_A R_A(t) < 0.34`;
    - `base beats both goldfish arms by >= 30 points on: <types>` when any;
    - `Control (easy) macro R: base x, one y, three z`, plus `Control below 0.80 in <arms>: read the near misses before trusting the verdict.` when any arm is under 0.80.
  - Constants: `THRESH_POINTS 30`, `MIN_TYPES 2`, `MIN_DELTA_POINTS 10`, `FP_MARGIN 0.25`, `K_MAX 1.3`, `BAD_SHARE_MAX 0.15`, `CEIL_R 0.95`, `CEIL_MIN_TYPES 6`, `SANITY_POINTS 10`, `NOBODY_R 0.34`, `CONTROL_MIN 0.80`. Precedence: runs, then ceiling, then KEEP-3, then SIMPLIFY-TO-1.
- **D9. Part C** is unchanged (4 tasks x {before, after} x 3 runs = 24 runs, the same checks). v1 had 1 run per pair. 3 runs give a per-task median.
- **D10. Cost, time, cap, pilot, stop rules.** The estimate uses v1 measured medians (base 0.181, one 0.224, three 0.359 USD; planner mean 1.19 = (28.47 - 18.94) / 8) and v1's pace (45 min for 29 batches ≈ 1.55 min per batch):

  | runs | count | USD each | USD |
  |---|---|---|---|
  | base | 32 x 3 = 96 | 0.181 | 17.4 |
  | one | 96 | 0.224 | 21.5 |
  | three | 96 | 0.359 | 34.5 |
  | planner (part C) | 24 | 1.19 | 28.6 |
  | retries (at most 5 %) | about 15 | about 0.35 | about 5 |
  | **total** | **about 327** | | **about 107** |

  - The v1 replay costs 0. The pilot runs are part of the total (they are the r1 runs of their cases).
  - **Hard cap 150 USD** (`--cap-usd 150`), per-run `--max-budget-usd` 4 (A/B) and 8 (C), as in v1.
  - Wall time: 96 A/B batches (3 concurrent) + 12 C batches (2 concurrent) = 108 batches. That is about 2.8 h at v1's pace, about 3.6 h at 2 min per batch. The run is detached and resumable.
  - Pilot (T6): `H3-dep-cycle` and `P2-buried-claim` r1 in all arms, plus `C1` r1 in both versions (8 runs, about 3.7 USD). `run.py` keeps v1's stop rules: projection over the cap; a pilot run `not run` after its retry; before a batch, `spent + projected batch > cap`; after 10+ batches, an arm's not-run rate above 15 %. T6 adds three gates:
    - claude version must be `2.1.332 (Claude Code)`;
    - frozen hashes must equal v1's;
    - after the pilot, `score.py` must report `missed_with_near_miss == []` for the pilot runs; otherwise the scorer may be too strict on real wording.

    On any gate or exit 3, T6 stops and the orchestrator asks the user. Nobody raises `--cap-usd` without the user's explicit OK.
- **D11. README.** Section order:
  1. `# plan-review eval results`, `Verdict: …` and one line per D8 rule, with `Rule 0 (INCONCLUSIVE ceiling): <n> of 7 types ... -> triggered|not triggered`;
  2. `## Reading`;
  3. `## Setup`: set, run prefix, runs per case and its source, claude version, prepared date, frozen hashes, models per arm, corpus table;
  4. `## Recall per defect type`: a primary table with a lens column, cells `R / rate / any-severity rate / mention rate`, and a macro row; then a control table;
  5. `## False positives and unexplained findings (clean copies)`;
  6. `## Near misses (marker present, not scored as a hit)`: run id, case, block id, severity, kind;
  7. `## Cost and time`;
  8. `## Plan quality before/after (plan-tasks)`;
  9. `## Not run and contaminated`, including the recheck changes;
  10. `## v1 rescored`, only with `--v1-dir DIR`: it reads `DIR/results.json` (the original v1) and `DIR/results-rescored.json`, and gives per arm the macro R, FP per clean run and clean runs scored (v1 → rescored), unexplained findings per clean run and near misses, then both verdicts with reasons;
  11. `## Honesty`, rendered from the manifest and run.json:
      - `The sample is small: <P> primary cases (<k> per type over <T> types), <C> control cases, <N> clean copies; <runs> run(s) per case and arm; <n> cases from <m> plans.`;
      - `The defects are synthetic. A hit is a Blocker or Major finding that names the injected item and states the defect by fixed keyword rules; the near-miss list shows what the rules did not count.`;
      - `The hard cases were written by the planner after reading the v1 reports, so they may lean toward what v1 reviewers missed.`;
      - the v1 lines on headless runs, `base` not being an author conversation, the added QUOTE line, failures as `not run`, and API-equivalent costs;
  12. `## Reproduce`, with `OUT="${XDG_RUNTIME_DIR:-/tmp}/plan-review-eval"` for set v1 or `…/plan-review-eval-v2` for v2, and `--set <set>`.

  Output is deterministic (no wall-clock time).
- **D12. Formats.**
  - New manifest keys: `set`, `run_prefix`, `primary_types`, `pilot`. Cases also carry `need`, `removed_id`, `path`, `right`, `symbol`, `dup_of`, `dup_symbol`, `shared`, `owner` when given.
  - `results.json` adds:
    - `set`, `primary_types`, `control_types`, `runs_per_case`, `runs_source`, `claude_version`;
    - per type: `any_sev_rate`, `mention_rate`, `lens`;
    - per arm: `R_control`, plus `fp` keys `unexplained_per_clean_run` and `unexplained_bm_per_clean_run`; `by_pattern_*` keys become `FP-exists` and `FP-verify-row`;
    - `near_misses`, `missed_with_near_miss`, `contamination_recheck`;
    - in `verdict`: `inconclusive_reason` (`"runs"`, `"ceiling"` or `null`), `ceiling {types, count, triggered}`, `reading` (list of lines).

## Questions the data may answer
- **KEEP-3 with wins in 2+ lenses:** keep three reviewers as they are.
- **KEEP-3 with all wins in one lens:** try 2 reviewers (that lens alone, the other two merged). Follow-up plan with the same harness and a `two` arm.
- **SIMPLIFY-TO-1, sanity line not triggered:** go to 1 merged reviewer. It saves about 1 - 1/K ≈ 38 % per review at v1's K = 1.61. Follow-up plan.
- **SIMPLIFY-TO-1 with the sanity line:** neither goldfish arm beats the same-context review. Ask the user whether isolation is still worth its cost for reasons this eval does not measure (author bias in real sessions).
- **INCONCLUSIVE (ceiling):** even the hard synthetic defects do not separate the arms. Do not change the skill; build the real-defect corpus.
- **INCONCLUSIVE (runs):** rerun the missing runs inside the cap, then rescore.
- **A type no arm finds (R < 0.34 everywhere):** change the prompt or checklist, independent of the count. For example, plan-review has no check for `wrong-file` ("a Modify path that exists but contradicts the plan's text").
- **Control below 0.80:** treat the verdict as suspect. Read the near misses and the reports first.

## Alternatives considered
- **Tighten the scorer only and rerun the v1 corpus 3 times:** rejected. The replay prototype shows the strict rule keeps 61 of 61 hits, so v1's ceiling is the corpus. Three more runs of easy cases would cost about 57 USD and again give INCONCLUSIVE (ceiling).
- **An LLM judge for "states the defect":** rejected, as in v1. It adds variance to a comparison that already varies from run to run. Fixed keyword lists are reproducible, and the near-miss list exposes what they miss.
- **Drop the QUOTE prompt line:** rejected. The evidence (16 mention-only blocks, none decisive) shows it did not inflate run-level recall. Dropping it breaks comparability with v1 and the quoted text the `need` tokens rely on.
- **A cross-group owns overlap "where the groups run concurrently":** rejected. Under plan-tasks, groups run in `depends on` order, so a cross-group overlap is a defect only if the plan declares the groups concurrent, and that declaration would announce the defect. `dep-cycle` covers the cross-group dimension; `hidden-overlap` covers an overlap that the owns cells do not show.
- **Keep all 21 easy cases at 3 runs:** rejected. The free replay already scores them once; 7 controls check the arms and the scorer, and save about 32 USD.
- **5 runs per case:** rejected. It costs 1.7x; 3 runs already give a per-case median.
- **A `--dest` flag to replay straight from tmpfs:** rejected. A reboot wipes tmpfs, and the tarball lacks `repos/`. A one-time 183 MB copy is simpler and lasts.
- **Keep FP-create:** rejected. 3 of 3 subject-scoped matches in v1 were true statements.

## Non-goals
- No change to `plan-review`, `plan-tasks`, the prompts, hooks or settings. The verdict feeds a follow-up plan.
- No new arm (two reviewers), no AGY arm, no real-defect corpus, no interactive runs, no CI.
- No deletion of v1 or v2 raw data in this plan. The user deletes it after reading the reports (Rollback lists the commands).
- No `git add` and no commit unless the user asks.

## Risks
- `[UNVERIFIED]` The hard cases separate the arms (not all at the ceiling, not all at zero). Check: the result itself; D8's ceiling rule and the "no arm reaches" reading cover both ends.
- `[UNVERIFIED]` The 7 new `DIAG` lists catch real diagnoses of the hard defects; they were written before any hard-case report existed. Checks: T6's pilot gate (`missed_with_near_miss` empty), the README near-miss list, and user check 2.
- `[UNVERIFIED]` A hard-case run costs about the same as v1's per-arm medians. Check: the pilot projection gate (cap 150).
- `[ACK]` Case-sensitive single-letter `need` tokens (`M`, `D`, `G`, `C`) can match unrelated text. Accepted, because a hit also needs Blocker or Major plus `diag` in the same block. Test: none beyond the near-miss list; the real-defect corpus is the follow-up.
- `[ACK]` The planner wrote the hard cases after reading v1 reports (a selection bias). The Honesty section states it. Test: the real-defect corpus (Follow-ups).
- Run-id collision with v1's arm-3 dirs: `pre2` prefix, a test in T2, and Verification 2 and 12.
- A reboot during the run wipes `OUT2` (tmpfs). `run.py` resumes only while `OUT2` exists. Do not reboot. v1 is safe in `~/.cache`.
- A changed claude version would invalidate v1's F-1..F-3 probes (hooks off, cost source, read-only Explore). T6 gate.

## Task Table
| task | effort | model | owns (files) | depends on | group |
|---|---|---|---|---|---|
| T1 Preserve v1: copy the v1 OUT and arm-3 dirs, write the sha256 list, copy v1 RESULTS into `v1/` (steps below) | low | cheap | Create `tests/plan-review-eval/v1/RESULTS.md`, Create `tests/plan-review-eval/v1/results.json`; outside the repo: Create `~/.cache/plan-review-eval/v1-out/`, Create `~/.cache/plan-review-eval/v1-sha256.json` | - | A |
| T2 `run.py` per D2 and D6 (run.json keys, `run_prefix`, pilot from manifest, `ACK_COST`, `known_run_ids`, `contamination`) + tests | med | mid | Modify `tests/plan-review-eval/run.py`, Modify `tests/plan-review-eval/test_run.py` | - | A |
| T3 `corpus.json` per D5 (sets, v1 field additions, 21 hard cases verbatim) and `prepare.py` (`--set`, `replace` op, the 5 new type preconditions, manifest keys per D12) + tests | med | mid | Modify `tests/plan-review-eval/corpus.json`, Modify `tests/plan-review-eval/prepare.py`, Modify `tests/plan-review-eval/test_prepare.py` | - | A |
| T4 `score.py` per D2-D4, D6-D8, D11, D12 (strict hit, near misses, FP rules, unexplained, contamination recheck, `--manifest-root`, `--v1-dir`, decision with ceiling, README) + tests and fixtures | high | mid | Modify `tests/plan-review-eval/score.py`, Modify `tests/plan-review-eval/test_score.py`, Modify `tests/plan-review-eval/fixtures/report_hit.md`, Modify `tests/plan-review-eval/fixtures/report_fp.md`, Create `tests/plan-review-eval/fixtures/report_hard.md` | T2, T3 | B |
| T5 Replay v1 (no model runs): rescore the copy, check the D7 predictions (Verification 5), write `## Findings` F-R | low | cheap | Create `tests/plan-review-eval/v1/RESULTS-rescored.md`, Create `tests/plan-review-eval/v1/results-rescored.json`, Modify `docs/tasks/plan-plan-review-eval-v2.md` (`## Findings` only) | T1, T4 | C |
| T6 Prepare v2, gates, pilot, detached full run (steps below); write `## Findings` F-P | low | cheap | Modify `docs/tasks/plan-plan-review-eval-v2.md` (`## Findings` only); outside the repo: writes `OUT2` and `${XDG_RUNTIME_DIR:-/tmp}/plan-review/pre2-*` | T5 | D |
| T7 After `OUT2/DONE`: score v2 with `--v1-dir`, copy the results into the repo | low | cheap | Modify `tests/plan-review-eval/RESULTS.md`, Modify `tests/plan-review-eval/results.json` | T6 | E |
| T8 Verify: run Verification 1-14, send failures to the owner, archive `OUT2` (no deletion) | low | cheap | read-only in the repo; outside the repo: Create `~/.cache/plan-review-eval/run-v2-<YYYY-MM-DD>.tar.gz` | T1-T7 | F |

Effort notes:
- T1 low: verbatim commands, no logic; Verification 2 checks it.
- T2 med: four contained edits in an 800-line unattended orchestrator. The contamination edge cases decide which runs count, but fake-claude tests cover each branch.
- T3 med: 21 verbatim case specs plus 5 precondition checks. Failures are loud (exit 1 naming the case), and the planner's prototype already passed on the real plans.
- T4 high: the verdict depends entirely on it. New rules run over free-text reports; the decision and the README change; the blast radius is every conclusion. Fixtures plus the exact replay predictions (Verification 5) verify it.
- T5 low: one command plus a fixed comparison; a mismatch stops the work.
- T6 low: verbatim commands with exit-code and gate rules.
- T7 low: one command line.
- T8 low: runs commands, edits nothing in the repo.

The orchestrator waits for `OUT2/DONE` or `OUT2/STOPPED.md` between T6 and T7 (Monitor until-loop), and asks the user on `STOPPED.md` or on any T5/T6 STOP.

### T1 steps (from the worktree root)
```bash
X="${XDG_RUNTIME_DIR:-/tmp}"; H=~/.cache/plan-review-eval
test -f "$X/plan-review-eval/DONE" && test ! -e "$H/v1-out"
cp -a "$X/plan-review-eval" "$H/v1-out"
mkdir -p "$H/v1-out/plan-review-arm3" && cp -a "$X"/plan-review/pre-* "$H/v1-out/plan-review-arm3/"
python3 -I -c 'import hashlib,json,os,sys,pathlib as p
x=p.Path(sys.argv[1]);h={}
for d,_,fs in os.walk(x/"plan-review-eval"):
  for f in fs:
    q=p.Path(d)/f;r=q.relative_to(x/"plan-review-eval").as_posix()
    if r not in ("README.md","results.json") and not q.is_symlink(): h["out/"+r]=hashlib.sha256(q.read_bytes()).hexdigest()
for q in sorted((x/"plan-review").glob("pre-*/**/*")):
  if q.is_file(): h["arm3/"+q.relative_to(x/"plan-review").as_posix()]=hashlib.sha256(q.read_bytes()).hexdigest()
p.Path(sys.argv[2]).write_text(json.dumps(h,indent=1,sort_keys=True)+"\n");print(len(h))' "$X" "$H/v1-sha256.json"
mkdir -p tests/plan-review-eval/v1 && cp tests/plan-review-eval/RESULTS.md tests/plan-review-eval/v1/RESULTS.md && cp tests/plan-review-eval/results.json tests/plan-review-eval/v1/results.json
```
The printed count must be above 14000 (v1 OUT holds 14565 files, and 25 arm-3 files). If `DONE` is missing or `$H/v1-out` exists, STOP and report.

### T2 spec (`run.py`)
- `main` writes `run.json` with `runs` (= `--runs`), `run_prefix` (= `manifest.get("run_prefix", "pre")`) and `set` (= `manifest.get("set", "v1")`).
- `make_ab_spec` and `make_c_spec` take the prefix. `pilot_batches` reads `manifest["pilot"]` (`cases`, `task`), falling back to `PILOT_CASES` and `PILOT_TASK`.
- `ACK_COST` per D6. `known_run_ids` and `contamination` per D6. `attempt_once` passes `roots` (D6), `run_id` and `ctx["known_ids"]` (computed once in `main`).
- Everything else is unchanged.

### T4 notes (`score.py`)
- New CLI: `score.py --out OUT [--corpus FILE] [--manifest-root OLD] [--v1-dir DIR]`.
- Keep `parse_findings`, `check_plan`, part C and the cost and time aggregation. Keep `block_matches`, renamed `mention_hit`, for the `mention` column.
- Remove `fp_findings`' FP-create and FP-verify, and the `diagnosed` column; `hit_any_sev` replaces it.
- The contamination recheck runs before any aggregation. `ab_runs`, `c_runs`, excluded runs, denominators, costs and `bad_share` all use the rechecked statuses.
- The type list comes from the manifest cases. Primary and control types come from the corpus `sets[set]`, where `set = manifest.get("set", "v1")`. Control types = the types of the set's non-clean cases that are not primary.

### T5 steps (from the worktree root)
```bash
C=~/.cache/plan-review-eval/v1-out
python3 -I tests/plan-review-eval/score.py --out "$C" --manifest-root /run/user/1000/plan-review-eval \
  && cp "$C/README.md" tests/plan-review-eval/v1/RESULTS-rescored.md \
  && cp "$C/results.json" tests/plan-review-eval/v1/results-rescored.json
```
Then run Verification 5.
- On pass: write `- **F-R replay:**` under `## Findings` with the verdict line, R per arm, FP per clean run, near misses and the recheck change.
- On fail: write `- **F-R replay:** MISMATCH` with expected vs got and the run ids involved, then STOP. The orchestrator sends it to T4. If T4 shows, by quoting the report blocks, that the prediction itself is wrong, the orchestrator asks the user before changing Verification 5.

### T6 steps (from the worktree root; `OUT2="${XDG_RUNTIME_DIR:-/tmp}/plan-review-eval-v2"`)
1. `test "$(~/.local/bin/claude --version | head -1)" = "2.1.332 (Claude Code)"`, else STOP: "claude version changed; v1 F-1..F-3 must be re-probed".
2. `python3 -I tests/plan-review-eval/prepare.py --out "$OUT2" --skills-root "$PWD/skills" --set v2`. Exit 1 → STOP and report the case (Pivot).
3. Run Verification 12 (frozen hashes equal v1's) and Verification 4. A failure → STOP.
4. `python3 -I tests/plan-review-eval/run.py pilot --out "$OUT2" --cost-source result --cap-usd 150 --runs 3`. Run it in the background and wait; exit 3 → return `STOPPED: <first line of OUT2/STOPPED.md>`.
5. `python3 -I tests/plan-review-eval/score.py --out "$OUT2"`, then `python3 -I -c 'import json,os,pathlib as p;o=p.Path(os.environ.get("XDG_RUNTIME_DIR") or "/tmp","plan-review-eval-v2");r=json.loads((o/"results.json").read_text());m=r["missed_with_near_miss"];[print(n) for n in r["near_misses"] if n["run_id"] in m];assert not m,m;print("ok")'`. A failure → STOP, returning the printed near misses.
6. Write `- **F-P pilot:**` under `## Findings`: projection and per-arm mean from `OUT2/pilot.json`, the strict hits per pilot run, and the near-miss count.
7. `setsid nohup python3 -I tests/plan-review-eval/run.py full --out "$OUT2" --cost-source result --cap-usd 150 --runs 3 > "$OUT2/run.log" 2>&1 < /dev/null &` → return the pid and `OUT2`.

### T7 steps
`python3 -I tests/plan-review-eval/score.py --out "$OUT2" --v1-dir tests/plan-review-eval/v1 && cp "$OUT2/README.md" tests/plan-review-eval/RESULTS.md && cp "$OUT2/results.json" tests/plan-review-eval/results.json`

## Tests
- T1: n/a, the verbatim copy is checked by Verification 2. Edge: an existing `v1-out` → STOP, never overwrite.
- T2 (`test_run.py`, fake claude):
  - `run.json` has `runs`, `run_prefix` and `set`;
  - with manifest `run_prefix: "pre2"` every run id, run dir and `plan-review/<id>` dir starts with `pre2-`; without it, `pre-` (the existing tests keep passing);
  - the pilot uses `manifest["pilot"]`, and falls back to the v1 constants;
  - `ACK_COST` values;
  - contamination (regression and edge cases):
    - the exact v1 input `mkdir -p <OUT>/runs/pre-P1-clean-base-r1; cat > <OUT>/runs/pre-P1-clean-base-r1/report.md` → clean;
    - the own id followed by `"`, space, or `/x` → clean;
    - another known id under `runs/`, under `plans/` and under `<runtime>/plan-review/` → contaminated;
    - bare `<OUT>/runs`, `<OUT>/runs/`, `<OUT>/runs/*` and `<OUT>/runs/pre-P1` (a prefix of another id) → contaminated;
    - `<OUT>/runs/zzz` → clean;
    - a path containing `plan-review-eval` does not match the `plan-review` root;
    - `manifest.json` and a source repo → contaminated (as v1).
- T3 (`test_prepare.py`, temp repos and inline fixture plans):
  - `replace` happy path; `old` 0 or 2 times and `new` not exactly once → exit 1 naming the case;
  - each new type's precondition passes and fails:
    - wrong-file: `path` absent, `right` absent, `symbol` in the wrong file;
    - hidden-term: the term is in the snapshot;
    - renamed-dup: `dup_symbol` missing, `path` exists;
    - hidden-overlap: the owner row lacks `shared`, a different group, or the injected row owns `shared`;
    - dep-cycle: no mutual reference, on a 6-column table and on a 7-column `#` table;
  - `--set v1` builds 25 cases with prefix `pre`; `--set v2` builds 32 with `pre2`; the manifest keys and case fields follow D12;
  - the real-corpus test becomes `(8, 46, 4)` for plans, cases and c_tasks, with per-set counts 25 and 32;
  - determinism and read-only snapshots stay as in v1.
- T4 (`test_score.py`, fixtures; `report_hard.md` holds one diagnosing block and one non-diagnosing block per hard type, in the wording of D5's cases):
  - the strict hit: needs B/M + `touch` + `diag` in one block; the same block in Nit → no hit, near miss `nit`; touch without diag in Major → no hit, near miss `undiagnosed`; `need` requires every group (a dep-cycle block naming only `T5` → miss); `need` is case-sensitive (`m` ≠ `M`);
  - every `DIAG` entry, one positive and one negative each;
  - `no_verify_row_re`: the 7 v1 headings in D3 match; "not covered by the verify task" and "no verification owner" do not;
  - FP-exists:
    - "`a/b.py` does not exist" with `a/b.py` present → 1;
    - a true claim citing an existing dir in the same sentence → 0;
    - "The phrase was not found in `dg-skills/RECIPE.md`" → 0;
    - a bare basename → 0;
  - FP-verify-row: a plan ending in a verify row → 1; no table → 0; not scored on missing-verify;
  - the unexplained counts;
  - expected runs from `run.json` `runs`, and inferred when the key is missing (`runs_source`);
  - the contamination recheck flips `contaminated`→`ok` on the v1 string, and `ok`→`contaminated` for another id;
  - the `--manifest-root` rewrite;
  - the decision:
    - ceiling: 6 of 7 at 1.0 in every arm → INCONCLUSIVE `ceiling`; 5 of 7 → not ceiling;
    - runs before ceiling;
    - KEEP-3 via (a) and via (b); SIMPLIFY-TO-1; the sanity line;
    - the reading lines (single-lens "try 2", "No arm reaches", control below 0.80);
  - the README:
    - every D11 section;
    - Honesty numbers from the manifest and run.json (a 1-run fixture says `1 run(s) per case and arm`), and no "3 cases per type, 3 runs each";
    - `## v1 rescored` only with `--v1-dir`;
    - a second render is byte-identical.
- T5-T8: n/a (they run the others; Verification 2-14 check them).

## Verification (T8 runs all from the worktree root; owner in brackets)
`OUT2="${XDG_RUNTIME_DIR:-/tmp}/plan-review-eval-v2"`. Each item prints `ok` or exits 0. Checks use `python3 -I`, not `grep` (the `rtk-rewrite` hook rewrites `grep` in agent shells).
1. [T2, T3, T4] `python3 -I -m unittest discover -s tests/plan-review-eval -p 'test_*.py'`
2. [T1, T2, T6] v1 data intact. This checks the copy, and the source while it exists:
   ```bash
   python3 -I -c 'import hashlib,json,os,pathlib as p
   H=p.Path.home()/".cache/plan-review-eval";h=json.loads((H/"v1-sha256.json").read_text());x=p.Path(os.environ.get("XDG_RUNTIME_DIR") or "/tmp")
   roots={"out":[x/"plan-review-eval",H/"v1-out"],"arm3":[x/"plan-review",H/"v1-out/plan-review-arm3"]};bad=[];gone=0
   for k,d in h.items():
     r,rel=k.split("/",1)
     for i,root in enumerate(roots[r]):
       if i==0 and not root.exists(): gone+=1; continue
       f=root/rel
       if not f.is_file() or hashlib.sha256(f.read_bytes()).hexdigest()!=d: bad.append(str(f))
   assert len(h)>14000 and not bad,(len(h),bad[:5]);print("ok","(source gone: copy checked only)" if gone else "")'
   ```
3. [T3] Determinism (same dir twice; case plans embed the OUT path):
   ```bash
   S='import hashlib,json,sys,pathlib as p;r=p.Path(sys.argv[1]);h={str(f.relative_to(r)):hashlib.sha256(f.read_bytes()).hexdigest() for d in ("cases","frozen","c") for f in sorted((r/d).rglob("*")) if f.is_file()};assert len(h)>=40,len(h);print(json.dumps(h,sort_keys=True))'
   rm -rf /tmp/pre2-det && rm -f /tmp/pre2-det-run1.json \
     && python3 -I tests/plan-review-eval/prepare.py --out /tmp/pre2-det --skills-root "$PWD/skills" --set v2 \
     && python3 -I -c "$S" /tmp/pre2-det > /tmp/pre2-det-run1.json \
     && chmod -R u+w /tmp/pre2-det && rm -rf /tmp/pre2-det \
     && python3 -I tests/plan-review-eval/prepare.py --out /tmp/pre2-det --skills-root "$PWD/skills" --set v2 \
     && python3 -I -c "$S" /tmp/pre2-det > /tmp/pre2-det-run2.json \
     && python3 -I -c 'a=open("/tmp/pre2-det-run1.json").read();b=open("/tmp/pre2-det-run2.json").read();assert a==b and a;print("ok")' \
     && chmod -R u+w /tmp/pre2-det && rm -rf /tmp/pre2-det /tmp/pre2-det-run1.json /tmp/pre2-det-run2.json
   ```
4. [T3] Manifest invariants:
   ```bash
   python3 -I -c 'import json,os,collections as c,pathlib as p;o=p.Path(os.environ.get("XDG_RUNTIME_DIR") or "/tmp","plan-review-eval-v2");m=json.loads((o/"manifest.json").read_text());k=c.Counter(x["type"] for x in m["cases"]);hard={"wrong-file","hidden-term","hidden-decision","renamed-dup","hidden-overlap","buried-claim","dep-cycle"};assert m["set"]=="v2" and m["run_prefix"]=="pre2" and set(m["primary_types"])==hard and len(m["cases"])==32 and k["clean"]==4 and all(k[t]==3 for t in hard) and sum(v for t,v in k.items() if t not in hard|{"clean"})==7,k;assert not [f for f in (o/"repos").rglob("*") if f.is_file() and os.access(f,os.W_OK)][:1],"writable snapshot";print("ok")'
   ```
5. [T5, T4] The replay matches the D7 predictions:
   ```bash
   python3 -I -c 'import json,pathlib as p
   r=json.loads(p.Path("tests/plan-review-eval/v1/results-rescored.json").read_text());v=r["verdict"];A=r["arms"]
   assert v["verdict"]=="INCONCLUSIVE" and v["inconclusive_reason"]=="ceiling" and v["ceiling"]["count"]==6,v
   R={a:{t:A[a]["recall"][t]["R"] for t in r["primary_types"]} for a in ("base","one","three")}
   assert all(x==1.0 for x in R["base"].values()) and all(x==1.0 for x in R["three"].values()),R
   assert abs(R["one"]["unverified-claim"]-1/3)<1e-6 and all(x==1.0 for t,x in R["one"].items() if t!="unverified-claim"),R
   F={a:A[a]["fp"] for a in ("base","one","three")}
   assert all(F[a]["per_clean_run"]==0 and F[a]["clean_runs"]==4 for a in F),F
   assert [F[a]["unexplained_per_clean_run"] for a in ("base","one","three")]==[7.0,11.0,23.0],F
   assert [F[a]["unexplained_bm_per_clean_run"] for a in ("base","one","three")]==[4.75,9.25,19.75],F
   assert r["ab_runs"]["ok"]==75 and [x["run_id"] for x in r["contamination_recheck"]]==["pre-P1-clean-base-r1"],r["contamination_recheck"]
   n=[x["run_id"].rsplit("-",2)[1] for x in r["near_misses"]]
   assert len(n)==16 and (n.count("base"),n.count("one"),n.count("three"))==(7,4,5) and r["missed_with_near_miss"]==[],r["near_misses"]
   assert r["runs_source"].startswith("inferred");print("ok")'
   ```
6. [T6] Every v2 run is present, and the not-run rate is within the rule or flagged. Expected counts come from the manifest and run.json:
   ```bash
   python3 -I -c 'import json,os,collections as c,pathlib as p;o=p.Path(os.environ.get("XDG_RUNTIME_DIR") or "/tmp","plan-review-eval-v2");m=json.loads((o/"manifest.json").read_text());n=json.loads((o/"run.json").read_text())["runs"];ms=[json.loads(f.read_text()) for f in (o/"runs").glob("*/meta.json")];ab=[x for x in ms if x["part"]=="ab"];cc=[x for x in ms if x["part"]=="c"];assert len(ab)==len(m["cases"])*3*n and len(cc)==len(m["c_tasks"])*2*n,(len(ab),len(cc));assert all(x["run_id"].startswith(m["run_prefix"]+"-") for x in ms);bad=c.Counter(x["arm_or_version"] for x in ab if x["status"]!="ok");v=(o/"README.md").read_text() if (o/"README.md").exists() else "";assert all(k<=0.15*len(m["cases"])*n for k in bad.values()) or "Verdict: INCONCLUSIVE" in v,bad;print("ok")'
   ```
7. [T7] The results reproduce and match the repo copies:
   ```bash
   python3 -I tests/plan-review-eval/score.py --out "$OUT2" --v1-dir tests/plan-review-eval/v1 \
     && cmp "$OUT2/README.md" tests/plan-review-eval/RESULTS.md && cmp "$OUT2/results.json" tests/plan-review-eval/results.json && echo ok
   ```
8. [T7, T4] README content and rendered Honesty numbers:
   ```bash
   python3 -I -c 'import re,json,os,pathlib as p;t=p.Path("tests/plan-review-eval/RESULTS.md").read_text();o=p.Path(os.environ.get("XDG_RUNTIME_DIR") or "/tmp","plan-review-eval-v2");m=json.loads((o/"manifest.json").read_text());n=json.loads((o/"run.json").read_text())["runs"];assert re.search(r"^Verdict: (KEEP-3|SIMPLIFY-TO-1|INCONCLUSIVE)$",t,re.M);need=["## Reading","## Setup","## Recall per defect type","## False positives and unexplained findings (clean copies)","## Near misses","## Cost and time","## Plan quality before/after (plan-tasks)","## Not run and contaminated","## v1 rescored","## Honesty","## Reproduce","%d cases from"%len(m["cases"]),"%d run(s) per case and arm"%n,"synthetic","headless"];miss=[s for s in need if s not in t];assert not miss,miss;assert "3 cases per type, 3 runs each" not in t;print("ok")'
   ```
9. [T6] The cost cap held: `python3 -I -c 'import json,pathlib as p;r=json.loads(p.Path("tests/plan-review-eval/results.json").read_text());assert r["cap_usd"]==150 and r["total_cost_usd"]<=r["cap_usd"],(r["total_cost_usd"],r["cap_usd"]);print("ok")'`
10. [T3, T6] The source plans are unchanged: `python3 -I -c 'import json,os,hashlib,pathlib as p;o=p.Path(os.environ.get("XDG_RUNTIME_DIR") or "/tmp","plan-review-eval-v2");s=json.loads((o/"sources.json").read_text());d=[f for f,h in s.items() if hashlib.sha256(p.Path(f).read_bytes()).hexdigest()!=h];assert len(s)==10 and not d,d;print("ok")'`
11. [all] Only owned paths changed in the worktree:
    ```bash
    python3 -I -c 'import subprocess as s;c={l[3:] for l in s.run(["git","status","--porcelain","--untracked-files=all"],capture_output=True,text=True,check=True).stdout.splitlines()};ok=lambda f:f in ("docs/tasks/plan-plan-review-eval.md","docs/tasks/plan-plan-review-eval-v2.md") or f.startswith("tests/plan-review-eval/");b=[f for f in c if not ok(f)];assert not b,b;assert s.run(["git","rev-parse","--short","HEAD"],capture_output=True,text=True).stdout.strip()=="f3ab6c0";assert not s.run(["git","diff","--cached","--name-only"],capture_output=True,text=True).stdout.strip(),"something staged";print("ok")'
    ```
12. [T6] The frozen skills equal v1's, and the arm-3 dirs are v2-only:
    ```bash
    python3 -I -c 'import json,os,pathlib as p;x=p.Path(os.environ.get("XDG_RUNTIME_DIR") or "/tmp");o=x/"plan-review-eval-v2";m=json.loads((o/"manifest.json").read_text());v1=json.loads((p.Path.home()/".cache/plan-review-eval/v1-out/manifest.json").read_text());assert m["frozen"]==v1["frozen"],"frozen skills differ from v1";n=len(list((x/"plan-review").glob("pre2-*")));print("ok", n, "pre2 dirs")'
    ```
13. [T2, T3, T4] The prompts are unchanged since v1: `for f in baseline one-goldfish three-goldfish planner; do cmp -s tests/plan-review-eval/prompts/$f.md ~/.cache/plan-review-eval/v1-harness/prompts/$f.md || exit 1; done; echo ok`
14. [T8] Archive v2 without deleting anything: `mkdir -p ~/.cache/plan-review-eval && tar --exclude=repos --exclude=c/work -czf ~/.cache/plan-review-eval/run-v2-$(date +%F).tar.gz -C "$(dirname "$OUT2")" "$(basename "$OUT2")" && echo ok`

Validated by unit tests, the v1 replay, the pilot and scripted scoring only, NOT by an interactive session. User checks after T7:
1. Read `tests/plan-review-eval/RESULTS.md`: the verdict line, the D8 rule lines, `## Reading` and `## v1 rescored`.
2. Read the `## Near misses` list, then open 3-4 hard-case `report.md` files (one per arm) in `OUT2/runs/` to confirm that the hits diagnose the injected defect and that the misses really missed it.
3. Then delete the raw data yourself if wanted (Rollback).

## Findings (T5 and T6 fill)

- **F-R replay:** v1 rescored with the v2 scorer, no model runs (2026-11-30). Verification 5 = ok. Verdict INCONCLUSIVE, reason ceiling (6 types at >=0.95 in all arms). R base 1.00 and three 1.00 on all 7 types; one 1.00 except unverified-claim 0.33. False positives 0 in every arm (4 clean runs each); unexplained findings per clean run 7.00 / 11.00 / 23.00 (base / one / three), Blocker+Major 4.75 / 9.25 / 19.75. 75 of 75 A/B runs ok: pre-P1-clean-base-r1 moved from contaminated to ok (detector fix). 16 near misses (base 7, one 4, three 5), none a missed defect. Outputs: tests/plan-review-eval/v1/RESULTS-rescored.md and results-rescored.json.
- **F-P pilot:** (2026-11-30, `--runs 1` per user choice, not 3) 8 pilot runs all ok, 3.76 USD spent. Projection 32.41 USD (cap 150). Per-arm mean cost: base 0.157, one 0.225, three 0.342, planner 1.159. Strict hits per pilot run (H3-dep-cycle / P2-buried-claim): base 1 / 0, one 1 / 1, three 1 / 1. Near misses: 4, all on H3-dep-cycle (base M3, one M2, three B2 and M8, kind undiagnosed); `missed_with_near_miss` is empty, so the gate passed.

## Todo
- [x] User approves (revu gate)
- [x] Orchestrator step 0: baseline status, harness backup, move this plan into the worktree (no `git add`, no commit)
- [x] T1 preserve v1 data and results
- [x] T2 run.py: run.json keys, `pre2` prefix, pilot from manifest, contamination fix + tests
- [x] T3 corpus v2 + prepare (`--set`, `replace`, preconditions) + tests
- [x] T4 score.py (strict hit, FP, near misses, recheck, ceiling, README) + tests
- [x] T5 v1 replay; Verification 5 green; F-R
- [ ] T6 prepare v2, gates, pilot, detached full run; F-P (stop and ask on any gate or exit 3)
- [ ] Orchestrator waits for `OUT2/DONE` (or asks the user on `STOPPED.md`)
- [ ] T7 score v2; RESULTS.md and results.json in the repo
- [ ] T8 verify: Verification 1-14 green, failures sent to the owners; archive written
- [ ] Commit and PR only when the user asks; log any wrong effort score in `docs/tasks/lessons.md`
- [ ] Open the follow-up plan the verdict and `## Reading` name; archive v1's and this plan once merged

## Rollback
- Pivot (STOP and re-plan, do not patch around). Write what happened under `## Findings` first.
  - a `prepare.py` precondition fails on the real corpus;
  - Verification 5 fails and T4 cannot show the prediction is wrong;
  - the claude version or the frozen hashes differ from v1;
  - a pilot gate fails;
  - more than half of the clean runs in every arm hit a D4 known-false pattern (the patterns are then wrong again).
- Harness (untracked, so there is no git history): `rm -rf tests/plan-review-eval && cp -a ~/.cache/plan-review-eval/v1-harness tests/plan-review-eval` restores the exact v1 state.
- A detached run: `pkill -f 'plan-review-eval/run.py full'`.
- v2 raw data, only after the user has read the reports: `chmod -R u+w "$OUT2" && rm -rf "$OUT2" "${XDG_RUNTIME_DIR:-/tmp}"/plan-review/pre2-*`.
- v1 raw data is never removed by this plan. The user may later run `chmod -R u+w ~/.cache/plan-review-eval/v1-out && rm -rf ~/.cache/plan-review-eval/v1-out`, and remove the tmpfs copies, once v2 is accepted.
- Nothing to roll back in herdr-mods or pluggy-expenses, which are only read.

## Follow-up plans (not tasks here)
- Per the verdict: SIMPLIFY-TO-1 (one merged reviewer from `one-goldfish.md`, plus the plan-tasks section 2 and diff-review lines), or a `two` arm when `## Reading` says "try 2".
- Real-defect corpus: label findings from past rework in `docs/tasks/lessons.md` and from reviewed PRs, and score the arms against them. This is the next step after a ceiling verdict, and the check on the `[ACK]` selection bias.
- A plan-review checklist line for any type that no arm finds (e.g. `wrong-file`: "a Modify path that exists but contradicts the plan's own text").
- Execution-level before/after for plan-tasks; an AGY arm.
- Archive v1's plan (`docs/tasks/plan-plan-review-eval.md`; its T7 cleanup was never run and is superseded here) together with this one.
