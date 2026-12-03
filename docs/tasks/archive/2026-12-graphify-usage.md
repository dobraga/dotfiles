# Plan: graphify usage (fresh graph on git events, no Claude Code nudge hook)

Status: not implemented, superseded (2026-12-03): Q1 answered "remove graphify"; hints, git hooks and graph were removed in 3c3c998. Kept as the investigation record.

## Scope
- **Repo / branch:** dotfiles, `master`.
- **Touched:** new `tools/graphify-rebuild.sh` and `tests/test_graphify_rebuild.py`; one line each in `.gitignore` and `docs/tasks/lessons.md`; the graphify entry removed from `.claude/settings.json`; `.claude/hooks/graphify-bash-hint.sh` deleted; the local, untracked `.git/hooks/post-commit`, `post-checkout` and new `post-merge`.
- **Not touched:** the AGY hint (`.claude/hooks/graphify-hint.sh`, `.gemini/hooks.json`, `tests/test_agy_hooks.py`), `skills/graphify/**`, the graphify package version (0.8.18), the other uncommitted edits in the tree.
- **Findings** (spec: Evidence, Benchmark): the live graph has 11,106 nodes, of which 5,080 are `.claude/worktrees/` copies, 1,575 belong to 100 deleted files (e.g. `skills/kb-ask`) and 1,369 are stale nodes inside files that still exist. `verify_plan.py` is missing because its commit's hook hit the rebuild lock and skipped. `skills/plan-review/**` is in the graph, although it was suspected missing. A fresh build of the same tree has 3,228 nodes (2.6 MB instead of 10.6 MB) and takes 1.5 s; today's 2-file incremental update takes 5.2 s.
- **Benchmark:** on 5 questions about this repo, `rg` answered 5/5 in 22-335 tokens; `graphify query` answered 0/5 on the live graph and at best 2/5 (plus 1 partial) on a fresh graph, in 1,600-3,850 tokens.
- **Dry run** (planner, in a scratch clone with the live graph): the Target text applied by extraction passes V1-V12; the existing 214 tests stay OK.
- **Problem:** `graphify query "o que faz o verify_plan.py"` returned unrelated nodes (`skills/obsidian-cli`, `skills/kb-ask`), and the graph lacked `verify_plan.py` after its commit.
- **Before T1:** the session runs `python3 -I skills/plan-tasks/verify_plan.py --baseline docs/tasks/plan-graphify-usage.md`. V5 needs `uvx`; V7 and V8 need `graphify` and an existing `graphify-out/`; `flock` is optional (the script skips it when absent). All present at planning time.

## Diagrams
```mermaid
flowchart LR
  G["git commit / checkout / merge"] --> H[".git/hooks/post-*<br/>exec tools/graphify-rebuild.sh"]
  H -->|"no graphify-out/ or no CLI"| X["exit 0"]
  H --> D["nohup ... --wait, detached<br/>log ~/.cache/graphify-rebuild.log"]
  D --> L["flock graphify-out/.build/lock<br/>bursts run one after another"]
  L --> B["rm .build/graph.json<br/>GRAPHIFY_OUT=graphify-out/.build graphify update .<br/>AST only, ~1.5 s, .gitignore excludes .claude/worktrees/"]
  B --> M["mv GRAPH_REPORT.md, graph.json<br/>into graphify-out/ (rename)"]
  C["Claude Code session"] -.->|"on demand only: /graphify, graphify explain"| M
```

## Decisions
- D1 Exclude `.claude/worktrees/` with one line in `.gitignore`. graphify reads `.gitignore` when there is no `.graphifyignore`, and never reads `.git/info/exclude`, the only place the path is excluded today (spec: Evidence E3)
- D2 Rebuild from scratch, never patch: `tools/graphify-rebuild.sh` builds into `graphify-out/.build` after deleting any old `.build/graph.json`, then renames `graph.json` and `GRAPH_REPORT.md` into place. `graphify update` and the post-checkout path keep the nodes of deleted and ignored files forever (spec: E2, E4, E5)
- D3 The post-commit, post-checkout and new post-merge hooks call the script (`git pull` fires none of the first two). It runs detached and takes a blocking `flock`, so a second commit in the same second waits instead of being dropped, which is what lost `4805c15` (spec: E1)
- D4 No Claude Code hook for graphify. The PreToolUse Bash hint goes, and no PostToolUse, Stop or SessionStart hook is added: the hint points at a tool that lost 5/5 to `rg` even on a fresh graph, and each git rebuild already reads the uncommitted tree (spec: Benchmark, Claude Code hook options)
- D5 Reject graphify's own Claude Code hooks (`hooks/hooks.json` on branch v8: `hook-guard` on Bash|Grep, Read|Glob and SessionStart compact). They cost 0.11-0.16 s on every such tool call and up to about 1,100 nudge tokens per session, need graphify 0.9.125 (we run 0.8.18), and steer to `query` (spec: Upstream Claude Code hooks)
- D6 graphify stays usable on demand (the `/graphify` skill, `graphify explain` for a file outline). A lesson line records the stale-node and ignore-file traps and the benchmark rule (spec: Target text LESSON)

## Alternatives considered
- **`.graphifyignore`:** rejected; it replaces the `.gitignore` fallback (`detect.py:643-647`), so it would have to copy all 17 `.gitignore` lines and track them by hand.
- **Keep incremental hooks, add the ignore line:** rejected; the lock still drops commits, deletions in skipped commits are never evicted, and the 5,080 worktree nodes stay (measured: `graphify update` with the ignore kept 5,073).
- **`graphify update --force` in place:** rejected; `--force` only bypasses the shrink guard, and stale nodes are still kept (11,589 nodes after it).
- **`rm graph.json && graphify update .` in place:** rejected; there is no graph during the 1.5 s build, and none at all if the build fails. The side dir plus a rename costs two lines.
- **PostToolUse Edit|Write rebuild:** rejected; about 1.6 s of CPU per edit (the ty hook was just removed for per-edit cost), and the fresher graph has no consumer.
- **Stop or SessionStart hook (rebuild or staleness notice):** rejected; it costs per turn or 60-200 tokens per session, and query loses even on a fresh graph.
- **Bash hint only when the graph is fresh:** rejected; the fresh graph answered 0/5 right with 0.8.18.
- **Adopt or adapt the upstream `hook-guard`:** rejected (D5). It adds a Python process to every Bash, Grep, Read and Glob call; at 100 calls that is 11-16 s of hook latency.
- **Upgrade to graphify 0.9.125:** deferred (Q3). Its query finds better start nodes (2/5 right), but answers run 1,600-3,850 tokens and miss callers and config references.
- **Do nothing:** rejected; the graph keeps growing with stale nodes, and the hint keeps sending agents to wrong 1,500-token answers.

## Non-goals
- The AGY SessionStart hint and its test (Claude Code was the request; Q2).
- Editing `skills/graphify/SKILL.md`: it is a byte copy of the package's `skill.md`, which `graphify install` overwrites.
- Plain `rg` skips the hidden `.claude/` (benchmark Q3 found 0 hits without `--hidden`). A ripgrep config is a separate change.
- Cleaning the leftover `graphify-out/cache/` and `manifest.json` (gitignored, unused by the new path), LLM semantic extraction, and git hooks on Windows.

## Risks
- macOS and Windows Git Bash have no `flock`, so concurrent builds there are not serialised. [ACK] Not tested; this repo's graph is built on Linux.
- A rebase of N commits queues N serial builds, about 1.6 s each, in the background. Accepted: a foreground build would add 1.6 s to every commit, and the blocking lock is what stops a commit from being dropped.
- Rerunning `graphify hook install` appends its incremental block to our hooks again. V6 detects it; no repo script runs it.
- The git hooks are local and untracked: a new clone gets `tools/graphify-rebuild.sh` but no hook, and no install script wires it (`install_packages.sh` only installs the CLI). Accepted, as with today's hooks.
- The harness may refuse a subagent edit to `.claude/settings.json`. If so, the session applies the SETTINGS edit (spec: T1 step 5).
- A future graphify release could change how `GRAPHIFY_OUT` or `update` behaves. [UNVERIFIED] check: V3 runs the installed CLI on every test run.

## Task Table
| task | effort | model | owns | depends on | group | check |
|---|---|---|---|---|---|---|
| T1 Rebuild script, test, ignore line, git hooks, drop Bash hint | low | cheap | Create `tools/graphify-rebuild.sh`; Create `tests/test_graphify_rebuild.py`; Modify `.gitignore`; Modify `.claude/settings.json`; Delete `.claude/hooks/graphify-bash-hint.sh`; Modify `docs/tasks/lessons.md`; Modify `.git/hooks/post-commit`; Modify `.git/hooks/post-checkout`; Create `.git/hooks/post-merge` | - | A | V1-V12 |
| T2 Verify, set Status, archive (session runs verify_plan.py; exit 1 while the person's Manual boxes are open is expected) | low | cheap | Modify `docs/tasks/plan-graphify-usage.md`; Modify `docs/tasks/plan-graphify-usage.spec.md`; Create `docs/tasks/archive/2026-12-graphify-usage.md`; Create `docs/tasks/archive/2026-12-graphify-usage.spec.md` | T1 | B | V1-V12 |

## Checks
```verify
V1: grep -qxF '.claude/worktrees/' .gitignore
V2: test -x tools/graphify-rebuild.sh && sh -n tools/graphify-rebuild.sh && grep -qF 'GRAPHIFY_OUT=graphify-out/.build graphify update .' tools/graphify-rebuild.sh
V3: out=$(python3 -m unittest discover -v -s tests -p test_graphify_rebuild.py 2>&1) && printf '%s\n' "$out" | grep -q '^Ran 2 tests' && ! printf '%s\n' "$out" | grep -q 'skipped'
V4: out=$(python3 -m unittest discover -s tests 2>&1) && printf '%s\n' "$out" | grep -q '^OK'
V5: uvx ruff check --no-fix --extend-select B,SIM,UP,C4,PIE,RET,S --ignore S101 tests/test_graphify_rebuild.py && uvx ruff format --check tests/test_graphify_rebuild.py && python3 -I -c "import ast;ast.parse(open('tests/test_graphify_rebuild.py').read(),feature_version=(3,9))"
V6: for h in post-commit post-checkout post-merge; do test -x .git/hooks/$h && grep -q 'exec tools/graphify-rebuild.sh' .git/hooks/$h && ! grep -q '_rebuild_code' .git/hooks/$h || exit 1; done
V7: tools/graphify-rebuild.sh --wait >/dev/null 2>&1 && python3 -I -c "import json;n=json.load(open('graphify-out/graph.json'))['nodes'];s=[x.get('source_file') or '' for x in n];assert len(n)<6000,len(n);assert not any('.claude/worktrees/' in f or f.startswith('skills/kb-ask/') for f in s);assert 'skills/plan-tasks/verify_plan.py' in s"
V8: rm -f graphify-out/GRAPH_REPORT.md && sh .git/hooks/post-commit && for i in $(seq 30); do test -s graphify-out/GRAPH_REPORT.md && exit 0; sleep 1; done; exit 1
V9: ! test -e .claude/hooks/graphify-bash-hint.sh && ! grep -q graphify .claude/settings.json && python3 -I -c "import json;h=json.load(open('.claude/settings.json'))['hooks']['PreToolUse'];assert [c['command'] for x in h for c in x['hooks']]==['~/.claude/hooks/rtk-rewrite.sh'],h"
V10: git diff --quiet HEAD -- .claude/hooks/graphify-hint.sh .gemini/hooks.json tests/test_agy_hooks.py
V11: graphify query "o que faz o verify_plan.py" | grep -qF verify_plan.py
V12: grep -qF 'rebuild fresh into a side dir and rename (`tools/graphify-rebuild.sh`)' docs/tasks/lessons.md
```

## Rollback
Git hooks: `rm .git/hooks/post-commit .git/hooks/post-checkout .git/hooks/post-merge && graphify hook install`. Tracked files: `git restore .gitignore docs/tasks/lessons.md && rm tools/graphify-rebuild.sh tests/test_graphify_rebuild.py`, or `git revert <sha>` after the commit. Put the SETTINGS block back in `.claude/settings.json` by hand (the file has other uncommitted edits), and restore the untracked hint script from its full text in the spec (spec: Rollback (full)).

## Open questions
- **Q1:** Should graphify go entirely (`graphify hook uninstall`, delete `graphify-out/`), given the benchmark and 0 uses of the skill since 2026-11-29? Default: keep. It costs 0 tokens and about 1.6 s of background CPU per git event, and the skill still works on demand.
- **Q2:** Should the AGY SessionStart hint (`.claude/hooks/graphify-hint.sh`, same text, same evidence) be removed in a follow-up? Default: yes, as a separate change with its test.
- **Q3:** Should graphify be upgraded to 0.9.x? Default: no; its query was still beaten by `rg` on all 5 questions.
- **M2:** Should `graphify` be defined for a zero-context reader (the CLI, and the subcommands `update`, `query`, `explain`, `hook install`) in Scope and T1? Justification: the spec names the package and `skills/graphify/SKILL.md` documents it; only a zero-context reader lacks it.
- **M3:** Should "AGY" and "the ty hook" be defined in Scope, Non-goals and Alternatives? Justification: project conventions (`AGENTS.md`, `docs/tasks/lessons.md`, `.gemini/hooks.json`); zero-context readers only.
- **M6:** Should V9 explain that it protects the `rtk-rewrite` PreToolUse hook (`.claude/hooks/rtk-rewrite.sh`, see `docs/tasks/lessons.md`)? Justification: zero-context readers cannot tell what V9 protects.
- **M9:** Should V4 run only after the uncommitted test edits are committed, or be scoped so an unrelated failure cannot block T1? Justification: the full suite ran `Ran 214 tests ... OK` in the planning session after that edit; the session commits those edits before T1.
- **M11:** Should the work proceed as planned, or shrink to removing graphify (`graphify hook uninstall`, delete `graphify-out/`)? Justification: a decision for the user at the gate; Q1 already asks it.

Spec: [plan-graphify-usage.spec.md](plan-graphify-usage.spec.md)
