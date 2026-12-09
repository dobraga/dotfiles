# Delegated Worker Brief

Use this template when building `--prompt` / `--prompt-file` for `herdr_delegate.py launch`.
Keep it focused: give only the task slice, never a whole plan or unrelated files.

```markdown
You are a delegated worker in Herdr (`<name>`). Complete only the task below.

## Task
<task description and target detail>

## Owns (files you may create/edit/delete)
<exact repo-relative paths, or "Read-only: edit nothing">

## Context
<only the relevant file:line pointers or spec excerpt>

## Checks (run last, must exit 0)
<exact verification command(s)>

## Boundaries
- Never start subagents or `hc` child terminals.
- Never edit files outside Owns.
- If blocked by missing context, ambiguity, or a permission prompt, stop and report `blocked: <reason>`.

## Reply
Write a concise summary (changed files, exact check commands + pass/fail output, or `blocked: <reason>`) to:
`Reply file: <reply_file>`

<if PARENT_HC_ID is known:>
When done or blocked, also notify your parent terminal:
`hc send <PARENT_HC_ID> "Done (<name>): <one-line summary>; details in <reply_file>"`
(or `"Blocked (<name>): <reason>"`).
```

## Read-Only Explorer Brief (for planning research)

Use this format with `plan_tasks.py launch --role explorer --read-only` (or `herdr_delegate.py launch --agent <agent> --model <model> --read-only`) to research code cheaply before writing a plan:

```markdown
You are a read-only explorer (`<name>`). Answer only the narrow question below.

## Question
<one narrow question about the codebase>

## Starting paths
<exact files or folders to inspect first>

## Boundaries
- Strictly read-only: never edit files, never run mutating commands, never start subagents or `hc` children.

## Reply
Write at most 40 lines of `path:line: <verbatim line>` followed by one line `answer: <one sentence>` (or `blocked: <reason>`) to:
`Reply file: <reply_file>`

<if PARENT_HC_ID is known:>
When done or blocked, notify your parent terminal:
`hc send <PARENT_HC_ID> "Done (<name>): <one-line answer>; details in <reply_file>"`
```
