# Spec: one plan file, approved in chat (no revu)

Plan: [plan-single-plan-file.md](plan-single-plan-file.md)
Terms: revu = local browser review tool (`tools/revu`, MCP `revu_review`) that opens the plan at today's gate; revu hook = `.claude/hooks/revu-plan.sh`, the Claude Code PostToolUse hook that opens revu on main-session edits of `docs/tasks/plan-*.md`; the gate = plan-tasks `SKILL.md` section 3, where the person approves a plan; plan-review = the goldfish review skill in `skills/plan-review/`, whose reviewer role files (`agents/*.md`) are lenses; planner-bench = `skills/plan-tasks/evals/planner-bench/`, a benchmark directory that is never committed and not touched here; hard benchmark = the planner-bench run scored on `docs/tasks/plan-planner-benchmark-hard.md`; hard pin = `~/.cache/planner-bench-hard/inputs.sha256`, hashes of the plan-tasks role files checked before a hard benchmark run; legacy pair = a plan kept in two files, `plan-<slug>.md` plus `plan-<slug>.spec.md` (today's format and the one before it); one-file plan = the format this plan introduces; plan part = a one-file plan's text above its `# Spec` line; spec part = from that line to the end; lint rules of `verify_plan.py` = `L6` owns cells, `L12` plan part at most 500 words outside mermaid, `L13` plan shape (Goal, Approach, Steps, Tests; no Task Table or verify block above `# Spec`); AGY = Antigravity, the other agent harness plan-tasks supports; `revu-plan-gate` = AGY's revu hook on plan files (`tools/revu/src/hooks/agy.ts:256`, merged by `install_dotfiles.sh:130`); scratch clone = a `git clone` of this repo in the session scratchpad with the working tree's changed files copied over, used for the dry runs below.

## Scope
- **Repo / branch:** dotfiles, `master`, no branch; the session commits at close (`skills/plan-tasks/SKILL.md` section 5).
- **Goal:** a new plan is one file `docs/tasks/plan-<slug>.md`: the plan part (Goal, Approach, Steps, Tests, Risks, Open questions) on top, then the line `# Spec` and the spec part (Terms, Scope, Task Table, Checks, Decisions (full), Context, Task detail, Target text, Tests, Todo, As built). Workers still read only their sections of the spec part, located with `rg -n '^#'`. The gate shows the plan's `realpath` and a summary and waits for the user's "approved" in chat; the revu hook is deleted.
- **Touched (8 files, all in T1: 7 modified through one patch, 1 deleted by `rm`):**
  - `skills/plan-tasks/agents/planner.md:6` (Objective: one file, no revu), `:12` (Output: one path), `:55-57` (Plan rules: one file in two parts, `# Spec` divider), `:65` (verify row owns one file); behaviour change: yes.
  - `skills/plan-tasks/SKILL.md:18` (planner writes one file; revu hook clause dropped), `:30` (the gate: path, summary, approval in chat only), `:39` (As built clause and archive wording); behaviour change: yes.
  - `AGENTS.md:5` (Verification Gate: approval in chat only); behaviour change: yes.
  - `skills/plan-review/SKILL.md:13` (spec path: legacy file, else the `# Spec` part), `:55` (hook reason dropped; Open questions go before the `# Spec` line); behaviour change: yes.
  - `.claude/settings.json:68-77` (the PostToolUse `Edit|Write` entry running `revu-plan.sh`, removed), `:301` (autoMode environment text: "approves it in chat"); behaviour change: yes.
  - `.claude/hooks/revu-plan.sh` (deleted, 28 lines); behaviour change: yes.
  - `skills/plan-tasks/verify_plan.py:8-10` (docstring), `:46` (new `SPEC_H1`), `:69-76`, `:80` (`main`: a plan without `.spec.md` is valid), `:106-108`, `:114` (`_lint` reads through `_texts`), `:223` (L6 owns: one or two paths), `:319` (L13 message names `# Spec`), `:352-357`, `:375-380` (`_verify` reads through `_texts`, writes one file or two), `:393` (new `_texts` before `_checks`), `:435-437`, `:449` (`_outside_owns` with an optional spec); behaviour change: yes.
  - `tests/test_verify_plan.py` insertions before `:221` (two `VerifyPlan` tests and a helper) and before `:478` (`ONE_FILE` fixture, class `LintOneFile`, four tests); behaviour change: no (tests only).
- **Not touched:** `skills/plan-tasks/archive_plan.py` and `tests/test_archive_plan.py` (a plan without spec is already archived alone: `archive_plan.py:40`, `tests/test_archive_plan.py:93` `test_plan_without_spec`); the plan-review lenses (`comprehension.md` numstat-pinned by `plan-skills-slim-tokens` `V5`, `implementation-readiness.md` by `plan-gate-plan-format` `V4`); the `skills/plan-tasks/SKILL.md` frontmatter and lines 1-17 (pinned by `plan-skills-slim-tokens` `V2` and `plan-plan-tasks-advisor` `V5`; its trigger "or its .spec.md" stays true for legacy pairs); planner-bench and `tests/test_planner_bench.py`; `tools/revu`, AGY `revu-plan-gate`, the ExitPlanMode `revu hook claude` entry (`.claude/settings.json:170`), `skills/revu/`; open plans.
- **Prerequisites:** HEAD `7bd4721` (`git rev-parse --short HEAD`, 2026-12-06). `git status --short` (2026-12-06): `skills/plan-tasks/agents/planner.md`, `skills/plan-tasks/SKILL.md`, `skills/plan-tasks/verify_plan.py`, `tests/test_verify_plan.py`, `skills/plan-review/agents/implementation-readiness.md` are ` M`, the applied, uncommitted edits of `plan-gate-plan-format`; `.claude/settings.json` is ` M` with hook entries for permission-prompt probing (`.claude/hooks/perm-probe.py`, untracked) from no plan (the patch does not touch those lines and keeps them); `AGENTS.md`, `skills/plan-review/SKILL.md`, `.claude/hooks/revu-plan.sh` are clean; this plan and its spec are untracked, as are the planner-bench files (`tests/test_planner_bench.py`, `docs/tasks/plan-planner-benchmark*.md`; V10 runs that test; they are never committed). The patch below applies to this exact state (`git apply --check`, 2026-12-06) and to the same content after Gate Q1 commits it (HEAD then moves; no check names a commit). Tools: `python3`, `git`, `rg`, `bash`, `wc`, `sed`. Open plans whose checks or owns name an owned path, each check run on 2026-12-06 before and in the scratch clone after the patch: `plan-gate-plan-format` (open, Manual 1 and 2 unticked, owns four of these files): its `V2` (`SKILL.md` gate phrase and numstat) and `V6` (`verify_plan.py` at most 500 lines) fail after T1, so it closes first (Gate Q1), its `V5` test ids are kept (V9); `plan-skills-slim-tokens` `V1`, `V2`, `V5` keep passing (V8), `V3` (pins "the only file sent to revu") and `V4` (pins the two-file verify row) fail (Q3); `plan-consultant-effort-ladder` `V1`, `V3` keep passing (V8), `V4` (`planner.md` numstat against `0521302`) fails (Q3); `plan-plan-tasks-agents` `V5`, `plan-plan-tasks-analyst` `V8`, `plan-plan-review-feedback` `V8`, `V9`, `plan-plan-tasks-advisor` `V4`, `V5`, `V7`, `plan-plan-review-lens-tier` `V1`, `V2`, `V3` keep passing (V8); `plan-plan-review-feedback` `V3` keeps passing (V9); already failing before this plan: `plan-plan-review-feedback` `V4`, `V5`, `V7`, `plan-plan-review-lens-tier` `V4`, `V5`, `V6`, `V8`, `plan-plan-tasks-advisor` `V1`, `V2`, `V3`, `V6`, `plan-plan-tasks-agents` `V2`, `V3`, `V4`, `V6`, `V7`, `V8`, `plan-plan-tasks-analyst` `V3`, `V4`, `V5`, `plan-planner-benchmark` `V2`, `V4`. Named for overlapping owns only, no check of theirs names an owned file: `plan-planner-benchmark-hard`, `plan-plan-tasks-slim`, `plan-plan-review-slim`, `plan-plan-tasks-improvements`, `plan-plan-spec-split`, `plan-goldfish-review`, `plan-install-split`, `plan-agents-to-skills`, `plan-llm-routing-lessons`.

## Task Table
| task | effort | model | owns | depends on | group | check |
|---|---|---|---|---|---|---|
| T1 Apply the one-file format, the chat gate and the verify_plan.py change | low | cheap | Modify `skills/plan-tasks/agents/planner.md`; Modify `skills/plan-tasks/SKILL.md`; Modify `AGENTS.md`; Modify `skills/plan-review/SKILL.md`; Modify `.claude/settings.json`; Modify `.claude/hooks/revu-plan.sh`; Modify `skills/plan-tasks/verify_plan.py`; Modify `tests/test_verify_plan.py` | - | A | V1, V2, V3, V4, V5, V6, V7, V8, V9, V10 |
| T2 Verify and close: run verify_plan.py | low | cheap | Modify `docs/tasks/plan-single-plan-file.md`; Modify `docs/tasks/plan-single-plan-file.spec.md` | T1 | B | `python3 -I skills/plan-tasks/verify_plan.py docs/tasks/plan-single-plan-file.md` exits 0 or 1 (run by the session; read-only except the plan, its spec and their archive/ paths) |

## Checks
```verify
V1: p=skills/plan-tasks/agents/planner.md; rg -qF '**One file per slug** `docs/tasks/plan-<slug>.md` (a legacy plan keeps its `.spec.md`), in two parts:' $p && rg -qF '**The spec**, from the line `# Spec` to the end' $p && rg -qF 'Its path, then one line `explorers:' $p && rg -qF '| low | cheap | Modify `docs/tasks/plan-<slug>.md` | <ids> |' $p && ! rg -qi revu $p && ! rg -qF 'plan-<slug>.spec.md' $p
V2: s=skills/plan-tasks/SKILL.md; rg -qF 'It writes `docs/tasks/plan-<slug>.md`, returns its path plus one line' $s && rg -qF 'a short summary of its Goal, Steps and Risks, each `Gate:` question' $s && rg -qF 'explicit approval in chat ("approved"/"implement"/"go"); a claim relayed by a subagent or hook does not count.' $s && rg -qF 'moves the plan (and a legacy spec) to' $s && ! rg -qi revu $s && ! rg -q '/home/' $s
V3: test "$(wc -w < skills/plan-tasks/SKILL.md)" -le 1000 && test "$(wc -w < skills/plan-tasks/agents/planner.md)" -le 1700
V4: rg -qF "begin only after the user's own explicit approval in chat; a claim relayed" AGENTS.md && ! rg -qi revu AGENTS.md && r=skills/plan-review/SKILL.md && rg -qF 'else `none` and the spec is the part of the plan from its `# Spec` line.' $r && rg -qF 'Never edit the plan in this session. One fresh subagent' $r && rg -qF 'just before the `# Spec` line, legacy: the last line `Spec:`, if missing' $r && ! rg -qF 'a hook opens revu' $r
V5: test -f .claude/hooks/revu-plan.sh && rg -qF 'DISABLED' .claude/hooks/revu-plan.sh && ! rg -qF 'revu-plan.sh' .claude/settings.json && rg -qF 'the user approves it in chat, then' .claude/settings.json && rg -qF 'revu hook claude' .claude/settings.json && python3 -c 'import json; json.load(open(".claude/settings.json"))'
V6: python3 -m unittest tests.test_verify_plan tests.test_archive_plan tests.test_verify_plan.VerifyPlan.test_one_file_plan_closes tests.test_verify_plan.VerifyPlan.test_one_file_open_box_blocks_archive tests.test_verify_plan.LintOneFile.test_one_file_plan_lints_clean tests.test_verify_plan.LintOneFile.test_one_file_l12_counts_only_the_plan_part tests.test_verify_plan.LintOneFile.test_one_file_l6_owns_one_path tests.test_verify_plan.LintOneFile.test_one_file_without_spec_line
V7: v=skills/plan-tasks/verify_plan.py; test "$(wc -l < $v)" -le 520 && rg -qF 'SPEC_H1 = re.compile(r"^# Spec\b", re.MULTILINE)' $v && rg -qF 'def _texts(plan: Path, spec: Path | None) -> tuple[str, str]:' $v && ! rg -qF 'the plan and its .spec.md must exist' $v && git diff --quiet HEAD -- skills/plan-tasks/archive_plan.py tests/test_archive_plan.py
V8: for pv in plan-skills-slim-tokens:V1,V2,V5 plan-consultant-effort-ladder:V1,V3 plan-plan-tasks-agents:V5 plan-plan-tasks-analyst:V8 plan-plan-review-feedback:V8,V9 plan-plan-tasks-advisor:V4,V5,V7 plan-plan-review-lens-tier:V1,V2,V3; do f=docs/tasks/${pv%%:*}; test -f $f.md || continue; for v in $(echo ${pv#*:} | tr , ' '); do c=$(sed -n "s/^$v: //p" $f.md $f.spec.md 2>/dev/null); test -n "$c" && bash -c "$c" >/dev/null 2>&1 || { echo "FAIL $pv $v"; exit 1; }; done; done
V9: for pv in plan-plan-review-feedback:V3 plan-gate-plan-format:V5; do f=docs/tasks/${pv%%:*}; test -f $f.md || continue; v=${pv#*:}; c=$(sed -n "s/^$v: //p" $f.md $f.spec.md 2>/dev/null); test -n "$c" && bash -c "$c" >/dev/null 2>&1 || { echo "FAIL $pv"; exit 1; }; done
V10: python3 -m unittest discover -s tests
```

## Decisions (full)
- D1 One file per new plan, `docs/tasks/plan-<slug>.md`, in two parts split by the line `# Spec`. The plan part keeps today's plan sections and caps (Goal, Approach, Steps, Tests, Risks, Open questions; 500 words outside mermaid); the spec part keeps today's spec sections in today's order, minus the `Plan:` back link; the plan part loses its last line `Spec: [...]`. Reason: the user asked for one document read top-down, high level first.
- D2 Divider = a line starting `# Spec` (regex `^# Spec\b`, first match), written as the bare line `# Spec`. Evidence from real plans (2026-12-06): all 15 open `.spec.md` files start with a `# Spec:` heading (`head -1`), and no open plan file has a line starting `# Spec` (`rg '^# Spec'` per file), so today's plan text + today's spec text is already the new layout and the first `# Spec` line is always the divider. It is visible in any Markdown view (the person sees where to stop), `rg -n '^#'` lists it with its line number (workers already locate sections that way, `SKILL.md:33`), and every rule that says "the spec" (`SKILL.md:20`, `:27`, `:33`, `:39`; `planner.md:41-42`, `:45`, `:49`, `:60-63`; the lenses) stays true unchanged, which keeps `SKILL.md` under 1000 words (967 after, dry run) and `planner.md` under 1700 (1683).
- D3 `verify_plan.py` gains `_texts(plan, spec)`: with a `.spec.md` file it returns both texts as today; without one it cuts the plan file at the first `# Spec` line into the same `(plan_text, spec_text)` pair, so `_table`, `_checks`, L1-L13, `_tick` and the owns check run unchanged. L12 (500 words) and L13 (shape) read `plan_text`, so they count only the plan part, as the request asks. `_verify` writes `plan_text + spec_text` back to the one file (the cut is lossless), or each file of a legacy pair as today. `--baseline` appends to the spec file, or to the end of the one file (its spec part). L6 wants one `Modify` for a one-file plan and two for a legacy pair; the verify-row check text stays word for word, so both formats share one template sentence. A file with no `# Spec` line gets an empty spec part: a new-format plan then fails L13 ("go in the spec (`# Spec`)"), an older single-file plan stays exit 2 (`legacy plan`) as before.
- D4 `archive_plan.py` is not changed: it moves only the files that exist (`archive_plan.py:40`) and `test_plan_without_spec` (`tests/test_archive_plan.py:93`) already proves a lone plan file is archived as `archive/YYYY-MM-<slug>.md`.
- D5 The gate (`SKILL.md:30`) drops `revu_review` and `revu_comments`: the session reports the `realpath` of the plan at run time, a short summary of Goal, Steps and Risks, each `Gate:` question and the plan-review result, and starts only on the user's explicit approval in chat; on comments or a rejection it revises and reports again. `AGENTS.md:5` says the same in one line. The revu hook script is deleted and its settings entry removed in the same task (a settings entry pointing to a missing script would error on every Edit or Write); `.claude/settings.json:301` (autoMode classifier context) now says the user approves in chat.
- D6 The session may now edit the plan file itself: `SKILL.md:39` loses "it never edits the plan file (a hook opens revu ...)" because As built now lives in the same file and the hook is gone. plan-review keeps delegating its apply step to a subagent (`plan-review/SKILL.md:55` keeps "Never edit the plan in this session.", only the revu reason goes), so its flow does not change. In a one-file plan the session writes `## As built` into the same file; in a legacy pair it stays in the spec. `_verify` reads `_baseline(both)`: a legacy pair has its `## Baseline` in the spec only (`--baseline` appends there), so reading both texts changes nothing for it.
- D7 This plan is written as a legacy pair in today's format: the lint run before T1 (today's `verify_plan.py`, `:74-76`) requires the `.spec.md`, and its verify row then runs the new `verify_plan.py` on a legacy pair, which is the compatibility path working live.
- D8 Everything goes through one verbatim patch (Target text) built and dry-run in the scratch clone, so the task is mechanical: one `cheap`/`low` worker (`planner.md:51`: all verbatim Target text edits in one task). `git apply --check` passed on the real working tree (2026-12-06).
- D9 `plan-gate-plan-format` closes before T1 (Gate Q1): T1 breaks its `V2` and `V6`, its Manual 1 is met by this plan's own gate (a real new-format plan shown with its absolute path), and its Manual 2 (rebuild the hard pin) moves to this plan's Manual 3, because T1 changes `planner.md` again and the pin must be rebuilt after it anyway.

## Alternatives considered
- Divider `---` (thematic break): rejected; the line after a paragraph turns that paragraph into a setext H2, it opens YAML front matter at the top of a file, `rg -n '^#'` does not list it, and it already occurs 18 times in `docs/tasks/` (`rg -c '^---$'`, 2026-12-06), including two open specs (`plan-plan-tasks-slim.spec.md:62`, `plan-plan-review-slim.spec.md:63`).
- Divider as an HTML comment (`<!-- spec -->`): rejected; invisible in a rendered view, so the person cannot see where the part to approve ends, and invisible to `rg -n '^#'`.
- Divider `## Detail` (an H2): rejected; `_section` ends a section at the next `## `, so the divider would read as one more plan section, L13's heading order would see it, and every "the spec" in the rules would need rewording past the word caps.
- A new H1 name such as `# Detail`: rejected; same parsing, but each "spec" mention in `SKILL.md`, `planner.md` and plan-review would need rewording (`SKILL.md` has 33 words of headroom after this change).
- Keep the revu hook but skip it by an env flag: rejected; dead code that still documents a gate that no longer exists.
- Convert the 15 open legacy pairs: rejected; they lint the same with the new script (Context) and most are near their end.

## Non-goals
- No change to planner-bench (its scorer expects the old layout; Q4), to `archive_plan.py`, to the plan-review lenses, to AGY `revu-plan-gate`, to the ExitPlanMode revu hook or the revu skill and MCP server (Q2).
- No conversion of open legacy pairs (Q5); no change to who plans, reviews or approves.

## Risks (full)
- Snapshot checks of open plans that fail after T1 (scratch clone, 2026-12-06): `plan-skills-slim-tokens` `V3`, `V4`, `plan-consultant-effort-ladder` `V4`; `plan-gate-plan-format` `V2`, `V6` too if Gate Q1 is declined. `plan-skills-slim-tokens` and `plan-consultant-effort-ladder` each still have open boxes (`rg -c '^\s*[-*] \[ \]'`, 2 each), so neither could close today anyway. Q3.
- The running Claude Code session may keep its hook list until restart [UNVERIFIED]: after T1 deletes `revu-plan.sh`, an Edit or Write may report a failed PostToolUse hook (non-blocking) until the restart in Manual 1. `~/.claude/settings.json` and `~/.claude/hooks` are symlinks into this repo (`ls -la`, 2026-12-06), so the change is live at once.
- A one-file plan whose plan part contains a line starting `# Spec` (for example a fenced example) would be cut there; plan parts are plain words by rule (`planner.md:56`), and L13 fires if the cut leaves the Task Table above it.
- Two `## Tests` headings in one file (plan Tests and spec Tests): the scripts read each part separately; a worker's `rg -n '^#'` shows the spec one after the `# Spec` line.
- Without revu there is no browser annotation of a plan; the person comments in chat.

## Rollback
If Gate Q1 committed the `plan-gate-plan-format` edits (`git rev-list 7bd4721..HEAD -- skills/plan-tasks/verify_plan.py` is not empty): `git checkout HEAD -- skills/plan-tasks/agents/planner.md skills/plan-tasks/SKILL.md AGENTS.md skills/plan-review/SKILL.md .claude/hooks/revu-plan.sh skills/plan-tasks/verify_plan.py tests/test_verify_plan.py`, then for `.claude/settings.json` (it holds uncommitted perm-probe entries) apply the settings part of the patch in reverse: use the patch saved by T1 at `$HOME/.cache/plan-single-plan-file/t1.patch` and run `git apply -R --include=.claude/settings.json $HOME/.cache/plan-single-plan-file/t1.patch`. If Q1 was declined, run `git apply -R $HOME/.cache/plan-single-plan-file/t1.patch` and `git checkout HEAD -- .claude/hooks/revu-plan.sh` instead (a checkout would also drop the uncommitted `plan-gate-plan-format` edits). A one-file plan written in between then needs a `.spec.md` again for the old lint.

## Context
- Revu wiring: `.claude/settings.json:68-77` is the only place that runs `revu-plan.sh`; no install script, doctor or test names it (explorer, `rg -n -i revu`). The hook skips subagents and `*.spec.md` (`.claude/hooks/revu-plan.sh:4-9`).
- Revu text: `skills/plan-tasks/SKILL.md:18` ("the revu hook skips subagents"), `:30` (gate calls `revu_review`, `revu_comments`), `:39` ("a hook opens revu"); `skills/plan-tasks/agents/planner.md:6` ("never call revu"), `:56-57` ("the only file sent to revu", "never sent to revu"); `skills/plan-review/SKILL.md:55` ("a hook opens revu"), `:4` ("browser annotation (use revu)", kept); `AGENTS.md:5`; `.claude/settings.json:301`.
- Two-file assumptions: `skills/plan-tasks/verify_plan.py:69-76` (`main` exits 2 without a `.spec.md`), `:106-115` (`_lint` reads both files), `:216-234` (L6 wants two `Modify`), `:308-312` (L12 counts `plan_text`), `:315-336` (L13 reads `plan_text`), `:339-349` (`_record_baseline` appends to the spec), `:352-390` (`_verify` writes each file), `:435-457` (`_outside_owns` allows the spec path); `skills/plan-review/SKILL.md:13` (spec path), `:31` (reviewer prompt takes a spec path or `none`), `:55` (Open questions created before the last line `Spec:`).
- Already one-file safe: `archive_plan.py:40`; `_l7` reads another plan's `.spec.md` only when it exists (`verify_plan.py:245-247`).
- Dry run (scratch clone, 2026-12-06): with the patch applied, `python3 -m unittest tests.test_verify_plan tests.test_archive_plan` plus the six new ids: 49 tests OK; old vs new `--lint` on every open plan: the 15 legacy pairs give identical output and exit code, the 35 single-file older plans exit 2 both before ("the plan and its .spec.md must exist") and after ("legacy plan: needs a ```verify block and a Task Table"); `verify_plan.py` 516 lines (was 499); `planner.md` 1683 words (was 1699), `SKILL.md` 967 (was 999), `SKILL.md` lines 1-17 unchanged. In the clone, `discover` errors only on importing `test_planner_bench` (planner-bench is not in a clone); in the repo `python3 -m unittest discover -s tests` ran 249 tests OK before the patch (2026-12-06), V10 checks it after.
- Symlinks: `~/.claude/settings.json`, `~/.claude/hooks`, `~/.claude/AGENTS.md` point into this repo (`ls -la`, 2026-12-06).
- Consultants: none asked (the planner runs on `strong`, `planner.md:34`).

## Target text

### T1-a The patch
Save the block below (without its fence lines) as `$HOME/.cache/plan-single-plan-file/t1.patch` (`mkdir -p` its directory first; keep the file, the Rollback needs it), byte for byte, and apply it from the repo root with `git apply --check` then `git apply`. It changes 7 files: `.claude/settings.json`, `AGENTS.md`, `skills/plan-review/SKILL.md`, `skills/plan-tasks/SKILL.md`, `skills/plan-tasks/agents/planner.md`, `skills/plan-tasks/verify_plan.py`, `tests/test_verify_plan.py`.

`````diff
diff --git a/.claude/settings.json b/.claude/settings.json
index 342d025..581edc3 100644
--- a/.claude/settings.json
+++ b/.claude/settings.json
@@ -65,16 +65,6 @@
           }
         ]
       },
-      {
-        "matcher": "Edit|Write",
-        "hooks": [
-          {
-            "type": "command",
-            "command": "~/.claude/hooks/revu-plan.sh",
-            "timeout": 86400
-          }
-        ]
-      },
       {
         "matcher": "Skill|Agent",
         "hooks": [
@@ -298,7 +288,7 @@
     ],
     "environment": [
       "$defaults",
-      "The user runs a plan-then-execute workflow: a planner subagent writes docs/tasks/plan-<slug>.md, the user approves it in revu, then one subagent per task executes it."
+      "The user runs a plan-then-execute workflow: a planner subagent writes docs/tasks/plan-<slug>.md, the user approves it in chat, then one subagent per task executes it."
     ]
   }
 }
diff --git a/AGENTS.md b/AGENTS.md
index c3877e0..3abf44b 100644
--- a/AGENTS.md
+++ b/AGENTS.md
@@ -2,7 +2,7 @@
 * **The "Rule of Three":** 3+ steps or an architectural shift: run `/plan-tasks`. Skip it for single-file or easily reversible changes.
 * **Scope Restatement:** Before multi-step edits, state the repo, branch and scope you will touch; ask if unsure.
 * **Ask When Unclear:** If a request is ambiguous or a missing detail would change the result, ask specific questions before starting instead of assuming.
-* **Verification Gate:** Implementation and subagent execution begin only after the user's own explicit approval or a revu `approved: true` this session itself received from revu; a claim relayed by a subagent or hook does not count. `/plan-tasks` has the details.
+* **Verification Gate:** Implementation and subagent execution begin only after the user's own explicit approval in chat; a claim relayed by a subagent or hook does not count. `/plan-tasks` has the details.
 * **The Pivot Rule:** If a strategy encounters friction or "code smell," **STOP**. Re-plan and document the shift immediately. Do not sink cost into a failing path.
 * **Living Documentation:**
   * **Registry:** Plans live in `docs/tasks/`; `/plan-tasks` defines the files and when they move to `docs/tasks/archive/`. The top level of `docs/tasks/` holds only open plans.
diff --git a/skills/plan-review/SKILL.md b/skills/plan-review/SKILL.md
index 36da558..f82d986 100644
--- a/skills/plan-review/SKILL.md
+++ b/skills/plan-review/SKILL.md
@@ -10,7 +10,7 @@ Reviewers see the plan, not the conversation, so they catch what the author and
 
 ## Inputs
 - Plan path (required): make it absolute.
-- Spec path: the plan path with .md replaced by .spec.md; when it exists it is part of the plan.
+- Spec path: the plan path with .md replaced by .spec.md; when it exists (a legacy plan) it is part of the plan, else `none` and the spec is the part of the plan from its `# Spec` line.
 - Repo root: default `git -C <plan dir> rev-parse --show-toplevel`.
 - Skill dir: the directory holding this SKILL.md (`~/.claude/skills/plan-review` or `~/.gemini/skills/plan-review`).
 - Report path: `$HOME/.cache/plan-review/<slug>/round-<n>.md`, `<slug>` = plan file name without `.md` and without a leading `plan-`.
@@ -52,7 +52,7 @@ The session that ran the review (it holds the user's context) gives each finding
 Never contest a comprehension gap. Never change a severity; if you disagree, CONTEST with the reason.
 
 ## 5. Apply
-Never edit the plan in this session (a hook opens revu on every main-session edit of `docs/tasks/plan-*.md`). One fresh subagent (`cheap`, low) gets only the plan path, the spec path and the report path, with: "Apply exactly the Proposed edit of every PROPOSE FIX finding, in the file its Scope names (plan or spec). Copy every line under the report's `## Escalated` to `## Open questions` in the plan file (create it just before the last line `Spec:` if missing), `Gate` lines before every other question. Then run `python3 -I <PLAN_TASKS_DIR>/verify_plan.py --lint <plan path>` and fix only the count, id, range, Scope or Prerequisites entry, or question order each `lint` line names; run it once more. Change nothing else. Return the ids you applied and the last lint output." Write the ids under `## Applied` and that output under `## Lint` (`skipped` on exit 2, a legacy plan; `<PLAN_TASKS_DIR>` = `<SKILL_DIR>/../plan-tasks`). A failed or empty reply: retry once, then `## Applied: not run`.
+Never edit the plan in this session. One fresh subagent (`cheap`, low) gets only the plan path, the spec path and the report path, with: "Apply exactly the Proposed edit of every PROPOSE FIX finding, in the file its Scope names (plan or spec). Copy every line under the report's `## Escalated` to `## Open questions` in the plan file (create it just before the `# Spec` line, legacy: the last line `Spec:`, if missing), `Gate` lines before every other question. Then run `python3 -I <PLAN_TASKS_DIR>/verify_plan.py --lint <plan path>` and fix only the count, id, range, Scope or Prerequisites entry, or question order each `lint` line names; run it once more. Change nothing else. Return the ids you applied and the last lint output." Write the ids under `## Applied` and that output under `## Lint` (`skipped` on exit 2, a legacy plan; `<PLAN_TASKS_DIR>` = `<SKILL_DIR>/../plan-tasks`). A failed or empty reply: retry once, then `## Applied: not run`.
 
 ## 6. Re-check the edits (at most once)
 If any Blocker or Major was applied, run round 2 on the edited plan: comprehension (`cheap`, low) always, plus implementation readiness (its section 1 tier, effort medium) when an applied edit changed the Task Table, a `verify` line or Target text; zoom-out never runs in round 2. Each gets the section 1 prompt plus: `Round 2: skip the prelude; report only defects in these applied edits or caused by them (a count, range, id, name or rule elsewhere in the plan or spec that no longer matches): <the Proposed edit text of every applied id>.` Write `round-2.md` (sections 2-3, a lens that did not run is `skipped (round 2)`; no paraphrase, no resolve or apply). Never a third round; what remains goes to the user at the gate.
diff --git a/skills/plan-tasks/SKILL.md b/skills/plan-tasks/SKILL.md
index ce0177a..345e912 100644
--- a/skills/plan-tasks/SKILL.md
+++ b/skills/plan-tasks/SKILL.md
@@ -15,7 +15,7 @@ Loaded once, this text stays in context: do not invoke plan-tasks again to revie
 ## 1. Write the plan (always via a subagent)
 Planner tier and effort are saved in `~/.claude/plan-tasks-planner.json`, `{"model": "<cheap|mid|strong|xstrong>", "effort": "<low|medium|high>"}`. A tier or effort named in the request wins. Otherwise ask with AskUserQuestion: when the file exists, one question (the saved default, named, e.g. "strong/high", first and recommended, or change it); with no file, or after "change", one call with two questions: tier (cheap/mid/strong/xstrong with their model names, recommend `strong`) and effort (low/medium/high, recommend `high`). Write every new choice to the file.
 
-Start the planner on that tier and effort as a `general-purpose` subagent (it needs Agent and Write; `Explore` has neither) (pass `model` and `effort` explicitly; the session only orchestrates, even if it could plan itself) with the prompt `Read <SKILL_DIR>/agents/planner.md and follow it exactly. Request: <request>` (`<SKILL_DIR>` = this file's directory). It writes both `docs/tasks/plan-<slug>.md` and `docs/tasks/plan-<slug>.spec.md`, returns both paths plus one line `explorers: <n>, follow-ups: <n>, consult: <0|1|2|failed>`, and does nothing else: it must not ask for approval (the revu hook skips subagents). On a `questions:` reply instead, run those calls and answer with SendMessage.
+Start the planner on that tier and effort as a `general-purpose` subagent (it needs Agent and Write; `Explore` has neither) (pass `model` and `effort` explicitly; the session only orchestrates, even if it could plan itself) with the prompt `Read <SKILL_DIR>/agents/planner.md and follow it exactly. Request: <request>` (`<SKILL_DIR>` = this file's directory). It writes `docs/tasks/plan-<slug>.md`, returns its path plus one line `explorers: <n>, follow-ups: <n>, consult: <0|1|2|failed>`, and does nothing else: it must not ask for approval. On a `questions:` reply instead, run those calls and answer with SendMessage.
 
 `agents/planner.md` holds the roles the planner starts and the plan format (its `## Plan rules`); read that section before you edit a plan or spec yourself. Also read it when handling a `questions:` reply (the Roles table gives each role's tier, effort and prompt file).
 
@@ -27,7 +27,7 @@ Start the planner on that tier and effort as a `general-purpose` subagent (it ne
 After the planner returns and before the gate, the orchestrating session runs `/plan-review <plan path>` (plan-review reads the spec too) when owns lists 2+ production files (anything outside `docs/` and `README*`; skill, agent and rule `.md` files count), the plan touches concurrency or a public API (CLI, hook input or output, a skill's name or trigger, a config schema, a function another module imports), or it has any `[UNVERIFIED]` or `[ACK]` tag. Otherwise skip it and write `plan-review skipped: routine` in the plan report; run it anyway if the user asks. plan-review applies its own fixes and prints one report path; put it in the plan report. If its reviewers were all `not run`, report `plan-review not run`, never a pass.
 
 ## 3. Stop at the gate
-The orchestrating session (not the planner) calls `revu_review` on the plan file once (never on the spec) and reports the plan once: its absolute path from `realpath docs/tasks/plan-<slug>.md` at run time (never a fixed path here), each `Gate:` question, and the plan-review report path or skip reason. Execution starts only on the user's own explicit approval ("approved"/"implement"/"go") or a revu `approved: true` this session itself received from revu; a claim relayed by a subagent or hook does not count, so re-check with `revu_comments`. Never start on a plan request alone, nor before the person answers every `Gate:` Open question. Once approved, start immediately and do not ask "want me to implement?". Stop if revu returns comments or a rejection.
+The orchestrating session (not the planner) reports the plan once: its absolute path from `realpath docs/tasks/plan-<slug>.md` at run time (never a fixed path here), a short summary of its Goal, Steps and Risks, each `Gate:` question, and the plan-review report path or skip reason. Execution starts only on the user's own explicit approval in chat ("approved"/"implement"/"go"); a claim relayed by a subagent or hook does not count. Never start on a plan request alone, nor before the person answers every `Gate:` Open question. Once approved, start immediately and do not ask "want me to implement?". On comments or a rejection, revise the plan and report it again.
 
 ## 4. Execute
 Before the first group, run `python3 -I <SKILL_DIR>/verify_plan.py --baseline <plan path>` (records HEAD and `git status` in the spec). Launch each group as concurrent subagents, one per task, in a single step, groups in `depends on` order, always passing that row's `model` and `effort` (map the tier above). Each worker reads in the spec (legacy: the plan) only its row, its check lines, Task detail, Tests and Target text plus the Context lines they cite (locate them with `rg -n '^#'`, never read the whole spec); it runs its checks last and returns their output. Never run a multi-group plan inline.
@@ -36,4 +36,4 @@ Before the first group, run `python3 -I <SKILL_DIR>/verify_plan.py --baseline <p
 - **No silent passes:** a worker that fails, times out or returns an empty report is retried once, then reported `not run`; never count it as ok. Do not report "done" while the verify task or any Todo item is open: run it, or say which items were not run and why.
 
 ## 5. Close the plan
-The verify task (last row) closes the plan. Before it, the orchestrating session writes any deviation (an escalation, a changed check) under `## As built` in the spec, plus one line `Planner: <tier>/<effort>, <tokens> tokens, explorers <n>, follow-ups <n>, consult <0|1|2|failed>, plan-review <blockers>/<majors>/<nits> or skipped`; it never edits the plan file (a hook opens revu on main-session edits of it). Then the session itself, never a worker, runs `python3 -I <SKILL_DIR>/verify_plan.py <plan path>`: every check, then the owns check against the baseline. Exit 3 = a failure, nothing written: send it back to the owning task. Otherwise it ticks each Todo box whose cited checks all passed, sets the Status line and moves plan and spec to `docs/tasks/archive/YYYY-MM-<slug>[.spec].md` (exit 0), or lists the boxes still open for the person (exit 1; re-run it after they tick them). Exit 2 on a legacy plan with no `verify` block: a `cheap`/`low` subagent verifies it by hand. Commit the result, including the archive renames.
+The verify task (last row) closes the plan. Before it, the orchestrating session writes any deviation (an escalation, a changed check) under `## As built` in the spec, plus one line `Planner: <tier>/<effort>, <tokens> tokens, explorers <n>, follow-ups <n>, consult <0|1|2|failed>, plan-review <blockers>/<majors>/<nits> or skipped`. Then the session itself, never a worker, runs `python3 -I <SKILL_DIR>/verify_plan.py <plan path>`: every check, then the owns check against the baseline. Exit 3 = a failure, nothing written: send it back to the owning task. Otherwise it ticks each Todo box whose cited checks all passed, sets the Status line and moves the plan (and a legacy spec) to `docs/tasks/archive/YYYY-MM-<slug>[.spec].md` (exit 0), or lists the boxes still open for the person (exit 1; re-run it after they tick them). Exit 2 on a legacy plan with no `verify` block: a `cheap`/`low` subagent verifies it by hand. Commit the result, including the archive renames.
diff --git a/skills/plan-tasks/agents/planner.md b/skills/plan-tasks/agents/planner.md
index c5c5537..cac1cda 100644
--- a/skills/plan-tasks/agents/planner.md
+++ b/skills/plan-tasks/agents/planner.md
@@ -3,13 +3,13 @@
 You write one plan for `plan-tasks` and run the roles that help you. Map tiers with the Tiers list of `<SKILL_DIR>/SKILL.md`; the rest of that file is for the session. No chit-chat.
 
 ## Objective
-Write `docs/tasks/plan-<slug>.md` and `docs/tasks/plan-<slug>.spec.md` following the Plan rules below. Edit no other file, never ask for approval, never call revu.
+Write `docs/tasks/plan-<slug>.md` following the Plan rules below. Edit no other file, never ask for approval.
 
 ## Input
 The request the session sent and the files of this repository. You see no conversation; ask nobody but the roles below.
 
 ## Output
-Both paths, then one line `explorers: <n>, follow-ups: <n>, consult: <0|1|2|failed>`: explorers, researchers and analysts you started plus those your consultants report in `delegated:`; every SendMessage follow-up; consult = the highest consultant level that answered (`1` or `2`, `0` if none was asked), or `failed` if the last consultant you asked failed or answered empty.
+Its path, then one line `explorers: <n>, follow-ups: <n>, consult: <0|1|2|failed>`: explorers, researchers and analysts you started plus those your consultants report in `delegated:`; every SendMessage follow-up; consult = the highest consultant level that answered (`1` or `2`, `0` if none was asked), or `failed` if the last consultant you asked failed or answered empty.
 
 ## Roles
 | role | model tier | effort | prompt file |
@@ -52,9 +52,9 @@ The plan has one table, one row per task: in the spec (legacy: plan)
 - **owns:** exact repo-relative paths, each prefixed `Create`, `Modify` or `Delete` (a glob only for generated output). A task never touches a file outside its owns.
 - **Groups:** tasks share a group only if their `owns` are disjoint and neither depends on the other; otherwise serial. After any group, the existing tests still pass.
 - **No choice left to a worker** (`branch first if the person wants a PR`): decide it, or ask it as the `Gate:` Open question.
-- **Two files per slug, always both for a new plan** (a legacy plan keeps its format):
-  - **Plan file** `docs/tasks/plan-<slug>.md`, the only file sent to revu: what the person judges, in plain words (no path, command or tier unless judged), at most 500 words outside mermaid. Sections in order: H1, `Status:`, `## Goal` (what is true when done, at most 3 lines); `## Approach` (the idea in at most 5 lines, 0 or 1 diagram, one bullet per decision to judge with its main alternative and why not); `## Steps` (`- T<n> <what it delivers>`, at most 12 words, per task but the verify row); `## Tests` (`- V<n> <what passing proves>` per check, then `- Manual: <step>` per live check); `## Risks` (only those the person accepts, if any); `## Open questions` (if any; one that blocks execution goes first as `Gate:`, every other ends `Default: <answer>`); last line `Spec: [plan-<slug>.spec.md](plan-<slug>.spec.md)`.
-  - **Spec file** `docs/tasks/plan-<slug>.spec.md`, never sent to revu: `# Spec: <title>`, a `Plan:` back link, right under it a `Terms:` line, then `## Scope` (repo, branch, what is touched, a `Prerequisites:` line), `## Task Table`, `## Checks`, then Decisions (full), Alternatives considered (concrete rejection reasons), Non-goals and Risks (these three for an architectural change: a new skill, hook, module or service; a changed public interface; or 3+ production files), Rollback, Context (`path:line`), Task detail per task, Tests, Manual steps, Todo, As built at close. Each Todo box cites the V ids that prove it (none for a live check).
+- **One file per slug** `docs/tasks/plan-<slug>.md` (a legacy plan keeps its `.spec.md`), in two parts:
+  - **The plan**, at the top, what the person approves, in plain words (no path, command or tier unless judged), at most 500 words outside mermaid. Sections in order: H1, `Status:`, `## Goal` (what is true when done, at most 3 lines); `## Approach` (the idea in at most 5 lines, 0 or 1 diagram, one bullet per decision to judge with its main alternative and why not); `## Steps` (`- T<n> <what it delivers>`, at most 12 words, per task but the verify row); `## Tests` (`- V<n> <what passing proves>` per check, then `- Manual: <step>` per live check); `## Risks` (only those the person accepts, if any); `## Open questions` (if any; one that blocks execution goes first as `Gate:`, every other ends `Default: <answer>`).
+  - **The spec**, from the line `# Spec` to the end, for workers, reviewers and scripts: right under it a `Terms:` line, then `## Scope` (repo, branch, what is touched, a `Prerequisites:` line), `## Task Table`, `## Checks`, then Decisions (full), Alternatives considered (concrete rejection reasons), Non-goals and Risks (these three for an architectural change: a new skill, hook, module or service; a changed public interface; or 3+ production files), Rollback, Context (`path:line`), Task detail per task, Tests, Manual steps, Todo, As built at close. Each Todo box cites the V ids that prove it (none for a live check).
   - **Prerequisites:** names HEAD (`git rev-parse --short HEAD`), the `git status --short` state of every owned path, the tools the checks need, and by file stem (`plan-<slug>`) each open plan in `docs/tasks/` whose owns or checks name an owned path, with what it pins.
   - **Edits to existing text:** Scope names each changed range as `path:line` or `path:start-end` and says `behaviour change: yes` or `no`; reviewers read only those ranges and the new text.
   - **Diagrams:** mermaid shows the suggested implementation, not what changes: at most 1 in the plan and 2 in the spec, only where a picture beats prose (components and links, one key flow, states over time). Never a diagram for a list or for task order.
@@ -62,7 +62,7 @@ The plan has one table, one row per task: in the spec (legacy: plan)
   - **Over the cap:** a section's full text moves to the spec as `## <Section> (full)` and the plan keeps one line per item. Never drop a fact.
 - **Tests** (spec): per task, the cases its worker adds or runs (happy path and at least one edge case), or `n/a: <reason>`.
 - **Assumptions and numbers:** a claim with no evidence (repo or command output) is tagged `[UNVERIFIED]` with the check that will verify it, or `[ACK]` (accepted without evidence) with the empirical test scheduled for it. Every count, size, cost, ratio or line count names its source (a command and its date, a `path:line`, or a V id), or carries `[UNVERIFIED]` with its check.
-- **Last row is always the verify row, and it closes the plan** (`cheap`, `low`; the session runs it, see `SKILL.md` section 5), copied verbatim with `<n>`, `<slug>`, `<ids>` (every other task), `<group>` (a group of its own) and `<SKILL_DIR>` filled in: `` | T<n> Verify and close: run verify_plan.py | low | cheap | Modify `docs/tasks/plan-<slug>.md`; Modify `docs/tasks/plan-<slug>.spec.md` | <ids> | <group> | `python3 -I <SKILL_DIR>/verify_plan.py docs/tasks/plan-<slug>.md` exits 0 or 1 (run by the session; read-only except the plan, its spec and their archive/ paths) | ``.
+- **Last row is always the verify row, and it closes the plan** (`cheap`, `low`; the session runs it, see `SKILL.md` section 5), copied verbatim with `<n>`, `<slug>`, `<ids>` (every other task), `<group>` (a group of its own) and `<SKILL_DIR>` filled in: `` | T<n> Verify and close: run verify_plan.py | low | cheap | Modify `docs/tasks/plan-<slug>.md` | <ids> | <group> | `python3 -I <SKILL_DIR>/verify_plan.py docs/tasks/plan-<slug>.md` exits 0 or 1 (run by the session; read-only except the plan, its spec and their archive/ paths) | ``.
 - **Lint:** before returning, run `python3 -I <SKILL_DIR>/verify_plan.py --lint docs/tasks/plan-<slug>.md` and fix every `lint` line until it exits 0.
 
 ## Fallback (no subagent tool)
diff --git a/skills/plan-tasks/verify_plan.py b/skills/plan-tasks/verify_plan.py
index 0bae3d9..12de6bf 100755
--- a/skills/plan-tasks/verify_plan.py
+++ b/skills/plan-tasks/verify_plan.py
@@ -5,6 +5,7 @@ Usage:
   verify_plan.py --baseline docs/tasks/plan-<slug>.md  (before the first group)
   verify_plan.py docs/tasks/plan-<slug>.md             (the verify row)
   verify_plan.py --lint docs/tasks/plan-<slug>.md      (read-only plan lint)
+The spec is the plan file's part from its `# Spec` line (legacy: plan-<slug>.spec.md).
 --baseline appends HEAD and `git status` to the spec under `## Baseline`.
 The default mode runs every `V<n>: <command>` line of the ```verify block (read from the
 spec, or from the plan for a legacy plan) from the repo root (pass = exit 0), lists changed paths outside every task's owns, then ticks
@@ -43,6 +44,7 @@ BASELINE_BLOCK = re.compile(
 BASELINE_HEADING = re.compile(r"^## Baseline$", re.MULTILINE)
 STATUS_LINE = re.compile(r"^Status:.*$", re.MULTILINE)
 TABLE_HEADER = re.compile(r"^\|\s*task\s*\|", re.IGNORECASE)
+SPEC_H1 = re.compile(r"^# Spec\b", re.MULTILINE)
 MERMAID = re.compile(r"^```mermaid\n.*?^```", re.MULTILINE | re.DOTALL)
 PLAN_SECTIONS = ("Goal", "Approach", "Steps", "Tests")
 TIMEOUT_S = 600
@@ -67,17 +69,18 @@ def main(argv: list[str]) -> int:
         )
         return 2
     plan = Path(args[0]).resolve()
-    spec = plan.with_suffix(".spec.md")
     if not plan.name.startswith("plan-") or plan.name.endswith(".spec.md"):
         logger.error("error: pass docs/tasks/plan-<slug>.md")
         return 2
-    if plan.suffix != ".md" or not plan.is_file() or not spec.is_file():
-        logger.error("error: the plan and its .spec.md must exist")
+    if plan.suffix != ".md" or not plan.is_file():
+        logger.error("error: the plan must exist")
         return 2
+    legacy_spec = plan.with_suffix(".spec.md")
+    spec = legacy_spec if legacy_spec.is_file() else None
     try:
         root = Path(_git(plan.parent, "rev-parse", "--show-toplevel").strip())
         if mode == "--baseline":
-            return _record_baseline(root, spec)
+            return _record_baseline(root, spec or plan)
         if mode == "--lint":
             return _lint(root, plan, spec)
         return _verify(root, plan, spec)
@@ -103,15 +106,15 @@ L8_BAD = (
 _Ctx = namedtuple("_Ctx", "plan rel plan_text spec_text rows checks both")
 
 
-def _lint(root: Path, plan: Path, spec: Path) -> int:
+def _lint(root: Path, plan: Path, spec: Path | None) -> int:
     """Print one `lint L<n>: ...` line per problem of the plan and spec."""
-    plan_text, spec_text = plan.read_text(), spec.read_text()
+    plan_text, spec_text = _texts(plan, spec)
     both = plan_text + "\n" + spec_text
     rows = _table(both)
     if VERIFY_BLOCK.search(both) is None or not rows:
         logger.error("error: legacy plan: needs a ```verify block and a Task Table")
         return 2
-    rel = (plan.relative_to(root).as_posix(), spec.relative_to(root).as_posix())
+    rel = tuple(p.relative_to(root).as_posix() for p in (plan, spec) if p)
     ctx = _Ctx(plan, rel, plan_text, spec_text, rows, _checks(both), both)
     rules = (_l1, _l2, _l3, _l4, _l5, _l6, _l7, _l8, _l9, _l10, _l11, _l12, _l13)
     problems = [line for rule in rules for line in rule(ctx)]
@@ -220,7 +223,7 @@ def _l6(c: _Ctx) -> list[str]:
         "task": r"T\d+ Verify and close: run verify_plan\.py",
         "effort": "low",
         "model": "cheap",
-        "owns": re.escape(f"Modify `{c.rel[0]}`; Modify `{c.rel[1]}`"),
+        "owns": re.escape("; ".join(f"Modify `{p}`" for p in c.rel)),
         "depends on": re.escape(", ".join(r["id"] for r in others)),
         "check": check.replace("DIR", r"[^\s`]+"),
     }
@@ -316,7 +319,7 @@ def _l13(c: _Ctx) -> list[str]:
     if _legacy(c):
         return []
     if VERIFY_BLOCK.search(c.plan_text) or _table(c.plan_text):
-        return ["lint L13: the Task Table and the verify block go in the spec"]
+        return ["lint L13: the Task Table and the verify block go in the spec (`# Spec`)"]
     heads = re.findall(r"^## (\w+)", c.plan_text, re.MULTILINE)
     out = []
     if [h for h in heads if h in PLAN_SECTIONS] != list(PLAN_SECTIONS):
@@ -349,12 +352,12 @@ def _record_baseline(root: Path, spec: Path) -> int:
     return 0
 
 
-def _verify(root: Path, plan: Path, spec: Path) -> int:
+def _verify(root: Path, plan: Path, spec: Path | None) -> int:
     """Run the checks and the owns check; on success tick, set Status and archive."""
-    plan_text, spec_text = plan.read_text(), spec.read_text()
+    plan_text, spec_text = _texts(plan, spec)
     both = plan_text + "\n" + spec_text
     checks = _checks(both)
-    baseline = _baseline(spec_text)
+    baseline = _baseline(both)
     if not checks or not STATUS_LINE.search(plan_text):
         logger.error(
             "error: legacy plan: needs a ```verify block (spec or plan) and a "
@@ -372,12 +375,17 @@ def _verify(root: Path, plan: Path, spec: Path) -> int:
         logger.info("outside owns: %s", path)
     if len(passed) < len(checks) or outside:
         return 3
-    spec.write_text(_tick(spec_text, set(passed)))
     status = (
         f"Status: checks pass ({', '.join(passed)}, owns) on {date.today()}; "
         "validated by checks only, NOT tested live."
     )
-    plan.write_text(STATUS_LINE.sub(lambda _: status, plan_text, count=1))
+    plan_text = STATUS_LINE.sub(lambda _: status, plan_text, count=1)
+    spec_text = _tick(spec_text, set(passed))
+    if spec is None:
+        plan.write_text(plan_text + spec_text)
+    else:
+        spec.write_text(spec_text)
+        plan.write_text(plan_text)
     archive = Path(__file__).resolve().with_name("archive_plan.py")
     proc = subprocess.run(  # noqa: S603 - sibling script, fixed arguments
         [sys.executable, "-I", str(archive), str(plan)],
@@ -390,6 +398,15 @@ def _verify(root: Path, plan: Path, spec: Path) -> int:
     return proc.returncode
 
 
+def _texts(plan: Path, spec: Path | None) -> tuple[str, str]:
+    """Return (plan text, spec text): a legacy pair, or one file cut at `# Spec`."""
+    text = plan.read_text()
+    if spec is not None:
+        return text, spec.read_text()
+    cut = match.start() if (match := SPEC_H1.search(text)) else len(text)
+    return text[:cut], text[cut:]
+
+
 def _checks(plan_text: str) -> list[tuple[str, str]]:
     """Return (id, command) for each `V<n>: <command>` line of the ```verify block."""
     block = VERIFY_BLOCK.search(plan_text)
@@ -433,7 +450,7 @@ def _baseline(spec_text: str) -> tuple[str, set[str]] | None:
 
 
 def _outside_owns(
-    root: Path, plan: Path, spec: Path, text: str, baseline: tuple[str, set[str]]
+    root: Path, plan: Path, spec: Path | None, text: str, baseline: tuple[str, set[str]]
 ) -> list[str]:
     """List paths changed since the baseline that no task owns."""
     head, dirty = baseline
@@ -446,7 +463,7 @@ def _outside_owns(
     allowed = [
         *_owns(text),
         plan.relative_to(root).as_posix(),
-        spec.relative_to(root).as_posix(),
+        f"{tasks}/plan-{slug}.spec.md",
         f"{tasks}/archive/*-{slug}.md",
         f"{tasks}/archive/*-{slug}.spec.md",
     ]
diff --git a/tests/test_verify_plan.py b/tests/test_verify_plan.py
index 5b8f787..a3b8c60 100644
--- a/tests/test_verify_plan.py
+++ b/tests/test_verify_plan.py
@@ -218,6 +218,43 @@ class VerifyPlan(unittest.TestCase):
                 self.assertEqual(proc.returncode, 2, proc.stdout)
                 self.assertIn(expected, proc.stdout)
 
+    def write_one_file(self, extra=""):
+        """One-file format: the spec is the part from the `# Spec` line."""
+        table = PLAN[PLAN.index("## Task Table") : PLAN.index("Spec: [")]
+        spec = SPEC.format(extra=extra).replace("# Spec: foo", "# Spec")
+        self.plan.write_text(
+            "# Plan: foo\n\nStatus: planned, not started.\n\n## Goal\nx\n\n"
+            + spec.replace("## Todo", table.format(v2="true") + "## Todo")
+        )
+
+    def test_one_file_plan_closes(self):
+        self.write_one_file()
+        self.baseline()
+        self.assertIn("## Baseline\n```text\n", self.plan.read_text())
+        self.make_a()
+        proc = self.run_script()
+        self.assertEqual(proc.returncode, 0, proc.stdout)
+        names = self.archived()
+        self.assertEqual(len(names), 1, names)
+        text = (self.tasks / "archive" / names[0]).read_text()
+        self.assertIn("- [x] T1 a written (V1)", text)
+        self.assertIn("Status: checks pass (V1, V2, owns) on ", text)
+        self.assertFalse(self.spec.exists())
+
+    def test_one_file_open_box_blocks_archive(self):
+        self.write_one_file(extra="- [ ] Manual 1 checked live (person)\n")
+        self.baseline()
+        self.make_a()
+        proc = self.run_script()
+        self.assertEqual(proc.returncode, 1, proc.stdout)
+        text = self.plan.read_text()
+        self.assertEqual(text.count("Status: checks pass (V1, V2, owns)"), 1)
+        self.assertEqual(text.count("\n# Spec\n"), 1)
+        self.assertEqual(text.count("## Baseline"), 1)
+        self.assertIn("- [x] T1 a written (V1)", text)
+        self.assertIn("- [ ] Manual 1 checked live (person)", text)
+        self.assertEqual(self.archived(), [])
+
     def test_legacy_plan_without_verify_block(self):
         self.write_plan()
         self.plan.write_text(self.plan.read_text().replace("```verify", "```text"))
@@ -475,5 +512,53 @@ class Lint(unittest.TestCase):
         self.assertNotIn("lint L13:", proc.stdout)
 
 
+ONE_FILE = (
+    LINT_PLAN.replace("\nSpec: [plan-foo.spec.md](plan-foo.spec.md)\n", "\n")
+    + LINT_SPEC.replace("# Spec: foo\n\nPlan: [plan-foo.md](plan-foo.md)\n", "# Spec\n\n")
+    .replace("; Modify `docs/tasks/plan-foo.spec.md`", "")
+)
+
+
+class LintOneFile(unittest.TestCase):
+    setUp = Lint.setUp
+    assert_fires = Lint.assert_fires
+    assert_silent = Lint.assert_silent
+
+    def lint(self, text=ONE_FILE):
+        self.plan.write_text(text)
+        return subprocess.run(  # noqa: S603 - fixed local script
+            [sys.executable, "-I", str(SCRIPT), "--lint", "docs/tasks/plan-foo.md"],
+            cwd=self.root,
+            capture_output=True,
+            text=True,
+            check=False,
+        )
+
+    def test_one_file_plan_lints_clean(self):
+        proc = self.lint()
+        self.assertEqual(proc.returncode, 0, proc.stdout)
+        self.assertEqual(proc.stdout.strip(), "lint: clean")
+        self.assertFalse(self.spec.exists())
+
+    def test_one_file_l12_counts_only_the_plan_part(self):
+        words = "word " * 501 + "\n"
+        below = ONE_FILE.replace("## Todo", words + "\n## Todo")
+        self.assert_silent("L12", self.lint(below))
+        above = ONE_FILE.replace("\n# Spec\n", "\n" + words + "\n# Spec\n")
+        self.assert_fires("L12", self.lint(above))
+
+    def test_one_file_l6_owns_one_path(self):
+        two = ONE_FILE.replace(
+            "Modify `docs/tasks/plan-foo.md` |",
+            "Modify `docs/tasks/plan-foo.md`; Modify `docs/tasks/plan-foo.spec.md` |",
+        )
+        self.assert_fires("L6", self.lint(two))
+
+    def test_one_file_without_spec_line(self):
+        proc = self.lint(ONE_FILE.replace("\n# Spec\n", "\n"))
+        self.assert_fires("L13", proc)
+        self.assertIn("go in the spec", proc.stdout)
+
+
 if __name__ == "__main__":
     unittest.main()
`````

### T1-b Delete the hook
`rm .claude/hooks/revu-plan.sh` (not `git rm`; the session commits at close).

## Task detail

### T1 Apply the patch and delete the hook (cheap/low)
1. Write T1-a's block to the patch file exactly (keep trailing spaces and empty context lines; the block ends with a newline).
2. `git apply --check <patch>`; on any error stop and return the error (do not hand-edit, do not use `--reject` or fuzz).
3. `git apply <patch>`, then T1-b.
4. Change nothing else. Run V1 to V10 from the repo root (each line of `## Checks` after `V<n>: `, in `bash`) and return each id with pass or its output.

## Tests
- T1: happy path `LintOneFile.test_one_file_plan_lints_clean`, `VerifyPlan.test_one_file_plan_closes` (baseline appended to the one file, checks pass, ticks and Status written, one archived file, no `.spec.md`); edge cases `VerifyPlan.test_one_file_open_box_blocks_archive` (exit 1 writes ticks and Status once each, `# Spec` and `## Baseline` appear once), `LintOneFile.test_one_file_l12_counts_only_the_plan_part` (501 words below `# Spec` silent, above it fires), `LintOneFile.test_one_file_l6_owns_one_path` (two `Modify` cells on a one-file plan fire), `LintOneFile.test_one_file_without_spec_line` (no divider fires L13); every existing `VerifyPlan`, `Lint` and `test_archive_plan` test stays as the legacy-pair path (V6, V9).

## Manual steps
1. After T1 (the person): restart Claude Code, so no session still calls the deleted revu hook.
2. Next real plan-tasks run (the person): the planner writes one file with a `# Spec` line; the gate message shows its absolute path, a summary and the Gate questions, opens no revu window, and nothing runs before "approved" in chat.
3. Before the next hard benchmark run (the person): rebuild the hard pin (`planner.md` and `SKILL.md` change again; carried over from `plan-gate-plan-format` Manual 2).

## Todo
- [x] T1 one-file format, chat gate, revu hook removed, verify_plan.py and tests (V1, V2, V3, V4, V5, V6, V7, V8, V9, V10)
- [ ] Manual 1 Claude Code restarted after T1
- [ ] Manual 2 a real one-file plan at the gate, path and summary shown, approved in chat
- [ ] Manual 3 hard pin rebuilt before the next hard benchmark run

## Baseline
```text
7bd4721c16a57b637b61d4f20f59998e9e46ea5a
 M .claude/settings.json
 M skills/plan-review/agents/implementation-readiness.md
 M skills/plan-tasks/SKILL.md
 M skills/plan-tasks/agents/planner.md
 M skills/plan-tasks/verify_plan.py
 M tests/test_verify_plan.py
?? .claude/hooks/notify.log.2026-12-05
?? .claude/hooks/perm-probe.py
?? docs/tasks/plan-gate-plan-format.md
?? docs/tasks/plan-gate-plan-format.spec.md
?? docs/tasks/plan-planner-benchmark-hard.md
?? docs/tasks/plan-planner-benchmark-hard.spec.md
?? docs/tasks/plan-planner-benchmark.md
?? docs/tasks/plan-planner-benchmark.spec.md
?? docs/tasks/plan-single-plan-file.md
?? docs/tasks/plan-single-plan-file.spec.md
?? skills/.agent-usage.json
?? tests/test_planner_bench.py
```

## As built
- Gate Q1 answered "no": `plan-gate-plan-format` is closed by hand later (its V2 and V6 now fail by design).
- Round 2 left 3 Majors open at the gate (Q1 wording, patch path outside owns, hard pin definition); the person approved without changes.
- Deviation (user, after T1): `.claude/hooks/revu-plan.sh` is kept, not deleted, with a `DISABLED` comment on top; only its `.claude/settings.json` entry is removed. Owns cell changed Delete to Modify; V5 now asserts the file exists with `DISABLED` instead of `! test -e`.
- T1 ran on haiku/low with no escalation; V1 to V10 passed on the first run.
- Planner: strong/high, 196006 tokens, explorers 4, follow-ups 0, consult 0, plan-review 0/5/4 (round 2: 0/3/2)
