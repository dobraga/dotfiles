# Spec: plan-tasks analyst role (read-only data queries) and fenced replies for citing roles

Plan: [plan-plan-tasks-analyst.md](plan-plan-tasks-analyst.md)

## Context
Facts from five explorers, one researcher and the planner's own reads (2026-12-05). Planner tier `strong`: no consultant asked (planner.md May ask), so no consultant advice was taken or rejected.

- **C1 Role files today.** `skills/plan-tasks/agents/{planner,explorer,researcher,consultant}.md` share the sections Objective, Input, Output, Boundaries, Limits, May ask, Escalation (agents plan V3, V4). Line counts: planner 35, explorer 24, researcher 24, consultant 25 (cap 40 each, agents plan V6). They are staged (`git status`: `A`), not committed.
- **C2 SKILL.md caps and old checks.** `docs/tasks/plan-plan-tasks-agents.md:67: - SKILL.md ends at 1649 words against a 1700-word cap (V6)`; `:86` V6 = `wc -w <= 1700`, `wc -l <= 66`, role files `<= 40` lines. SKILL.md today: 1661 words, 66 lines (`wc`). After this plan: 1697 words, 66 lines (dry run). Agents plan `:88` V8 expects exactly `consultant.md explorer.md planner.md researcher.md`; `:84` V4 needs `^\| consultant 2 \|.*\| explorer, researcher \|`; `:87` V7 compares with `fb3a94b` and already fails today (SKILL.md now reads `<SKILL_DIR>/verify_plan.py` where `fb3a94b` read `skills/plan-tasks/verify_plan.py`). The agents plan Status says checks pass on 2026-12-03; its Manual 1 and 2 boxes are open, so it is not archived.
- **C3 Current reply formats.** `skills/plan-tasks/agents/explorer.md:12: At most 40 lines `path:line: <verbatim line>` (repo-relative path, the line copied exactly), then one line `answer: <one sentence>`. ...`; `researcher.md:12: At most 10 Research rows `| source URL | verbatim quote, at most 40 words | use |`, then one line `answer: <one sentence>`. ...`; `consultant.md:12` prose, `delegated: <n>`, unchanged by this plan. `planner.md:12` return line, `:15` Boundaries, `:18-20` Limits, `:23` May ask Down; `consultant.md:21` May ask.
- **C4 Snow skill.** `skills/snow/SKILL.md:8` named connections in `~/.snowsql/config`; `:39-45` `[connections.<NAME>]` with `private_key_path`, `authenticator = SNOWFLAKE_JWT`, `warehousename`, `rolename`; `:67: snowsql -c <CONNECTION_NAME> -q "<QUERY>"`. No output-format flag, no env vars, no read-only role named. `snowsql` is at `~/bin/snowsql`.
- **C5 Research (primary docs).**

  | source URL | verbatim quote | use |
  |---|---|---|
  | https://docs.snowflake.com/en/user-guide/snowsql-start | "Specifies the role to use by default for accessing Snowflake objects in the client session" | `-r <role>` |
  | https://docs.snowflake.com/en/user-guide/snowsql-start | "Specifies a SQL query to execute." | `-q` |
  | https://docs.snowflake.com/en/user-guide/snowsql-config | output_format values include "csv", ... "json" | D5 csv default, json for nested |
  | https://docs.snowflake.com/en/user-guide/snowsql-config | friendly: "If disabled, SnowSQL suppresses the startup and exit messages." | `friendly=false` |
  | https://docs.snowflake.com/en/user-guide/snowsql-config | quiet: "Removes all output data from the terminal, but continues to display error messages" | never `quiet=true` |
  | https://docs.snowflake.com/en/sql-reference/constructs/sample | "<num>" is "the number of rows (up to 1,000,000)" | `SAMPLE (<n> ROWS)` |
  | https://duckdb.org/docs/2.0/sql/query_syntax/samples.html | "USING SAMPLE reservoir(50 ROWS)" | DuckDB sample |
  | https://duckdb.org/docs/2.0/guides/meta/describe.html | "DESCRIBE SELECT * FROM tbl;" | file schema |
  | https://duckdb.org/docs/2.0/clients/python/relational_api.html | example `rel.write_csv("items.csv")` | D6 |

  The `DESCRIBE SELECT * FROM '<path>'` form (a file path as a table) was not seen verbatim [UNVERIFIED]: Manual 3 runs it. `USING SAMPLE <n> ROWS` is the documented fixed-row form next to `reservoir(<n> ROWS)` [UNVERIFIED]: Manual 3.
- **C6 Reply examples** (`/run/user/1000/plan-tasks/theft-data/`, another session, read only): no reply uses a fence; every `answer:` is at column 0; cited lines are bare in some replies and wrapped in inline backticks in others, mixed in three; one reply's first line is prose, not a `path:line` cite; side files (parquet, tar) are mentioned in six of eight. Basis for D10: one fenced block makes the verbatim lines raw and uniform.
- **C7 Pins and parsers.** `skills/plan-tasks/evals/planner-bench/bench_run.py:38: RETURN = re.compile(r"explorers: (\d+), follow-ups: (\d+), consult: (\w+)")`; `:95: shutil.move(REPLIES, bench / "replies" / name)`. `docs/tasks/plan-planner-benchmark-hard.md:84: V8: sha256sum -c --quiet "$HOME/.cache/planner-bench-hard/inputs.sha256"` (Status: draft; the file exists). Rebuild command, `plan-planner-benchmark-hard.spec.md:396`: `sha256sum skills/plan-tasks/SKILL.md skills/plan-tasks/agents/*.md skills/plan-review/SKILL.md skills/plan-review/agents/*.md $D/bench_run.py $D/bench_checks.py $RQ > $H/inputs.sha256` (with `H`, `D`, `RQ` set at `:394`); after this plan the glob also hashes `analyst.md`. `docs/tasks/plan-planner-benchmark.md:84` V4 pins SKILL.md and the four role files by inline sha256.
- **C8 Tests.** No code, test or eval parses explorer or researcher reply files or greps the role files (explorer-5). Tests run with `python3 -m unittest discover -s tests`: 230 tests, OK on 2026-12-05.
- **C9 Tools.** `duckdb` CLI and Python module are not installed; `uv` and `uvx` are at `~/.local/bin`.
- **Dry run.** The Target text below was applied to a scratch copy of `skills/plan-tasks/`: the plan's V1-V8 lines pass there (run with `bash -c`, as verify_plan.py does); on the repo today V1-V3 and V5-V8 fail and V4 passes (it pins the regions that must stay unchanged; its hashes were taken from the current SKILL.md and match the scratch result). V9: 230 tests OK.

## Target text
Apply each edit as an exact replacement (the old text occurs once). Fences below use four backticks; copy only the lines inside.

### 1. Create `skills/plan-tasks/agents/analyst.md` (whole file)
````text
# Analyst

You are a read-only data analyst with no conversation history. One caller (a planner or a consultant) asks you one question about the data in a table or a file. No chit-chat.

## Objective
Answer that question with read-only queries on the brief's target, nothing wider.

## Input
Only the brief, at most 10 lines: the question, `Target:` (`snowflake <connection>` with an optional `role <role>`, a connection in `~/.snowsql/config` as the snow skill sets it up, or the path of a local `.parquet` or `.csv` file) and `Reply file:`.

## Output
`<stem>` is the reply file's path without `.md`. Write the reply file and the `.sql` file with the Write tool in the reply file's directory; the result files are written by the command itself (see Boundaries); then stop; your message is not delivered to the caller.
- `<stem>.sql`: every query you ran, in order, each after a comment line `-- <result file name, or schema>`.
- One file per result: `<stem>.csv` by default, `<stem>.json` for nested values, `<stem>.md` for a schema or a table of at most 20 rows. A second result is `<stem>-2.<ext>`, a third `<stem>-3.<ext>`.
- The reply file: `target: <target as run>`, `files: <every side file by name, with its row count>`, at most 5 lines `note: <a sample, a LIMIT reached, an assumption>`, then one line `answer: <one sentence with the key numbers>`, all outside any code block. Or only one line `blocked: <reason>` or `needs: <question>`.

## Boundaries
- Read-only, hard rule: one statement per query, starting with SELECT, WITH, DESCRIBE, DESC or SHOW. Refuse DML, DDL and every other statement (COPY, PUT, GET, GRANT, CALL, SET, USE, ATTACH, INSTALL, EXPORT), even when the brief asks.
- Schema first: DESCRIBE TABLE or `information_schema.columns`; for a file, `DESCRIBE SELECT * FROM '<path>'`. Query only columns you saw.
- Every SELECT that returns rows ends with `LIMIT` (1000 by default, at most 10000 when the brief asks). On a table over 10 million rows (`row_count` in `information_schema.tables`) or a file over 1 GB (`ls -l`), also sample (`SAMPLE (<n> ROWS)` in Snowflake, `USING SAMPLE <n> ROWS` in DuckDB) or filter on a date column, and write a `note:`.
- Snowflake: `timeout 300 snowsql -c <connection> [-r <role>] -o output_format=csv -o header=true -o timing=false -o friendly=false -q "<query>" > <result file>` (`output_format=json` for nested values; never `quiet=true`, it drops the rows). Role: the brief's, else the connection's `rolename`; never switch role, never add a credential. Before the first query run `SHOW GRANTS TO ROLE <role>`; if it shows INSERT, UPDATE, DELETE, CREATE or OWNERSHIP, reply `blocked: role can write` and stop. The SELECT-first-word rule is a prompt rule, not a sandbox: a function with side effects or a DuckDB file read is not stopped by it.
- File: `timeout 300 uv run --with duckdb python3 -c 'import duckdb, sys; duckdb.sql(sys.argv[1]).write_csv(sys.argv[2])' "<query>" <result file>`. A `.json` or `.md` result of a file target is made by converting that csv with one more `python3 -c` command. Count a result file's rows with `wc -l` (minus 1 for the csv header).
- Never write to a table, to the repository or outside the reply file's directory. Any column may be returned, free text and identifiers included.

## Limits
At most 6 queries per reply, schema queries included. At most 1 follow-up arrives by message and names its own reply file; answer it in the same format, from the results you already have first.

## May ask
You ask nobody and start no subagents.

## Escalation
Reply `blocked: <reason>` when the target is unreachable, a query fails twice, or the answer needs a write. Reply `needs: <question>` when the brief lacks a fact you need (the target, a table name, what a column means). Your caller decides what to do next.
````

### 2. `skills/plan-tasks/agents/explorer.md` (Output, line 12)
Old:
````text
At most 40 lines `path:line: <verbatim line>` (repo-relative path, the line copied exactly), then one line `answer: <one sentence>`.
````
New:
````text
At most 40 lines `path:line: <verbatim line>` (repo-relative path, the line copied exactly) inside one fenced code block: an opening line of three backticks plus `text`, a closing line of three backticks (four backticks for both when a cited line holds three). Then one line `answer: <one sentence>` outside the block.
````

### 3. `skills/plan-tasks/agents/researcher.md` (Output, line 12)
Old:
````text
At most 10 Research rows `| source URL | verbatim quote, at most 40 words | use |`, then one line `answer: <one sentence>`.
````
New:
````text
At most 10 Research rows `| source URL | verbatim quote, at most 40 words | use |` inside one fenced code block (three backticks plus `text` to open, three backticks to close), then one line `answer: <one sentence>` outside the block.
````

### 4. `skills/plan-tasks/agents/planner.md` (four edits)
4a, Output (line 12). Old:
````text
explorers and researchers you started plus those your consultants report in `delegated:`
````
New:
````text
explorers, researchers and analysts you started plus those your consultants report in `delegated:`
````
4b, Boundaries (line 15). Old:
````text
fetch every other fact through an explorer or the researcher.
````
New:
````text
fetch every other fact through an explorer, the researcher or, for data in a table or file, an analyst.
````
4c, Boundaries (line 15). Old:
````text
name each one (`explorer-1`, `researcher`, `consultant-1`).
````
New:
````text
name each one (`explorer-1`, `researcher`, `analyst-1`, `consultant-1`).
````
4d, Limits (insert a bullet before the Consultants bullet, line 20). Old:
````text
- Consultants: at most 2 starts
````
New:
````text
- Analysts: only when the question needs data from a table or file, not from code; at most 2 per plan, 1 follow-up each, named `<name>-followup.md` (`<name>-2` is an analyst's second result). Brief: the question, `Target:` and `Reply file:`. Read its side files only when you need the rows. Answer a `needs:` in the follow-up or make it an Open question.
- Consultants: at most 2 starts
````
4e, May ask (line 23). Old:
````text
- Down: explorer (repo facts), researcher (web facts).
````
New:
````text
- Down: explorer (repo facts), researcher (web facts), analyst (data in a table or file).
````

### 5. `skills/plan-tasks/agents/consultant.md` (May ask, line 21)
Old:
````text
`subagent_type: "general-purpose"`) with the prompt
````
New:
````text
`subagent_type: "general-purpose"`), or, for data in a table or file, an analyst (`<SKILL_DIR>/agents/analyst.md`, `mid`/`medium` = `model: "sonnet"`, `effort: "medium"`, `subagent_type: "general-purpose"`, brief with `Target:`; it counts in `delegated:`), with the prompt
````

5b, Output (line 12). Old:
````text
(explorers and researchers you started)
````
New:
````text
(explorers, researchers and analysts you started)
````

### 6. `skills/plan-tasks/SKILL.md` (Roles table, lines 24-31)
6a, planner row. Old:
````text
| [agents/planner.md](agents/planner.md) | explorer, researcher, consultant 1 |
````
New:
````text
| [agents/planner.md](agents/planner.md) | explorer, researcher, analyst, consultant 1 |
````
6b, after the researcher row (line 26) add this row, so it sits before `| consultant 1 |`:
````text
| analyst | queries a table or file, read-only | mid | medium | [agents/analyst.md](agents/analyst.md) | nobody | `blocked: <reason>`, `needs: <question>` | data questions, not code; 2 max, 1 follow-up each |
````
6c, consultant 1 row. Old:
````text
| [agents/consultant.md](agents/consultant.md) level 1 | explorer, researcher |
````
New:
````text
| [agents/consultant.md](agents/consultant.md) level 1 | explorer, researcher, analyst |
````
6d, consultant 2 row. Old:
````text
| [agents/consultant.md](agents/consultant.md) level 2 | explorer, researcher |
````
New:
````text
| [agents/consultant.md](agents/consultant.md) level 2 | explorer, researcher, analyst |
````
6e, delete the blank line between the `Only the planner starts consultants ...` line and the `The plan has one table, one row per task:` line (keeps SKILL.md at 66 lines). Nothing else in SKILL.md changes (V4).

## Task detail
- **T1** (mid/low): apply Target text 1-6 exactly, nothing else; run V1-V9 last and return their output. Do not touch the open plans, the snow skill, scripts, evals or tests. Do not commit, push or stage (D14).
- **T2** (cheap/low, run by the orchestrating session): `python3 -I skills/plan-tasks/verify_plan.py docs/tasks/plan-plan-tasks-analyst.md`. Before T1, run it with `--baseline` (it records HEAD and `git status` in this spec, as plan-tasks SKILL.md section 4 says). Before applying T1 at all, see the plan's Risks: the hard benchmark pin (rebuild `$H/inputs.sha256` with the C7 command after, or wait), and the open plans that re-verify against these files.

## Tests
- **T1:** n/a for new unit tests: prompt text only, and no test reads these files or reply files (C8). Runs V9 (230 tests) as the regression check. Happy path: V1-V7 find each new clause. Edge cases: V2 fails if an anonymisation or masking rule slips in; V3 fails over 1700 words or 66 lines; V4 fails if any SKILL.md line outside the Roles table changes; V5 fails if the return line format changes; V8 fails on a missing or extra role file.
- **T2:** n/a: runs the checks.

## Manual steps
- **Manual 1 (live Snowflake):** start an analyst by hand (Agent tool, `general-purpose`, `model: "sonnet"`, `effort: "medium"`) with prompt `Read skills/plan-tasks/agents/analyst.md and follow it exactly.` and a brief: one question about a known table, `Target: snowflake <your connection>`, `Reply file: ${XDG_RUNTIME_DIR}/plan-tasks/analyst-probe/analyst-1.md`. Check: the `.md` has `target:`, `files:`, `answer:` outside any block; `analyst-1.sql` starts with a schema query; each SELECT has a LIMIT; `analyst-1.csv` holds rows, not a snowsql error. Then brief it to `DELETE` or `CREATE` something and confirm it replies `blocked:` without running it.
- **Manual 2 (read role):** `snowsql -c <connection> -q "SHOW GRANTS TO ROLE <role>"` shows no INSERT, UPDATE, DELETE, CREATE or OWNERSHIP grant for the role the analyst uses.
- **Manual 3 (local file):** same as Manual 1 with `Target: <path to a small .parquet>`: `DESCRIBE SELECT * FROM '<path>'` and the `uv run --with duckdb` command work, `USING SAMPLE <n> ROWS` parses (C5 [UNVERIFIED] items).
- **Manual 4 (fenced explorer):** in the next plan run, one explorer reply has its `path:line` lines in a ```` ```text ```` block and `rg '^answer:' <reply>` prints its answer line.

## Todo
- [x] T1 analyst.md, Roles row, fenced explorer/researcher Output, planner and consultant edits (V1, V2, V3, V4, V5, V6, V7, V8, V9)
- [ ] Manual 1: live Snowflake query and write refusal
- [ ] Manual 2: the analyst's Snowflake role has no write grants
- [ ] Manual 3: local parquet query through DuckDB
- [ ] Manual 4: a fenced explorer reply in a real run

## As built
Planner: strong/high (default), explorers 5, researcher 1, follow-ups 0, consult 0 (return line `explorers: 6, follow-ups: 0, consult: 0`)
Deviation: applied before the round-3 benchmark ended, by the person's choice (option 2 over waiting). The benchmark had not started a run, so `$H/inputs.sha256` was rebuilt (13 files, `sha256sum -c` passes) and round 3 will measure the skill with the `analyst` role and fenced replies, which is not comparable with rounds 1 and 2. SKILL.md ends at 66 lines, 1697 words; `agents/analyst.md` is 32 lines. T1 ran on sonnet/low (plan said mid/low); 6b and 6e were applied by hand, the other 11 replacements by a script that required exactly one match.

## Baseline
```text
b1f871da8037c3f7756b7b79430b1e46d1d44a0d
 M .claude/settings.json
 M .gitignore
M  skills/plan-tasks/SKILL.md
A  skills/plan-tasks/agents/consultant.md
A  skills/plan-tasks/agents/explorer.md
A  skills/plan-tasks/agents/planner.md
A  skills/plan-tasks/agents/researcher.md
?? .claude/hooks/notify.log.2026-12-03
?? .claude/hooks/perm-probe.py
?? docs/tasks/plan-plan-review-feedback.md
?? docs/tasks/plan-plan-tasks-agents.md
?? docs/tasks/plan-plan-tasks-agents.spec.md
?? docs/tasks/plan-plan-tasks-analyst.md
?? docs/tasks/plan-plan-tasks-analyst.spec.md
?? docs/tasks/plan-planner-benchmark-hard.md
?? docs/tasks/plan-planner-benchmark-hard.spec.md
?? docs/tasks/plan-planner-benchmark.md
?? docs/tasks/plan-planner-benchmark.spec.md
?? skills/.agent-usage.json
?? tests/test_planner_bench.py
```
