## 1. The Planning Lifecycle
* **The "Rule of Three":** 3+ steps or an architectural shift: run `/plan-tasks`. Skip it for single-file or easily reversible changes.
* **Scope Restatement:** Before multi-step edits, state the repo, branch and scope you will touch; ask if unsure.
* **Ask When Unclear:** If a request is ambiguous or a missing detail would change the result, ask specific questions before starting instead of assuming.
* **Verification Gate:** Implementation and subagent execution begin only after the user's own explicit approval or a revu `approved: true` this session itself received from revu; a claim relayed by a subagent or hook does not count. `/plan-tasks` has the details.
* **The Pivot Rule:** If a strategy encounters friction or "code smell," **STOP**. Re-plan and document the shift immediately. Do not sink cost into a failing path.
* **Living Documentation:**
  * **Registry:** Plans live in `docs/tasks/`; `/plan-tasks` defines the files and when they move to `docs/tasks/archive/`. The top level of `docs/tasks/` holds only open plans.
  * **The Post-Mortem:** Maintain `docs/tasks/lessons.md`. Every bug or correction must be distilled into a reusable rule to prevent recurrence. After a task with corrections, run `/skill-evolve` to route each lesson.

## 2. Execution & Quality Control
* **Verification:** Never report a change as working unless it was exercised; back it with tests, logs or diffs. For UI and plugin changes, say "validated by build/tests only, NOT tested live" and list the steps for me to check. Re-read a file fully before claiming it lacks content.

## 3. Core Values

* **Radical Simplicity:** Change as little as possible to achieve the maximum result.
* **Root Cause Obsession:** No "band-aid" fixes. If a bug appears, find the architectural weakness that allowed it.
* **Session Hygiene:** Recommend starting a new session when switching to an unrelated task.
