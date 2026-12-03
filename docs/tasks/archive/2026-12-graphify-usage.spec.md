# Spec: graphify usage (fresh graph on git events, no Claude Code nudge hook)

Plan: [plan-graphify-usage.md](plan-graphify-usage.md)

## Context

All numbers below were measured by the planner on 2026-12-03 with graphify 0.8.18 (`~/.local/share/uv/tools/graphifyy`, Python 3.14) unless marked 0.9.125. Rebuild measurements ran on a scratch copy of the repo (`rsync` without `.git` and `node_modules`), never on the live `graphify-out/`. Tokens are approximated as characters / 4 [ACK] (no tokenizer installed; the ratio is the same for both sides of every comparison).

### Current wiring
- `.git/hooks/post-commit:2-85` (one graphify block, written by `graphify hook install`): `CHANGED=$(git diff --name-only HEAD~1 HEAD)` (line 13), skips during rebase, merge and cherry-pick (lines 7-11), then detaches `python -c` calling `graphify.watch._rebuild_code(Path('.'), changed_paths=changed)` (lines 54-84) and writes `~/.cache/graphify-rebuild.log` with `>` (each run truncates it).
- `.git/hooks/post-checkout:2-84`: same detached rebuild on branch switch, but with `changed_paths=None` (full path, see E2). Only runs if `graphify-out/` exists.
- No `post-merge` hook: `git pull` (fast-forward or merge) does not touch the graph.
- `.claude/settings.json:57-65`: PreToolUse `Bash` entry running `~/.claude/hooks/graphify-bash-hint.sh` (uncommitted; `HEAD` has an inline version that fired on every search command, not once per session).
- `.claude/hooks/graphify-bash-hint.sh` (untracked, created 2026-12-03): on `grep|rg|find|fd|ack|ag` commands, once per session (marker in `$XDG_RUNTIME_DIR`), injects about 70 tokens telling the agent to use `graphify query` instead of grepping. Measured cost 0.00 s per call.
- AGY only: `.claude/hooks/graphify-hint.sh` (SessionStart, same text), wired in `.gemini/hooks.json:25-29`, tested in `tests/test_agy_hooks.py:185-207` and `:455`. Out of scope (Non-goals).
- `skills/graphify/SKILL.md` (1,156 lines) is byte-identical to the package's `graphify/skill.md` (`cmp` exit 0), so `graphify install` overwrites any edit; `skills/.usage.json` records 0 uses since 2026-11-29.
- `install_packages.sh:88-91` installs `graphifyy` with `uv tool install`; no repo script runs `graphify hook install`.

### Evidence
- **E1 Why `verify_plan.py` is missing.** Commits `ec5f040` (6 files, `skills/plan-review/**`) and `4805c15` (5 files, `verify_plan.py`, `test_verify_plan.py`) share the timestamp 13:09:51. Each post-commit launches a detached rebuild; `_rebuild_code` takes a non-blocking per-repo lock and returns "Rebuild already in progress - skipping" when it is held (`graphify/watch.py:321-327`). The log shows only the 6-file run ("6 file(s) changed", 11,106 nodes). So `skills/plan-review/**` is in the graph (6 source files, although it was suspected missing) and `4805c15`'s files were dropped. The skip line itself was overwritten by the other run's `>` redirect [ACK: inferred from the code path, the shared timestamp and the log; not reproduced].
- **E2 Stale nodes are never evicted.** `_rebuild_code` keeps every existing node whose id is not in the new AST output (`watch.py:403-420`); it evicts by source file only for paths named in `changed_paths`. `graphify update` and the post-checkout hook pass `changed_paths=None` (`__main__.py:2223-2260`), so they evict nothing. Live graph vs a fresh build of the same tree (3,228 nodes): 1,575 nodes from 100 files that no longer exist (e.g. `skills/kb-ask/SKILL.md`, `skills/kb-*/SKILL.md`, `.claude/mods/filetree/**`), 1,369 stale nodes inside files that still exist (old versions of `tools/revu/src/ui/vendor/marked.min.js`, `skills/graphify/SKILL.md`, `herdr-app/keys.json`, ...), 13 from now-ignored `skills/.evals.json`; and 13 current files missing (`skills/plan-tasks/verify_plan.py`, `tests/test_verify_plan.py`, `tests/test_archive_plan.py`, `bootstrap.ps1`, `skills/weekly-recap/SKILL.md`, ...). Symptom 1 (the Portuguese query landing in `skills/obsidian-cli` and `skills/kb-ask`) hits deleted kb-ask nodes and "Query ..." headings.
- **E3 Worktrees are indexed.** `.claude/worktrees/` is excluded only in `.git/info/exclude:11` (`**/.claude/worktrees/`). graphify reads `.graphifyignore`, falling back to `.gitignore` only when no `.graphifyignore` exists (`detect.py:643-647`); it never reads `.git/info/exclude`. Its hard skip list has `.worktrees` but not `.claude/worktrees` (`detect.py:538-557`). Live graph: 5,080 of 11,106 nodes (46%) come from `.claude/worktrees/adaptive-leaping-parrot/`. `detect()` on the copy: 266 code + 236 docs + 1,175 images in 2.54 s; with `.claude/worktrees/` excluded: 102 code + 133 docs + 0 images in 0.21 s. Appending `.claude/worktrees/` to the copy's `.gitignore` gives the same 102/133 (verified). `git ls-files .claude/worktrees` is empty, so the line changes nothing for git.
- **E4 Rebuild cost.**
  | run (scratch copy) | wall | nodes | worktree nodes | verify_plan nodes |
  |---|---|---|---|---|
  | today's incremental (`_rebuild_code(changed_paths=[2 files])`) on the live 11,106-node graph | 5.15 s | 11,146 | 5,080 | 44 |
  | `graphify update .` with ignore, existing graph kept | 3.44 s | 11,589 | 5,073 | 48 |
  | fresh build, no existing graph, warm AST cache | 1.63 s | 3,228 | 0 | 44 |
  | fresh build, cold cache | 1.52 s | 3,228 | 0 | 44 |
  | draft `tools/graphify-rebuild.sh --wait` | 1.64 s | 3,230 | 0 | present |
  | 3 parallel `--wait` runs (flock serialises them) | 4.74 s | 3,230 each | 0 | present |
  | 0.9.125 fresh build via `uvx` | 2.23 s | 2,502 | 0 | present |
  Fresh graph: 2.6 MB `graph.json` (live 10.6 MB), 64 KB `GRAPH_REPORT.md` (live 177 KB). The graph is AST-only: `graphify-out/cache/` holds only `ast/`, edges are 16,837 EXTRACTED + 147 INFERRED, no LLM extraction exists to lose, and no rebuild path here calls an LLM.
- **E5 Side-dir build works.** `GRAPHIFY_OUT` is read from the environment (`watch.py:11`, `cache.py:14`, `__main__.py:19`) and joined to the scan root, so `GRAPHIFY_OUT=graphify-out/.build graphify update .` builds into `graphify-out/.build` (skipped as input: `graphify-out` is in `_SKIP_DIRS`) and leaves `graphify-out/graph.json` untouched (md5 unchanged). A second run into the same dir with its `graph.json` present keeps stale nodes again (E2), so the script deletes `.build/graph.json` first. Negative control: in a temp repo, `graphify update .` over a graph holding a node of a missing `gone.py` keeps it (`['alpha.py', 'alpha.py', 'gone.py']`); the draft script drops it.

### Benchmark: `graphify query` vs `rg` on 5 questions about this repo
Graphs: "live" = today's `graphify-out/graph.json`; "clean" = fresh 0.8.18 build (3,228 nodes); "0.9" = fresh 0.9.125 build queried with 0.9.125. Default `--budget 2000`. Query wall time 0.13-0.22 s. Right = the output names the file or lines that answer it.

| # | question | rg command (tokens, right?) | live | clean | 0.9 |
|---|---|---|---|---|---|
| 1 | `o que faz o verify_plan.py` | `sed -n '1,/^import/p' skills/plan-tasks/verify_plan.py; rg -n '^def ' <same>` (335, right: docstring + functions) | 1,580, wrong (obsidian-cli, kb-ask) | 1,530, partial (its functions mixed with `skill_usage.py`) | 1,640, right (docstring node; 50 of 116 nodes shown) |
| 2 | `what does verify_plan.py do` | same (335, right) | 1,430, wrong (scheduler plans) | 1,540, partial | 1,615, right |
| 3 | `where is graphify-bash-hint.sh registered as a hook` | `rg -n --hidden graphify-bash-hint` (23, right: `.claude/settings.json:62`); without `--hidden` 0 hits | 710, wrong (worktree `main.js`) | 86, wrong (the script only) | 3,040, wrong (no `settings.json`) |
| 4 | `what calls archive_plan` | `rg -l archive_plan` (107, right: `verify_plan.py`, tests, plans) | 103, wrong (`calls` nodes in tests) | 120, wrong (the file only) | 3,850, wrong (no `verify_plan.py`, no test) |
| 5 | `how does revu render mermaid diagrams` | `rg -l -i mermaid tools/revu/src` (22) + `rg -n -i mermaid tools/revu/src/server.ts` (~120), right | 1,550, wrong | 1,530, wrong (plans' "Diagrams" headings) | 1,620, partial (`mermaidCache`, `renderMermaid()`, plus `md_to_pdf` noise) |

Also: `graphify explain "verify_plan.py"` (clean) = 166 tokens, a correct function list, about what `rg -n '^def '` gives in 100. `graphify path "verify_plan.py" "archive_plan.py"` = "via `datetime`" (both import it), which misleads: the real link is a subprocess call the AST graph does not see. Result: rg right 5/5 at 22-335 tokens; the best graphify setup right 2/5 plus 1 partial at 1,600-3,850 tokens. A fresh graph fixes the wrong-file answers of the live graph but does not make `query` competitive here (a dotfiles repo of Markdown, shell, JSON and small scripts, with few call edges). Side finding: plain `rg` skips `.claude/` (hidden) and missed Q3 entirely; noted under Non-goals.

### Upstream Claude Code hooks (`Graphify-Labs/graphify` branch `v8`, `hooks/hooks.json`, fetched 2026-12-03)
| | upstream `hooks/hooks.json` | ours today | this plan |
|---|---|---|---|
| events | PreToolUse `Bash\|Grep` -> `hook-guard search`; PreToolUse `Read\|Glob` -> `hook-guard read`; SessionStart matcher `compact` -> `hook-guard compact`; timeout 10 s each | PreToolUse `Bash` -> `graphify-bash-hint.sh`; git post-commit/post-checkout incremental rebuild | git post-commit/post-checkout/post-merge fresh rebuild; no Claude Code hook |
| what runs | `uvx --from graphifyy[sql,mcp]==0.9.125 graphify hook-guard <kind>`: a Python process per call (`graphify/cli.py:1624` `_run_hook_guard`). Search: on search commands or the Grep tool, if `graph.json` exists, emits a nudge to `graphify query "<terms>"` plus up to 4 matching graph nodes, softened to a "stale" wording if `needs_update` exists or a single-file target is newer than the graph. Read: on Read/Glob of source extensions, nudge to `graphify explain` with the file's nodes. Cap 5 nudges per session and agent (`GRAPHIFY_HOOK_NUDGE_CAP`), none after a recent query; opt-in strict mode denies the first Grep/Read. Compact: resets the counters and restates the graph. Writes markers to `graphify-out/cache/hook_sessions/`. | shell + jq, once per session | `tools/graphify-rebuild.sh` detached on git events |
| cost per call (measured on the scratch copy, warm uv cache) | 0.11-0.16 s on every Bash/Grep/Read/Glob call (a non-search `git status` still costs 0.11 s, 0 output); first call 1.39 s; nudge 791 chars (~200 tokens) search, 860 chars (~215 tokens) read; up to 5 nudges, about 1,000-1,100 tokens per session | 0.00 s; ~70 tokens once per session | 0 tokens; ~1.6 s background CPU per git event |
| version | needs 0.9.125 (`hook-guard` does not exist in our 0.8.18 `graphify --help`) | 0.8.18 | 0.8.18 (the test runs the installed CLI) |

Decision: reject; do not adopt or adapt. Its best part (naming the matching nodes inline) was accurate for the `verify_plan` search, but it steers every session toward `query`, which lost all 5 benchmark questions on tokens, and it adds a process to every Bash, Grep, Read and Glob call (100 such calls = 11-16 s of hook latency). Its staleness gating solves a problem that disappears with the fresh rebuild.

### Claude Code hook options (all rejected; the git hooks stay the only trigger)
| option | cost | benefit here | verdict |
|---|---|---|---|
| PostToolUse `Edit\|Write` rebuild | ~1.6 s CPU per edit (async) or blocking per edit; edit bursts queue serial builds | fresher graph for a tool we stop steering to | reject: per-edit cost (the ty hook was just removed for that) with no consumer |
| Stop hook rebuild | ~1.6 s per turn | same | reject: each git rebuild already reads the whole working tree, uncommitted files included |
| SessionStart staleness notice | ~60-200 tokens per session | none: query loses even on a fresh graph | reject |
| Keep the Bash hint | ~70 tokens per session | negative: points to 1,500-token answers that were wrong 5/5 on the live graph | remove |
| Bash hint only when the graph is fresh | same | still negative (clean graph 0/5 right) | reject |
| upstream `hook-guard` | see table above | negative | reject |

## Target text

### SCRIPT: new `tools/graphify-rebuild.sh` (mode 755)
~~~sh
#!/bin/sh
# Rebuild graphify-out/graph.json from scratch: AST only, no LLM, about 1.5 s on this repo.
# Called by the post-commit, post-checkout and post-merge git hooks; runs detached unless --wait.
# A fresh build in graphify-out/.build replaces `graphify update`, which keeps the nodes of
# deleted and ignored files forever; the lock runs bursts one after another so none is lost.
cd "$(git rev-parse --show-toplevel 2>/dev/null || pwd)" || exit 0
[ -d graphify-out ] || exit 0
command -v graphify >/dev/null 2>&1 || exit 0

if [ "${1:-}" != --wait ]; then
  log="${XDG_CACHE_HOME:-$HOME/.cache}/graphify-rebuild.log"
  mkdir -p "$(dirname "$log")"
  nohup sh tools/graphify-rebuild.sh --wait >"$log" 2>&1 </dev/null &
  exit 0
fi

mkdir -p graphify-out/.build
(
  if command -v flock >/dev/null 2>&1; then flock 9; fi
  rm -f graphify-out/.build/graph.json
  GRAPHIFY_OUT=graphify-out/.build graphify update . || exit 1
  mv -f graphify-out/.build/GRAPH_REPORT.md graphify-out/GRAPH_REPORT.md
  mv -f graphify-out/.build/graph.json graphify-out/graph.json
) 9>graphify-out/.build/lock
~~~

### TEST: new `tests/test_graphify_rebuild.py`
~~~python
"""Tests for tools/graphify-rebuild.sh (fresh graphify rebuild run by the git hooks)."""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "tools" / "graphify-rebuild.sh"


def _run(cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603 - the repo's own script
        ["sh", str(SCRIPT), "--wait"],  # noqa: S607 - sh from PATH
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )


class GraphifyRebuildTests(unittest.TestCase):
    def test_no_graph_dir_is_a_noop(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            proc = _run(root)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertFalse((root / "graphify-out").exists())

    @unittest.skipIf(shutil.which("graphify") is None, "graphify CLI not installed")
    def test_fresh_build_drops_stale_and_ignored_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)  # noqa: S607
            (root / "alpha.py").write_text(
                "def alpha():\n    return 1\n", encoding="utf-8"
            )
            (root / "skip").mkdir()
            (root / "skip" / "beta.py").write_text(
                "def beta():\n    return 2\n", encoding="utf-8"
            )
            (root / ".gitignore").write_text("skip/\n", encoding="utf-8")
            out = root / "graphify-out"
            out.mkdir()
            stale = {"id": "gone", "label": "gone.py", "source_file": "gone.py"}
            (out / "graph.json").write_text(
                json.dumps(
                    {
                        "directed": False,
                        "multigraph": False,
                        "graph": {},
                        "nodes": [stale],
                        "links": [],
                    }
                ),
                encoding="utf-8",
            )
            proc = _run(root)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            nodes = json.loads((out / "graph.json").read_text(encoding="utf-8"))[
                "nodes"
            ]
            sources = {n.get("source_file") for n in nodes}
            self.assertIn("alpha.py", sources)
            self.assertNotIn("gone.py", sources)
            self.assertFalse(any(s and s.startswith("skip/") for s in sources))
            self.assertTrue((out / "GRAPH_REPORT.md").is_file())


if __name__ == "__main__":
    unittest.main()
~~~

### HOOK: whole content of `.git/hooks/post-commit`, `.git/hooks/post-checkout` and new `.git/hooks/post-merge` (mode 755 each)
~~~sh
#!/bin/sh
# graphify: fresh background rebuild of graphify-out/ (tools/graphify-rebuild.sh). Replaces the
# `graphify hook install` block, which patched the graph incrementally and lost updates.
[ -x tools/graphify-rebuild.sh ] && exec tools/graphify-rebuild.sh
exit 0
~~~

### IGNORE: line appended to `.gitignore` (after the last line, `skills/.evals.json`)
~~~text
.claude/worktrees/
~~~

### SETTINGS: in `.claude/settings.json`, replace this text (lines 56-65)
~~~json
      },
      {
        "matcher": "Bash",
        "hooks": [
          {
            "type": "command",
            "command": "~/.claude/hooks/graphify-bash-hint.sh"
          }
        ]
      }
    ],
~~~
with
~~~json
      }
    ],
~~~

### LESSON: line appended to `docs/tasks/lessons.md`
~~~text
- graphify: `graphify update` and the post-checkout rebuild keep every node whose file was deleted or newly ignored, and the post-commit hook drops a commit when a rebuild already holds the lock; rebuild fresh into a side dir and rename (`tools/graphify-rebuild.sh`). graphify reads `.gitignore` (or a `.graphifyignore`, which replaces it), never `.git/info/exclude`. Before nudging agents toward a tool, benchmark it against `rg` on real questions: here `graphify query` lost 5/5 on tokens.
~~~

## Task detail

### T1 Fresh-rebuild script, test, ignore line, git hooks, drop the Bash hint (`cheap`, `low`)
Write every Target text block above verbatim:
1. Create `tools/graphify-rebuild.sh` from SCRIPT; `chmod 755`.
2. Create `tests/test_graphify_rebuild.py` from TEST.
3. Append the IGNORE line to `.gitignore`.
4. Overwrite `.git/hooks/post-commit` and `.git/hooks/post-checkout`, and create `.git/hooks/post-merge`, each with the HOOK text; `chmod 755` all three. These files are untracked (`.git/` is not in the tree); the original blocks are restorable with `graphify hook install` (Rollback).
5. Apply the SETTINGS replacement with an exact-text edit (never rewrite the file with a JSON dumper: Claude Code also edits this file and the diff must stay minimal, `docs/tasks/lessons.md:30`). Do it before step 6 so a session that hot-reloads settings never points at a missing script. If the harness refuses the edit to `.claude/settings.json`, stop and report it; the session applies it.
6. Delete `.claude/hooks/graphify-bash-hint.sh` (untracked; its full text is under Rollback).
7. Append the LESSON line to `docs/tasks/lessons.md`.
8. Run V1-V12 and return their output. V7 and V8 rebuild the live `graphify-out/` (intended).

### T2 Verify and close (`cheap`, `low`, run by the session)
`python3 -I skills/plan-tasks/verify_plan.py docs/tasks/plan-graphify-usage.md`.

## Tests
- T1 adds `tests/test_graphify_rebuild.py` (2 tests): happy path, a fresh build over a stale graph drops the `gone.py` node, keeps `alpha.py`, honours `.gitignore` (`skip/`), and writes `GRAPH_REPORT.md`; edge case, no `graphify-out/` means exit 0 and nothing created. The first test skips when the `graphify` CLI is absent; V3 fails on a skip. Dry run on the planner's scratch copy: 2 tests OK; ruff and Python 3.9 parse clean. Negative control: the stale node survives a plain `graphify update .` (E5), so the test fails on the old behaviour.
- The existing suite stays green: 214 tests OK at planning time; V4 requires OK, not a count.

## Manual steps
1. In a live session, commit any change; within about 5 s `~/.cache/graphify-rebuild.log` ends with "Code graph updated" and `graphify-out/graph.json` is newer than the commit. Then `git pull` on a branch with new commits and check the same (post-merge). Tick the box below.
2. Start a new Claude Code session in this repo, run an `rg` search, and confirm no "graphify: knowledge graph at graphify-out/" context appears and no hook error is shown. Tick the box below.

## Todo
- [-] T1 ignore line and script in place (V1, V2)
- [-] T1 new tests pass, suite green, lint clean (V3, V4, V5)
- [-] T1 git hooks call the script; live graph fresh and clean (V6, V7, V8, V11)
- [-] T1 Bash hint removed, AGY hint untouched (V9, V10)
- [-] T1 lesson recorded (V12)
- [-] Manual 1 live commit and pull rebuild the graph (person)
- [-] Manual 2 new session shows no graphify hint (person)

## Rollback (full)
- Git hooks: `rm .git/hooks/post-commit .git/hooks/post-checkout .git/hooks/post-merge && graphify hook install` (writes the original post-commit and post-checkout blocks; there was no post-merge).
- Tracked files: `git restore .gitignore docs/tasks/lessons.md && rm tools/graphify-rebuild.sh tests/test_graphify_rebuild.py`, or `git revert <sha>` after commit.
- `.claude/settings.json`: re-insert the SETTINGS block removed above (the file has unrelated uncommitted edits; do not `git restore` it).
- `.claude/hooks/graphify-bash-hint.sh` (untracked, mode 755), original text:
~~~sh
#!/usr/bin/env bash
# PreToolUse/Bash: remind once per session to use `graphify query` when a search command runs and a graph exists.
in=$(cat)
[ -f graphify-out/graph.json ] || exit 0
cmd=$(printf '%s' "$in" | jq -r '.tool_input.command // empty')
case "$cmd" in
  grep\ *|rg\ *|*\|\ grep\ *|*\|\ rg\ *|find\ *|fd\ *|ack\ *|ag\ *) ;;
  *) exit 0 ;;
esac
sid=$(printf '%s' "$in" | jq -r '.session_id // empty')
mark="${XDG_RUNTIME_DIR:-/tmp}/graphify-hint-${sid:-nosession}"
[ -e "$mark" ] && exit 0
: >"$mark"
jq -n '{hookSpecificOutput:{hookEventName:"PreToolUse",additionalContext:"graphify: knowledge graph at graphify-out/. For focused questions, run `graphify query \"<question>\"` (scoped subgraph, usually much smaller than GRAPH_REPORT.md) instead of grepping raw files. Read GRAPH_REPORT.md only for broad architecture context."}}'
~~~
- Graph: `graphify-out/` is gitignored and rebuildable; after a rollback run `graphify update .` (it will again keep stale nodes).

## As built

Not implemented (2026-12-03). Decision Q1: the person chose to remove graphify instead of fixing its rebuild. Removed in `3c3c998` (Claude Code and AGY hints, git hooks, AGY test) and `graphify-out/` deleted; the `/graphify` skill and the CLI stay. Boxes marked `[-]` were not done. Kept as the record of the investigation (benchmark, lock, stale nodes).
