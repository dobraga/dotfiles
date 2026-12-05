# Plan: plan-tasks analyst role (read-only data queries) and fenced replies for citing roles

Status: checks pass (V1, V2, V3, V4, V5, V6, V7, V8, V9, owns) on 2026-12-05; validated by checks only, NOT tested live.

## Scope
- **Repo / branch:** dotfiles, `master` (HEAD `b1f871d`; the role files and SKILL.md edits of the agents plan are staged, not committed).
- **Touched:** new `skills/plan-tasks/agents/analyst.md`; `skills/plan-tasks/SKILL.md` Roles table only (one row added, `analyst` in three may-ask cells, one blank line removed); one Output sentence each in `agents/explorer.md` and `agents/researcher.md`; three sentences and one Limits bullet in `agents/planner.md`; one May ask sentence and the `delegated:` parenthesis of the Output line in `agents/consultant.md`.
- **Not touched:** SKILL.md lines 1-21 and from `The plan has one table` to the end (V4), `skills/snow/**`, `verify_plan.py`, `archive_plan.py`, `evals/`, `tests/`, `skills/plan-review/**`, the open plans `plan-plan-tasks-agents`, `plan-planner-benchmark` and `plan-planner-benchmark-hard`.
- **Result:** a planner or consultant can ask an `analyst` (`mid`/`medium`) one data question about a Snowflake table or a local parquet/csv file; it inspects the schema, runs read-only SQL with a LIMIT, and replies with a short `.md` plus side files (`.sql`, `.csv`/`.json`/`.md`). Explorer and researcher replies put their citations in one ```` ```text ```` block, with `answer:` outside it.
- **Terms:** reply dir = `${XDG_RUNTIME_DIR:-/tmp}/plan-tasks/<slug>/`; stem = the reply file path without `.md`; snow skill = `skills/snow/SKILL.md` (snowsql, RSA key pair, connections in `~/.snowsql/config`); `$H` = `~/.cache/planner-bench-hard`; agents plan = `docs/tasks/plan-plan-tasks-agents.md`. Prerequisites this plan does not set up: `snowsql` with a working connection and RSA key pair (snow skill), and `uv` on PATH.

## Diagrams
```mermaid
sequenceDiagram
    participant C as planner or consultant
    participant A as analyst (mid/medium)
    participant T as snowsql -c conn / DuckDB via uv
    participant D as reply dir
    C->>A: brief: question, Target:, Reply file: analyst-1.md
    A->>T: DESCRIBE / information_schema (schema first)
    A->>T: one read-only SELECT ... LIMIT n (SAMPLE if large)
    T-->>D: analyst-1.csv (analyst-1-2.csv for a 2nd result)
    A->>D: analyst-1.sql, then analyst-1.md (target, files, note, answer:)
    C->>D: read analyst-1.md; open .csv only when it needs the rows
```

## Decisions
- D1 New role `analyst`: tier `mid`, effort `medium`, prompt `agents/analyst.md` with the seven sections of the other roles; a planner or consultant starts it; escalation `blocked: <reason>` and `needs: <question>` (spec: Context C1, Target text 1)
- D2 Brief = question + `Target:` (`snowflake <connection>` with optional `role <role>`, or a local `.parquet`/`.csv` path) + `Reply file:`; schema first: DESCRIBE / `information_schema.columns`, or `DESCRIBE SELECT * FROM '<path>'` for a file (spec: Target text 1)
- D3 Read-only hard rule: one statement per query, starting SELECT, WITH, DESCRIBE, DESC or SHOW; refuses DML, DDL and every other statement even when asked; never writes to a table or the repo (spec: Target text 1)
- D4 LIMIT on every row-returning SELECT (1000 default, at most 10000 on request); SAMPLE or a date filter on tables over 10M rows or files over 1 GB, reported in a `note:`; thresholds are this plan's choice (spec: Context C5)
- D5 Snowflake via the snow skill's path: `timeout 300 snowsql -c <connection> [-r <role>] -o output_format=csv -o header=true -o timing=false -o friendly=false -q`; never `quiet=true` (it drops result output); role = brief's, else the connection's `rolename`, never switched (spec: Context C4, C5)
- D6 Local files via DuckDB, `uv run --with duckdb` + `duckdb.sql(q).write_csv(path)`: duckdb is not installed, and SQL keeps the `.sql` side file the same for both targets (spec: Context C9)
- D7 Reply format: the reply `.md` holds `target:`, `files:` (every side file by name), at most 5 `note:` and one `answer:` line, outside any block; `<stem>.sql` holds every query; results are `<stem>.csv` (default), `.json` (nested) or `.md` (schema, at most 20 rows); a 2nd result `<stem>-2.<ext>` (spec: Target text 1)
- D8 An analyst follow-up names `<name>-followup.md`, not `<name>-2.md`: `analyst-1-2.md` would write `analyst-1-2.csv`, the first reply's second result (spec: Target text 4)
- D9 No data restrictions: any column, free text and identifiers included; no anonymisation or aggregate-only rule (spec: Target text 1)
- D10 Explorer and researcher: citations (explorer `path:line` lines, researcher Research rows) inside one fenced `text` block, `answer:` on its own line outside it, so `rg '^answer:'` finds it; four-backtick fence when a cited line holds three (this repo's plans cite ```` ```verify ```` lines); consultant Output unchanged (spec: Context C3, C6, Target text 2-3)
- D11 SKILL.md: analyst row plus `analyst` in the may-ask cells of planner, consultant 1 and consultant 2; delete the blank line before `The plan has one table` to stay at 66 lines; 1697 of 1700 words (spec: Context C2, Target text 6)
- D12 planner.md: Analysts bullet (data only, 2 per plan, 1 follow-up each); the return line keeps its three fields, analysts count in `explorers:`, since `bench_run.py:38` parses that line (spec: Context C7, Target text 4)
- D13 consultant.md: May ask adds the analyst (`mid`/`medium`), inside its 2 calls, counted in `delegated:` (spec: Target text 5)
- D14 No commit, no push; the person decides (spec: Task detail)

## Alternatives considered
- **pandas or polars for local files:** rejected; no SQL text for the `.sql` side file and a second query style next to Snowflake.
- **Rows inline in the reply `.md`:** rejected by the person (D7); side files keep the caller's context small.
- **A fourth return-line field `analysts: <n>`:** rejected; `bench_run.py:38` and `tests/test_planner_bench.py` parse the three-field line.
- **Read-only only through a Snowflake read role:** rejected; the role lives in the person's config, so the prompt rule and the role both apply.
- **Keep `<name>-2.md` for analyst follow-ups:** rejected; collides with the second result file (D8).
- **Keep consultant rows' may-ask unchanged:** rejected; the table would hide that consultants start analysts.
- **The `data-analyst` skill:** rejected; it is a user-invoked notebook and EDA skill, not a subagent role a planner can start with a brief.

## Non-goals
- Anonymisation, masking or aggregate-only output (D9); new credentials or connection setup; a data-connection test in Checks; changing consultant prose; editing the snow skill, benchmark scripts, tests or the open plans.

## Risks
- **Benchmark pin:** `plan-planner-benchmark-hard` V8 runs `sha256sum -c $H/inputs.sha256`, which hashes SKILL.md and `agents/*.md`. Do not apply this plan until that benchmark ends, or rebuild `$H/inputs.sha256` after with the `sha256sum ... > $H/inputs.sha256` command of step 1 in `skills/plan-tasks/evals/planner-bench/protocol-hard.md` (spec: Context C7).
- **Other open plans fail on re-verify:** `plan-planner-benchmark` V4 pins the same files by inline sha256; agents plan V8 expects exactly four role files and V4 the consultant 2 cell `explorer, researcher` (its V7 already fails today). Close or archive them first, or accept those failures (spec: Context C2, C7).
- **Uncommitted base:** the agents plan's staged edits to the same files; commit them first so this diff stands alone.
- **Read-only rests on the prompt and the role:** a role with write grants would still allow a misbehaving write; Manual 2 checks the grants.
- **Raw rows on disk:** result files (identifiers, free text) stay in the reply dir; `bench_run.py:95` moves that dir into the bench folder.
- **SKILL.md word budget:** 1697 of 1700 after this plan.

## Task Table
| task | effort | model | owns | depends on | group | check |
|---|---|---|---|---|---|---|
| T1 Analyst role file, Roles row, fenced replies, planner and consultant edits | low | mid | Create `skills/plan-tasks/agents/analyst.md`; Modify `skills/plan-tasks/SKILL.md`, `skills/plan-tasks/agents/planner.md`, `skills/plan-tasks/agents/explorer.md`, `skills/plan-tasks/agents/researcher.md`, `skills/plan-tasks/agents/consultant.md` | - | 1 | V1-V9 |
| T2 Verify and close the plan | low | cheap | Modify `docs/tasks/plan-plan-tasks-analyst.md`, `docs/tasks/plan-plan-tasks-analyst.spec.md` (and their `archive/` paths) | T1 | 2 | V1-V9, owns |

## Checks
```verify
V1: f=skills/plan-tasks/agents/analyst.md; for s in Objective Input Output Boundaries Limits 'May ask' Escalation; do rg -q "^## $s\$" $f || exit 1; done && test "$(wc -l < $f)" -le 40
V2: f=skills/plan-tasks/agents/analyst.md; for p in 'Reply file:' '<stem>.sql' '<stem>.csv' '<stem>.json' '<stem>.md' '<stem>-2.<ext>' 'answer: <one sentence' 'outside any code block' 'blocked: <reason>' 'needs: <question>' 'SELECT, WITH, DESCRIBE' 'Refuse DML, DDL' 'ends with `LIMIT`' 'SAMPLE (<n> ROWS)' 'snowsql -c <connection>' '~/.snowsql/config' 'never switch role' 'You ask nobody' 'At most 1 follow-up' 'identifiers included'; do rg -qF -- "$p" $f || exit 1; done && ! rg -qi 'anonymi|aggregate[- ]only|redact|mask' $f
V3: s=skills/plan-tasks/SKILL.md; rg -q '^\| analyst \|[^|]+\| mid \| medium \| \[agents/analyst\.md\]\(agents/analyst\.md\) \| nobody \| `blocked: <reason>`, `needs: <question>` \| data questions, not code;' $s && rg -q '^\| planner \|.*\| explorer, researcher, analyst, consultant 1 \|' $s && test "$(rg -c '\| explorer, researcher, analyst \|' $s)" -eq 2 && test "$(wc -w < $s)" -le 1700 && test "$(wc -l < $s)" -le 66
V4: s=skills/plan-tasks/SKILL.md; test "$(sed -n 1,21p $s | sha256sum | cut -c1-64)" = 36fad75faedafc766a35ad387f92c303677e81ef5acc981da2a9d86dcdb78afb && test "$(sed -n '/^The plan has one table/,$p' $s | sha256sum | cut -c1-64)" = a6a9e7d14d0b99e650881f124a1aaf09f4aa2c3179e411e4a9645fea9db756fe && rg -qxF 'Only the planner starts consultants (at most three nesting levels) and counts all calls; prompt files hold briefs, caps and escalation rules.' $s
V5: p=skills/plan-tasks/agents/planner.md; rg -q '^- Analysts: only when the question needs data from a table or file, not from code; at most 2 per plan, 1 follow-up each' $p && rg -qF '<name>-followup.md' $p && rg -qF 'explorers, researchers and analysts you started' $p && rg -qF 'analyst (data in a table or file)' $p && rg -qF '`analyst-1`' $p && rg -qF 'explorers: <n>, follow-ups: <n>, consult: <0|1|2|failed>' $p && test "$(wc -l < $p)" -le 40
V6: for r in explorer researcher; do f=skills/plan-tasks/agents/$r.md; { rg -qF 'inside one fenced code block' $f && rg -qF 'three backticks plus `text`' $f && rg -qF 'one line `answer: <one sentence>` outside the block' $f && rg -qF 'blocked: <reason>' $f && test "$(wc -l < $f)" -le 40; } || exit 1; done && rg -qF 'four backticks for both' skills/plan-tasks/agents/explorer.md
V7: c=skills/plan-tasks/agents/consultant.md; rg -qF '`<SKILL_DIR>/agents/analyst.md`, `mid`/`medium`' $c && rg -qF 'it counts in `delegated:`' $c && rg -qF 'At most 300 words, one line per point' $c && rg -qF '(explorers, researchers and analysts you started)' $c && test "$(wc -l < $c)" -le 40
V8: test "$(ls skills/plan-tasks/agents | sort | tr '\n' ' ')" = "analyst.md consultant.md explorer.md planner.md researcher.md "
V9: python3 -m unittest discover -s tests
```

## Rollback
Delete `skills/plan-tasks/agents/analyst.md` and restore the five modified files with `git checkout -- <path>` (they are staged: `git checkout` restores the index version, the agents plan's text).

## Open questions
- Q1 Default target: the planner cannot ask the person, so a request that names no Snowflake connection (and role) yields `needs:` and an Open question in that plan. Name the connection in the request, or later store a default? This plan stores none.
- **M10:** Fenced reply format is bundled into this plan: `answer:` is already at column 0 today, so the fence has no stated problem and adds two role files and two checks. Justification: the person asked in conversation for code in replies to sit in fenced blocks; that decision is outside anything the reviewer could read, so the question is whether to keep D10 here or split it into its own plan.

Spec: [plan-plan-tasks-analyst.spec.md](plan-plan-tasks-analyst.spec.md)
