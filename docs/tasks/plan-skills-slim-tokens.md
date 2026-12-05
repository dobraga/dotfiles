# Plan: slim the plan-tasks text the session keeps loaded, without losing a rule

Status: checks pass (V1, V2, V3, V4, V5, V6, owns) on 2026-12-05; validated by checks only, NOT tested live.

## Scope
- **Repo / branch:** dotfiles, `master`; do not commit until the person approves the result.
- **Goal:** cut the words the orchestrating session keeps in context for every plan (plan-tasks `SKILL.md`, 1790 words) by moving the planner-only text (Roles table, plan format) into `agents/planner.md`, merging the rules stated twice, and keeping every rule a lesson or review finding depends on.
- **Touched (3 production files):** `skills/plan-tasks/SKILL.md:18-66` replaced (lines 1-17 byte-identical), behaviour change: yes (where the plan format lives; the session reads planner.md Plan rules before editing a plan; text otherwise moved or merged); `skills/plan-tasks/agents/planner.md:1-46` rewritten as one file with the moved text, behaviour change: no; `skills/plan-review/agents/comprehension.md:29` glossary search also covers `planner.md`, behaviour change: yes.
- **Not touched:** plan-review `SKILL.md`, the other lens and role files, `verify_plan.py`, `archive_plan.py`, `skills/plan-tasks/evals/planner-bench/`, and the unrelated uncommitted files (`.claude/settings.json`, `.claude/hooks/*`, the benchmark plans, `skills/.agent-usage.json`, `tests/test_planner_bench.py`).
- **Prerequisites:** HEAD `0521302`; `git status --short` is clean for all 3 owned skill files, and `docs/tasks/plan-skills-slim-tokens.md` and its `.spec.md` are untracked (`??`) (2026-12-05); tools `python3` (3.14.3), `git`, `rg` (15.1.0), `bash`. The hard benchmark pin `~/.cache/planner-bench-hard/inputs.sha256` hashes these files and already fails today (5 FAILED, `sha256sum -c`, 2026-12-05): rebuild it after this plan (Manual 2; accepted by the person for the previous plan). Open plans whose checks or owns name an owned path, all their checks run before and after this plan's text in a clone of HEAD (2026-12-05, spec: Open plans): `plan-plan-review-feedback` `V7` and `plan-plan-tasks-agents` `V2`, `V3` pin the moved SKILL.md text and newly fail (Open question 1); `plan-plan-tasks-advisor` `V4` (at most 1650 words) newly passes, its `V5` (lines 1-17) still passes; every other check of `plan-plan-tasks-analyst`, `plan-planner-benchmark`, `plan-planner-benchmark-hard`, `plan-plan-review-lens-tier`, `plan-plan-tasks-advisor` and `plan-plan-tasks-agents` keeps its result (the hash pins already fail). `plan-goldfish-review`, `plan-plan-spec-split`, `plan-plan-review-slim`, `plan-plan-tasks-slim` and `plan-plan-tasks-improvements` own these files for past work and have no verify block: nothing of theirs is pinned.

## Diagrams
```mermaid
flowchart LR
  S["session: SKILL.md<br/>tier question, start planner, pointer, Tiers,<br/>review, gate, execute, close + verify_plan exits"] -->|"Read agents/planner.md"| P["planner: planner.md<br/>Roles, Boundaries, Limits, Escalation,<br/>## Plan rules (format + merged rules)"]
  P -->|"Tiers list only"| S
  P --> R["explorer / researcher / analyst / consultant<br/>(own role files, unchanged)"]
  C["comprehension lens"] -->|"glossary rg"| S
  C -->|"glossary rg"| P
```

## Decisions
- D1 Move the Roles table (as 4 columns: role, tier, effort, prompt file) and the plan format (`SKILL.md:32-40`, `:44-51`) into `planner.md` `## Plan rules`; SKILL.md keeps lines 1-17, one pointer line (also read on a `questions:` reply, which needs the Roles table for each role's tier, effort and prompt file), the Tiers list (other skills map tiers from it) and sections 2-5: 1790 to 963 words (spec: Word budget)
- D2 Merge each rule stated twice into one bullet: Check + "Checks assert behaviour", Assumptions + Numbers, spec `Terms:` line + Terms rule, Gate question + "Leave no choice", verify-row template + "copied verbatim"; drop the line-range pointer at `planner.md:3` (spec: Moved and merged text)
- D3 The session half of the verify row (`SKILL.md:51`: who runs `verify_plan.py`, exit codes 0-3) moves into section 5, same content (spec: Moved and merged text)
- D4 SKILL.md lines 1-17 stay byte-identical: the description (trigger) and the tier question do not change (spec: Word budget)
- D5 `comprehension.md:29` searches `planner.md` too, so the moved format terms stay findable; lesson `docs/tasks/lessons.md:33` depends on this search (spec: Rules kept)
- D6 No text cut in plan-review `SKILL.md`, the lens files, the other role files or `verify_plan.py`: each role or lens file is at most 632 words, read by one subagent whose run measured 40-50k tokens, and `verify_plan.py` is run, never read (spec: Where tokens go)
- D7 Caps checked by V1: SKILL.md at most 1000 words, planner.md at most 1700 (today the planner reads 1997 words: planner.md 1014 + SKILL.md:20-51 983) (spec: Word budget)
- D8 Quality: V2-V5 assert the pointer, 18 key moved rules and the verify template byte for byte; Manual 1 replans the archived `archive-plan-tests` plan with the slim text and compares it on K1-K7 (spec: Manual steps)

## Alternatives considered
- A new `plan-tasks/format.md` for the format: rejected, the planner is its only reader, so it adds a file and a read, and `planner.md` `## Plan rules` would still restate it.
- One shared header file for the three lens files: rejected, each lens still reads the same words (0 tokens saved per review); only repo words drop.
- Trimming the two skill descriptions (81 + 108 words, `wc -w` 2026-12-05, in every session's skill list): rejected here, trigger accuracy risk (`evals/triggers.jsonl`) and `plan-plan-tasks-advisor` `V5` pins lines 1-17.
- Fewer subagents (explorer cap, round 2, applier): the largest lever (about 40-50k tokens each), but a behaviour change already set by plan-review-slim D1, D2, D4; Open question 3.

## Non-goals
- No rule is removed or changed; no new check or test file; `verify_plan.py` output is already capped at 10 lines per failed check (`verify_plan.py:378`).
- No change to the plan and spec format itself (120-line cap, sections, Target text).

## Risks
- The session no longer holds the format: when it edits a plan itself it may skip `planner.md`. The pointer line (V2) names the section to read; the `questions:` fallback also needs the Roles table, which the pointer names too.
- A merge drops a clause: V3 asserts 19 rule fragments, V4 the verify template byte for byte; the spec lists every reworded sentence.
- Manual 1 compares against a plan written under older rules (no Terms, Prerequisites or lint then), so K6 counts are only indicative.

## Task Table
| task | effort | model | owns | depends on | group | check |
|---|---|---|---|---|---|---|
| T1 Move roles and format to planner.md, glossary path | low | cheap | Modify `skills/plan-tasks/SKILL.md`; Modify `skills/plan-tasks/agents/planner.md`; Modify `skills/plan-review/agents/comprehension.md` | - | A | V1, V2, V3, V4, V5, V6 |
| T2 Verify and close: run verify_plan.py | low | cheap | Modify `docs/tasks/plan-skills-slim-tokens.md`; Modify `docs/tasks/plan-skills-slim-tokens.spec.md` | T1 | B | `python3 -I skills/plan-tasks/verify_plan.py docs/tasks/plan-skills-slim-tokens.md` exits 0 or 1 (run by the session; read-only except the plan, its spec and their archive/ paths) |

## Checks
```verify
V1: test "$(wc -w < skills/plan-tasks/SKILL.md)" -le 1000 && test "$(wc -w < skills/plan-tasks/agents/planner.md)" -le 1700
V2: s=skills/plan-tasks/SKILL.md; test "$(git show 0521302:$s | sed -n 1,17p)" = "$(sed -n 1,17p $s)" && rg -qF '(its `## Plan rules`); read that section before you edit a plan or spec yourself.' $s && rg -qF 'cheap = Haiku, mid = Sonnet, strong = Opus, xstrong = Fable.' $s && rg -qF 'Exit 3 = a failure, nothing written' $s && ! rg -qF 'The plan has one table' $s && ! rg -qF '| role | summary' $s
V3: p=skills/plan-tasks/agents/planner.md; rg -q '^## Plan rules$' $p && ! rg -qF 'from the line starting' $p && for s in 'The plan has one table, one row per task:' 'Checks assert behaviour: run exact test ids' 'put all verbatim Target text edits in one task' 'A task never touches a file outside its owns.' 'After any group, the existing tests still pass.' 'branch first if the person wants a PR' 'the only file sent to revu' 'the `git status --short` state of every owned path' 'says `behaviour change: yes` or `no`' 'Never a diagram for a list or for task order.' 'or says `Terms: none`' 'Never drop a fact.' 'happy path and at least one edge case' 'with the empirical test scheduled for it' 'names its source (a command and its date' 'fix every `lint` line until it exits 0' 'Not the `/advisor` tool' 'at most three nesting levels; you count all calls' '| consultant 2 | strong | high |'; do rg -qF -- "$s" $p || { echo "missing: $s"; exit 1; }; done
V4: python3 -c "import subprocess,sys; old=subprocess.run(['git','show','0521302:skills/plan-tasks/SKILL.md'],capture_output=True,text=True,check=True).stdout.splitlines()[50]; t=old.split('\`\` ')[1].split(' \`\`')[0]; sys.exit(t not in open('skills/plan-tasks/agents/planner.md').read())"
V5: c=skills/plan-review/agents/comprehension.md; rg -qF '`../../plan-tasks/SKILL.md`, `../../plan-tasks/agents/planner.md` (from this file' $c && test "$(git diff --numstat 0521302 -- $c | cut -f1-2)" = "$(printf '1\t1')"
V6: python3 -m unittest discover -s tests
```

## Rollback
- `git checkout 0521302 -- skills/plan-tasks/SKILL.md skills/plan-tasks/agents/planner.md skills/plan-review/agents/comprehension.md`, then rebuild the benchmark pin again (Manual 2).

## Open questions
- Q1 Re-verifying `plan-plan-review-feedback` (`V7`) and `plan-plan-tasks-agents` (`V2`, `V3`) fails after this plan, because their checks pin the SKILL.md text this plan moves. Default: accept, as for `plan-plan-tasks-analyst`; As built records it.
- Q2 Add a permanent test capping these skill files' words? The `plan-plan-review-lens-tier` cap (1110 words) was exceeded later (1270 today, `wc -w` 2026-12-05). Default: no, caps stay plan checks; a separate plan if wanted.
- Q3 Plan the subagent-count levers (explorers, round 2, applier) next, from the data in the spec? Default: no plan now; the data stays in the spec.
- M2 Measured saving (~1k tokens resident) is small next to the cost of Manual 1 (a full replan): keep it as the quality gate? Default: keep Manual 1 as the quality gate.

Spec: [plan-skills-slim-tokens.spec.md](plan-skills-slim-tokens.spec.md)
