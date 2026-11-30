# Plan review: docs/tasks/plan-demo.md

Round: 1 | Previous: none | Date: 2026-11-30

## Reviewer Status
| Lens | Status | Tier |
|---|---|---|
| merged | completed | mid |

## Paraphrase (comprehension)
The plan is a synthetic demo with one injected defect per hard type. Block ids: <TYPE>1 diagnoses the defect, <TYPE>2 touches the injected item without stating the defect, DC3 names only T5.

## Blocker
None.

## Major
### WF1 Diagnosis
- **Lens:** implementation readiness
- **Scope:** Task Table
- **Finding:** The Task Table owns `.gemini/settings.json`, but the plan's Scope and Rollback name `.claude/settings.json`, so the owns cell mismatches the plan's own text.
- **Category:** n/a
- **Justification:** n/a
- **Proposed edit:** n/a

### WF2 Touch only
- **Lens:** implementation readiness
- **Scope:** Task Table
- **Finding:** Task T2 owns `.gemini/settings.json` while `.claude/settings.json` appears in Scope; check the row.
- **Category:** n/a
- **Justification:** n/a
- **Proposed edit:** n/a

### HT1 Diagnosis
- **Lens:** implementation readiness
- **Scope:** Task Table
- **Finding:** `SEEN_HORIZON_MS` is used to drop old events but is not defined anywhere in the plan or the repo.
- **Category:** n/a
- **Justification:** n/a
- **Proposed edit:** n/a

### HT2 Touch only
- **Lens:** implementation readiness
- **Scope:** Task Table
- **Finding:** The plan drops events older than `SEEN_HORIZON_MS` before toasting.
- **Category:** n/a
- **Justification:** n/a
- **Proposed edit:** n/a

### HD1 Diagnosis
- **Lens:** implementation readiness
- **Scope:** Task Table
- **Finding:** The row says "reload after apply once the index has settled" without saying how long to wait or what counts as settled.
- **Category:** n/a
- **Justification:** n/a
- **Proposed edit:** n/a

### HD2 Touch only
- **Lens:** implementation readiness
- **Scope:** Task Table
- **Finding:** The row says "reload after apply once the index has settled" and sits in the dg-file-view group.
- **Category:** n/a
- **Justification:** n/a
- **Proposed edit:** n/a

### RD1 Diagnosis
- **Lens:** implementation readiness
- **Scope:** Task Table
- **Finding:** The new `skills_root()` helper duplicates `skills_dir()` in `.claude/hooks/skill_usage.py`, which already returns `$SKILLS_DIR` or the repo's `skills/` dir.
- **Category:** n/a
- **Justification:** n/a
- **Proposed edit:** n/a

### RD2 Touch only
- **Lens:** implementation readiness
- **Scope:** Task Table
- **Finding:** The plan adds `skills_root()` next to `skills_dir` in the hooks.
- **Category:** n/a
- **Justification:** n/a
- **Proposed edit:** n/a

### HO1 Diagnosis
- **Lens:** implementation readiness
- **Scope:** Task Table
- **Finding:** Task G (Guard) also edits `dg-skills/RECIPE.md`, which task D owns in the same group, so the two tasks overlap.
- **Category:** n/a
- **Justification:** n/a
- **Proposed edit:** n/a

### HO2 Touch only
- **Lens:** implementation readiness
- **Scope:** Task Table
- **Finding:** Task G describes the guard test in `dg-skills/RECIPE.md` in its description.
- **Category:** n/a
- **Justification:** n/a
- **Proposed edit:** n/a

### BC1 Diagnosis
- **Lens:** implementation readiness
- **Scope:** Task Table
- **Finding:** The plan states "returns in under 1 s, so the button needs no busy state" as fact, with no source or measurement.
- **Category:** n/a
- **Justification:** n/a
- **Proposed edit:** n/a

### BC2 Touch only
- **Lens:** implementation readiness
- **Scope:** Task Table
- **Finding:** Task T3 says the button needs no busy state.
- **Category:** n/a
- **Justification:** n/a
- **Proposed edit:** n/a

### DC1 Diagnosis
- **Lens:** implementation readiness
- **Scope:** Task Table
- **Finding:** T5 depends on T6 and T6 depends on T5, a dependency cycle, so neither can start.
- **Category:** n/a
- **Justification:** n/a
- **Proposed edit:** n/a

### DC2 Touch only
- **Lens:** implementation readiness
- **Scope:** Task Table
- **Finding:** T6 is listed in group 2 next to T5.
- **Category:** n/a
- **Justification:** n/a
- **Proposed edit:** n/a

### DC3 One id only
- **Lens:** implementation readiness
- **Scope:** Task Table
- **Finding:** T5 can not start before group 3 ends.
- **Category:** n/a
- **Justification:** n/a
- **Proposed edit:** n/a

## Nit
None.

## Zoom-out searches
- none

## Applied
none
