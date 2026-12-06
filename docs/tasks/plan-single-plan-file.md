# Plan: one plan file, approved in chat (no revu)

Status: checks pass (V1, V2, V3, V4, V5, V6, V7, V8, V9, V10, owns) on 2026-12-06; validated by checks only, NOT tested live.

## Goal
A new plan is one file: on top what you approve, then a `# Spec` heading and the detail for workers and scripts.
You approve in chat after the session shows the file's absolute path and a summary; revu no longer opens on plans.

## Approach
Today's spec becomes the bottom part of the plan file; the scripts cut it at `# Spec` and read both parts as before.
- Divider `# Spec`, a second top-level heading: visible to you, found by the workers' heading search, and rules saying "the spec" stay true. Not `---` (also a heading underline) nor a hidden comment (invisible to you).
- The 500-word cap and the shape check count only the part above `# Spec`.
- Old two-file plans keep working (same lint result on all 15 open ones); archiving needs no change.
- Gate in chat: path, summary, Gate questions; work starts only on your "approved". The revu hook is deleted, not switched off.
- This plan is still two files: today's lint needs that, and its close proves old plans still close.

## Steps
- T1 Apply the one-file format, the chat gate and the script change

## Tests
- V1 planner rules describe one file with a `# Spec` part, no revu
- V2 the gate shows path and summary and waits for approval in chat
- V3 both plan-tasks text files stay under their word caps
- V4 AGENTS.md and plan-review drop the hook and know the `# Spec` part
- V5 the hook file and its settings entry are gone; settings still parse
- V6 a one-file plan lints clean and closes, one copy of each part
- V7 the script stays small and cuts at `# Spec`; archive script unchanged
- V8 other open plans' checks that pass today still pass
- V9 other open plans' test checks still pass
- V10 the whole test suite passes
- Manual: restart Claude Code after T1
- Manual: the next real plan is one file and the gate waits for "approved"
- Manual: rebuild the hard pin before its next run

## Risks
- Three old-wording checks of two open plans fail (Q3); declining Q1 adds two failing checks of `plan-gate-plan-format`.
- No browser view of plans: you read the file or the summary.

## Open questions
- **Gate Q1:** Close `plan-gate-plan-format` before this one? Tick its Manual 1 (this gate is that check) and Manual 2 (moved here); the session then closes and commits it. If not, its `V2` and `V6` fail and it is closed by hand.
- **Q2:** Keep the other revu uses (Antigravity plan gate, plan-mode hook, revu skill)? Default: yes.
- **Q3:** Accept that plan-skills-slim-tokens `V3`, `V4` and plan-consultant-effort-ladder `V4` fail? Default: yes, both have open boxes anyway.
- **Q4:** Teach planner-bench one-file plans? Default: no, separately.
- **Q5:** Convert open two-file plans? Default: no, they keep working.

Spec: [plan-single-plan-file.spec.md](plan-single-plan-file.spec.md)
