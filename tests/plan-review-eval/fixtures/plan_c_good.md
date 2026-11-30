# Plan: demo feature

## Scope
Repo demo, branch feat/demo. Touches the files in the Task Table.

## Task Table
| task | effort | model | owns (files) | depends on | group |
|---|---|---|---|---|---|
| T1 add the parser | med | mid | Modify `src/existing.py` | - | A |
| T2 add the helper | low | cheap | Create `src/new_helper.py`, Create `tests/test_helper.py` | - | A |
| T3 wire the parser | med | mid | Modify `src/main.py` | T1 | B |
| T4 verify | low | cheap | none (read-only) | T1-T3 | C |

## Alternatives considered
- Keep the parser inline: rejected, too long.

## Non-goals
- No CLI change.

## Risks
- The parser may reject odd input.

## Tests
- T1: parser unit tests.
- T2: helper unit tests.
- T3: integration test through main.

## Verification
Run the unit tests.

## Todo
- [ ] T1
- [ ] T2
- [ ] T3
- [ ] T4

## Rollback
Revert the branch.
