---
name: bitbucket
description: "Read and write Bitbucket Cloud pull requests (list, details, CI, comments; open PR, edit title/description, comment, reply) using only bb.py via uv run. TRIGGER when the user gives a bitbucket.org URL or asks about a Bitbucket PR, pipeline, build status or review comments."
---

# Bitbucket Cloud

Use only `bb.py` from this skill's folder, always through `uv run`. Do not call the API with `curl`, `python -c` or any other route. If `bb.py` cannot do something, say so and offer to add a command to it.

```sh
S=bb.py   # relative to this skill's folder; cd there first, or prefix the folder shown when the skill loads
```

## Credentials

`bb.py` reads `BB_EMAIL` (Atlassian email, not a username), `BB_TOKEN` and optional `BB_WORKSPACE` (only for `prs --mine`) from the environment, then the dotfiles repo's `.env` (gitignored). The environment wins: a `BB_TOKEN` exported by the shell (`~/.zshrc` sources `~/.env`, a link to that `.env`) is the one used, and it is fixed at shell start, so after changing the file restart the session or unset the variable. Never print, log or commit the values, and never ask the user to paste a token. A 401 means bad credentials. A 403 means the token lacks a scope, and the error text lists `required=[...] granted=[...]`; scopes are fixed when a token is created, so a missing one means a new token.

Scopes the token needs (all end in `:bitbucket`):

| Scope | What it allows | Commands that need it |
|---|---|---|
| `read:pullrequest` | View and list PRs, their CI statuses, diffstat and comments | `prs`, `pr`, `ci`, `comments` |
| `write:pullrequest` | Create and update PRs, comment, reply, approve, merge | `pr-create`, `pr-edit`, `comment`, `reply` |
| `read:repository` | Read repository data | granted on the working token; not shown to be required by itself |
| `read:user` | Read the token owner's account | `prs --mine` (also needs `BB_WORKSPACE`) |
| `read:pipeline` | List pipelines and steps, read step logs | `ci-log` |

Verified on a token with exactly these five: `write:pullrequest` alone created a PR without `write:repository`. Do not add `write:pipeline` (it can trigger and stop pipelines) or `write:repository`.

## Read commands (run freely)

```sh
uv run $S prs WS/SLUG                  # open PRs with CI roll-up (ok / run / FAIL / none)
uv run $S prs --mine                   # my open PRs
uv run $S pr WS/SLUG#ID                # title, reviewers, +/- lines, description, CI, last 5 comments
uv run $S ci WS/SLUG#ID                # CI checks with URLs
uv run $S ci-log WS/SLUG#ID [--build N] [--tail 40]   # log tail of the failed step of the failed pipeline
uv run $S comments WS/SLUG#ID --limit 10   # "#id [re #parent] author @file:line: text"
```

Find `WS/SLUG` from the repo's git remote (`git remote -v`) when the user names a repo.

## Write commands (always confirm first)

```sh
uv run $S pr-create WS/SLUG --title T --source BRANCH [--dest develop] --body-file f.md
uv run $S pr-edit WS/SLUG#ID [--title T] [--body-file f.md]
uv run $S comment WS/SLUG#ID --body "..." [--path FILE --line N]
uv run $S reply WS/SLUG#ID <comment_id> --body "..."
```

Without `--yes` a write command only prints a PREVIEW (method, URL, body) and sends nothing. Required flow:

1. Run the command without `--yes` and show the user the preview.
2. Wait for an explicit OK.
3. Rerun the same command with `--yes`, then report what was sent and the returned link.

Long bodies (PR descriptions): write to a temp `.md` file, pass `--body-file`, and offer `/revu` for editing. `--yes` calls are in the `ask` list of `settings.json`, so the harness prompts on every send.

## Report back

State the PR key (`workspace/slug#id`) and the CI roll-up. For failures, name the failing check, give its URL, and run `ci-log` to say why it failed. If something could not be verified, say so.
