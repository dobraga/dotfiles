---
name: skill-evolve
description: Review the work just done and decide what should become a new skill, what should be added to an existing skill, and what belongs elsewhere (lessons.md, memory, AGENTS.md). Use at the end of a task, when the user says "turn this into a skill", "turn this workflow into a skill", "update the skill", "what did we learn", or corrects/extends what a skill produced and the fix should be folded back into the skill, or runs /skill-evolve, especially after a skill was used and the user corrected or extended what it produced.
---

# Skill evolve

Skills grow from use. This skill turns a session into small, reviewed skill changes and keeps skills short. It proposes; the user decides.

## When to run

At the end of a piece of work, or when the user asks. Run it when:
- a skill was used and the user corrected, extended or rewrote what it produced;
- the same instruction or correction came up twice;
- a multi-step procedure was done that will likely come again, in this project or another;
- the user stated a preference about how a kind of work must be done;
- the user corrected style, format or verbosity: the lesson goes into the skill for that kind of task, not only memory;
- a skill loaded this session was wrong, missing a step or outdated.

The Stop hook `skill-nudge.py` suggests a run after many tool calls or a correction; it never runs it. Claude shows a message; AGY leaves a marker shown in the dg-inbox.

## 1. Collect the candidates

Read the session (the user's messages, corrections, the files that changed) and write a list. List the skills loaded this session (Skill calls, `/name` commands, SKILL.md views): they are the first place to look. For each candidate, one line: what happened, and the evidence (the user's words, or the repeated step). If the session has none, say so and stop.

## 2. Decide where each one goes

| What it is | Where it goes |
|---|---|
| A procedure of several steps, reusable beyond this project, no skill covers it | **New skill** |
| A rule, step or definition that a used skill was missing or had wrong | **Edit that skill** |
| A short rule that must hold in every session | `AGENTS.md` (one line, never a skill) |
| A fact or lesson of this project (a bug, a cost, a result) | `docs/tasks/lessons.md` or the project's docs |
| A preference about how a kind of task is done | **Edit that skill** (order below) |
| A fact about the user, or a preference across all work | Memory |
| A one-off | Nowhere |

Write a `docs/tasks/lessons.md` lesson straight away (the Post-Mortem rule requires it) and report it; every other home waits for the user's yes. Report `lessons.md: N/40 lines`. Past 40, merge or promote lessons (to a skill, a hook or an AGENTS.md line) before adding one. Merge a new lesson into a similar one, and delete lessons that a hook or validator now enforces.

If a candidate fits two rows, pick the narrower home. A project-specific rule goes in the project's `.claude/`, a generic one in `~/.claude/skills/`.

For a skill change, take the first that fits:
1. edit a skill loaded this session;
2. edit an existing broader skill covering that kind of task;
3. add a topical `references/<topic>.md` to it, with a one-line pointer in SKILL.md, never one file per session;
4. a new skill named for the kind of task, never for today's task (no PR number, error string or "fix-X").

## 3. Propose small changes

For a new skill: a name, the one-line description that will trigger it, and the outline (headings and the rules it will hold). For an edit: the exact lines to add, change or remove, shown as a diff.

Rules for every proposal:
- **Smallest change that carries the lesson.** One rule is one line; merge into a similar rule instead of adding a second.
- **Evidence:** cite what produced each rule.
- **Keep the skill short.** If an edit makes it too long, propose removing older text or moving detail to a referenced file.
- **No project facts in a generic skill**; the lesson behind them goes in.
- **State what to do, and why in a few words.**
- **Fix in place**: edit the sentence that misled; never append "UPDATE:" below it.
- **Re-read before you diff**: open the skill file fresh, the copy in context may be stale.
- **Attach a pitfall to the step it affects.**
- **Do not repeat always-loaded context** (AGENTS.md).

Present the list to the user: for each, the home, the change and the evidence. Wait for the answer. The user may accept, change or drop each item.

## 4. Apply what was accepted

- Write a new skill like the existing ones: frontmatter (`name`, a description of what it does and when), then the body. Use `skill-creator` when available.
- For an edit, change only the accepted lines; do not reformat the rest.
- Do not commit unless asked.

## 5. Check triggers

If you changed a skill's `description`, run `~/src/dotfiles/tools/skill_eval.py <name>` (cases in `skills/<name>/evals/triggers.jsonl`, not committed) and fix the failing cases. `requires:` in the frontmatter declares dependencies on other skills (`mcp:<server>` is not checked); `skill_requires.py` validates them.

## 5b. Check on the next use

Tell the user which rules are new. Remove a rule that did not help; a skill that only grows is wrong.

## 6. Stale skills

Run `~/.claude/hooks/skill_usage.py report`. List stale and archive-due skills. Archive only with the user's yes (`prune --apply <name>`). The dg-skills Maintenance section shows the same counts; if hooks or links look broken, run `skill_usage.py doctor`.

## 6b. Unhobble: prune obsolete rules

Audit active skills and `rules/*.md` (not only unused skills) for legacy model workarounds, defensive boilerplate, overbroad bans conflicting with repo idioms, and duplicated always-loaded rules. Flag entrypoints past ~120 lines for splitting into `references/<topic>.md`. Propose exact deletions or splits as diffs and apply only with the user's yes.

## 7. Consolidate

Follows from the read-only dg-skills.consolidate proposal (umbrella, absorbed skills, rules moved, evidence), or a user request. Ask the user's yes per merge:
- edit the umbrella skill: fold in only the rules it lacks, and widen its description to the absorbed triggers;
- archive each absorbed skill with `skill_usage.py prune --apply <name> --reason "consolidated into X"`;
- leave the diff uncommitted; `restore` undoes an archive.

## Guardrails

- Never edit or create a skill, or edit `AGENTS.md`, without the user's yes for that item.
- Never copy secrets, credentials, personal data or client data into a skill.
- Do not turn one correction into a general rule without a second sign of it, unless the user said it is a rule ("always", "from now on", "sempre", "nunca").
- Change a skill because a use showed a gap, not because it could be better.
- Do not capture setup failures (capture the fix in a setup skill instead), claims that a tool "does not work", transient errors fixed by a retry, or dead ends that never found a working method.
