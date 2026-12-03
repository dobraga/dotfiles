# Spec: slim the plan-review skill (fewer reviewers, one cheap re-check, fewer false positives)

Plan: [plan-plan-review-slim.md](plan-plan-review-slim.md)

Terms: **orchestrating session** = the main Claude Code (or AGY) session that runs `plan-tasks` and `plan-review`; **lens** = one reviewer role with its own file under `skills/plan-review/agents/`; **applier** = the subagent of plan-review section 5 that writes the PROPOSE FIX edits; **round 2** = plan-review section 6; **revu** = the local browser review tool, opened by `.claude/hooks/revu-plan.sh` on main-session writes of `docs/tasks/plan-*.md` (not `*.spec.md`, not from subagents); **AGY** = Antigravity CLI, which reads the same `skills/` folders; **PTI** and **APT** = the two real plan-review runs audited here (`plan-tasks-improvements`, `archive-plan-tests`).

Line numbers are from `HEAD` `ece4624`, read on 2026-12-03: `skills/plan-review/SKILL.md` 72 lines / 1005 words, `agents/comprehension.md` 31 / 242, `agents/implementation-readiness.md` 33 / 334, `agents/zoom-out.md` 32 / 289 (`wc -l -w`).

## Context

### Research (sources read with WebFetch/WebSearch on 2026-12-03)
| # | Source | What was taken | Used in |
|---|---|---|---|
| R1 | https://code.claude.com/docs/en/sub-agents | "Explore and Plan start without your CLAUDE.md files and the git status snapshot"; a subagent "doesn't see your conversation history"; per-invocation `model` and `effort`; "each subagent spends tokens of its own while it runs". | D6 (the isolation fact is documented, the probe section goes); D1, D2 (the lever is the number of subagents) |
| R2 | https://code.claude.com/docs/en/costs | "Token costs scale with context size"; for simple subagent tasks "specify `model: haiku`"; teams: "token usage is roughly proportional to team size"; "Keep spawn prompts focused". | D1, D2, D4 |
| R3 | https://code.claude.com/docs/en/prompt-caching | A subagent's "first request doesn't read the parent's cache", it warms its own, 5-minute TTL; cache reads bill at the cached rate. So each subagent pays its own uncached start, and token counts that include cache reads overstate dollar cost. | Saving estimate is in tokens; Manual 1 also records cache fields [UNVERIFIED] |
| R4 | https://www.anthropic.com/engineering/multi-agent-research-system | Multi-agent systems use "about 15x more tokens than chats"; explicit effort-scaling rules ("Simple fact-finding requires just 1 agent"); for evaluation "a single LLM call with a single prompt" was more consistent than multiple judges. | D1 (scale lenses to the plan), D2 (one round-2 reviewer) |
| R5 | https://code.claude.com/docs/en/code-review | Find (several agents in parallel), Verify (filters false positives), Rank (dedupe, severity), Post; review levels Quick/Standard/Deep trade cost for depth. | Keep parallel lenses plus the session's evidence-based resolve as the verify step; D1 is a level choice by plan shape |
| R6 | https://code.claude.com/docs/en/code-review-local | "At `low`, the review reports the findings it's most confident in, so you see fewer false positives"; a findings cap (`--max-findings`, 32 in the findings tool). | D3 (cut known false-positive patterns, not add reviewers) |
| R7 | https://cursor.com/blog/building-bugbot | Early Bugbot: eight parallel passes + majority voting + a validator model; the move to one agentic reviewer was "the largest source of gains"; they measure resolution rate (flagged bugs actually fixed), 52% to over 70%. | Reject majority voting (Alternatives); Manual 1 measures the fixed rate |
| R8 | https://greptile.com/blog/make-llms-shut-up | Baseline 79% nits; prompting could not cut nits without cutting critical comments; an LLM-as-judge severity filter was "nearly random" and slower; filtering by similarity to past downvoted comments raised the address rate from 19% to 55+%. | Reject a judge pass (Alternatives); D3 encodes our own contested history |
| R9 | https://docs.coderabbit.ai/configuration/guides/reduce-noise.md | The profile is "the main volume control"; `quiet` posts only critical and major findings; each push gets an incremental review. | D2 (re-check only the increment), D5 (output counts only open Blocker/Major) |
| R10 | https://github.com/github/spec-kit/blob/main/templates/commands/analyze.md | One read-only pass with six detection passes (A-F), four severities, "Limit to 50 findings total", "Minimal necessary context from each artifact". | Validates read-only review of plan + spec; no findings cap (our rounds had at most 23) |
| R11 | https://arxiv.org/abs/2404.18796v2 | A panel of smaller diverse models "outperforms a single large judge", has less intra-model bias, and is "over seven times less expensive". | Keep two different lenses with a cheap comprehension reviewer rather than one strong reviewer (Alternatives) |
| R12 | https://arxiv.org/html/2406.06461v3 | At comparable compute a self-consistency baseline often beats complex strategies; debate can get worse with more budget. [UNVERIFIED] from the search snippet only; check: open the URL. | Reject multi-sample or debate reviewers (Alternatives) |
| R13 | https://code.claude.com/docs/en/best-practices | "A reviewer that's asked to find problems will always find *something*"; "A fresh reviewer does help". Read 2026-12-03 for `plan-plan-tasks-improvements.spec.md` R7, not re-fetched. | Keep fresh reviewers; D3 |

Searched, not used: Sourcery review rules (https://docs.sourcery.ai/reviews/review-rules.md, snippet only) show no severity gate, only per-rule filters.

### Audit (evidence from the two real runs)
Reports read: `/run/user/1000/plan-review/plan-tasks-improvements/round-{1,2}.md` (PTI) and `/run/user/1000/plan-review/archive-plan-tests/round-{1,2}.md` (APT). Subagent tokens as measured by the orchestrating session (Agent result lines): PTI round 1 comprehension 45.5k, implementation readiness 44.1k, zoom-out 41.8k, applier 40.3k; round 2 50.2k, 40.3k, 41.9k; total 304.1k. APT round 1 32.7k, 32.1k, 31.7k, applier 45.3k; round 2 36.0k, 31.7k, 31.7k; total 241.2k. Both: 545.3k.

Round 1 Majors by lens (a finding counts for every lens that raised it; "unique" = no other lens raised it at any severity):
| Lens | Raised | Fixed | Unique fixed | Contested | Tokens (4 runs) |
|---|---|---|---|---|---|
| comprehension | 19 (PTI 11, APT 8) | 10 | 8 (PTI M12 M13 M15; APT M6 M7 M9 M10 M11) | 9 of the 10 contested | 164.4k |
| implementation readiness | 9 (PTI 4, APT 5) | 9 | 3 (PTI M3; APT M2 M5) | 0 | 148.2k |
| zoom-out | 3 Major (PTI M1 M2 M5) + 3 as Nit (PTI M4, APT M1 M4) | 5, all also raised by implementation readiness | 0 | 1 (PTI M5) | 147.1k (27%) |

Fixed Majors: 17 (PTI 7, APT 10); 10 of them have a spec scope (PTI M1 M2 M13 M15; APT M1 M2 M4 M7 M9 M10). Zoom-out's own Nits (PTI N6 N7, APT N3) were all declined.

| id | Where | Finding | Change |
|---|---|---|---|
| A1 | zoom-out lens | 0 unique fixed findings in both round 1s; every finding it shared was also raised by implementation readiness; 27% of all tokens. Neither plan created a file outside `docs/` and `tests/` (PTI Modify-only; APT created `tests/test_archive_plan.py`), so its mandatory reuse search had nothing to find. Its unique round-2 Majors (PTI M3 escalation stop rule, M5 mandatory lessons log) were not acted on: `skills/plan-tasks/SKILL.md:50` still has both. | D1 |
| A2 | comprehension false positives | 9 of 10 contested Majors are comprehension's. 8 fall in two patterns: the plan format's own terms (APT M8 tiers and groups, M12 `[ACK]`/`[UNVERIFIED]`) and text the plan keeps unchanged (PTI M6 M7 M8 M9 M10 M11, all old skill wording kept per that plan's Audit A7/A10). None of its 10 fixed findings falls in either pattern. Round 2 re-raised the same points (PTI M7, APT M9). | D3 |
| A3 | round 2 (`SKILL.md:61-62`) | 17 round-2 Majors: 6 caused by round-1 edits (PTI M1; APT M1 stale `V1-V4`, M2 "all five" vs six boxes, M5 "next month", M7 rewritten V3, M8 rollback), 3 repeats of round-1 contests or declines (PTI M7 M8, APT M9), 8 older points round 1 missed, sent to the user (PTI M3 and M5 were not acted on: `skills/plan-tasks/SKILL.md:50`). Comprehension raised all 6 edit-caused ones (M5 as a Nit). APT M1 and M2 were not fixed and resurfaced in the verify task (`docs/tasks/archive/2026-12-archive-plan-tests.spec.md:100-101`); the worker got M5 right anyway (`tests/test_archive_plan.py:123`). Round 2 cost 132.4k (PTI) and 99.4k (APT), three reviewers each. | D2, D5 |
| A4 | applier (`SKILL.md:59`) | 40.3k and 45.3k at `mid`. It applies exact text written by the session; plan-tasks runs verbatim replacements on `cheap` (PTI T1 and T2 passed V1/V2). It cannot be dropped: `.claude/hooks/revu-plan.sh:4-10` opens revu on every main-session write of `docs/tasks/plan-*.md`. | D4 |
| A5 | edits that broke counts | APT P7 wrote "all five" and P9 added a sixth box and V5 without touching "V1-V4": both from adding an item without updating its counts. | D5 (resolve rule) |
| A6 | report layout (`SKILL.md:35-42`) | PROPOSE FIX Justifications mostly say only "valid" (PTI M1, M2, M12, M13, M15; APT M1-M4, M6, M7, M9, M11); the fix itself is the justification. `## Zoom-out searches` (PTI 9 lines) was never cited by a fix. | D7 |
| A7 | `SKILL.md:67-72` Isolation | 6 lines restating a probe that `skills/qa-roaster/SKILL.md:35` keeps in its own Isolation section; R1 now documents the same fact. `SKILL.md:52,55` say "not evidence" twice; `SKILL.md:28,33` assume three reviewers. | D6 |
| A8 | agent files | 242-334 words each (about 400 tokens), about 1% of a 32-50k reviewer run; the shared header (severity, finding format) is read once per reviewer. | No change (Alternatives) |
| A9 | trigger (`skills/plan-tasks/SKILL.md:42`) | Both runs had one production file in owns and fired on the `[ACK]`/`[UNVERIFIED]` trigger; both still had real Majors fixed (7 and 10). | No change to plan-tasks |
| A10 | dependents | `command rg -n -i -e plan-review -e goldfish -e zoom-out --glob '!docs/tasks/**' --glob '!graphify-out/**'` -> only `skills/plan-tasks/SKILL.md:41,42,45` and plan-review itself. `skills/qa-roaster/SKILL.md:20` keeps its own Isolation. `docs/tasks/plan-plan-tasks-improvements.spec.md` V7 needs the phrase "mapped from the tier as in plan-tasks" in plan-review's SKILL.md (kept). No test, hook or `AGENTS.md` line names plan-review. `skills/plan-review/evals/triggers.jsonl` is gitignored (`.gitignore:16`). Tests: `Ran 206 tests`, `OK`. | V6 |

### Saving estimate [UNVERIFIED] (check: Manual 1)
Replaying the two runs under the new rules, with each remaining subagent at its measured size: PTI round 1 = 45.5k + 44.1k + 40.3k (zoom-out skipped), round 2 = one comprehension reviewer at about 50k: about 180k instead of 304k (-41%). APT round 1 = 32.7k + 32.1k + 45.3k, round 2 about 36k: about 146k instead of 241k (-39%). The applier also moves from `mid` to `cheap` (same tokens, lower price). Fewer contested findings shorten the session's resolve output (not measured). No fixed finding of either run would have been lost: zoom-out had no unique fix, and the round-2 findings that mattered were all comprehension's.

## Target text
### T1: the whole new `skills/plan-review/SKILL.md`
Replace the whole file with this block, byte for byte; the file ends with one newline. The `~~~` fence lines are not part of it. The reviewer prompt line is unchanged from `HEAD`.
<!-- target:T1 -->
~~~markdown
---
name: plan-review
description: >-
  Goldfish review of a written plan by two or three fresh read-only subagents (comprehension, implementation readiness, zoom-out), merged into one Blocker/Major/Nit report and resolved under strict rules. TRIGGER when plan-tasks reaches its review step, when the user runs /plan-review, or when the user asks to review, audit, goldfish or sanity-check a written plan (a plan file or a plan just written) or whether it is implementable by a fresh reader. Invoke this skill first, before any search or file lookup, even when the user points at an existing file. Not for git diffs or PRs (use code-review), browser annotation (use revu) or writing a new plan (use plan-tasks).
---

# Plan review (goldfish)

Reviewers see the plan, not the conversation, so they catch what the author and the user both assume (unstated terms, choices left to the worker, files that do not exist, code that already does the job). The author resolves their findings under strict rules; the human gate stays in `plan-tasks`.

## Inputs
- Plan path (required): make it absolute.
- Spec path: the plan path with .md replaced by .spec.md; when it exists it is part of the plan.
- Repo root: default `git -C <plan dir> rev-parse --show-toplevel`.
- Skill dir: the directory holding this SKILL.md (`~/.claude/skills/plan-review` or `~/.gemini/skills/plan-review`).
- Report path: `${XDG_RUNTIME_DIR:-/tmp}/plan-review/<slug>/round-<n>.md`, `<slug>` = plan file name without `.md` and without a leading `plan-`.

## 0. Guard
No subagent tool (Claude `Agent`, AGY `invoke_subagent`): print `plan-review not run: a same-context review is not a goldfish review` and stop.

## 1. Reviewers
| Lens | File | Tier | Effort | Runs |
|---|---|---|---|---|
| comprehension | [agents/comprehension.md](agents/comprehension.md) | cheap | low | always |
| implementation readiness | [agents/implementation-readiness.md](agents/implementation-readiness.md) | mid | medium | always |
| zoom-out | [agents/zoom-out.md](agents/zoom-out.md) | mid | medium | if owns has a `Create` outside `docs/` and `tests/`, or a `Modify` on 3+ production files (outside `docs/`, `tests/` and `README*`), or the user asks |

Launch the running lenses in one message. Claude Code: `subagent_type: "Explore"` (it sees neither the conversation nor `CLAUDE.md`/`AGENTS.md`), plus `model` and `effort` mapped from the tier as in `plan-tasks`. AGY: `invoke_subagent` (isolation [UNVERIFIED]). Prompt, verbatim, nothing else added (no conversation, no author justification):

`You are a fresh, read-only plan reviewer with no conversation history; do not ask questions. Read <SKILL_DIR>/agents/<lens>.md and follow it exactly. Plan: <ABS_PLAN_PATH> (read all of it). Spec: <ABS_SPEC_PATH or none> (read all of it; it is part of the plan; prefix each Scope with plan: or spec:). Repository root: <REPO_ROOT> (read and search it; never edit or write files, never run commands that change files). Return your report as your final message.`

## 2. Failed reviewers
An error, timeout or empty reply (or one with neither findings nor `NO FINDINGS`) means the reviewer did not review: retry once, then status `not run`. Never count it as zero findings. If every launched reviewer is `not run`, the chat line says `plan-review not run`.

## 3. Synthesize
Merge duplicates (same scope, same defect) into one finding that lists every lens and keeps the highest severity. Write it to the report path:
- `# Plan review: <plan path>`, then `Round: <n> | Previous: <path or none> | Date: <YYYY-MM-DD>`.
- `## Reviewer Status`: `| Lens | Status | Tier |`, status `completed`, `skipped` or `not run`.
- `## Paraphrase (comprehension)`: verbatim (round 1 only).
- `## Blocker`, `## Major`, `## Nit` (`None.` when empty). Each finding is `### B1 <title>` (M1, N1, ...) with `- **Lens:**`, `- **Scope:**`, `- **Finding:**`, `- **Category:**`, then `- **Proposed edit:**` for PROPOSE FIX or `- **Justification:**` for any other category.
- `## Applied`: finding ids, or `none`.

## 4. Resolve
The session that ran the review (it holds the user's context) gives each finding exactly one category, written into the report:
- PROPOSE FIX: valid; give the exact replacement text and where. An edit that adds, removes or renumbers an item (task, check, test, Todo box) also fixes every count or range that names it.
- CONTEST: wrong; cite evidence the reviewer could read (repo path and symbol or line, or a plan section). "Intentional" or the wish to contest is not evidence.
- ESCALATE: wrong, but the evidence is outside anything the reviewer could read (a verbal decision, a team convention), or it is context only a zero-context reviewer needs; goes to the user.
- DECLINE: a Nit not worth fixing (a Nit may also get PROPOSE FIX).

Never contest a comprehension gap. Never change a severity; if you disagree, CONTEST with the reason.

## 5. Apply
Never edit the plan in this session (a hook opens revu on every main-session edit of `docs/tasks/plan-*.md`). One fresh subagent (`cheap`, low) gets only the plan path, the spec path and the report path, with: "Apply exactly the Proposed edit of every PROPOSE FIX finding, in the file its Scope names (plan or spec). Append every ESCALATE finding as a question under `## Open questions` in the plan file (create it at the end if missing), prefixed with its id. Change nothing else. Return the ids you applied." Write the ids under `## Applied`. A failed or empty reply: retry once, then `## Applied: not run`.

## 6. Re-check the edits (at most once)
If any Blocker or Major was applied, run one comprehension reviewer (`cheap`, low) on the edited plan with the section 1 prompt plus: `Round 2: skip the prelude; report only defects in these applied edits or caused by them (a count, range, id, name or rule elsewhere in the plan or spec that no longer matches): <the Proposed edit text of every applied id>.` Write `round-2.md` (sections 2-3, no paraphrase, no resolve or apply). Never a third round; what remains goes to the user at the gate.

## 7. Output
The chat shows only `plan-review: <path of the last round's report> (open: <n> Blocker, <n> Major)` (open = the last round's Blocker and Major findings that no applied edit fixed and that were not contested; ESCALATEd findings, findings whose edit is `not run`, and every round-2 finding count as open), plus a second line `not run: <lens>, ...` when any reviewer did not run. Never paste findings into the chat.
~~~

### T2: `skills/plan-review/agents/comprehension.md`
Edit 1, replace the line
`1. Project-specific terms, tools, files or acronyms with no definition or link anywhere in the plan: Major (Blocker if a task depends on it). Never flag general engineering terms.`
with
~~~markdown
1. Project-specific terms, tools, files or acronyms with no definition or link anywhere in the plan: Major (Blocker if a task depends on it). Never flag general engineering terms or the plan format's own terms, which `plan-tasks` defines: Task Table columns, tiers (cheap/mid/strong/xstrong), groups, owns, the verify row, `[UNVERIFIED]` and `[ACK]`.
~~~
Edit 2, after the last line (`3. Vague mechanisms ...`) append one line:
~~~markdown
4. Text the plan says it keeps unchanged (existing wording carried over word for word) is out of scope: never a finding.
~~~
Edit 3, after the line appended by Edit 2 add one line:
~~~markdown
5. Round 2 (the prompt says `Round 2`): skip the paraphrase prelude; read the listed edits and check every count, range, id, name or rule they name in the plan and spec; searching the plan and spec for these is allowed.
~~~

### T3: `agents/implementation-readiness.md` and `agents/zoom-out.md`
- `implementation-readiness.md`: after the last line (`8. Each ...`) append one line:
~~~markdown
9. Architectural change (new skill, hook, module or service; changed public interface; 3+ production files) without `Alternatives considered` (concrete rejection reasons), `Non-goals` and `Risks`: Major.
~~~
- `zoom-out.md`: delete the line that starts `6. Architectural change` (old line 31), then change `7. Altitude:` to `6. Altitude:`. Nothing else changes.

## Task detail

### T1 Replace plan-review SKILL.md (`cheap`, `low`)
Owns: Modify `skills/plan-review/SKILL.md`. Write the T1 block as the whole file. Run V1, V2, V3 last and return their output.

### T2 Narrow comprehension check 1, add kept-text rule (`cheap`, `low`)
Owns: Modify `skills/plan-review/agents/comprehension.md`. Apply T2 edits 1, 2 and 3 exactly. Run V4 last and return its output.

### T3 Move the architectural-sections check to implementation readiness (`cheap`, `low`)
Owns: Modify `skills/plan-review/agents/implementation-readiness.md`; Modify `skills/plan-review/agents/zoom-out.md`. Apply the T3 edits exactly. Run V5 last and return its output.

### T4 Verify, set Status, archive (`cheap`, `low`)
Read-only except this plan, this spec and their `archive/` paths. The orchestrator's prompt gives it the baseline (sha and `git status --porcelain` recorded before T1). Run V8 first, then V1-V7, and report pass/fail with evidence per line. Then follow the verify row of `skills/plan-tasks/SKILL.md` steps 2-3: tick the Todo boxes it proved (T1-T4, not the Manual boxes), set the plan's `Status:` line ("validated by checks only, NOT tested live" plus what passed), write `## As built` here if anything differs, and run `python3 -I skills/plan-tasks/archive_plan.py docs/tasks/plan-plan-review-slim.md` only if every V passed (it reports `blocked:` while the Manual boxes are open; expected).

## Tests
- T1: n/a: a Markdown skill has no unit tests; happy path V1 (file equals the block, so the description and TRIGGER text are exact), edge cases V2 (removed sections gone) and V3 (size).
- T2: n/a: same; V4 (all three new phrases present once), V6 (nothing else in the skill set changed).
- T3: n/a: same; V5 (the check exists in implementation readiness only; zoom-out numbered 1-6).
- T4: n/a: read-only verify task.

## Verification
Run from the repo root; needs `python3`, `rg`, `wc`, `git` and the `tests/` directory. `command rg` bypasses the rtk rewrite hook (`docs/tasks/lessons.md`, install-split lesson).
- V1 T1 block is the file: `python3 -I -c "import re,pathlib as P;s=P.Path('docs/tasks/plan-plan-review-slim.spec.md').read_text();b=re.search(r'<!-- target:T1 -->\n~~~markdown\n(.*?)~~~\n',s,re.S).group(1);print(P.Path('skills/plan-review/SKILL.md').read_text()==b)"` prints `True` (`False` on `HEAD`).
- V2 removed text gone: `command rg -n -F -e '## Isolation' -e 'Probed 2026-11-30' -e 'Launch all three' -e '## Zoom-out searches' -e 'rerun only the lenses' -e 'All three' -e 'medium) gets only' skills/plan-review/SKILL.md` prints nothing (exit 1).
- V3 size: `wc -l < skills/plan-review/SKILL.md` prints at most 60 and `wc -w < skills/plan-review/SKILL.md` at most 1040 (baseline 72 and 1005; target about 59 and about 1025).
- V4 comprehension: `command rg -c -F -e "the plan format's own terms" -e '4. Text the plan says it keeps unchanged' -e '5. Round 2 (the prompt says' skills/plan-review/agents/comprehension.md` prints `3`.
- V5 moved check: `command rg -c -F 'Alternatives considered' skills/plan-review/agents/` prints exactly one line, `skills/plan-review/agents/implementation-readiness.md:1`; `command rg -c '^[0-9]+\. ' skills/plan-review/agents/zoom-out.md` prints `6` and the same on `implementation-readiness.md` prints `9`.
- V6 dependents intact: `command rg -c 'mapped from the tier as in .plan-tasks.' skills/plan-review/SKILL.md skills/qa-roaster/SKILL.md` prints 1 for each file, and `git diff --quiet HEAD -- skills/plan-tasks skills/qa-roaster AGENTS.md .claude/hooks/revu-plan.sh tests` exits 0.
- V7 tests: `python3 -m unittest discover -s tests` prints `Ran 206 tests` and `OK`; run V8 before V7 so test caches cannot affect it.
- V8 owns: `git status --porcelain` differs from the baseline only by ` M` on the four files under `skills/plan-review/` and by this plan's two files (or their `archive/` renames); the plan and spec are untracked (`??`) in the baseline, so their edits are not a difference.

## Manual steps
1. On the next real plan-review run, record in `## As built` here: which lenses ran (and whether zoom-out was skipped), each subagent's `subagent_tokens` from its completion notice in the chat, the total against the 241k-304k baseline, the Majors fixed and contested per lens, whether round 2 ran and what it found. Then note any defect found later (verify task `## As built`, execution) that a skipped zoom-out or the single round-2 reviewer should have caught. If the total is not at least 30% below the baseline for a comparable plan, or such a defect appears, reopen D1 or D2. Tick the box below.
2. Open R12's URL and confirm it says what R12 records; if not, delete R12's claim. Tick the box below.

## Todo
- [x] T1 SKILL.md replaced (V1, V2, V3)
- [x] T2 comprehension edited (V4)
- [x] T3 check moved (V5)
- [x] T4 V1-V8 pass, Status set
- [ ] Manual 1 measured on the next real plan-review run (person)
- [ ] Manual 2 R12 URL checked (person)

## As built
- V3 size: SKILL.md is 59 lines and exactly 1040 words, the ceiling in V3; the plan said about 1025. Passes, but there is no margin.
- No other deviation found. V8: the only change from baseline is ` M` on the four `skills/plan-review/` files. V2 passes by printing nothing (exit 1). V7: `Ran 206 tests`, `OK`.
- Not tested live: the plan-review skill was not run on a real plan. Manual 1 and Manual 2 remain open.
