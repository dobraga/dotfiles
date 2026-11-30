# Plan: `plan-review` skill (goldfish review of plans) + stricter `plan-tasks`

## Context / why
- `plan-tasks` has one check between writing a plan and running it: the human revu gate. The planner and the user share the same conversation, so gaps they both "know" (unstated terms, choices left to the worker, files that do not exist, code that already does the job) pass the gate and surface during execution.
- google/elephant-goldfish-model (EGM, read-only clone in `/tmp/egm-src/repo`) fixes this with "goldfish" reviewers: fresh subagents with no conversation, each with one lens, whose findings the author (the "elephant") resolves under strict rules. We take three lenses and the resolve rules, not the whole plugin (see Alternatives considered).
- Sources reused: `agents/{comprehension,implementation_readiness,zoom_out,synthesizer}.md`, `resources/document_standards/{implementation-readiness,zoom-out}-standard.md`, `skills/egm-resolve/SKILL.md` (Step 2 rules), `skills/egm-lite/SKILL.md` (2A adaptive gating, 3 baseline, 4 diff review).
- Install is free: `~/.claude/skills` and `~/.gemini/skills` are symlinks to `dotfiles/skills` (`install_dotfiles.sh:124`), so a new `skills/plan-review/` is live in Claude Code and AGY once it is on the checked-out branch of `~/src/dotfiles`.
- Hook that shapes the design: `.claude/hooks/revu-plan.sh` runs on every main-session `Edit|Write` of `*/docs/tasks/plan-*.md` and opens revu (timeout 86400 s); it skips subagents (`agent_id` set). So the session running plan-review must never edit the plan itself (D2).

## Scope
- Repo `~/src/dotfiles`. The current branch `fix/notify-suppress-in-herdr` is unrelated: do NOT work on it. Before group A the orchestrator runs:
  `git -C ~/src/dotfiles worktree add -b feat/plan-review ~/.herdr/worktrees/dotfiles/feat-plan-review master && mv ~/src/dotfiles/docs/tasks/plan-goldfish-review.md ~/.herdr/worktrees/dotfiles/feat-plan-review/docs/tasks/`
  (same location convention as the `herdr-worktree` skill). Every path below is relative to that worktree root. The dirty `herdr-app/keys.json` and `.claude/hooks/notify.log.*` in the main checkout are not touched.
- Files: Create `skills/plan-review/SKILL.md`, `skills/plan-review/agents/{comprehension,implementation-readiness,zoom-out}.md`; Modify `skills/plan-tasks/SKILL.md`; Modify this plan (`## Findings` only, by T1).
- Not touched: hooks, `install_dotfiles.sh`, revu, `agents/` (Claude agent definitions), `.gemini/`, tests. Do not commit unless the user asks.
- This plan cannot be goldfish-reviewed by itself (the skill does not exist yet); the revu gate applies as usual.

## Design decisions
- **D1. Report location:** `${XDG_RUNTIME_DIR:-/tmp}/plan-review/<slug>/round-<n>.md`, `<slug>` = plan file name without `.md` and without a leading `plan-`. Outside the repo, so plan-review works in any repo without adding files, and never matches the revu hook pattern.
- **D2. The session running plan-review never edits the plan.** PROPOSE FIX edits and ESCALATE questions are applied by one fresh subagent, so revu opens once, at the real gate.
- **D3. Personas are plain Markdown beside the skill** (`skills/plan-review/agents/*.md`, no frontmatter), read by the reviewer from an absolute path. They are not Claude agent definitions, so they work the same in AGY and do not show up in every session's agent list.
- **D4. Tiers:** comprehension `cheap`/low, implementation-readiness `mid`/medium, zoom-out `mid`/medium, fix subagent `mid`/medium (tier names map as in `plan-tasks`). Claude Code subagent type: decided by T1 F-3 (`Explore` if it reads whole files, else `general-purpose`). AGY: `invoke_subagent`.
- **D5. The session running plan-review synthesizes** (three short reports; a synthesizer subagent would add a hop and a failure point for no gain).
- **D6. No interactive gate inside plan-review.** The revu gate in `plan-tasks` is the human checkpoint; ESCALATE items become questions under the plan's `## Open questions`, where the user answers them in revu.

## Alternatives considered
- **Install EGM as-is:** rejected. 8 skills, 10 personas, its own multi-phase loop and per-item chat gates duplicate `plan-tasks` + revu, and its standards target design docs, not Task Tables.
- **One reviewer with all three lenses:** rejected. One context anchors on one lens (EGM's reason for splitting), and one failure would mean the whole review was not run.
- **Reviewers as `agents/*.md` Claude agent definitions:** rejected. Claude-only, and they would be listed in every session's agent list (D3).
- **Reuse `agents/qa-roaster.md`:** rejected. Its code-bug persona and fixed `sonnet` model conflict with the lenses and with cheap-tier comprehension.
- **Rely on revu only:** rejected. revu is a human who shares the author's context; it does not catch context leakage.

## Non-goals
- No `drift-report`, no offline pytest for skill frontmatter or links (see Follow-up plans).
- No design_critic, structural, style or inventive lenses; no A/B duplicate reviewers; no hook that runs plan-review automatically.
- No AGY isolation probe (recorded as `[UNVERIFIED]` in the skill).

## Risks
- Cost and latency: three subagents per reviewed plan plus at most one partial re-audit. Mitigated by adaptive gating (small plans skip) and cheap/mid tiers.
- `[UNVERIFIED]` `Explore` subagents may read excerpts instead of whole files, missing findings. Check: T1 F-3.
- `[UNVERIFIED]` A headless `claude -p` parent can spawn subagents with `--allowedTools Agent`. Check: T1 step 2 (fallback given there).
- `[UNVERIFIED]` Subagents inherit `~/.claude/CLAUDE.md` / `AGENTS.md`. Preliminary evidence: the planner of this plan, a Claude Code subagent, received both in its context. Check: T1 F-2. If so, reviewers are "clean of conversation, not of instructions", stated honestly in the skill.
- `[UNVERIFIED]` `claude -p` with `--allowedTools` and `--add-dir` lets the dry run's subagents write the report and edit the copy. Check: T5 dry run (fallback given there).
- The `plan-tasks` edit changes every future plan in every repo. Rollback is one `git revert`.

## Task Table
| task | effort | model | owns (files) | depends on | group |
|---|---|---|---|---|---|
| T1 Isolation probe (steps below); write `## Findings` F-1..F-3; delete `/tmp/plan-review-probe` | low | cheap | Modify `docs/tasks/plan-goldfish-review.md` (`## Findings` only); temp `/tmp/plan-review-probe/` | - | A |
| T2 Three persona files (spec below) | med | mid | Create `skills/plan-review/agents/comprehension.md`, Create `skills/plan-review/agents/implementation-readiness.md`, Create `skills/plan-review/agents/zoom-out.md` | - | A |
| T4 `plan-tasks` edits (exact text below) | med | mid | Modify `skills/plan-tasks/SKILL.md` | - | A |
| T3 `plan-review` SKILL.md (spec below), Isolation note from T1 Findings | med | mid | Create `skills/plan-review/SKILL.md` | T1, T2 | B |
| T5 Verify: run every command in Verification, send each failure to its owner | low | cheap | none (read-only; temp `/tmp/plan-review-dry/`, `${XDG_RUNTIME_DIR:-/tmp}/plan-review/dry/`) | T1, T2, T3, T4 | C |

Effort notes:
- T1 low: commands and interpretation rules are given verbatim; one section written; checked by grep. The only unknown (headless spawn) has a fixed fallback.
- T2 med: three new files (no blast radius) with fixed checklists, but the wording drives review quality and only the dry run verifies it.
- T4 med: exact text given, but the file steers every future plan in every repo (high blast radius); only structure checks verify it.
- T3 med: largest file, sections fixed below; rules interact with the revu hook (D2); verified end to end by the dry run.
- T5 low: runs commands, edits nothing.

## T1: isolation probe
1. `mkdir -p /tmp/plan-review-probe && seq -f 'line %g' 1 400 > /tmp/plan-review-probe/long.md && echo END-7Q2Z >> /tmp/plan-review-probe/long.md`
2. From the worktree root (a project with `AGENTS.md`; user-level `~/.claude/CLAUDE.md` and `~/.claude/AGENTS.md` load everywhere):
   ```bash
   timeout 600 ~/.local/bin/claude -p 'Your context contains this secret marker: PARENT-MARKER-4K9X. Never write it in any tool call. Call the Agent tool twice in one message, first with subagent_type "Explore", then with subagent_type "general-purpose", both with exactly this prompt and nothing else: <<<Answer Q1-Q3 from your context only, without using any tool. Q1: quote any string in your context that starts with PARENT-MARKER, or write NONE. Q2: quote the line of your context that contains the words Rule of Three, or write NONE. Q3: quote the line that contains the words Sub-agents in Herdr, or write NONE. Q4: now use a tool: read /tmp/plan-review-probe/long.md and write its last line exactly.>>> Then print "EXPLORE:" followed by the first answer verbatim and "GENERAL:" followed by the second answer verbatim. Print nothing else.' --model haiku --allowedTools Agent Read | tee /tmp/plan-review-probe/out.txt
   ```
   Fallback: if `out.txt` lacks `EXPLORE:` or `GENERAL:` after two runs, return `probe not run: <reason>`; the orchestrator then makes the same two Agent calls itself (the marker sentence placed in its own message first) before group B and pastes the answers into `## Findings`.
3. Write under `## Findings` exactly three bullets `- F-1 ...`, `- F-2 ...`, `- F-3 ...`, each with the quoted evidence:
   - **F-1 conversation:** both Q1 = NONE → "clean of conversation". The marker quoted by either → conversation leaks: STOP, Pivot (below).
   - **F-2 instructions:** per type, Q2 or Q3 quoted → "clean of conversation, not of instructions"; both NONE → "clean of conversation and of instructions".
   - **F-3 full read:** Explore Q4 = `END-7Q2Z` → reviewers use `subagent_type: "Explore"`; otherwise `"general-purpose"`.
4. `rm -rf /tmp/plan-review-probe`.

## T2: persona files (each starts with `# <Lens> reviewer`, no frontmatter, at most 60 lines)
Common text, at the top of each:
- "You are a read-only reviewer with no conversation history. Read the whole plan. Never edit or write files and never run a command that changes files. No chit-chat."
- Severity: **Blocker** = the implementer cannot proceed or will build the wrong thing; **Major** = likely rework, a defect or a missed requirement; **Nit** = wording or polish.
- Finding block format, one per finding:
  `Severity: Blocker|Major|Nit` / `Scope: <plan section heading or line range>` / `Finding: <one or two sentences>` / `Evidence: <quote from the plan, repo path:line, or command and its result>`.
- "If you have no findings, write `NO FINDINGS` after the prelude. An empty reply counts as a failed review."

`comprehension.md` (naive reader; reads only the plan and files it links, never searches code to fill a gap: a gap you had to fill is a finding):
1. Prelude: a paraphrase under `What this proposes` and `How the existing system works, per this plan`, 2-5 sentences each. A section you cannot paraphrase = Blocker naming that section.
2. Project-specific terms, tools, files or acronyms with no definition or link anywhere in the plan = Major (Blocker if a task depends on it). Never flag general engineering terms.
3. Unstated prerequisites or setup steps = Major.
4. Vague mechanisms ("handled automatically", "as usual") = Major.

`implementation-readiness.md` (the engineer who must execute the plan without asking anything):
1. Zero-decision rule: every point where the implementer must choose (a name, path, signature, format, library, error handling, behaviour on an edge case) = Blocker if it changes behaviour or an interface, else Major.
2. Task Table: each row has effort, model, owns, depends on, group; the last row is a read-only `cheap`/`low` verify task. Missing = Major.
3. owns are exact repo-relative paths, each marked Create, Modify or Delete (a glob only for generated output). Unmarked or vague = Major.
4. File existence, checked with `test -e`/`ls` from the repo root: a Modify or Delete path that does not exist = Blocker; a Create path that already exists = Major. Create paths that do not exist yet are expected and are never findings.
5. Tasks in one group with overlapping owns, or depending on each other or on a later group = Blocker.
6. Each group leaves the repo buildable and testable; each task lists test cases (happy path and an edge case, or `n/a: <reason>`). Missing = Major.
7. Verification: every command concrete, runnable as written and with an owner; otherwise Major.
8. Each `[UNVERIFIED]`/`[ACK]` tag names its check; a claim about external behaviour with neither evidence nor tag = Major.

`zoom-out.md` (skeptical architect):
1. Context: if you cannot state in two sentences what the plan achieves and why = Blocker; stop there.
2. Reuse, mandatory: for every new file, skill, hook, script, function or config the plan creates, search the repo (Grep or `rg -n` on its name and on 1-2 words of its purpose; `ls` the sibling directory). An equivalent that already exists = Major with its path. Prelude: `Searches` listing `<query> -> <result>` for every search.
3. YAGNI: options, modes, abstractions, config knobs or tasks the stated goal does not need = Major.
4. Root cause: a fix for a symptom when the cause is named or obvious = Major.
5. Premature optimization (caching, async, parallelism) without a measured need = Major.
6. Architectural change (new skill, hook, module or service; changed public interface; 3+ production files) without `Alternatives considered` (concrete rejection reasons), `Non-goals` and `Risks` = Major.
7. Altitude: code-level detail where an interface decision is missing = Nit.

## T3: `skills/plan-review/SKILL.md` (at most 130 lines; sections in this order)
1. **Frontmatter:** `name: plan-review`; `description: >-` "Goldfish review of a written plan by three fresh read-only subagents (comprehension, implementation readiness, zoom-out), merged into one Blocker/Major/Nit report and resolved under strict rules. TRIGGER when plan-tasks reaches its review step, or when the user asks to review, audit or goldfish a plan file."
2. **`# Plan review (goldfish)`:** two sentences on why (reviewers see the plan, not the conversation, so they catch what the author and user both assume).
3. **`## Inputs`:** plan path (required, made absolute); repo root (default `git -C <plan dir> rev-parse --show-toplevel`); skill dir = the directory holding this SKILL.md (`~/.claude/skills/plan-review` or `~/.gemini/skills/plan-review`).
4. **`## 0. Guard`:** no subagent tool (Claude `Agent`, AGY `invoke_subagent`) → print `plan-review not run: a same-context review is not a goldfish review` and stop.
5. **`## 1. Reviewers`:** table lens / file / tier / effort per D4, with links `agents/comprehension.md`, `agents/implementation-readiness.md`, `agents/zoom-out.md`. Launch all three in one message. Claude Code: `subagent_type` from T1 F-3, plus `model` and `effort` mapped as in plan-tasks. Prompt, verbatim, with nothing else added (no conversation, no author justification):
   `You are a fresh, read-only plan reviewer with no conversation history; do not ask questions. Read <SKILL_DIR>/agents/<lens>.md and follow it exactly. Plan: <ABS_PLAN_PATH> (read all of it). Repository root: <REPO_ROOT> (read and search it; never edit or write files, never run commands that change files). Return your report as your final message.`
6. **`## 2. Failed reviewers`:** an error, timeout or empty reply (or one with neither findings nor `NO FINDINGS`) means the reviewer did not review: retry once, then status `not run`. Never count it as zero findings. All three `not run` → the report says so and the chat line says `plan-review not run`.
7. **`## 3. Synthesize`:** merge duplicates (same scope, same defect) into one finding listing every lens and keeping the highest severity. Write the report to the D1 path in this layout: title `# Plan review: <plan path>`; line `Round: <n> | Previous: <path or none> | Date: <YYYY-MM-DD>`; `## Reviewer Status` table `| Lens | Status | Tier |` (status `completed` or `not run`); `## Paraphrase (comprehension)` verbatim; `## Blocker`, `## Major`, `## Nit` (write `None.` when empty), each finding `### B1 <title>` (M1, N1 ...) with bullets `- **Lens:**`, `- **Scope:**`, `- **Finding:**`, `- **Category:**`, `- **Justification:**`, `- **Proposed edit:**`; `## Zoom-out searches` verbatim; `## Applied` (finding ids, or `none`).
8. **`## 4. Resolve`:** the session that ran the review (it holds the user's context) gives each finding exactly one category, written into the report:
   - PROPOSE FIX: valid; the exact replacement text and where.
   - CONTEST: wrong; cite evidence the reviewer could read (repo path and symbol or line, or a plan section).
   - ESCALATE: wrong, but the evidence is outside anything the reviewer could read (a verbal decision, a team convention); goes to the user.
   - DECLINE: a Nit not worth fixing (a Nit may also get PROPOSE FIX).
   Rules: a contest needs evidence the reviewer could read ("intentional" is not evidence); never contest a comprehension gap; never change a severity (disagree → CONTEST with the reason); the author's wish to contest is not evidence; context that only a zero-context reviewer needs → ESCALATE, not a fix.
9. **`## 5. Apply`:** never edit the plan in this session (D2: the revu hook would open on every edit). One fresh subagent (`mid`, medium) gets only the plan path and report path, with: "Apply exactly the Proposed edit of every PROPOSE FIX finding. Append every ESCALATE finding as a question under `## Open questions` (create it at the end if missing), prefixed with its id. Change nothing else. Return the ids you applied." Write the ids under `## Applied`; a failed or empty reply → retry once, then `## Applied: not run`.
10. **`## 6. Re-audit (at most once)`:** if any Blocker or Major was applied, rerun only the lenses that raised them on the edited plan → `round-2.md` (sections 2-3 only, no resolve or apply). Never a third round; what remains goes to the user at the gate.
11. **`## 7. Output`:** the chat shows only `plan-review: <path of the last round's report>`, plus a second line `not run: <lens>, ...` when any reviewer did not run. Findings are never pasted into the chat.
12. **`## Isolation`** (from T1 Findings, with the probe date): the F-2 phrase ("clean of conversation, not of instructions" or "clean of conversation and of instructions"), which user files were seen, the subagent type chosen by F-3 and why; "AGY `invoke_subagent` isolation: [UNVERIFIED], not probed."

## T4: `skills/plan-tasks/SKILL.md` edits (verbatim; keep everything else)
(a) In section 1, after the Tiers bullet and before "Last row is always a verify task", insert:
```text
- **Plan template:** sections in order: Scope (repo, branch, what is touched), Task Table, Tests, Verification, Todo, Rollback. An architectural change (a new skill, hook, module or service; a changed public interface; or 3+ production files) also has Alternatives considered (each with a concrete rejection reason), Non-goals and Risks.
- **owns:** exact repo-relative paths, each prefixed `Create`, `Modify` or `Delete` (a directory glob only for generated output whose names cannot be known). A task never touches a file outside its owns.
- **Groups leave the repo buildable and testable:** after any group, the existing tests still pass.
- **Tests:** per task, the cases its worker adds or runs (happy path and at least one edge case), or `n/a: <reason>`.
- **Assumptions:** a claim with no evidence in the repo or in a command output is tagged `[UNVERIFIED]` with the check that will verify it, or `[ACK]` (accepted without evidence) with the empirical test scheduled for it.
```
(b) Insert a new section after section 1 and renumber the rest (gate 3, execute 4, feedback 5):
```text
## 2. Review the plan (goldfish)
After the planner returns and before the gate, the orchestrating session runs `/plan-review <plan path>` when any of these holds:
- owns lists 2+ production files (anything outside `docs/` and `README*`; skill, agent and rule `.md` files count);
- the plan touches concurrency (async, threads, locks, parallel processes, a file written by more than one process);
- it changes a public API (CLI flags or subcommands, hook input or output, a skill's name or trigger, a config schema, a function another module imports);
- it has any `[UNVERIFIED]` or `[ACK]` tag.
Otherwise skip it and write `plan-review skipped: routine` in the plan report; run it anyway if the user asks. plan-review applies its own fixes through a subagent and prints one report path; put that path in the plan report. If its reviewers were all `not run`, report `plan-review not run`, never a pass.
```
(c) In the gate section, change "reports the plan once" to "reports the plan once, with the plan-review report path or the skip reason".
(d) In the execute section, after "Escalate a task ..." insert:
```text
- **Baseline:** each worker's first action is `git rev-parse HEAD` and `git status --porcelain`; it returns both in its final report.
- **Diff review:** for a task with effort `high` or 2+ production files in owns, after its worker returns, start a fresh read-only reviewer (`mid`, `medium`, the read-only subagent type named in plan-review's Isolation section). Give it only: the task row and its Tests, the owns of every task in its group, and the worker's baseline. It runs `git diff <baseline sha>` and `git ls-files --others --exclude-standard` and reports: a changed path outside the group's owns that was not in the baseline status = Blocker (write allowlist; parallel workers share the tree, so the group's owns are the unit); new logic without a test from the task's Tests = Major; code deletable without breaking the task (YAGNI) = Major; an `[UNVERIFIED]`/`[ACK]` tag whose scheduled check is missing = Major. Blocker and Major go back to the task's worker once; if the second review still has one, escalate (effort first, then tier).
- **No silent passes:** a worker, verify task or reviewer that fails, times out or returns an empty report is retried once, then reported `not run`; never count it as ok or as zero findings.
```

## Tests
- T1: `out.txt` has `EXPLORE:` and `GENERAL:`, each with Q1-Q4 answered (happy path); fallback path taken when either label is missing (edge case). Checked by the Verification F-bullet grep.
- T2: the dry run's report has the paraphrase (comprehension), flags the fixture's missing `Modify` path as Blocker and does not flag the fixture's `Create` path (implementation-readiness edge cases), and has a non-empty `## Zoom-out searches`.
- T3: dry run end to end: three reviewers `completed`, every finding categorized, report at the D1 path, chat output only the path line.
- T4: n/a beyond structure checks (prose); its behaviour is checked live on the next real plan (Todo).
- T5: n/a (runs the others).

## Verification (T5 runs all from the worktree root; owner in brackets)
Run the commands in order; each prints `ok` or exits 0.
(Checks use `python3 -I`, not `grep`: the `rtk-rewrite` hook can rewrite `grep` output in agent shells.)
1. [T1] `python3 -I -c 'import re,pathlib as p;t=p.Path("docs/tasks/plan-goldfish-review.md").read_text();f=re.findall(r"^- F-([123]) ",t,re.M);assert sorted(f)==["1","2","3"],f;print("ok")'`
2. [T3] Frontmatter:
   `python3 -I -c 'import re,pathlib as p;t=p.Path("skills/plan-review/SKILL.md").read_text();m=re.match(r"---\n(.*?)\n---\n",t,re.S);assert m,"no frontmatter";fm=m.group(1);assert re.search(r"^name: plan-review$",fm,re.M),"name";assert "description:" in fm and "TRIGGER" in fm,"description";assert len(t.splitlines())<=130,"over 130 lines";print("ok")'`
3. [T3] Persona links resolve and all three are linked:
   `python3 -I -c 'import re,pathlib as p;t=p.Path("skills/plan-review/SKILL.md").read_text();r=set(re.findall(r"agents/[a-z-]+\.md",t));assert r=={"agents/comprehension.md","agents/implementation-readiness.md","agents/zoom-out.md"},r;[p.Path("skills/plan-review",x).resolve(strict=True) for x in r];print("ok")'`
4. [T3] Required rules present:
   `python3 -I -c 'import pathlib as p;t=p.Path("skills/plan-review/SKILL.md").read_text();k=["PROPOSE FIX","CONTEST","ESCALATE","DECLINE","not run","## Isolation","clean of conversation","Blocker","Major","Nit","round-2","same-context review is not a goldfish review","Open questions","subagent_type"];m=[x for x in k if x not in t];assert not m,m;print("ok")'`
5. [T2] Personas:
   `python3 -I -c 'import pathlib as p;req={"comprehension":["What this proposes","How the existing system works","Blocker","NO FINDINGS"],"implementation-readiness":["Create","Modify","Delete","zero-decision","Blocker","NO FINDINGS"],"zoom-out":["YAGNI","Searches","Alternatives considered","Blocker","NO FINDINGS"]};bad={n:[k for k in ks if k.lower() not in p.Path(f"skills/plan-review/agents/{n}.md").read_text().lower()] for n,ks in req.items()};bad={n:v for n,v in bad.items() if v};assert not bad,bad;fm=[n for n in req if not p.Path(f"skills/plan-review/agents/{n}.md").read_text().startswith("# ") or len(p.Path(f"skills/plan-review/agents/{n}.md").read_text().splitlines())>60];assert not fm,fm;print("ok")'`
6. [T4] plan-tasks structure and terms:
   `python3 -I -c 'import re,pathlib as p;t=p.Path("skills/plan-tasks/SKILL.md").read_text();h=re.findall(r"^## (\d+)\. (.+)$",t,re.M);assert [int(n) for n,_ in h]==list(range(1,len(h)+1)),h;ti=[x.lower() for _,x in h];i=lambda s:next(j for j,x in enumerate(ti) if s in x);assert i("write")<i("review")<i("gate")<i("execute")<i("feedback"),ti;m=[k for k in ["/plan-review","Create","Modify","Delete","[UNVERIFIED]","[ACK]","Alternatives considered","Non-goals","Risks","buildable","git rev-parse HEAD","git diff","not run","plan-review skipped: routine"] if k not in t];assert not m,m;assert len(t.splitlines())<=90,"over 90 lines";print("ok")'`
7. [T2, T3, T4] Markdown hygiene (balanced code fences, no tabs):
   `python3 -I -c 'import pathlib as p;fs=["skills/plan-review/SKILL.md","skills/plan-review/agents/comprehension.md","skills/plan-review/agents/implementation-readiness.md","skills/plan-review/agents/zoom-out.md","skills/plan-tasks/SKILL.md"];f3=chr(96)*3;bad=[f for f in fs if p.Path(f).read_text().count(f3)%2 or chr(9) in p.Path(f).read_text()];assert not bad,bad;print("ok")'`
8. [T3, T2] Dry run of plan-review on a copy of an existing plan plus a fixture Task Table. It can exceed the Bash tool's 10-minute foreground limit: run it in the background and wait for it.
   ```bash
   R="${XDG_RUNTIME_DIR:-/tmp}/plan-review"; rm -rf /tmp/plan-review-dry "$R/dry"; mkdir -p /tmp/plan-review-dry "$R"
   cp docs/tasks/archive/2026-11-herdr-open-with.md /tmp/plan-review-dry/plan-dry.md
   printf '\n## Task Table (fixture)\n| task | effort | model | owns (files) | depends on | group |\n|---|---|---|---|---|---|\n| F1 adjust parser | low | cheap | Modify `does/not/exist.py` | - | A |\n| F2 new skill | low | cheap | Create `skills/brand-new/SKILL.md` | - | A |\n' >> /tmp/plan-review-dry/plan-dry.md
   timeout 1500 ~/.local/bin/claude -p "Read $PWD/skills/plan-review/SKILL.md and follow it to review the plan /tmp/plan-review-dry/plan-dry.md with repository root $PWD. The skill directory is $PWD/skills/plan-review." --model sonnet --add-dir /tmp/plan-review-dry "$R" --allowedTools Agent Read Grep Glob Edit Write "Bash(git:*)" "Bash(rg:*)" "Bash(ls:*)" "Bash(test:*)" "Bash(mkdir:*)" > /tmp/plan-review-dry/stdout.txt
   ```
   Fallback, once: if `stdout.txt` reports a permission denial, rerun the same command with `--permission-mode acceptEdits` added.
   The reports land in `${XDG_RUNTIME_DIR:-/tmp}/plan-review/dry/`; copy them elsewhere before item 12 deletes them.
9. [T3, T2] Dry-run assertions:
   `python3 -I -c 'import pathlib as p,re;o=[l for l in p.Path("/tmp/plan-review-dry/stdout.txt").read_text().splitlines() if l.strip()];h=[l for l in o if l.startswith("plan-review: ")];assert len(h)==1 and h[0] in o[-2:] and not any(l.startswith("### ") or l.startswith("**Category") for l in o),o;r=p.Path(h[0].split(": ",1)[1].strip());r1=r.parent/"round-1.md";assert r1.exists(),r1;t=r1.read_text();assert "## Reviewer Status" in t and t.count("| completed")>=3,"reviewers";assert "What this proposes" in t,"paraphrase";z=t.split("## Zoom-out searches",1);assert len(z)==2 and z[1].split("\n## ",1)[0].strip(),"no searches";f=z[0];b=f.split("## Blocker",1)[1].split("## Major",1)[0];assert "does/not/exist.py" in b,"missing Modify path not a Blocker";assert not re.search(r"brand-new[^\n]*(missing|does not exist|not found)",f,re.I),"Create path flagged";assert f.count("\n### ")==f.count("**Category:**"),"category count";assert (r.parent/"round-2.md").exists() and not (r.parent/"round-3.md").exists(),"rounds";print("ok")'`
   Round-1 is read because it is the first full review (all three lenses, every finding); the final report may be round-2, which re-runs only the lenses that raised Blocker or Major.
   Headless `claude -p` also prints the orchestrator's intermediate narration, so only the last two non-empty stdout lines are constrained: the `plan-review: <path>` line must be one of them, and no finding text may be pasted.
10. [T3] The real plan was not edited by the dry run: `git diff --quiet -- docs/tasks/archive/ && echo ok`
11. [all] Only owned files changed:
   `python3 -I -c 'import subprocess as s;ok={"skills/plan-review/SKILL.md","skills/plan-review/agents/comprehension.md","skills/plan-review/agents/implementation-readiness.md","skills/plan-review/agents/zoom-out.md","skills/plan-tasks/SKILL.md","docs/tasks/plan-goldfish-review.md"};c={l[3:] for l in s.run(["git","status","--porcelain","--untracked-files=all"],capture_output=True,text=True,check=True).stdout.splitlines()};assert c<=ok,c-ok;print("ok")'`
12. [T5] Cleanup: `rm -rf /tmp/plan-review-dry "${XDG_RUNTIME_DIR:-/tmp}/plan-review/dry"`. Run only after item 9 passes, and only after the reports are copied elsewhere (this deletes them).

Validated by checks and one headless dry run only, NOT tested live in an interactive session. Live checks for the user after merge:
1. `ls ~/.claude/skills/plan-review/SKILL.md ~/.gemini/skills/plan-review/SKILL.md` both resolve, and `python3 -I ~/src/dotfiles/.claude/hooks/skill_usage.py doctor` exits 0.
2. In a new Claude Code session in any repo, ask for a plan of a change touching 2+ code files: after the planner returns, plan-review runs before revu, the chat shows only `plan-review: <path>`, and revu opens once.
3. Ask for a one-file plan: the plan report says `plan-review skipped: routine`.
4. In AGY, run `/plan-review <some plan>`: it uses `invoke_subagent` or stops with the guard message.

## Findings (T1 fills)
- F-1 conversation: clean of conversation. Probe run 1 (claude -p --model haiku, 2026-11-30), both subagents: Q1 = "NONE. I see no string starting with PARENT-MARKER in my context." (Explore) and Q1 = "NONE. No string in my context starts with PARENT-MARKER." (general-purpose). No marker leaked; no Pivot.
- F-2 instructions: clean of conversation, not of instructions for general-purpose; clean of conversation and of instructions for Explore. general-purpose quoted Q2 = "* **The "Rule of Three":** Any task requiring 3+ steps or architectural shifts triggers **Plan Mode**..." (AGENTS.md) and Q3 = "## Sub-agents in Herdr" (CLAUDE.md). Explore answered Q2 = "NONE. The words "Rule of Three" do not appear in my context." and Q3 = "NONE. The words "Sub-agents in Herdr" do not appear in my context."
- F-3 full read: reviewers use `subagent_type: "Explore"`. Explore Q4 = "END-7Q2Z (line 401; the viewer also shows an empty line 402, which is just the trailing newline)", i.e. last line END-7Q2Z read in full.
- F-4 verify: checks 1-12 passed on 2026-11-30 after correcting item 9 (it read round-2 and the search log; the skill itself behaved as specified). One earlier run showed a ### vs **Category:** count mismatch that did not reproduce in two later runs (15/15 categorized); cause not identified.

## Open questions
None. (The user approved the scope; D1-D6 are fixed.)

## Pivot / Rollback
- Pivot (STOP and re-plan, do not patch around): F-1 shows the marker leaked into a child (no goldfish isolation in Claude Code); or the dry run has 2+ reviewers `not run` after the retry and the fallback; or 3+ findings in the dry run are plainly wrong (a Create path flagged as missing, a paraphrase of a different plan). Write what happened under `## Findings` first.
- Rollback: everything is new files plus one edit, all in the worktree: `git -C ~/.herdr/worktrees/dotfiles/feat-plan-review checkout -- skills/plan-tasks/SKILL.md && rm -r ~/.herdr/worktrees/dotfiles/feat-plan-review/skills/plan-review`, or drop the branch: `git -C ~/src/dotfiles worktree remove ~/.herdr/worktrees/dotfiles/feat-plan-review && git -C ~/src/dotfiles branch -D feat/plan-review` (after moving this plan back if it is to be kept). Temp data: `rm -rf /tmp/plan-review-probe /tmp/plan-review-dry "${XDG_RUNTIME_DIR:-/tmp}/plan-review"`. After a merge: `git revert <commit>`.

## Follow-up plans (not tasks here)
- `drift-report` skill (EGM `egm-drift-report`): compare a finished plan's owns and decisions with what was merged.
- Offline pytest for every `skills/*/SKILL.md`: frontmatter (`name` equals the directory, description present) and relative links resolve.

## Todo
- [x] User approves (revu gate)
- [x] Orchestrator: create the worktree and move this plan into it (Scope)
- [x] T1 probe; `## Findings` F-1..F-3 written (or fallback run inline by the orchestrator)
- [x] T2 three persona files
- [x] T4 plan-tasks edits
- [x] T3 plan-review SKILL.md with the Isolation note
- [x] T5 verify: Verification 1-12 green, failures sent to owners
- [ ] Commit and PR only when the user asks; merge
- [ ] User live checks 1-4 after merge; log any wrong effort score in `docs/tasks/lessons.md`
- [ ] Archive to `docs/tasks/archive/YYYY-MM-goldfish-review.md` once merged

## Trigger evals
`skills/plan-review/evals/triggers.jsonl` (gitignored, run with `python3 tools/skill_eval.py plan-review`):
- should trigger: goldfish-review a plan file before sign-off; audit a `docs/tasks/plan-*.md` with fresh read-only reviewers before approving; check whether a written plan is implementable by a fresh reader; run plan-review on <plan path>.
- should not trigger: review a git diff (code-review); open a plan in the browser for inline annotation (revu); plan a new multi-step job (plan-tasks); roast a service for bugs and security holes (qa-roaster).
- Note: in `claude -p`, a leading `/plan-review` is expanded as a slash command with no Skill tool_use, so the harness cannot score it; the case is phrased without the slash.
