---
name: herdr-tasks
description: Use the Herdr Tasks panel (dg-tasks mod) and its scheduler `herdr-tasks`: detected scripts, saved command/prompt/set tasks, cron schedules, run history and inbox. TRIGGER when the user asks to create, schedule, run, pause, retry or inspect a Herdr task, set or cron job, asks why a scheduled run failed or is missing, or asks how the Tasks panel or `herdr-tasks` works.
---

# Herdr Tasks (dg-tasks + herdr-tasks)

The Tasks panel lists the scripts of the active folder (npm/bun/pnpm/yarn, make, just, pyproject), saves your own tasks, runs them now or on a cron, and shows history. The panel is only a front end: the scheduler `herdr-tasks` (bun, login service) runs schedules and background runs. Source: `herdr-mods/dg-tasks` (docs: its `README.md`, `RECIPE.md`) and `herdr-mods/tools/tasks`.

## Task kinds

| Kind | Runs | Where |
|---|---|---|
| script | detected, read-only; `▶` opens a tab running it | panel only, not in the store |
| command | `sh -c <command>` | new tab (`▶`) or background via `herdr-tasks run` |
| prompt | headless agent (`claude` or `agy`) with `permission` read-only / edit / full | background, output is a Markdown file per run |
| set | ordered steps (command, prompt or reference to a saved task) | background |

Prompt `workspace`: `worktree` (new git worktree and branch per run) or `root` (the folder). Scheduled prompts run unattended; `full` disables the agent's safety prompts, so never pick it without the user's OK.

## Store

`~/.config/herdr-app/data/tasks/tasks.json` (`{version:1, folders:{<folder>:[task]}, pins:{<folder>:[key]}}`). A folder key starting with `@` is a space profile (`@work`, or `@*`): shown in every folder of it, runs from home.

Task fields: `id`, `name`, `kind`, `command` or `prompt` (+ `agent`, `model`, `effort`, `permission`, `workspace`) or `steps`, `cwd`, `schedule: {cron}|null`, `paused`, `catchUpMinutes`, `timeoutMinutes`, `pinned`.

Prefer the panel (`+`) for creating and editing. If editing the file by hand, keep valid JSON, back it up first, and have the user check it in the panel. Do not delete tasks without the user's OK.

## CLI (`herdr-tasks`)

```sh
herdr-tasks ls                      # JSON: scheduler pid (0 = stopped), tasks with cron, next, last run
herdr-tasks history [--task ID] [--limit N]   # JSON runs: status, trigger, started, output_file
herdr-tasks run ID [--wait]         # detached by default; --wait prints the run JSON and exits 1 on failure
herdr-tasks run ID --from STEP --retry-of RUN_ID   # retry a failed set from a step, keeping earlier results
herdr-tasks pause|resume ID | --all
herdr-tasks next "0 9 * * 1-5" --count 3   # validate a cron and show the next runs
herdr-tasks seen RUN_ID | --all     # mark runs read
herdr-tasks service status|install|uninstall   # login service for the scheduler
herdr-tasks version
```

Run output: `output_file` of the run in `history` (Markdown per run, under `~/.local/state/herdr/tasks/runs`). Daemon log: `~/.local/state/herdr/tasks/daemon.log`.

## Sets

- Steps `{id, kind, command|prompt|ref, when, onFailure}`; `id` matches `[a-z][a-z0-9_]{0,31}`; `when`: `always` | `prev_ok` | `prev_output`; `onFailure`: `stop` | `continue`.
- Results flow to later **prompt** steps as `{{steps.<id>.<field>}}` (prompt: `response`, `exit_code`, `failed`; command: `stdout`, `stderr`, `exit_code`, `failed`).
- **Command steps never get `{{...}}`** (the panel rejects it on Save). Use env vars: `$HERDR_<ID>_<FIELD>` (e.g. `$HERDR_S1_STDOUT`, trimmed, capped at 100 KB).
- A `task` step references a saved task live: editing the task changes the set, deleting it breaks the set. A set cannot include itself.

## Schedules

Standard 5-field cron. Presets: hourly `0 * * * *`, every morning `0 9 * * *`, weekdays `0 9 * * 1-5`, Mondays `0 9 * * 1`, Fridays `0 17 * * 5`. Always validate with `herdr-tasks next "<cron>" --count 3` and show the user the times. The daemon picks up store changes on its next 30 s tick. `catchUpMinutes` runs a missed schedule if the machine is back within that window (omit = default, skip if missed).

## Troubleshooting

1. `herdr-tasks ls`: `scheduler: 0` means the daemon is stopped. Fix with `herdr-tasks service status`, then ask the user to run `! herdr-tasks service install` (the panel banner also has a Start button).
2. Task not firing: check `paused`, `paused_all`, cron validity (`next`), then `daemon.log`.
3. Failed run: `herdr-tasks history --task ID --limit 5`, read its `output_file`, report the error. Retry a set with `--from`/`--retry-of`.
4. Prompt tasks need `claude` or `agy` on PATH (`command -v claude`).
5. Without `herdr-tasks` the panel still lists scripts and `▶` in a tab works; schedules and background runs are off.
6. Panel not showing: the mod ships with `"place": "none"`; add `{ "id": "tasks", "type": "block", "content": { "mod": "dg-tasks" } }` to a layout and restart Herdr. Install: `./install.sh dg-tasks` in `herdr-mods` (`--no-tasks` skips the scheduler).

## Rules

- `run` executes whatever command or prompt is stored: confirm with the user before running a task they did not ask for, and before scheduling anything with `permission: full`.
- Report UI changes as "not tested live" unless exercised; list the panel steps to check.
