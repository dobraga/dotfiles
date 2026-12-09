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

`bb.py` reads `BB_EMAIL`, `BB_TOKEN` and optional `BB_WORKSPACE` from the environment, then the dotfiles `.env`. Never print, log or commit them, and never ask the user to paste a token. On a 401 or 403 (the 403 text lists `required=[...] granted=[...]`), read [references/credentials.md](references/credentials.md) for the scope table and the environment-over-`.env` precedence.

## Check, then run

Chain the login check and the command in one Bash call, so a bad login stops before the command runs:

```sh
uv run $S status && uv run $S prs --mine
```

If `status` fails, report its message (401 bad credentials, missing `BB_TOKEN`) and stop; see Credentials. Do the same for every command below.

## Read commands (run freely)

```sh
uv run $S prs WS/SLUG                  # open PRs with CI roll-up (ok / run / FAIL / none)
uv run $S prs --mine                   # my open PRs
uv run $S pr WS/SLUG#ID                # title, reviewers, +/- lines, description, CI, last 5 comments
uv run $S diff WS/SLUG#ID              # unified diff of the PR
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
uv run $S ci-run WS/SLUG#ID [--build N]   # start a new pipeline like the failed one (not a retry)
```

`ci-run` is not a retry: Bitbucket's API has no retry endpoint and rejects a pull-request target, so it starts a new pipeline on the PR's source branch and commit, and the old failed status stays on the PR next to the new one. Run `ci-log` first, and only start a new one when the failure is not caused by the change (for example a provider download that failed). To retry the same pipeline, use "Rerun" in the Bitbucket UI.

Without `--yes` a write command only prints a PREVIEW (method, URL, body) and sends nothing. Required flow:

1. Run the command without `--yes` and show the user the preview.
2. Wait for an explicit OK.
3. Rerun the same command with `--yes`, then report what was sent and the returned link.

Long bodies (PR descriptions): write to a temp `.md` file, pass `--body-file`, and let the user edit it before sending. `--yes` calls are in the `ask` list of `settings.json`, so the harness prompts on every send.

## Report back

State the PR key (`workspace/slug#id`) and the CI roll-up. For failures, name the failing check, give its URL, and run `ci-log` to say why it failed. If something could not be verified, say so.
