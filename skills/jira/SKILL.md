---
name: jira
description: "Read and write Jira Cloud work items (search with JQL, view, create, edit, transition, assign, comment, link) and browse projects, boards and sprints using only the Atlassian CLI `acli`. TRIGGER when the user gives a *.atlassian.net/browse/KEY-123 URL or a Jira key (ABC-123), or asks about Jira tickets, sprints, boards, backlog, or to create/move/comment on a ticket."
---

# Jira (acli)

Use only `acli jira ...`. Do not call the Jira REST API with `curl` or scripts. If `acli` cannot do something, say so. Docs: https://developer.atlassian.com/cloud/acli/guides/introduction/

## Setup check

Chain the check and the command in one Bash call, so a failed check stops the run: `skills/jira/doctor.sh && acli jira workitem view KEY-123`. Do this for every acli call below, read or write (a write still needs the user's OK first). If the check reports acli missing, tell the user to run `! skills/jira/install.sh` (Linux, macOS, Windows Git Bash; installs to `~/.local/bin`). If it reports not authenticated, tell the user to run `! acli jira auth login` (OAuth in the browser) themselves. Never ask for or print tokens.

## Read commands (run freely)

```sh
acli jira workitem view KEY-123                          # default fields
acli jira workitem view KEY-123 --fields '*all' --json   # everything (comments, links, custom fields)
acli jira workitem search --jql 'project = TEAM AND assignee = currentUser() AND statusCategory != Done'
acli jira workitem search --jql '...' --fields key,summary,status --limit 50 [--json|--csv|--count|--paginate]
acli jira workitem comment list --key KEY-123 [--limit 10 --order -created]
acli jira workitem link list --key KEY-123
acli jira project list | acli jira project view --key TEAM
acli jira board search --project TEAM --type scrum
acli jira board list-sprints --id <board_id>   # flags unverified: acli 1.3.40 prints root help for this command; try --id, then --board
acli jira sprint view --id <sprint_id>          # same caveat
acli jira sprint list-workitems --sprint <id> --board <id> [--jql '...']
```

Prefer `--json` when you need to parse output, and `--fields` to keep it small. `search` without `--limit`/`--paginate` returns one page only. Use `acli jira <group> <cmd> --help` for flags not listed here.

## Write commands (always confirm first)

```sh
acli jira workitem create --project TEAM --type Task --summary "T" [--description-file f.md] [--assignee @me] [--label a,b] [--parent KEY-1]
acli jira workitem edit --key KEY-1,KEY-2 [--summary S] [--description-file f.md] [--labels a,b] [--assignee EMAIL]
acli jira workitem transition --key KEY-1 --status "In Progress"
acli jira workitem assign --key KEY-1 --assignee @me     # or --remove-assignee
acli jira workitem comment create --key KEY-1 --body-file c.md
acli jira workitem link type                             # list link types; `link create` flags are unverified in acli 1.3.40, so ask the user before guessing
```

Required flow:

1. Show the user the exact command and content (summary, description, comment body, target keys).
2. Wait for an explicit OK.
3. Run it, then report the key and URL (`https://<site>.atlassian.net/browse/KEY-123`).

Rules:
- Bulk targets (`--jql`, `--filter`) first run as a `search` with the same JQL; show the matched keys and count before the write.
- `--yes` skips acli's own confirmation. Only add it after the user's OK, and never together with `--jql`/`--filter` without having shown the match list.
- `delete`, `archive` and project/board/sprint deletion are destructive: confirm each key explicitly.
- Long text: write to a temp file (let the user edit it before sending) and use `--description-file` / `--body-file`. Those files are **not** Markdown: plain text puts each paragraph on one line and shows `- ` and `|` literally. For anything with headings, bullets or a table, build ADF (see "Structured descriptions") and pass the `.json` file.
- `transition --status` takes the status name as defined in the project's workflow; on failure, view the item and report its current status instead of guessing.

## Report back

Give the key, summary, status and assignee for reads; the key, URL and what changed for writes. If something could not be verified, say so.

## Structured descriptions (cards with sections, lists, tables)

Build an ADF document in Python and write it to a `.json` file; `create --from-json` and `edit --description-file` both accept it. Node shapes: `{"type":"doc","version":1,"content":[...]}` with `heading` (`attrs.level` 3), `paragraph`, `bulletList` > `listItem` > `paragraph`, and `table` (`attrs` `isNumberColumnEnabled` false, `layout` default) > `tableRow` > `tableHeader`/`tableCell` > `paragraph`. Text nodes are `{"type":"text","text":"..."}` (bold: `marks` `[{"type":"strong"}]`); never put `\n` in a text node, it collapses. Keep a card short: Context, Done, Results (table), Open items, Acceptance. Check the stored shape after writing: `view KEY --fields description --json`.

## Creating cards: pitfalls (acli 1.3.40)

- `Work type is required` with a valid `--type` means the project has a required custom field, not a bad type. Find it by viewing a recent card with `--fields '*all' --json`, then copy the sibling's value (ML: `customfield_11122`, `platform` or `data`; pick the one cards of the same kind use). Pass it through `create --from-json` as `"additionalAttributes": {"customfield_11122": {"value": "data"}}`; the flag form of `create` has no way to set it.
- In `--from-json`, `"assignee": "@me"` is not resolved (error "cannot be assigned"); use the user's email.
- `--from-json` keys: `projectKey`, `type`, `summary`, `assignee`, `description` (ADF), `labels`, `additionalAttributes`. `acli jira workitem create --generate-json` prints the template.
- Unassigned by default; ask whether to assign, and to whom, before creating.
