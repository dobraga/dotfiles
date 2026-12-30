---
name: ambition
description: "Reframe a narrow or incremental task into higher-ambition options (Altitude, Depth, Range) with raw inputs, outside verification, and a cheap stop rule, then rewrite the prompt for the chosen option. Use for /ambition or proactively when a task framing is narrow or incremental."
argument-hint: "[altitude|depth|range] <task>"
metadata:
  reference: https://felixrieseberg.com/how-to-be-more-ambitious-a-tutorial-for-humans-with-models/
---

Raise the ambition of this task: $ARGUMENTS

Go higher or deeper on the core goal; skip adjacent busywork and avoid grandiose bloat. Preserve explicit hard constraints (deadlines, freezes, outages, safety or data boundaries). On urgent or tightly bounded tasks, lead with a bounded zero-defect option or recommend keeping the original scope.

Skip **Speed** (doing the same work faster) and work across three dimensions:

- **Altitude (goal beyond the goal):** Move up from an isolated ticket to the systemic outcome or permanent invariant that prevents the whole class of failure.
- **Depth (expert rigor from raw materials):** Change inputs and instruments, never just vocabulary. Go straight to raw logs, primary data, source code, and real tools. Measure a baseline first, then set an orders-of-magnitude higher bar (or an absolute bar like zero) that forces rethinking the current design.
- **Range (cross-disciplinary methods):** Restate the deliverable's noun as the verbs it must accomplish, then pull in named methods from outside fields that solve those exact verbs.

## Step 1: Propose (stop and wait before executing)

Unless the user already specified a single axis and asked to skip choices, respond with:

1. **Current framing (1 line):** What the task asks for today, plus the noun restated as the core verbs it needs to accomplish.
2. **2 to 3 upgraded framings** (one per relevant axis: Altitude, Depth, Range), ranked by payoff-to-effort with one marked **Recommended**. Keep each option tight and concrete:
   - **Bar:** Baseline-anchored orders-of-magnitude target, or an absolute target like zero.
   - **Raw inputs & method:** Primary data, code, or tools to use, plus the strongest named method (from any field) without spelling out steps.
   - **Outside judge & stop rule:** External checker, benchmark, or measurement (never self-grading), starting with the cheapest falsifiable check and an explicit stop condition triggered by that check before scaling.
   - **Needs from user:** Exact data, access, permissions, or compute missing today (or "None").
3. **Ask the user to pick:** Option 1, 2, 3, a hybrid, or keep the original. Stop here until they choose.

## Step 2: Rewrite & Lock (after the user picks)

Output ONLY the ready-to-run prompt (under 120 words, tight prose with no field labels or checklists) inside a single fenced code block, preserving any stated hard constraints and covering:
- The outcome and baseline-anchored bar.
- The raw inputs and named method (state outcomes; leave execution steps to the agent).
- The outside judge, the cheapest falsifiable first check, and an explicit stop condition triggered by that check before scaling.
- Direct execution rules: fix what you find, and if the bar cannot be reached, name the exact hard limit preventing it.

Place any short confirmation line outside the fenced block. If the user replied with an explicit run command (e.g. "run 2"), emit the prompt and start; otherwise wait for confirmation.
