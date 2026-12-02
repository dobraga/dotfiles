---
name: weekly-recap
description: Summarize the week's work per project from claude-mem (work done, metrics, open points). TRIGGER when the user asks to resume, recap or summarize what was worked on this week or in a date range, by project.
requires: [claude-mem:mem-search]
---

<overview>
Builds a per-project recap of a date range (default: this week, Monday to today) from claude-mem memory. Every number comes from memory or a prompt, never invented. The recap says which projects have rich notes and which only have prompts.
</overview>

<prerequisite>
Load `claude-mem:mem-search` first and follow its 3-layer workflow (search, then timeline, then `get_observations`, filtering before fetching). Load its MCP tools with ToolSearch if they are deferred. This skill only adds the recap workflow on top; it does not read the database directly.
</prerequisite>

<constants>
- Range: `dateStart` / `dateEnd` as `YYYY-MM-DD`; show times in the user's local time.
- Excluded by default, unless the user says otherwise: `dotfiles`, `herdr-mods`, `publish`, and any project named `tmp*`. Always honour exclusions in the request.
</constants>

<workflow>
## Step 1: Check capture health before saying anything is missing
Run `search(type="observations", orderBy="date_desc", limit=1)` and the same with `type="prompts"`. If the latest prompt is hours or days ahead of the latest observation, capture stalled: say so, and use prompts for that gap. Never answer "nothing recorded" before this check.

## Step 2: Index per project
`search(type="observations", dateStart=..., dateEnd=..., orderBy="date_asc", limit=100)`, paging with `offset`, then group by project and drop the exclusions. Do the same with `type="prompts"` and skip prompts that start with `<task-notification` or are under 30 chars.

## Step 3: Read selectively
- `get_observations` in batches of about 10, only for hand-saved notes ("Manual memory") and `decision`, `bugfix` and `feature` observations. For more than about 20, delegate the extraction to a subagent that returns every number verbatim with its observation ID.
- `timeline` around an observation only when its title is unclear.
- For projects with prompts only, read the first 20-25 real prompts: they give intent, not outcomes.

## Step 4: Write the recap
Per project, in this order, in the user's language:
1. **Work:** what was done and decided, with branch, PR or commit ids when present.
2. **Metrics:** only numbers found in memory, as a table when there are several variants, with units. Say when a number is assumed or from a non-controlled comparison.
3. **Open points:** pending todos, unverified items, decisions waiting for the user.
Mark projects that came only from prompts as "inferred from prompts". End with the limits: capture gaps and what was not read.
</workflow>

<guardrails>
- Do not mix in the current session's own tooling work unless asked.
- Projects with few prompts and no observations get one line, not a section.
- If the search tools fail, say so and stop; do not fall back to reading the database.
- Offer to save the recap to a file only after showing it.
</guardrails>
