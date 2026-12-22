---
name: herdr-tasks
description: Use the Herdr Tasks panel (dg-tasks mod) and its scheduler `herdr-tasks`: detected scripts, saved workflows (command, prompt, saved task, approval, alert and condition steps), cron and `at` schedules, run history and inbox. TRIGGER when the user asks to create, schedule, run, pause, retry, approve or inspect a Herdr task or workflow, set or cron job, asks why a scheduled run failed or is missing, or asks how the Tasks panel or `herdr-tasks` works.
---

# Herdr Tasks (dg-tasks + herdr-tasks)

The Tasks panel lists the scripts of the active folder (npm/bun/pnpm/yarn, make, just, pyproject), saves your own workflows, runs them now or on a schedule, and shows history. The panel is only a front end: the scheduler `herdr-tasks` (bun, login service) runs schedules and background runs. Source: `herdr-mods/dg-tasks` (docs: its `README.md`, `RECIPE.md`) and `herdr-mods/tools/tasks`.

## Task kinds

| Kind | Runs | Where |
|---|---|---|
| script | detected, read-only; `▶` opens a tab running it | panel only, not in the store |
| workflow | trigger (manual, cron, "at") plus steps: command, prompt, saved task, approval, alert, condition; parallel steps side by side | background |

Every saved task is a workflow (see `## Workflows`). A single command or prompt is a workflow with one step.

Prompt steps: headless agent (`claude` or `agy`) with `permission` read-only / edit / full; output is a Markdown file per run. Prompt `workspace`: `worktree` (new git worktree and branch per run) or `root` (the folder). Scheduled prompts run unattended; `full` disables the agent's safety prompts, so never pick it without the user's OK.

## Store

`~/.config/herdr-app/data/tasks/tasks.json` (`{version:1, folders:{<folder>:[task]}, pins:{<folder>:[key]}}`). A folder key starting with `@` is a space profile (`@work`, or `@*`): shown in every folder of it, runs from home.

Task fields: `id`, `name`, `kind` (`workflow`), `steps` (at least one), `schedule: {cron}|{at}|null`, `cwd`, `paused`, `catchUpMinutes`, `timeoutMinutes`, `pinned`. A prompt step also has `agent`, `model`, `effort`, `permission`, `workspace`.

Prefer the panel (`+`) for creating and editing. If editing the file by hand, keep valid JSON, back it up first, and have the user check it in the panel. Do not delete tasks without the user's OK.

## CLI (`herdr-tasks`)

```sh
herdr-tasks ls                      # JSON: scheduler pid (0 = stopped), tasks with cron, next, last run
herdr-tasks history [--task ID] [--limit N]   # JSON runs: status, trigger, started, output_file
herdr-tasks run ID [--wait]         # detached by default; --wait prints the run JSON and exits 1 on failure
herdr-tasks run ID --from STEP --retry-of RUN_ID   # retry a failed workflow from a step, keeping earlier results
herdr-tasks run ID --from STEP --retry-of RUN_ID --approve   # approve a waiting approval step; continues the same run (refused with "is not waiting" otherwise)
herdr-tasks pause|resume ID | --all
herdr-tasks next "0 9 * * 1-5" --count 3   # validate a cron and show the next runs
herdr-tasks seen RUN_ID | --all     # mark runs read
herdr-tasks service status|install|uninstall   # login service for the scheduler
herdr-tasks version
```

Run output: `output_file` of the run in `history` (Markdown per run, under `~/.local/state/herdr/tasks/runs`). Daemon log: `~/.local/state/herdr/tasks/daemon.log`.

## Workflows

- Steps `{id, kind, ...}`: `command` (`command`), `prompt` (`prompt` plus agent options), `task` (`ref` to a saved task), `approval` (`{id, kind: "approval", message?, when?}`), `alert` (`level`: `info` | `warn`, `message`), `condition` (`check`: `{step, field, op, value?}`). `id` matches `[a-z][a-z0-9_]{0,31}`; `when`: `always` | `prev_ok` | `prev_output`; `onFailure`: `stop` | `continue`.
- `parallel: true` runs a step alongside the step above. Consecutive steps form a layer. A layer holds at most 3 steps. Steps side by side share the worktree and cannot use each other's results; a later layer may reference any earlier layer's results.
- `when` looks at the previous layer: `prev_ok` needs all of it `done`; `prev_output` also needs non-empty output.
- Results flow to later **prompt** steps as `{{steps.<id>.<field>}}` (prompt: `response`, `exit_code`, `failed`; command: `stdout`, `stderr`, `exit_code`, `failed`).
- **Command steps never get `{{...}}`** (the panel rejects it on Save). Use env vars: `$HERDR_<ID>_<FIELD>` (e.g. `$HERDR_S1_STDOUT`, trimmed, capped at 100 KB).
- A `task` step references a saved task live: editing the task changes the workflow, deleting it breaks the workflow. A workflow cannot include itself.
- Approval: the run stops at the approval step and gets status `waiting` ("waiting for approval"); later steps are skipped with the same reason. Approve in the panel or with `run ... --approve`. Approve continues the same run; a second approve is refused. A waiting run is not running, so it survives scheduler restarts.
- The timeout applies to each step (side-by-side steps each their own; an approval step waits with no timeout).
- Alert: `{id, kind: "alert", level: "info"|"warn", message}`. The message may use `{{steps.<id>.<field>}}` (text, never a shell). It never fails; the run goes on. When the run ends (or waits), the Tasks panel raises one toast per alert (unless notifications are `off`), the run's Inbox row shows the messages tagged INFO or WARN (warn: under Review), and history keeps `level` and `message` on the step record. A saved task with an alert step cannot be used as a step of another workflow.
- Condition: `{id, kind: "condition", check: {step, field, op, value?}}` compares one field (`exit_code`, `stdout`, `stderr`, `response`, `failed`) of a step in an earlier layer, `op` `equals` | `not_equals` | `contains` | `not_contains` | `empty` | `not_empty`, as trimmed text (a step that did not run reads as empty). Its `response` is `yes` or `no`. A failing step stops the run unless its IF THIS STEP FAILS is "keep going", so a condition on a step's exit code reaches its No branch only when that step keeps going; the run still ends failed.
- Branches: a step with `"branch": {"of": "<condition id>", "on": "yes"|"no"}` runs only when that condition answered `on`, else it is skipped ("branch not taken"). Branch steps come right after their condition (yes and no in any order); the first step without that branch joins both paths, and its `when` looks at the path that ran. No condition inside a branch; approval, condition and branch steps never run side by side.
- Editor canvas: every card shows its step id (`s1`, `s2`…) as a chip; the "Pass:" chips under a message, prompt or command field read `<id> · <name>.<field>` (name: the agent, the saved task, or `command`), so `{{steps.s2.response}}` can be matched to its card.
- A task with a legacy kind `command`/`prompt`/`set` is read as `workflow`; the panel saves it back after a backup `tasks.json.pre-workflows`.

## Outcome-loop patterns

Frame recurring workflows around durable outcomes (verb-level loops) rather than passive reminders. A compact 4-step pattern using valid primitives (`command` -> `prompt` -> `command`/`prompt` outside judge -> `condition` + `branch` to `alert` (`warn`) or `approval`):

1. `fetch` (`command`): pull raw primary data (git diff, metrics, logs, test output) — never ask a prompt to guess.
2. `act` (`prompt`, `read-only` or `worktree`): analyze or prepare a candidate change using `{{steps.fetch.stdout}}`.
3. `judge` (`command` verifier/test or separate read-only `prompt` judge): evaluate against an objective check/rubric using `$HERDR_ACT_RESPONSE` (for `command`) or `{{steps.act.response}}` (for `prompt`).
4. `gate` (`condition` + `branch`): check `judge` (`exit_code` or `response`); on failure or warning, emit `alert` (`warn`) or stop at `approval` before any external or mutating step.

Note: `condition` sits in its own layer after `judge` (`onFailure: "continue"` if checking `exit_code` on a failing command), followed by `branch` steps (`"on": "yes"` / `"no"`).

## Schedules

Standard 5-field cron (`{"cron": "..."}`), or a one-time `at` (`{"at": "<ISO time>"}`, runs once). Presets: hourly `0 * * * *`, every morning `0 9 * * *`, weekdays `0 9 * * 1-5`, Mondays `0 9 * * 1`, Fridays `0 17 * * 5`. Always validate with `herdr-tasks next "<cron>" --count 3` and show the user the times. The daemon picks up store changes on its next 30 s tick. `catchUpMinutes` runs a missed schedule if the machine is back within that window (omit = default, skip if missed).

## Troubleshooting

1. `herdr-tasks ls`: `scheduler: 0` means the daemon is stopped. Fix with `herdr-tasks service status`, then ask the user to run `! herdr-tasks service install` (the panel banner also has a Start button).
2. Task not firing: check `paused`, `paused_all`, cron validity (`next`), then `daemon.log`.
3. Failed run: `herdr-tasks history --task ID --limit 5`, read its `output_file`, report the error. Retry a workflow with `--from`/`--retry-of`.
4. Prompt steps need `claude` or `agy` on PATH (`command -v claude`).
5. Without `herdr-tasks` the panel still lists scripts and `▶` in a tab works; schedules and background runs are off.
6. Panel not showing: the mod ships with `"place": "none"`; add `{ "id": "tasks", "type": "block", "content": { "mod": "dg-tasks" } }` to a layout and restart Herdr. Install: `./install.sh dg-tasks` in `herdr-mods` (`--no-tasks` skips the scheduler).
7. A run stuck on `waiting`: it needs Approve (panel, or `run ID --from STEP --retry-of RUN_ID --approve`). It is not an error.
8. After upgrading the mod or tools, restart the scheduler: `systemctl --user restart herdr-tasks.service`.

## Rules

- `run` executes whatever command or prompt they are given: confirm with the user before running a task they did not ask for, and before scheduling anything with `permission: full`.
- Report UI changes as "not tested live" unless exercised; list the panel steps to check.
