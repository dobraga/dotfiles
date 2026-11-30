# Plan: demo feature

## Scope
Repo demo.

## Task Table
| task | effort | model | owns (files) | depends on | group |
|---|---|---|---|---|---|
| T1 add the parser | med | mid | Modify `src/missing.py`, `src/bare.py` | - | A |
| T2 add the helper | low | cheap | Create `src/existing.py` | - | A |
| T3 touch the parser again | med | mid | Modify `src/missing.py` | - | A |
| T4 wrap up | med | mid | Create `tools/SKILL.md` | T1 | B |

## Tests
- T1: parser unit tests.
- T3: integration test.

## Todo
- [ ] T1

## Verification
Run the tests.

## Rollback
Revert.
