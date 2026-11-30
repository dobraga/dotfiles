# Bitbucket credentials and scopes

Reference for `bb.py` auth; read it when a command fails with 401 or 403, or when creating a token.

`bb.py` reads `BB_EMAIL` (Atlassian email, not a username), `BB_TOKEN` and optional `BB_WORKSPACE` (only for `prs --mine`) from the environment, then the dotfiles repo's `.env` (gitignored). The environment wins: a `BB_TOKEN` exported by the shell (`~/.zshrc` sources `~/.env`, a link to that `.env`) is the one used, and it is fixed at shell start, so after changing the file restart the session or unset the variable. Never print, log or commit the values, and never ask the user to paste a token. A 401 means bad credentials. A 403 means the token lacks a scope, and the error text lists `required=[...] granted=[...]`; scopes are fixed when a token is created, so a missing one means a new token.

Scopes the token needs (all end in `:bitbucket`):

| Scope | What it allows | Commands that need it |
|---|---|---|
| `read:pullrequest` | View and list PRs, their CI statuses, diffstat and comments | `prs`, `pr`, `ci`, `comments` |
| `write:pullrequest` | Create and update PRs, comment, reply, approve, merge | `pr-create`, `pr-edit`, `comment`, `reply` |
| `read:repository` | Read repository data | granted on the working token; not shown to be required by itself |
| `read:user` | Read the token owner's account | `prs --mine` (also needs `BB_WORKSPACE`) |
| `read:pipeline` | List pipelines and steps, read step logs | `ci-log`, `ci-run` (to find the failed run) |
| `write:pipeline` | Start and stop pipelines | `ci-run` |

Verified on a token with exactly these six. `write:pullrequest` alone created a PR without `write:repository`, so do not add that. `write:pipeline` is the most sensitive of the set (it can start pipelines on any branch), so the token only has it because `ci-run` needs it.
