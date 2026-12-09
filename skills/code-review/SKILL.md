---
name: code-review
description: >-
  Low-token, high-precision two-stage code review of local changes (workspace,
  branch, commit) and GitHub/Bitbucket PRs. Deterministic diff pre-filtering
  and bounded grouping, fresh read-only reviewer(s), cheap-tier
  diff-only fact-checker, plus a Needs Manual Review callout for complex,
  critical, or behavior-changing code. Fixes nothing unless asked. TRIGGER when
  the user asks to review code, a diff, uncommitted changes, a branch, a commit,
  or a GitHub/Bitbucket PR (e.g., "review my changes", "review this branch",
  "code review", "review PR #42", or a PR URL). Invoke this skill first, before
  any search or file lookup, even when the user points at an existing PR,
  branch, commit or diff. Not for ruthless security/infra roasts (qa-roaster),
  ML methodology (ds-roast), or written plans (plan-review).
---

# Code review

Fresh, diff-first two-stage review: deterministic prep strips noise and packs bounded bundles (0 LLM tokens), fresh reviewers (per-harness `reviewer` slot) inspect only added/modified lines with capped context lookups and score every confirmed defect on 1-10 Impact x Frequency, and a diff-only fact-checker (per-harness `fact_checker` slot) removes proven false positives without touching those scores. Complex, critical, or behavior-changing code is always surfaced under `## Needs Manual Review`; unproven contract questions go to `## Unverified Obligations`.

## Inputs
- Target: default = workspace changes (staged, unstaged, untracked). Or the branch, commit, or GitHub/Bitbucket PR the user names.
- Repo root: `git rev-parse --show-toplevel` (fallback: current directory).
- Skill dir: the directory holding this `SKILL.md` (`~/.claude/skills/code-review` or `~/.gemini/skills/code-review`). `<DOTFILES_SKILLS>` is its parent `skills/` root (holds `herdr-delegate`).

## 0. Routing & Guard
- **Routing:** run `python3 -I <SKILL_DIR>/scripts/code_review.py discover` (fast-path when a saved config exists; `setup.md` runs `--with-models` if models are still needed):
  - **If `saved_config` exists for `current_harness` (and the user did not ask to redo setup):** ask 1 question — keep the saved `[<current_harness>]` preset (naming `reviewer`, `fact_checker` and `needs_delegate`, recommended) or `Change config`.
  - **If `saved_config` is null, user picks `Change config`, or asks to run/redo setup:** read `<SKILL_DIR>/setup.md` and follow it. After a setup-only request, report the saved profile and stop.
- **Guard:** both stages must run in fresh isolated agents, never in the calling session. For each slot in `~/.config/code-review/config.json`: `agent == "current"` requires a native subagent tool (Claude `Agent`; AGY never uses `"current"` — AGY slots run via `herdr-delegate`/`hc` with `agent: "agy"` or another external agent), and `agent != "current"` requires `hc_available == true`. If any required slot cannot be launched in isolation, print `code-review not run: a same-context review is not a fresh review (<missing subagent tool or hc>)` and stop.

## 1. Prepare (0 LLM tokens)
Run `prepare_review.py` once to filter noise, detect deterministic manual-review triggers, and write group bundles plus `<run_dir>/manifest.json` (feed that manifest to both stages):

| Target | Command |
|---|---|
| Workspace (default) | `python3 -I <SKILL_DIR>/scripts/prepare_review.py --mode workspace` |
| Branch vs base | `python3 -I <SKILL_DIR>/scripts/prepare_review.py --from <base>` (`--from auto` if base omitted) |
| Single commit | `python3 -I <SKILL_DIR>/scripts/prepare_review.py --commit <sha>` |
| GitHub PR (`#N` or URL) | `python3 -I <SKILL_DIR>/scripts/prepare_review.py --gh-pr <ref>` |
| Bitbucket PR (`bitbucket.org/WS/SLUG/pull-requests/ID` or `WS/SLUG#ID`) | Chain `uv run <SKILL_DIR>/../bitbucket/bb.py status && uv run <SKILL_DIR>/../bitbucket/bb.py pr <WS/SLUG#ID>` (1-3 sentence context) and `mkdir -p "$HOME/.cache/code-review" && uv run <SKILL_DIR>/../bitbucket/bb.py diff <WS/SLUG#ID> > "$HOME/.cache/code-review/bb-<ID>.diff"`, then `python3 -I <SKILL_DIR>/scripts/prepare_review.py --diff-file "$HOME/.cache/code-review/bb-<ID>.diff"` |

Add `--include-tests` only if the user asks to include tests. Pass `--exclude <glob>` for extra exclusions.

If `reviewable_count == 0` (no `groups`, so no manifest is written), print the excluded summary plus any `manual_review_triggers` (e.g., `excluded-too-large`) and stop.

## 2. Stage 1 — Review (parallel per group)
Launch every group in one call (it returns verbatim `prompt`s for native slots and starts the external terminals):
```sh
python3 -I <SKILL_DIR>/scripts/code_review.py launch-stage \
  --stage review --manifest <run_dir>/manifest.json [--context "<1-3 sentence PR/intent summary>"]
```
- **`native` entries (`agent == "current"`):** launch one fresh subagent per entry in a single message — Claude Code: `Agent` with `subagent_type: "Explore"`, passing the entry's `model` and `effort`. Send its `prompt` verbatim; add nothing (no conversation, no git history).
- **`external` entries:** follow `<SKILL_DIR>/../herdr-delegate/SKILL.md`. Wait reactively with `hc wait --children all` (inside Herdr) or `hc wait <terminal>` (outside Herdr) — never sleep or poll. Then collect replies and clean up all terminals in one call (`exit 3` = `blocked`: inspect and ask the user, never `hc send --force`):
  ```sh
  python3 -I <SKILL_DIR>/../herdr-delegate/scripts/herdr_delegate.py collect <terminal...>
  ```
  An `external` entry carrying an `error` key failed to launch: retry once, then mark that group `not run`.
- Reviewers must never start subagents or `hc` children.

**Failed reviewer:** an error, timeout, or reply with neither `### F` findings nor `NO FINDINGS` means the group was not reviewed — clean up any failed `hc` terminal (`hc kill <terminal> && hc rm <terminal>`), retry once, then mark it `not run`. Never report a failure as `NO FINDINGS`.

## 3. Stage 2 — Fact-Check (parallel per group with defects)
Skip completely for any group that returned `NO FINDINGS` (even if it emitted `## Needs Manual Review` or `## Unverified Obligations`) or `not run`.

Write each remaining group's `### F...` blocks verbatim to `<run_dir>/candidates/group-<id>.md`, dropping `NO FINDINGS`, `## Unverified Obligations` and `## Needs Manual Review`. Then:
```sh
python3 -I <SKILL_DIR>/scripts/code_review.py launch-stage \
  --stage fact-check --manifest <run_dir>/manifest.json --candidates-dir <run_dir>/candidates
```
Groups with no candidates file or no `### F` block are skipped by the command without error. Route `native`/`external` entries exactly as in Stage 1 (the fact-checker is diff-only, so its prompt already forbids repo reads).

**Failed fact-check:** retry once (clean up any failed `hc` terminal first: `hc kill <terminal> && hc rm <terminal>`); if it still fails, keep all Stage 1 defects for that group and note `fact-check: not run`.

## 4. Output
1. **`### Risk Matrix`** — one row per surviving defect, columns `F# | File:Line | Origin | Impact | Frequency | I×F | Quadrant | Title`. Quadrants use `I>=6` (High Impact 6-10) and `F>=6` (High Frequency 6-10): `Immediate` (I>=6, F>=6), `Guard` (I>=6, F<=5), `Quick Win` (I<=5, F>=6), `Defer` (I<=5, F<=5). Sort by tier (`Immediate`, then `Guard` with `I>=8`, then remaining `Guard`, `Quick Win`, `Defer`), then `I×F` desc, `Impact` desc, `Frequency` desc.
2. **Detailed `### F<n>` blocks** in that same order (verbatim from Stage 1, minus dropped findings, renumbered sequentially across groups). Print `No defects found.` when nothing survived and at least one group completed.
3. **`## Unverified Obligations`** — merged and deduplicated across groups, one bullet each: `- <file:line> [<reason>] — <unknown obligation or contract ambiguity; contrasting outcomes>`. Omit only if empty.
4. **`## Needs Manual Review`** — merged and deduplicated, combining `prepare_review.py`'s `manual_review_triggers` (`excluded-too-large`, `critical-path`, `heavy-churn`) and Stage 1's flagged items (`behavior-change`, `complexity`, `critical-path`, `unverified-callers`). Omit only if empty.
5. End with a 1-line coverage footer:
   `code-review: <N> finding(s) | reviewed <R> file(s) in <G> group(s) | excluded <E> (<reason:count, ...>) | filtered <F> false positive(s) | manual-review: <M> item(s)`
   Add a second line `not run: <group/fact-check list>` if any subagent or terminal failed.
6. Fix nothing unless the user explicitly asks afterward.

## Scope
- Ruthless security/infrastructure audit or full-file roast: `qa-roaster`.
- ML methodology, leakage, or modeling review: `ds-roast`.
- Written plan/spec goldfish audit: `plan-review`.
