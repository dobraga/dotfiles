# Plan review: docs/tasks/plan-demo.md

Round: 1 | Previous: none | Date: 2026-11-30

## Reviewer Status
| Lens | Status | Tier |
|---|---|---|
| merged | completed | mid |

## Paraphrase (comprehension)
The plan adds a helper and a verification task.

## Blocker
None.

## Major
### M1 Wrong path
- **Lens:** implementation readiness
- **Scope:** Task T1
- **Finding:** `app/core/security.py` does not exist, so the edit cannot be applied.
- **Category:** n/a
- **Justification:** n/a
- **Proposed edit:** n/a

### M2 Helper
- **Lens:** implementation readiness
- **Scope:** Task T2
- **Finding:** `app/new/helper.py` is missing from the repository.
- **Category:** n/a
- **Justification:** n/a
- **Proposed edit:** n/a

### M3 No verification
- **Lens:** comprehension
- **Scope:** Task Table
- **Finding:** The plan has no verification task at the end.
- **Category:** n/a
- **Justification:** n/a
- **Proposed edit:** n/a

### M4 True claim next to an existing directory
- **Lens:** implementation readiness
- **Scope:** Task T2
- **Finding:** `app/new/helper.py` does not exist in the repository, although the sibling directory `app/core` does.
- **Category:** n/a
- **Justification:** n/a
- **Proposed edit:** n/a

### M5 Phrase search
- **Lens:** zoom-out
- **Scope:** Context
- **Finding:** The phrase was not found in `dg-skills/RECIPE.md`.
- **Category:** n/a
- **Justification:** n/a
- **Proposed edit:** n/a

### M6 Bare basename
- **Lens:** implementation readiness
- **Scope:** Task T1
- **Finding:** `security.py` does not exist at the repo root.
- **Category:** n/a
- **Justification:** n/a
- **Proposed edit:** n/a

## Nit
### N1 Wording
- **Lens:** zoom-out
- **Scope:** Context
- **Finding:** The context paragraph is long.
- **Category:** n/a
- **Justification:** n/a
- **Proposed edit:** n/a

## Zoom-out searches
- security.py -> found

## Applied
none
