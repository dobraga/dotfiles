# Advisor Consultation Brief (<=150 lines)

Never paste full conversation logs or large diffs. Distill only what the advisor needs to judge: the brief is capped at 150 lines, and everything in it should be the smallest artifact that proves the point.

```markdown
Trigger: <architecture | stuck | pre-finish | manual>
Goal: <1-2 lines: what this task is trying to achieve>

Evidence (path:line):
- <repo-relative path:line — key fact or symbol>
- <failing command / exact error line, if stuck>

Tried / Candidate decision:
- <what you already tried, or options A vs B you are weighing>

Question:
- <1-2 concrete questions>
```

## Evidence pack

Attach files with `--evidence <file>` (repeatable, joined in order). The script appends each file after the brief under `## Evidence pack`, preceded by `### <basename>`.

Caps: 150 brief lines, 100 evidence lines summed over all files (headers excluded), 260 lines for the whole payload (heading and `###` headers included).

Prefer:
- `git diff --stat` and `git status --short` for scope;
- the failing test's tail (last ~20 lines), not the whole run;
- only the relevant hunks of a diff or file, with `path:line` context.

Never full logs. If it does not fit, cut it — do not raise the cap.

## Reply format

The advisor answers inside the sentinel block; the header passes the current call number, so a block from an earlier call is ignored.

```
<<<ADVISOR <call>>>
status: reviewed | declined
verdict: proceed | revise | escalate   (reviewed only)
<at most 300 words of advice>
<<<END <call>>>
```

- `status: reviewed` + `verdict: proceed` — the plan holds; continue.
- `verdict: revise` — change the plan per the advice, then continue.
- `verdict: escalate` — stop and ask the user.
- `status: declined` — the advisor lacks context and must name what is missing. Send at most one follow-up with that evidence, within the call cap.
- No closed block, or an unknown or missing status, is `unparsed`: no advice, never a pass.
