Read sections 2 and 3 of {FROZEN}/plan-review/SKILL.md. Do not read the plan or the repository yourself, and do not add findings of your own.
Launch exactly one Agent call with subagent_type "Explore", model "sonnet", effort "medium" and this prompt, verbatim:
You are a fresh, read-only plan reviewer with no conversation history; do not ask questions. Read {FROZEN}/one-goldfish.md and follow it exactly. Plan: {PLAN} (read all of it). Repository root: {REPO} (read and search it; never edit or write files, never run commands that change files). Return your report as your final message.
Handle its reply as section 2 says, then write the report to {REPORT} as section 3 says, with one Reviewer Status row `| merged | <completed or not run> | mid |`, the reviewer's comprehension prelude under `## Paraphrase (comprehension)` and its Searches under `## Zoom-out searches`. Write `n/a` for Category, Justification and Proposed edit, and `none` under `## Applied`.
{QUOTE}
Your last line is `plan-review: {REPORT}`.
