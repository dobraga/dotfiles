---
name: weekly-recap
description: Summarize the week's work per project from the brain wiki (work done, metrics, open points). TRIGGER when the user asks to resume, recap or summarize what was worked on this week or in a date range, by project.
requires: [brain-ask]
---

<overview>
Builds a per-project recap of a date range (default: this week, Monday to today) from the brain wiki (`brain search`). Every number comes from a brain page, never invented. The recap says which projects have rich pages and which only have raw session stubs.
</overview>

<prerequisite>
Load `brain-ask` first (`brain search`: filter by tag and date, then read pages). This skill only adds the recap workflow on top; it does not read the index files directly.
</prerequisite>

<constants>
- Range: `--since` / `--until` as `YYYY-MM-DD` (default Monday to Sunday of this week); show times in the user's local time.
- Excluded by default, unless the user says otherwise: `dotfiles`, `herdr-mods`, `publish`, and any project named `tmp*`. Always honour exclusions in the request.
</constants>

<workflow>
## Step 1: Check capture health before saying anything is missing
Run `brain search "" --scope all --limit 1 --date-field created --json`. If the newest page is hours or days older than now, capture stalled: say so. Never answer "nothing recorded" before this check.

## Step 2: Index per project
`brain search "" --scope all --since <monday> --until <sunday> --json`, then group by `project` (or the `project/<slug>` tag) and drop the exclusions. Pages with no project go in one "other" group; skip raw stubs that are trivial (under about 30 words).
A hit whose path starts with `inbox:` is a pending note in the inbox database; read it with `brain inbox show <stem>`.

## Step 3: Read selectively
- Read pages from `BRAIN_DIR/<path>` in batches of about 10, starting with `decision`, `bugfix` and `feature` notes and project pages. For more than about 20, delegate the extraction to a subagent that returns every number verbatim with its page path.
- Use `tldr` to decide what to open.
- For projects with raw session stubs only, read the first 20-25 stubs: they give intent, not outcomes.

## Step 4: Write the recap
Per project, in this order, in the user's language:
1. **Work:** what was done and decided, with branch, PR or commit ids when present.
2. **Metrics:** only numbers found in brain pages, as a table when there are several variants, with units. Say when a number is assumed or from a non-controlled comparison.
3. **Open points:** pending todos, unverified items, decisions waiting for the user.
Mark projects that came only from raw stubs as "inferred from session stubs". End with the limits: capture gaps and what was not read.
</workflow>

<guardrails>
- Do not mix in the current session's own tooling work unless asked.
- Projects with few stubs and no wiki pages get one line, not a section.
- If `brain search` fails, say so and stop; do not fall back to reading the index files.
- Offer to save the recap to a file only after showing it.
</guardrails>
