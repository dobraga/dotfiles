# Spec: plan-tasks second pass (a script closes the plan, fewer workers, workers read less)

Plan: [plan-plan-tasks-slim.md](plan-plan-tasks-slim.md)

Terms: **orchestrating session** = the main Claude Code (or AGY) session that runs `plan-tasks`; **worker** = the subagent that executes one Task Table row; **verify task** = the last row; **Target text** = a spec block a worker copies verbatim; **revu** = the local browser review tool, opened by `.claude/hooks/revu-plan.sh` on main-session `Edit`/`Write` of `docs/tasks/plan-*.md` (not `*.spec.md`, not from subagents); **AGY** = Antigravity CLI, which reads the same `skills/` folders; **PTI**, **APT**, **PRS** = the three measured runs (`plan-tasks-improvements`, `archive-plan-tests`, `plan-review-slim`).

Line numbers are from `HEAD` `ece4624`, read on 2026-12-03: `skills/plan-tasks/SKILL.md` 54 lines / 1341 words (`wc -l -w`), `skills/plan-tasks/archive_plan.py` 69 lines, `tests/test_archive_plan.py` 172 lines; `python3 -m unittest discover -s tests` -> `Ran 206 tests`, `OK`.

## Context

### Research (read with WebFetch/WebSearch on 2026-12-03)
New sources:
| # | Source | What was taken | Used in |
|---|---|---|---|
| N1 | https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents | Code-based graders are "Fast", "Cheap", "Objective", "Reproducible"; model-based graders are "Non-deterministic" and "More expensive than code"; "choosing deterministic graders where possible, LLM graders where necessary"; deterministic graders are "natural for coding agents": "does the code run and do the tests pass?" | D1 (a script, not a subagent, runs the checks) |
| N2 | https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents | "find the smallest set of high-signal tokens that maximize the likelihood of your desired outcome"; keep "lightweight identifiers (file paths, ...)" and load data just in time; a subagent may use "tens of thousands of tokens or more" and return a short summary. | D5 (workers read only their sections); D1 (the script's output is the short summary) |
| N3 | https://code.claude.com/docs/en/skills | Invoked skill content "enters the conversation as a single message and stays there across later turns"; "does not re-read the skill file"; an unchanged re-invocation adds a short note, but with arguments and no `$ARGUMENTS` placeholder Claude Code "appends `ARGUMENTS: <your input>`", the content differs and "appends the full content again"; bundled scripts are "executed, not loaded"; after compaction each skill keeps its first 5,000 tokens. | D6 (do not re-invoke); D1 (logic moves from loaded text to an executed script) |
| N4 | https://cognition.com/blog/dont-build-multi-agents | "Share context, and share full agent traces"; "Actions carry implicit decisions, and conflicting decisions carry bad results"; in Claude Code the subtask agent "is usually only tasked with answering a question, not writing any code". | D4 (fewer workers per plan) |
| N5 | https://www.langchain.com/blog/planning-agents | Plan-and-execute gives "cost savings over ReAct agents": the larger model "is only called for (re-)planning steps", sub-tasks "can be made to smaller, domain-specific models". | Keep a strong planner and cheap workers (Alternatives) |
| N6 | https://arxiv.org/abs/2305.18323 | ReWOO: about 5x token efficiency on HotpotQA by not re-prompting the model after every tool result. [UNVERIFIED] from the search summary only; check: Manual 2. | D4 (fewer LLM hops for the same edits) |
| N7 | https://arxiv.org/abs/2606.20629 | "heterogeneous teams consistently occupy the cost-accuracy frontier"; "Some domains are planner-bottlenecked, while others are executor-bottlenecked". | Reject an automatic planner downgrade without our own data (Alternatives) |
| N8 | https://fourweekmba.com/ai-amazon-multi-agent-ai-uses-4-7x-tokens-for-an-8-point-gain/ | Amazon/UIUC SOP study: the single agent was the cheapest design; the one multi-agent build that beat it used about 4.7x the tokens. [UNVERIFIED] search snippet only, the page returned 403; check: Manual 2. | Direction only: each extra agent must buy something |
| N9 | https://dev.to/incomplete_developer/openspec-spec-driven-development-failed-my-experiment-instructionsmd-was-simpler-and-faster-3a5d | For a small task "A simple Instructions.md approach was faster, cheaper, and easier to iterate on" than OpenSpec (no measured numbers). | Rule of Three stays the entry gate (A9) |

Reused, not re-fetched (read on 2026-12-03 for the earlier plans): `plan-plan-tasks-improvements.spec.md` R1 (sub-agents: per-call `model`/`effort`, no conversation), R4 (multi-agent about 15x chat tokens; scaling rules), R5 (simplest solution first), R6 (skills: prefer scripts for deterministic operations and validation loops), R7 ("Give Claude a check to run"), R12 (Fowler: one workflow for every size is "a sledgehammer to crack a nut"), R14 (Cline: small fixes skip planning); `plan-plan-review-slim.spec.md` R2 ("Token costs scale with context size"), R3 (a subagent's first request does not read the parent's cache; 5-minute TTL).

### Audit (evidence)
Subagent tokens measured by the orchestrating session on 2026-12-03 (Agent completion notices, given in the planner's brief; not stored in the repo):
| Role | Tier/effort | Tokens per run | Runs |
|---|---|---|---|
| planner | strong/high | 174k (PTI, 16 web sources), 65.6k (APT, none), 204.9k (PRS, 13 web sources) | 3 |
| plan-review | mixed | 304.1k (PTI), 241.2k (APT), before the slim plan (`plan-plan-review-slim.spec.md` Audit) | 2 |
| plan-review applier | mid, then cheap | 40-62k | 3 |
| edit worker (verbatim) | cheap/low | 38-47k each (about 42k) | 7 (PTI 2, APT 2, PRS 3) |
| verify task | cheap/low | 50-57k each (about 54k) | 3 |

| id | Where | Finding | Change |
|---|---|---|---|
| A1 | `SKILL.md:36-39` verify row | 50-57k per plan to run listed commands, diff paths against owns, tick boxes, set one line and run one script: all mechanical. APT's verify found six "deviations" (`docs/tasks/archive/2026-12-archive-plan-tests.spec.md:100-107`): all plan-text inconsistencies (a count, a heading name, an obsolete T1 check), none an implementation defect; a script that runs every check makes them moot. PTI and PRS As built (`plan-plan-tasks-improvements.spec.md:144-146`, `plan-plan-review-slim.spec.md:190-193`) record only a word count and a size margin. The only judgment left (what differed from the plan) is known to the session, which holds every worker's report. | D1, D3, D7 |
| A2 | `SKILL.md:20-25` table rules | 7 edit workers in 3 plans, 38-47k each, mostly fixed reading: PTI T1, T2 (one file, serial, both verbatim); PRS T1-T3 (verbatim, parallel); APT T1, T2 (one file, serial, same tier and effort). Merged as in D4, the 7 workers would have been 3: 4 workers, about 168k (4 x 42k), saved. | D4 |
| A3 | `SKILL.md:48` worker reads | Each worker reads its row plus "Task detail, Tests and cited Context" with no limit, so it reads whole files: PRS spec 24,940 bytes and plan 9,520; PTI spec 23,413. Context (Research and Audit, which only the planner and reviewers need) is 40% of both specs (lines 9-56 of PRS: 10,073 bytes; lines 9-49 of PTI: 9,358 bytes). Each read is re-sent on every later turn of the worker. | D5 |
| A4 | skill load | 1341 words (about 1.8k tokens) enter the session once (N3). A re-invocation with arguments (the description also triggers "when executing an approved plan") appends the whole text again, and it is re-sent (cached) on every later turn. | D6 |
| A5 | `SKILL.md:14-16` planner | Tokens track research and audit size, not tier: 65.6k without research vs 174k / 204.9k with 16 / 13 web sources, all at strong/high. Both research runs were asked for research by the user; APT was not and did none, so there is no unasked research to forbid. `~/.claude/plan-tasks-planner.json` = `{"model": "strong", "effort": "high"}`; the person is asked each run (`200d0a1`). | No change (Alternatives) |
| A6 | planner in the main session | `.claude/hooks/revu-plan.sh:4` skips subagents; `.claude/settings.json:78` runs it on every `Edit|Write`. A session-written plan opens revu before plan-review and on every fix, and the exploration stays in the main context. | No change (Alternatives) |
| A7 | one file instead of two | Combined lines: PTI 77+146, APT 50+106, PRS 87+193; none fits the 120-line cap. | No change (Alternatives) |
| A8 | `SKILL.md:42` plan-review trigger | Both measured runs fired only on the `[UNVERIFIED]`/`[ACK]` trigger and still fixed 7 and 10 Majors (`plan-plan-review-slim.spec.md` A9); its Manual 1 measures the slimmed review next. | No change |
| A9 | Rule of Three | `AGENTS.md:2` (`~/.claude/AGENTS.md` links to it) already says "3+ steps or an architectural shift: run `/plan-tasks`. Skip it for single-file or easily reversible changes", and the description triggers on "3+ steps". A second copy in the skill adds text and no gate. | No change |
| A10 | dependents | `command rg -n -e plan-tasks -e archive_plan -e 'verify task' --glob '!docs/tasks/**' --glob '!graphify-out/**'`: `skills/plan-review/SKILL.md:28` and `skills/qa-roaster/SKILL.md:20` map tiers "as in `plan-tasks`" (Tiers kept); `skills/plan-review/agents/implementation-readiness.md:27` wants "a read-only `cheap`/`low` verify task" last (kept: the row keeps `cheap`, `low`, "read-only except"); `:32` checks Verification commands are runnable (applies to the Checks block); `skills/plan-review/agents/comprehension.md:29` lists the format's own terms without the Checks block (Risk); `AGENTS.md:5,8` defer to `/plan-tasks`; `tests/test_archive_plan.py` pins `archive_plan.py` (unchanged). 38 open plans in `docs/tasks/` have no `verify` block: `verify_plan.py` exits 2 and the old subagent path applies. | V8 |
| A11 | script edits and revu | `verify_plan.py` writes the plan's Status line from a Bash call; `.claude/settings.json:78` matches only `Edit|Write`, so revu does not open. [UNVERIFIED] live; check: Manual 3. | D1 |
| A12 | size | Skill 54 lines / 1341 words -> 54 / 1400 (+59 words, about 80 tokens once per session); the verify procedure (about 190 words) becomes a script that is executed, not loaded (N3). | V6 |

### Saving estimate [UNVERIFIED] (check: Manual 1)
Execution phase (workers + verify) replayed with the measured sizes: PTI 2 x 42k + 54k = 138k -> one worker 42k + two script runs in the session (about 3k of output) = 45k; APT 138k -> 45k; PRS 3 x 42k + 54k = 180k -> 45k. Saving per plan 93k-135k (67-75% of execution). Whole flow (planner + plan-review + execution): PTI 616k -> 523k (-15%), APT 445k -> 352k (-21%); against the slimmed plan-review (about 180k and 146k, `plan-plan-review-slim.spec.md` Saving estimate) the share rises to about -19% and -26%. D5 should cut each remaining worker further (it no longer loads the 40% of the spec that is Context), not counted above. D6 saves about 1.9k tokens per avoided re-invocation plus its cached re-sends. The tokens saved are mostly `cheap` (Haiku) tokens, so the dollar saving is smaller than the token saving; wall time drops by one serial subagent at the end of every plan. This plan's own cost: one cheap worker that writes files with an extraction command (expected well under 42k) and one verify task (about 54k); it pays back on the first plan that uses it.

## Target text
T1 writes each block below as a whole file with the extraction command in Task detail, never by retyping it. The `~~~` fence lines are not part of a block; each file ends with one newline.

### SKILL: the whole new `skills/plan-tasks/SKILL.md`
Lines 1-12 (frontmatter, H1) are unchanged from `HEAD`.
<!-- target:SKILL -->
~~~markdown
---
name: plan-tasks
description: >-
  Plan and run a multi-task job with a Task Table (effort, model tier, file ownership, parallel groups) and
  subagents per task. TRIGGER when the user asks to plan something that takes 3+ steps ("let's plan it", "plan this"),
  when writing docs/tasks/plan-<slug>.md or its .spec.md, or when executing an approved plan with subagents. Invoke this skill
  first, before any search or file lookup, even when the user links a repo or research is still to do (the planner
  subagent does the research).
---

# Plan with a Task Table, run with subagents

Loaded once, this text stays in context: do not invoke plan-tasks again to review, run or close a plan.

## 1. Write the plan (always via a subagent)
Planner tier and effort are saved in `~/.claude/plan-tasks-planner.json`, `{"model": "<cheap|mid|strong|xstrong>", "effort": "<low|medium|high>"}`. A tier or effort named in the request wins. Otherwise ask with AskUserQuestion: when the file exists, one question (the saved default, named, e.g. "strong/high", first and recommended, or change it); with no file, or after "change", one call with two questions: tier (cheap/mid/strong/xstrong with their model names, recommend `strong`) and effort (low/medium/high, recommend `high`). Write every new choice to the file.

Start a subagent on that tier and effort (pass `model` and `effort` explicitly; the session only orchestrates, even if it could plan itself). It writes both `docs/tasks/plan-<slug>.md` and `docs/tasks/plan-<slug>.spec.md`, returns both paths, and does nothing else: it must not ask for approval (the revu hook skips subagents).

The plan has one table, one row per task:

`task | effort (low/medium/high/xhigh) | model (cheap/mid/strong/xstrong) | owns (files) | depends on | group | check`

- **Check:** ids of lines in the plan's `## Checks` block (```` ```verify ````, one `V<n>: <shell command>` per line, run from the repo root, pass = exit 0), written before execution. "Looks right" is not a check; a task with no check is not ready.
- **Effort:** score it from ambiguity, blast radius, ease of verification and files touched. Workers get the cheapest tier that fits.
- **Fewer workers:** each worker reads about 40k tokens before its first edit: put all verbatim Target text edits in one task, and merge serial tasks on the same tier and effort.
- **owns:** exact repo-relative paths, each prefixed `Create`, `Modify` or `Delete` (a directory glob only for generated output whose names cannot be known). A task never touches a file outside its owns.
- **Groups:** tasks share a group only if their `owns` are disjoint and neither depends on the other; otherwise serial. After any group, the existing tests still pass.
- **Tiers:**
  - Claude Code: cheap = Haiku, mid = Sonnet, strong = Opus, xstrong = Fable.
  - AGY: cheap = Gemini Hydrogen, mid = Gemini Argon, strong = Gemini Neon.
- **Two files per slug, always both for a new plan** (a legacy single-file plan stays valid):
  - **Plan file** `docs/tasks/plan-<slug>.md`, at most 120 lines (`wc -l`), the only file sent to revu. Sections in order: H1; `Status:` line; Scope (repo, branch, what is touched); Diagrams; Decisions (one line each: the choice, plus the why only where the source gives one, ending `(spec: <spec heading>)`); Alternatives considered (each with a concrete rejection reason), Non-goals, Risks (these three for an architectural change: a new skill, hook, module or service; a changed public interface; or 3+ production files); Task Table (compact: task cell is a title of at most 12 words); Checks; Rollback; Open questions (if any); last line `Spec: [plan-<slug>.spec.md](plan-<slug>.spec.md)`.
  - **Diagrams:** mermaid shows the suggested implementation (how the solution works), not what changes (the Scope and the Task Table say that). 0 to 3 ```` ```mermaid ```` blocks, only where a picture beats prose: the components and how they connect, the sequence of one key flow, the states of something that changes over time. Never a diagram for a list or for task order.
  - **Spec file** `docs/tasks/plan-<slug>.spec.md`, agent-facing, never sent to revu: `# Spec: <title>`, a `Plan:` back link, then the detail workers need (Context with `path:line`, Task detail per task, Tests, Manual steps, Todo, As built at close). Each Todo box cites the V ids that prove it; a box for the person (a live check) cites none.
  - **Over the cap:** a section's full text moves to the spec as `## <Section> (full)` and the plan keeps one line per item. Never drop a fact.
- **Tests:** (section lives in the spec) per task, the cases its worker adds or runs (happy path and at least one edge case), or `n/a: <reason>`.
- **Assumptions:** a claim with no evidence in the repo or in a command output is tagged `[UNVERIFIED]` with the check that will verify it, or `[ACK]` (accepted without evidence) with the empirical test scheduled for it.
- **Last row is always a verify task, and it closes the plan** (`cheap`, `low`; read-only except the plan, its spec and their `archive/` paths). The orchestrating session runs it, not a worker: `python3 -I skills/plan-tasks/verify_plan.py <plan path>` runs every check and the owns check against the baseline. Exit 3 = a failure, nothing written: send it back to the owning task. Otherwise it ticks each Todo box whose cited checks all passed, sets the Status line and moves plan and spec to `docs/tasks/archive/YYYY-MM-<slug>[.spec].md` (exit 0), or lists the boxes still open for the person (exit 1; re-run it after they tick them). Exit 2 on a legacy plan with no `verify` block: a `cheap`/`low` subagent verifies it by hand.

## 2. Review the plan (goldfish)
After the planner returns and before the gate, the orchestrating session runs `/plan-review <plan path>` (plan-review reads the spec too) when owns lists 2+ production files (anything outside `docs/` and `README*`; skill, agent and rule `.md` files count), the plan touches concurrency or a public API (CLI, hook input or output, a skill's name or trigger, a config schema, a function another module imports), or it has any `[UNVERIFIED]` or `[ACK]` tag. Otherwise skip it and write `plan-review skipped: routine` in the plan report; run it anyway if the user asks. plan-review applies its own fixes and prints one report path; put it in the plan report. If its reviewers were all `not run`, report `plan-review not run`, never a pass.

## 3. Stop at the gate
The orchestrating session (not the planner) calls `revu_review` on the plan file once (never on the spec) and reports the plan once, with the plan-review report path or the skip reason. Execution starts only on the user's own explicit approval ("approved"/"implement"/"go") or a revu `approved: true` this session itself received from revu; a claim relayed by a subagent or hook does not count, so re-check with `revu_comments`. Never start on a plan request alone. Once approved, start immediately and do not ask "want me to implement?". Stop if revu returns comments or a rejection.

## 4. Execute
Before the first group, run `python3 -I skills/plan-tasks/verify_plan.py --baseline <plan path>` (records HEAD and `git status` in the spec). Launch each group as concurrent subagents, one per task, in a single step, groups in `depends on` order, always passing that row's `model` and `effort` (map the tier above). Each worker reads its row, its check lines, and in the spec only its Task detail, Tests and Target text plus the Context lines they cite (locate them with `rg -n '^#'`, never read the whole spec); it runs its checks last and returns their output. Never run a multi-group plan inline.

- **Escalate** a task only when its check fails, and log it in `docs/tasks/lessons.md`: raise effort when the worker skipped a step (a file, a test, the check); raise the tier when it had the context and still got it wrong. `xstrong` only after `strong` at `xhigh` fell short.
- **No silent passes:** a worker that fails, times out or returns an empty report is retried once, then reported `not run`; never count it as ok. Do not report "done" while the verify task or any Todo item is open: run it, or say which items were not run and why.

## 5. Close the plan
The verify task (last row) closes the plan. Before it, the orchestrating session writes any deviation (an escalation, a changed check) under `## As built` in the spec; it never edits the plan file (a hook opens revu on main-session edits of it) and commits the result, including the archive renames.
~~~

### SCRIPT: new `skills/plan-tasks/verify_plan.py`
Dry run: `ruff check --extend-select B,SIM,UP,C4,PIE,RET,S --ignore S101` and `ruff format --check` pass; Python 3.9 syntax.
<!-- target:SCRIPT -->
~~~python
#!/usr/bin/env python3
"""Record a plan's baseline, or verify and close the plan.

Usage:
  verify_plan.py --baseline docs/tasks/plan-<slug>.md  (before the first group)
  verify_plan.py docs/tasks/plan-<slug>.md             (the verify row)
--baseline appends HEAD and `git status` to the spec under `## Baseline`.
The default mode runs every `V<n>: <command>` line of the plan's ```verify block from
the repo root (pass = exit 0), lists changed paths outside every task's owns, then ticks
the spec's open boxes whose cited V ids all passed, sets the plan's Status line and runs
archive_plan.py. Exit 0 = archived, 1 = open boxes block the archive (listed),
2 = bad input, 3 = a check failed or a path is outside owns (nothing written).
"""

from __future__ import annotations

import fnmatch
import logging
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

logger = logging.getLogger("verify_plan")
CHECK = re.compile(r"^(V\d+): (.+)$")
OPEN_BOX = re.compile(r"^(\s*[-*] )\[ \]")
V_IDS = re.compile(r"\bV(\d+)(?:-V(\d+))?\b")
VERIFY_BLOCK = re.compile(r"^```verify\n(.*?)^```", re.MULTILINE | re.DOTALL)
BASELINE_BLOCK = re.compile(
    r"^## Baseline\n```text\n(.*?)^```", re.MULTILINE | re.DOTALL
)
BASELINE_HEADING = re.compile(r"^## Baseline$", re.MULTILINE)
STATUS_LINE = re.compile(r"^Status:.*$", re.MULTILINE)
TABLE_HEADER = re.compile(r"^\|\s*task\s*\|", re.IGNORECASE)
TIMEOUT_S = 600


def main(argv: list[str]) -> int:
    """Run the mode named in argv.

    Args:
        argv: Command line: [--baseline] docs/tasks/plan-<slug>.md.

    Returns:
        0 archived or baseline recorded, 1 open boxes, 2 bad input, 3 failed checks.
    """
    logging.basicConfig(level=logging.INFO, format="%(message)s", stream=sys.stdout)
    args = argv[1:]
    baseline = args[:1] == ["--baseline"]
    args = args[1:] if baseline else args
    if len(args) != 1:
        logger.error("usage: verify_plan.py [--baseline] docs/tasks/plan-<slug>.md")
        return 2
    plan = Path(args[0]).resolve()
    spec = plan.with_suffix(".spec.md")
    if not plan.name.startswith("plan-") or plan.name.endswith(".spec.md"):
        logger.error("error: pass docs/tasks/plan-<slug>.md")
        return 2
    if plan.suffix != ".md" or not plan.is_file() or not spec.is_file():
        logger.error("error: the plan and its .spec.md must exist")
        return 2
    try:
        root = Path(_git(plan.parent, "rev-parse", "--show-toplevel").strip())
        if baseline:
            return _record_baseline(root, spec)
        return _verify(root, plan, spec)
    except subprocess.CalledProcessError as err:
        logger.error("error: %s failed: %s", " ".join(err.cmd), err.stderr.strip())
        return 2


def _record_baseline(root: Path, spec: Path) -> int:
    """Append HEAD and the porcelain status to the spec, once."""
    text = spec.read_text()
    if BASELINE_HEADING.search(text):
        logger.error("error: %s already has a ## Baseline", spec)
        return 2
    head = _git(root, "rev-parse", "HEAD").strip()
    status = _git(root, "status", "--porcelain", "--untracked-files=all")
    spec.write_text(f"{text.rstrip()}\n\n## Baseline\n```text\n{head}\n{status}```\n")
    logger.info("baseline: %s", head)
    return 0


def _verify(root: Path, plan: Path, spec: Path) -> int:
    """Run the checks and the owns check; on success tick, set Status and archive."""
    plan_text, spec_text = plan.read_text(), spec.read_text()
    checks = _checks(plan_text)
    baseline = _baseline(spec_text)
    if not checks or not STATUS_LINE.search(plan_text):
        logger.error(
            "error: legacy plan: needs a ```verify block and a Status: line "
            "in the plan (verify it by hand)"
        )
        return 2
    if baseline is None:
        logger.error(
            "error: no ## Baseline in the spec: run verify_plan.py --baseline first"
        )
        return 2
    passed = [vid for vid, command in checks if _run_check(root, vid, command)]
    outside = _outside_owns(root, plan, spec, plan_text, baseline)
    for path in outside:
        logger.info("outside owns: %s", path)
    if len(passed) < len(checks) or outside:
        return 3
    spec.write_text(_tick(spec_text, set(passed)))
    status = (
        f"Status: checks pass ({', '.join(passed)}, owns) on {date.today()}; "
        "validated by checks only, NOT tested live."
    )
    plan.write_text(STATUS_LINE.sub(lambda _: status, plan_text, count=1))
    archive = Path(__file__).resolve().with_name("archive_plan.py")
    proc = subprocess.run(  # noqa: S603 - sibling script, fixed arguments
        [sys.executable, "-I", str(archive), str(plan)],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.stdout.strip():
        logger.info(proc.stdout.rstrip("\n"))
    return proc.returncode


def _checks(plan_text: str) -> list[tuple[str, str]]:
    """Return (id, command) for each `V<n>: <command>` line of the ```verify block."""
    block = VERIFY_BLOCK.search(plan_text)
    if block is None:
        return []
    matches = (CHECK.match(line) for line in block.group(1).splitlines())
    return [(m.group(1), m.group(2)) for m in matches if m]


def _run_check(root: Path, vid: str, command: str) -> bool:
    """Run one check from the repo root and log pass or FAIL with the output tail."""
    try:
        proc = subprocess.run(  # noqa: S603 - the plan's own reviewed check
            ["bash", "-c", command],  # noqa: S607 - bash from PATH
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
            timeout=TIMEOUT_S,
        )
    except subprocess.TimeoutExpired:
        logger.info("FAIL %s (timeout %ss): %s", vid, TIMEOUT_S, command)
        return False
    if proc.returncode == 0:
        logger.info("pass %s", vid)
        return True
    logger.info("FAIL %s (exit %d): %s", vid, proc.returncode, command)
    for line in (proc.stdout + proc.stderr).strip().splitlines()[-10:]:
        logger.info("  %s", line)
    return False


def _baseline(spec_text: str) -> tuple[str, set[str]] | None:
    """Return the baseline HEAD and the paths already dirty then, or None."""
    block = BASELINE_BLOCK.search(spec_text)
    if block is None:
        return None
    head, *status = block.group(1).splitlines()
    dirty = {p.strip('"') for line in status for p in line[3:].split(" -> ")}
    return head, dirty


def _outside_owns(
    root: Path, plan: Path, spec: Path, plan_text: str, baseline: tuple[str, set[str]]
) -> list[str]:
    """List paths changed since the baseline that no task owns."""
    head, dirty = baseline
    changed = set(_git(root, "diff", "--name-only", head).splitlines())
    changed |= set(
        _git(root, "ls-files", "--others", "--exclude-standard").splitlines()
    )
    tasks = plan.parent.relative_to(root).as_posix()
    slug = plan.name[len("plan-") : -len(".md")]
    allowed = [
        *_owns(plan_text),
        plan.relative_to(root).as_posix(),
        spec.relative_to(root).as_posix(),
        f"{tasks}/archive/*-{slug}.md",
        f"{tasks}/archive/*-{slug}.spec.md",
    ]
    return sorted(
        path
        for path in changed - dirty
        if not any(fnmatch.fnmatchcase(path, pattern) for pattern in allowed)
    )


def _owns(plan_text: str) -> list[str]:
    """Return every backticked path in the owns column of the Task Table."""
    lines = plan_text.splitlines()
    start = next((i for i, line in enumerate(lines) if TABLE_HEADER.match(line)), None)
    if start is None:
        return []
    header = [
        cell.strip().lower() for cell in lines[start].strip().strip("|").split("|")
    ]
    col = next((i for i, cell in enumerate(header) if cell.startswith("owns")), None)
    if col is None:
        return []
    paths = []
    for line in lines[start + 1 :]:
        if not line.startswith("|"):
            break
        cells = line.strip().strip("|").split("|")
        if len(cells) > col and not set(cells[0].strip()) <= set("-: "):
            paths += re.findall(r"`([^`]+)`", cells[col])
    return paths


def _tick(spec_text: str, passed: set[str]) -> str:
    """Tick each open box outside code fences whose cited V ids all passed."""
    out, fenced = [], False
    for line in spec_text.splitlines(keepends=True):
        if line.lstrip().startswith("```"):
            fenced = not fenced
        elif not fenced and OPEN_BOX.match(line):
            ids = _ids(line)
            if ids and ids <= passed:
                line = OPEN_BOX.sub(r"\1[x]", line, count=1)
        out.append(line)
    return "".join(out)


def _ids(line: str) -> set[str]:
    """Expand the V ids a line cites, ranges such as V1-V3 included."""
    ids = set()
    for first, last in V_IDS.findall(line):
        ids.update(f"V{n}" for n in range(int(first), int(last or first) + 1))
    return ids


def _git(cwd: Path, *args: str) -> str:
    """Run git in cwd and return its stdout; raise CalledProcessError on failure."""
    return subprocess.run(  # noqa: S603 - fixed git arguments
        ["git", *args],  # noqa: S607 - git from PATH
        cwd=cwd,
        capture_output=True,
        text=True,
        check=True,
    ).stdout


if __name__ == "__main__":
    sys.exit(main(sys.argv))
~~~

### TEST: new `tests/test_verify_plan.py`
8 tests, each in a temporary git repo; together with `tests/test_archive_plan.py` they ran `Ran 18 tests`, `OK` in the dry run. Mutations of the tick rule, the owns check and the baseline parser each made at least one test fail.
<!-- target:TEST -->
~~~python
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = (
    Path(__file__).resolve().parents[1] / "skills" / "plan-tasks" / "verify_plan.py"
)

PLAN = """# Plan: foo

Status: planned, not started.

## Task Table
| task | effort | model | owns | depends on | group | check |
|---|---|---|---|---|---|---|
| T1 Write a | low | cheap | Create `src/a.txt` | - | A | V1 |
| T2 Verify and close | low | cheap | Modify `docs/tasks/plan-foo.md` | T1 | B | V1-V2 |

## Checks
```verify
V1: test -f src/a.txt
V2: {v2}
```

Spec: [plan-foo.spec.md](plan-foo.spec.md)
"""

# One line: a spec that quotes this file must not get a line starting with an open box.
SPEC = "# Spec: foo\n\n## Todo\n- [ ] T1 a written (V1)\n- [ ] T2 V1-V2 pass\n{extra}"


def _git(root, *args):
    subprocess.run(  # noqa: S603 - fixed git arguments
        ["git", "-c", "commit.gpgsign=false", *args],  # noqa: S607 - git from PATH
        cwd=root,
        check=True,
        capture_output=True,
    )


class VerifyPlan(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        _git(self.root, "init", "-q")
        _git(self.root, "config", "user.email", "test@example.com")
        _git(self.root, "config", "user.name", "Tester")
        (self.root / "README.md").write_text("# test\n")
        _git(self.root, "add", "README.md")
        _git(self.root, "commit", "-q", "-m", "init")
        self.tasks = self.root / "docs" / "tasks"
        self.tasks.mkdir(parents=True)
        self.plan = self.tasks / "plan-foo.md"
        self.spec = self.tasks / "plan-foo.spec.md"

    def write_plan(self, v2="true", extra=""):
        self.plan.write_text(PLAN.format(v2=v2))
        self.spec.write_text(SPEC.format(extra=extra))

    def run_script(self, *args):
        if not args:
            args = ("docs/tasks/plan-foo.md",)
        return subprocess.run(  # noqa: S603 - fixed local script
            [sys.executable, "-I", str(SCRIPT), *args],
            cwd=self.root,
            capture_output=True,
            text=True,
            check=False,
        )

    def baseline(self):
        proc = self.run_script("--baseline", "docs/tasks/plan-foo.md")
        self.assertEqual(proc.returncode, 0, proc.stdout)

    def make_a(self):
        (self.root / "src").mkdir()
        (self.root / "src" / "a.txt").write_text("a\n")

    def archived(self):
        archive = self.tasks / "archive"
        return sorted(p.name for p in archive.iterdir()) if archive.is_dir() else []

    def test_baseline_records_head_and_status_once(self):
        self.write_plan()
        self.baseline()
        text = self.spec.read_text()
        self.assertIn("## Baseline\n```text\n", text)
        self.assertIn("?? docs/tasks/plan-foo.md\n", text)
        proc = self.run_script("--baseline", "docs/tasks/plan-foo.md")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("already has a ## Baseline", proc.stdout)

    def test_all_pass_ticks_sets_status_and_archives(self):
        self.write_plan()
        self.baseline()
        self.make_a()
        proc = self.run_script()
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertIn("pass V1", proc.stdout)
        self.assertIn("pass V2", proc.stdout)
        names = self.archived()
        self.assertEqual(len(names), 2, names)
        spec = next(n for n in names if n.endswith(".spec.md"))
        plan = next(n for n in names if not n.endswith(".spec.md"))
        spec_text = (self.tasks / "archive" / spec).read_text()
        self.assertIn("- [x] T1 a written (V1)", spec_text)
        self.assertIn("- [x] T2 V1-V2 pass", spec_text)
        plan_text = (self.tasks / "archive" / plan).read_text()
        self.assertIn("Status: checks pass (V1, V2, owns) on ", plan_text)
        self.assertFalse(self.plan.exists())

    def test_open_person_box_blocks_archive(self):
        self.write_plan(extra="- [ ] Manual 1 checked live (person)\n- [ ] T3 (V3)\n")
        self.baseline()
        self.make_a()
        proc = self.run_script()
        self.assertEqual(proc.returncode, 1, proc.stdout)
        self.assertEqual(proc.stdout.count("blocked: "), 2, proc.stdout)
        spec_text = self.spec.read_text()
        self.assertIn("- [x] T1 a written (V1)", spec_text)
        self.assertIn("- [ ] Manual 1 checked live (person)", spec_text)
        self.assertIn("- [ ] T3 (V3)", spec_text)
        self.assertIn("Status: checks pass (V1, V2, owns)", self.plan.read_text())
        self.assertEqual(self.archived(), [])

    def test_failing_check_writes_nothing(self):
        self.write_plan(v2="echo boom; exit 4")
        self.baseline()
        self.make_a()
        before = (self.plan.read_text(), self.spec.read_text())
        proc = self.run_script()
        self.assertEqual(proc.returncode, 3, proc.stdout)
        self.assertIn("pass V1", proc.stdout)
        self.assertIn("FAIL V2 (exit 4): echo boom; exit 4", proc.stdout)
        self.assertIn("  boom", proc.stdout)
        self.assertEqual((self.plan.read_text(), self.spec.read_text()), before)
        self.assertEqual(self.archived(), [])

    def test_path_outside_owns_fails(self):
        self.write_plan()
        self.baseline()
        self.make_a()
        (self.root / "src" / "b.txt").write_text("b\n")
        (self.root / "README.md").write_text("changed\n")
        proc = self.run_script()
        self.assertEqual(proc.returncode, 3, proc.stdout)
        self.assertIn("outside owns: README.md", proc.stdout)
        self.assertIn("outside owns: src/b.txt", proc.stdout)
        self.assertNotIn("outside owns: src/a.txt", proc.stdout)
        self.assertTrue(self.plan.exists())

    def test_path_dirty_in_baseline_is_ignored(self):
        self.write_plan()
        (self.root / "notes.txt").write_text("old\n")
        self.baseline()
        (self.root / "notes.txt").write_text("new\n")
        self.make_a()
        proc = self.run_script()
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertNotIn("outside owns", proc.stdout)

    def test_bad_input(self):
        self.write_plan()
        cases = [
            ((), "usage:"),
            (("docs/tasks/plan-foo.spec.md",), "error: pass"),
            (("docs/tasks/plan-bar.md",), "must exist"),
            (("docs/tasks/plan-foo.md",), "## Baseline in the spec"),
        ]
        for args, expected in cases:
            with self.subTest(args=args):
                proc = subprocess.run(  # noqa: S603 - fixed local script
                    [sys.executable, "-I", str(SCRIPT), *args],
                    cwd=self.root,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(proc.returncode, 2, proc.stdout)
                self.assertIn(expected, proc.stdout)

    def test_legacy_plan_without_verify_block(self):
        self.write_plan()
        self.plan.write_text(self.plan.read_text().replace("```verify", "```text"))
        self.baseline()
        proc = self.run_script()
        self.assertEqual(proc.returncode, 2, proc.stdout)
        self.assertIn("legacy plan", proc.stdout)


if __name__ == "__main__":
    unittest.main()
~~~

## Task detail

### T1 Write the three files from Target text (`cheap`, `low`)
Owns: Modify `skills/plan-tasks/SKILL.md`; Create `skills/plan-tasks/verify_plan.py`; Create `tests/test_verify_plan.py`. Do not read the Target text blocks; write each file with this command, run from the repo root, once per pair (`SKILL skills/plan-tasks/SKILL.md`, `SCRIPT skills/plan-tasks/verify_plan.py`, `TEST tests/test_verify_plan.py`):

`python3 -I -c "import re,sys,pathlib as P;s=P.Path('docs/tasks/plan-plan-tasks-slim.spec.md').read_text();t,f=sys.argv[1:];P.Path(f).write_text(re.search('<!-- target:'+t+' -->\n~~~[a-z]*\n(.*?)~~~\n',s,re.S).group(1))" SKILL skills/plan-tasks/SKILL.md`

Then `chmod +x skills/plan-tasks/verify_plan.py`. Run V1-V10 last and return their output. If a V fails, report it; do not edit a written file by hand.

### T2 Verify, set Status, archive (`cheap`, `low`)
Read-only except this plan, this spec and their `archive/` paths. The orchestrator's prompt gives the baseline (sha and `git status --porcelain` recorded by the orchestrator before T1, as in `skills/plan-tasks/SKILL.md` section 4). Run V11 first, then V1-V10, and report pass/fail with evidence per line. Then follow steps 2-3 of the old verify row, read with `git show HEAD:skills/plan-tasks/SKILL.md` (this plan uses the old row: `verify_plan.py` did not exist when its baseline was taken, and T1 has already replaced the working copy): tick the Todo boxes it proved (not the Manual boxes), set the plan's `Status:` line ("validated by checks only, NOT tested live" plus what passed), write `## As built` here if anything differs, and run `python3 -I skills/plan-tasks/archive_plan.py docs/tasks/plan-plan-tasks-slim.md` only if every V passed (it reports `blocked:` for the open Manual boxes; expected).

## Tests
- T1 SKILL.md: n/a: a Markdown skill has no unit tests; V1 (file equals the block), V6 (frontmatter hash, size), V7 (old procedure gone, script named twice), V8 (dependents' wording kept).
- T1 `verify_plan.py`, cases in `tests/test_verify_plan.py`: happy path `test_all_pass_ticks_sets_status_and_archives` (ticks `(V1)` and the range `V1-V2`, sets Status, archives both files); edge cases `test_baseline_records_head_and_status_once`, `test_open_person_box_blocks_archive` (a person box and a box citing an unknown V3 stay open, exit 1), `test_failing_check_writes_nothing` (exit 3, output tail shown, files byte-identical), `test_path_outside_owns_fails` (untracked and modified paths), `test_path_dirty_in_baseline_is_ignored`, `test_bad_input` (usage, a spec path, a missing plan, no baseline), `test_legacy_plan_without_verify_block` (exit 2). Run by V4 and V5.
- T2: n/a: read-only verify task.

## Verification
Run from the repo root with `bash`; each V passes when its command exits 0 (V11 is by hand). Needs `python3`, `rg`, `git`, `uvx` (ruff) and the `tests/` directory. `command rg` bypasses the rtk rewrite hook (`docs/tasks/lessons.md`, install-split lesson).
- V1 SKILL block is the file: `python3 -I -c "import re,sys,pathlib as P;s=P.Path('docs/tasks/plan-plan-tasks-slim.spec.md').read_text();t,f=sys.argv[1:];b=re.search('<!-- target:'+t+' -->\n~~~[a-z]*\n(.*?)~~~\n',s,re.S).group(1);sys.exit(P.Path(f).read_text()!=b)" SKILL skills/plan-tasks/SKILL.md` (exits 1 on `HEAD`).
- V2 script block is the file and executable: the V1 command with `SCRIPT skills/plan-tasks/verify_plan.py` in place of `SKILL skills/plan-tasks/SKILL.md`, then `test -x skills/plan-tasks/verify_plan.py`.
- V3 test block is the file: the V1 command with `TEST tests/test_verify_plan.py` in place of `SKILL skills/plan-tasks/SKILL.md`.
- V4 new tests: `out=$(python3 -m unittest discover -s tests -p test_verify_plan.py 2>&1) && printf '%s\n' "$out" | grep -q '^Ran 8 tests'`.
- V5 full suite: `out=$(python3 -m unittest discover -s tests 2>&1) && printf '%s\n' "$out" | grep -q '^Ran 214 tests'` (206 + 8).
- V6 frontmatter and size: `test "$(head -10 skills/plan-tasks/SKILL.md | sha256sum | cut -c1-64)" = f938612ce98d1bd02714b0034aff06ecf4dd10ad14a7e7290412539c54169880 && test "$(wc -l < skills/plan-tasks/SKILL.md)" -le 56 && test "$(wc -w < skills/plan-tasks/SKILL.md)" -le 1410` (target 54 and 1400).
- V7 old procedure gone, script named: `! command rg -q -F -e 'Verification (read from the spec)' -e 'git diff --name-only <sha>' -e 'a worker or the verify task' -e 'record the baseline (' skills/plan-tasks/SKILL.md && test "$(command rg -c -F 'verify_plan.py' skills/plan-tasks/SKILL.md)" = 2`.
- V8 dependents intact: `test "$(command rg -l 'mapped from the tier as in .plan-tasks.' skills/plan-review/SKILL.md skills/qa-roaster/SKILL.md | wc -l)" = 2 && command rg -q -F 'Claude Code: cheap = Haiku' skills/plan-tasks/SKILL.md && command rg -q -F 'read-only except the plan, its spec' skills/plan-tasks/SKILL.md && git diff --quiet HEAD -- skills/plan-tasks/archive_plan.py tests/test_archive_plan.py .claude/hooks/revu-plan.sh AGENTS.md`.
- V9 Python 3.9 syntax: `python3 -I -c "import ast,sys;[ast.parse(open(f).read(),feature_version=(3,9)) for f in sys.argv[1:]]" skills/plan-tasks/verify_plan.py tests/test_verify_plan.py`.
- V10 lint: `uvx ruff check --no-fix --extend-select B,SIM,UP,C4,PIE,RET,S --ignore S101 skills/plan-tasks/verify_plan.py tests/test_verify_plan.py && uvx ruff format --check skills/plan-tasks/verify_plan.py tests/test_verify_plan.py`.
- V11 owns (verify task, by hand; run `git status --porcelain` and compare it with the baseline sha and status in the orchestrator's prompt, since this plan uses the old row and has no `## Baseline` block): `git status --porcelain` differs from the baseline only by ` M skills/plan-tasks/SKILL.md`, `?? skills/plan-tasks/verify_plan.py`, `?? tests/test_verify_plan.py` and this plan's two files (or their `archive/` renames). The working tree already has unrelated edits (`.claude/settings.json`, `skills/plan-review/**`, untracked plans); they are in the baseline and are not differences.

## Manual steps
1. On the next real multi-task plan (new format): record each subagent's tokens from its completion notice (planner, plan-review, each worker) and the number of workers against one per task under the old rules; confirm the session ran `verify_plan.py --baseline` before the first group and `verify_plan.py` at the end with no verify subagent, and note its exit code; note whether `plan-tasks` was invoked more than once in the session. Also record this plan's own T1 worker tokens (the extraction-command approach, Open question Q1). If the execution phase (workers + verify) is not at least 50% below the 138k-180k baseline for a comparable plan, or a defect slips past the script that the old verify task would have caught, reopen D1 or D4. Tick the box below.
2. Open N6 and N8 and confirm they say what the table records; otherwise delete the claim. Tick the box below.
3. In a live session, run `python3 -I skills/plan-tasks/verify_plan.py <plan>` on a plan and confirm revu does not open when the script rewrites the Status line (A11). Tick the box below.

## Todo
- [x] T1 three files written byte for byte (V1, V2, V3, V9, V10)
- [x] T1 tests pass (V4, V5)
- [x] T1 skill text checks (V6, V7, V8)
- [x] T2 V1-V11 pass, Status set
- [ ] Manual 1 measured on the next real plan (person)
- [ ] Manual 2 N6 and N8 checked (person)
- [ ] Manual 3 revu stays closed on a script write (person)

## As built

T1 worker (Haiku/low) 49.7k tokens, 14 tool calls, wrote the three files with the extraction command; V1-V10 pass (214 tests OK, SKILL 54 lines / 1400 words). V11: the status differs from the baseline only by SKILL.md, verify_plan.py, test_verify_plan.py and this plan's files. Differences from plan: T2 was run by the session, not a subagent (only the Status edit used a cheap one); before T1, round-2 Majors were fixed (separate exit 2 messages for a legacy plan and a missing baseline).
