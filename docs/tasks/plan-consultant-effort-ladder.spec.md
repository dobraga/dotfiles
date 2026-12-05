# Spec: consultant ladder on one model (strong/medium, then strong/high)

Plan: [plan-consultant-effort-ladder.md](plan-consultant-effort-ladder.md)
Terms: consultant level = the `Level: 1` or `Level: 2` first line of a consultant brief (`skills/plan-tasks/agents/consultant.md:3`); tier ladder = consultant levels on different models (today mid, then strong); effort ladder = consultant levels on one model at rising effort (strong/medium, then strong/high); consultant 0 = a rejected extra level before consultant 1; slim plan = `docs/tasks/plan-skills-slim-tokens.md`, applied and uncommitted; planner-bench = `skills/plan-tasks/evals/planner-bench/`, the uncommitted planner-tier benchmark (read-only here); arms a1-a4 = its planner tier/effort runs (a1 strong/high, a2 strong/medium, a3 mid/high, a4 mid/medium, `protocol.md:8`); hard pin = `~/.cache/planner-bench-hard/inputs.sha256`, the sha256 list the hard benchmark checks (the pin check of `docs/tasks/plan-planner-benchmark-hard.md`); readiness lens = the plan-review implementation-readiness reviewer, whose tier rule at `skills/plan-review/SKILL.md:26` is strong when the planner tier is cheap or mid, else mid (it keys on the planner tier, not the consultant's); `bench_run.py` = `skills/plan-tasks/evals/planner-bench/bench_run.py`, the planner benchmark runner (its `usage()` sums child-agent cost into one figure); saved planner tier = `~/.claude/plan-tasks-planner.json`; Target text = the Old and New strings below, applied verbatim.

## Context

### This planner run
Planner `strong` (Opus), so no consultant (`planner.md:34`): `consult: 0`. Four `cheap`/`low` explorers: tests that read the consultant rows (explorer-1), mentions outside the role files (explorer-2: no reply after polling; the planner ran its `rg -n -i consult` search itself, results below), open plans whose checks pin owned paths (explorer-3), benchmark pin and cost recording (explorer-4). No follow-ups. The planner read `planner.md`, `consultant.md`, `SKILL.md`, the slim plan and `skills/plan-tasks/evals/planner-bench/bench_run.py:100-160` to confirm Decision facts, and ran every open plan's checks before and after the edit (Open plans). Counts are `wc -w`, `rg` or command output on 2026-12-05 unless a `path:line` is given.

### Where the ladder is stated (`rg -n -i consult`, excluding planner-bench, archive and plan files)
| place | what it says | change |
|---|---|---|
| `skills/plan-tasks/agents/planner.md:20` | `\| consultant 1 \| mid \| high \|` | D1: becomes `strong \| medium` |
| `skills/plan-tasks/agents/planner.md:21` | `\| consultant 2 \| strong \| high \|` | none |
| `skills/plan-tasks/agents/planner.md:12` | `consult: <0\|1\|2\|failed>` = highest level that answered | none (D2) |
| `skills/plan-tasks/agents/planner.md:30,34,37-42` | caps, who consults (cheap or mid planner), escalation, `strong`/`high` for consultant 2 at `:39` | none (D2, D4) |
| `skills/plan-tasks/agents/consultant.md:3` | `Level: 1` (tier `mid`) or `Level: 2` (tier `strong`, ...) | D3 |
| `skills/plan-tasks/agents/consultant.md:24-25` | escalation triggers (a)-(c), level 2 never escalates | none |
| `skills/plan-tasks/SKILL.md:18,39` | `consult: <0\|1\|2\|failed>` in the return line and the As built line | none: no tier or effort stated |
| `skills/plan-review/SKILL.md:26` | readiness lens `strong if the planner tier is cheap or mid` | none: keys on the planner tier (D4) |
| explorer, researcher, analyst role files `:3` | "a planner or a consultant" may call them | none |
| `docs/tasks/lessons.md` | no consultant tier or effort (`rg -i consult`: 0 hits) | none |
| `tests/test_planner_bench.py:217,237,249,255` | parses the `consult:` value only, through `skills/plan-tasks/evals/planner-bench/bench_run.py:38` | none (explorer-1: no test reads the Roles table or `consultant.md`) |
| planner-bench | `skills/plan-tasks/evals/planner-bench/bench_run.py:38` parses the `consult:` value; arms are planner-only (`skills/plan-tasks/evals/planner-bench/bench_run.py:24-25`); no file names consultant tiers (explorer-4) | none (read-only) |

### Unchanged rules
- Who consults: only a `cheap` or `mid` planner; `strong`/`xstrong` consults nobody (`planner.md:34`). The saved planner tier is `strong/high` (`~/.claude/plan-tasks-planner.json`, 2026-12-05), so by default no consultant runs before or after this plan.
- Caps: at most 2 starts, 1 follow-up to consultant 1 only (`planner.md:30`); briefs 150 and 200 lines (`:38-39`); `escalate:` and `unresolved:` endings (`consultant.md:12,24-25`).
- `consult:` line format unchanged in `planner.md:12` and `SKILL.md:18,39`; only the meaning of `1` (now strong/medium) changes.

### Open plans
Every `V` line of every open plan in `docs/tasks/` was run in two copies of the working tree (scratch, 2026-12-05): as is, and with the Target text applied. All 65 results are identical (`diff` exit 0). Relevant ones (check ids as `plan:id`): `plan-skills-slim-tokens:V1` to `:V6` pass in both; `plan-plan-tasks-analyst:V7` (`consultant.md` analyst line) passes in both, `plan-plan-tasks-analyst:V5` fails in both; `plan-plan-review-feedback:V7` fails in both; `plan-plan-tasks-agents:V2` to `:V4` fail in both (they pin the consultant rows in `SKILL.md`, which the slim plan moved); `plan-planner-benchmark:V4` (sha256 of `SKILL.md`, `planner.md`) and the hard pin check of `plan-planner-benchmark-hard` fail in both.

### Cost and quality
No repo measurement exists of a consultant run's cost or quality at any tier or effort. What the repo has:
- Per-token price: planner-bench's table charges Opus exactly 2x Sonnet on each of input, cache write, cache read and output (`skills/plan-tasks/evals/planner-bench/bench_run.py:34-35`). [UNVERIFIED] that this table matches today's list prices; check: the Anthropic pricing page. Effort changes the number of tokens, not the price per token.
- Whole-planner proxy (not the consultant role): arm a2 strong/medium cost $0.94, judge 4.30, Blocker+Major 19, objective fails 3.50; arm a3 mid/high cost $0.74, judge 3.90, Blocker+Major 20, objective fails 3.50 (`results.md:13-14`, 2 runs each, one request). Run spread overlaps (a2 r1 $0.86, a3 r2 $0.80, `results.md:29,32`).
- Claim: consultant 1 at strong/medium costs about the same or more per call than at mid/high, and gives advice at least as good. [UNVERIFIED]; check: Open question 1 (per-agent cost and quality of consultant-1 runs before and after, on a cheap or mid planner).
- Exposure: only runs with a `cheap` or `mid` planner start a consultant; the saved default does not.
- Can the benchmark measure it? Not as it stands. `usage()` sums every child agent into one `children` cost and token total (`skills/plan-tasks/evals/planner-bench/bench_run.py:121,128,151`), so a consultant's share is not separable, though each message's model is read per transcript (`skills/plan-tasks/evals/planner-bench/bench_run.py:142`) and a per-agent split is possible with a code change (planner-bench is read-only here). Arms a3 and a4 (mid planners) start consultant 1 (`consult 1` in 3 of 4 runs, `results.md:40-43`), so rerunning them would show the change in whole-run cost and judge score, but with 2 runs per arm the spread above may hide it. The hard benchmark runs an Opus planner only, which consults nobody (`docs/tasks/plan-planner-benchmark-hard.spec.md:8`): it cannot measure this.

### Word budget
| file | before | after | cap |
|---|---|---|---|
| `skills/plan-tasks/SKILL.md` | 982 | 982 (untouched) | 1000 (slim V1) |
| `skills/plan-tasks/agents/planner.md` | 1687 | 1687 (`mid \| high` to `strong \| medium`: 2 words for 2) | 1700 (slim V1) |
| `skills/plan-tasks/agents/consultant.md` | 457 | 461 | none |
After values measured with `wc -w` on the scratch copy with the Target text applied.

## Task detail

### T1 Apply the effort-ladder text to planner and consultant files
Replace each Old string below with its New string, exactly once per file (each Old occurs once). Change nothing else: `planner.md` holds uncommitted slim-plan edits that must stay. Then run V1-V5.

## Target text

### PLANNER-ROW: `skills/plan-tasks/agents/planner.md:20`
Old:
```text
| consultant 1 | mid | high | [consultant.md](consultant.md), `Level: 1` |
```
New:
```text
| consultant 1 | strong | medium | [consultant.md](consultant.md), `Level: 1` |
```

### CONSULTANT-LEVELS: `skills/plan-tasks/agents/consultant.md:3` (substring of the line)
Old:
```text
`Level: 1` (tier `mid`) or `Level: 2` (tier `strong`, after level 1 escalated)
```
New:
```text
`Level: 1` (tier `strong`, effort `medium`) or `Level: 2` (tier `strong`, effort `high`, after level 1 escalated)
```

## Tests
- T1: no new test (two text lines). V1 checks the new row, the unchanged consultant 2 row and `:39`, and that no `consultant 1 | mid` remains (edge: a half-applied edit); V2 the new label, no `tier \`mid\`` left, and a one-line diff of `consultant.md` against HEAD; V3 the slim word caps; V4 that `planner.md`'s diff against HEAD keeps its size (34 added, 11 deleted: one already-added line replaced, slim edits intact); V5 the existing unit tests (exit 0 before the edit, 2026-12-05).
- T2: n/a: the verify row runs `verify_plan.py`.

## Manual steps
1. After T1 and before the next hard benchmark run, the person rebuilds the hard pin with the command at `skills/plan-tasks/evals/planner-bench/protocol-hard.md:17` (it hashes `skills/plan-tasks/agents/*.md`, now including the edited `consultant.md`) and removes leftover reply dirs under `${TMPDIR:-/tmp}/plan-tasks` (that protocol's step 1 requires none; this planner left `/tmp/plan-tasks/consultant-effort-ladder`). No task owns this step. Accepted by the person on 2026-12-05 (see As built of plan-skills-slim-tokens).
2. Live check (the person): plan once with a `mid` planner; in the session transcript, the `consultant-1` Agent call passes `model` Opus and `effort: "medium"`, and a `consultant-2` call, if any, Opus and `high`.

## Todo
- [x] T1 Roles row and consultant level labels changed, caps and tests hold (V1, V2, V3, V4, V5)
- [ ] Manual 1 hard pin rebuilt before the next hard benchmark run
- [ ] Manual 2 live check of the consultant-1 model and effort

## As built
- Approved in chat by the person (2026-12-05); revu opened through the CLI, no comments. Round-2 M1 stays as written: the pin acceptance cited as "As built of plan-skills-slim-tokens" is really recorded in the As built of `docs/tasks/plan-plan-review-feedback.spec.md` (person chose "run now, rebuild the pin"); the plan text was not edited.
- Open questions Q1 and Q2 left on their defaults (no).
- No escalations; no check changed.
- Planner: strong/high, 98890 tokens, explorers 4, follow-ups 0, consult 0, plan-review 0/2/0 (round 1) then 0/1/0 (round 2, open for the gate).

## Baseline
```text
05213021d946024994c2d66a7e5105a2ea3e8d6e
 M .claude/settings.json
 M skills/plan-review/agents/comprehension.md
 M skills/plan-tasks/SKILL.md
 M skills/plan-tasks/agents/planner.md
?? .claude/hooks/notify.log.2026-12-03
?? .claude/hooks/perm-probe.py
?? docs/tasks/plan-consultant-effort-ladder.md
?? docs/tasks/plan-consultant-effort-ladder.spec.md
?? docs/tasks/plan-planner-benchmark-hard.md
?? docs/tasks/plan-planner-benchmark-hard.spec.md
?? docs/tasks/plan-planner-benchmark.md
?? docs/tasks/plan-planner-benchmark.spec.md
?? docs/tasks/plan-skills-slim-tokens.md
?? docs/tasks/plan-skills-slim-tokens.spec.md
?? skills/.agent-usage.json
?? tests/test_planner_bench.py
```
