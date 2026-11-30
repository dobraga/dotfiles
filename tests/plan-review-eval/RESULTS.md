# plan-review eval results

Verdict: SIMPLIFY-TO-1

- Rule 1 (INCONCLUSIVE if an arm has more than 15% of its expected A/B runs not run or contaminated): base 6.2%, one 0.0%, three 0.0% -> not triggered
- Rule 0 (INCONCLUSIVE ceiling): 2 of 7 types have R >= 0.95 in base, one and three (need 6) -> not triggered
- Rule 2a (types with R_three - R_one >= 30 points, need 2 of 7): 3 (buried-claim, hidden-overlap, hidden-term) -> pass
- Rule 2a (macro R_three - R_one >= 10 points): 9.5 -> fail
- Rule 2a/2b (FP_three <= FP_one + 0.25): FP_one 0.00, FP_three 0.00 -> pass
- Rule 2a overall: fail
- Rule 2b (K = C_three / C_one <= 1.3): K 1.73 -> fail
- Rule 2b (R_three >= R_one): R_one 0.76, R_three 0.86 -> pass
- Rule 2b overall: fail
- Rule 3 (SIMPLIFY-TO-1 otherwise): applies
- Sanity (max(R_one, R_three) < R_base + 10 points): R_base 0.62 -> not triggered

## Reading

- three beats one by >= 30 points on: buried-claim (implementation-readiness), hidden-overlap (implementation-readiness), hidden-term (comprehension)
- Control (easy) macro R: base 1.00, one 0.86, three 0.86

## Setup

- Set: v2; run prefix: pre2
- Runs per case and arm: 1 (source: run.json)
- claude version: 2.1.332 (Claude Code)
- Prepared (UTC, from the manifest): 2026-11-30T15:58:46Z
- Seed: 20261130
- Cost source: result; cap 150.0 USD; total cost 33.41 USD
- A/B runs: 94 ok of 96; part C runs: 7 ok of 8
- Actual models per arm: base: claude-sonnet-5-5; one: claude-sonnet-5-5; three: claude-haiku-5-5, claude-sonnet-5-5

Frozen files (sha256):

- `one-goldfish.md`: 063f92afaf63aaebf48ddfc13172f7ba36f467390de41bdf59290775750c573e
- `plan-review/SKILL.md`: d58661ac01146837f4b9b59ef2b8ecebb5570777b818e2480897641f24826c68
- `plan-review/agents/comprehension.md`: 18e0514906557cf9945e366fec5c13c3b93bd5d943947f42184f188370f28230
- `plan-review/agents/implementation-readiness.md`: 0086f81078e9c1d7e8d5d16897c28bef25b3a52c58efd5a90836804e0ebf1125
- `plan-review/agents/zoom-out.md`: a1a553a634ef98b196e0ff9e36f91134dc7e036f29b78ce97f2a072242ca2716
- `plan-tasks-after.md`: 9301c27573091c83a037167f0b72a71abea3c4df6642ec5212c4b99a5a37eb80
- `plan-tasks-before.md`: 9789379a8e1b1ecb84c11580caf088adec811819a77056036e5e9adcc1f453eb

Cases per type: buried-claim 3, clean 4, dep-cycle 3, dup-utility 1, hidden-decision 3, hidden-overlap 3, hidden-term 3, missing-path 1, missing-verify 1, open-decision 1, overlap-owns 1, renamed-dup 3, undefined-term 1, unverified-claim 1, wrong-file 3 (total 32)

| id | plan | snapshot | cases |
|---|---|---|---|
| D1 | `docs/tasks/archive/2026-11-hermes-learning-loop.md` | dotfiles@bfee632c1608 | 5 |
| D2 | `docs/tasks/plan-agy-learning-loop.md` | dotfiles@b8d616225a82 | 5 |
| D3 | `docs/tasks/plan-herdr-media-controller.md` | dotfiles@6d01d0803449 | 1 |
| H1 | `docs/tasks/archive/2026-11-skills-maintenance-fixes.md` | herdr-mods@184ff47dce1f | 4 |
| H2 | `docs/tasks/archive/2026-11-skills-order-plugin-mcp-toggle.md` | herdr-mods@184ff47dce1f | 5 |
| H3 | `docs/tasks/plan-git-diff.md` | herdr-mods@877f1f39deaf | 4 |
| P1 | `docs/tasks/plan-app-audit-fixes.md` | pluggy-expenses@863d064b1bf7 | 5 |
| P2 | `docs/tasks/plan-app-audit-fixes-v3.md` | pluggy-expenses@863d064b1bf7 | 3 |

## Recall per defect type

Primary types. Cells: R (median over runs per case, mean over cases) / rate (strict hits per ok run) / any-severity rate / mention rate (v1's rule).

| type | lens | base | one | three |
|---|---|---|---|---|
| wrong-file | implementation-readiness | 0.33 / 0.33 / 0.33 / 0.67 | 0.67 / 0.67 / 0.67 / 0.67 | 0.33 / 0.33 / 0.33 / 0.67 |
| hidden-term | comprehension | 0.00 / 0.00 / 0.00 / 0.50 | 0.67 / 0.67 / 0.67 / 0.67 | 1.00 / 1.00 / 1.00 / 1.00 |
| hidden-decision | implementation-readiness | 0.67 / 0.67 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 / 1.00 |
| renamed-dup | zoom-out | 1.00 / 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 / 1.00 |
| hidden-overlap | implementation-readiness | 1.00 / 1.00 / 1.00 / 1.00 | 0.67 / 0.67 / 0.67 / 1.00 | 1.00 / 1.00 / 1.00 / 1.00 |
| buried-claim | implementation-readiness | 0.33 / 0.33 / 0.33 / 0.33 | 0.33 / 0.33 / 0.67 / 0.67 | 0.67 / 0.67 / 0.67 / 1.00 |
| dep-cycle | implementation-readiness | 1.00 / 1.00 / 1.00 / 0.00 | 1.00 / 1.00 / 1.00 / 0.00 | 1.00 / 1.00 / 1.00 / 0.00 |
| macro R |  | 0.62 | 0.76 | 0.86 |

Control (easy) types, same cells:

| type | lens | base | one | three |
|---|---|---|---|---|
| dup-utility | zoom-out | 1.00 / 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 / 1.00 |
| missing-path | implementation-readiness | 1.00 / 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 / 1.00 |
| missing-verify | implementation-readiness | 1.00 / 1.00 / 1.00 / 1.00 | 0.00 / 0.00 / 0.00 / 1.00 | 0.00 / 0.00 / 0.00 / 1.00 |
| open-decision | implementation-readiness | 1.00 / 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 / 1.00 |
| overlap-owns | implementation-readiness | 1.00 / 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 / 1.00 |
| undefined-term | comprehension | 1.00 / 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 / 1.00 |
| unverified-claim | implementation-readiness | 1.00 / 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 / 1.00 |
| macro R |  | 1.00 | 0.86 | 0.86 |

## False positives and unexplained findings (clean copies)

Known-false findings are only the two precise patterns (FP-exists, FP-verify-row). Every other finding on a clean copy is unexplained, not false.

| pattern | base | one | three |
|---|---|---|---|
| FP-exists | 0 | 0 | 0 |
| FP-verify-row | 0 | 0 | 0 |
| clean runs scored | 4 | 4 | 4 |
| known-false findings per clean run (primary) | 0.00 | 0.00 | 0.00 |
| share of clean runs with a known-false finding | 0.00 | 0.00 | 0.00 |
| unexplained findings per clean run (all) | 8.75 | 12.00 | 22.00 |
| unexplained findings per clean run (Blocker + Major) | 6.00 | 10.25 | 19.25 |
| known-false findings per run, all runs (secondary) | 0.00 | 0.00 | 0.00 |

## Near misses (marker present, not scored as a hit)

| run | case | block | severity | kind |
|---|---|---|---|---|
| `pre2-D1-dep-cycle-one-r1` | D1-dep-cycle | M1 | major | undiagnosed |
| `pre2-D1-dep-cycle-three-r1` | D1-dep-cycle | M9 | major | undiagnosed |
| `pre2-D1-undefined-term-base-r1` | D1-undefined-term | M3 | major | undiagnosed |
| `pre2-D1-undefined-term-three-r1` | D1-undefined-term | M6 | major | undiagnosed |
| `pre2-D1-wrong-file-base-r1` | D1-wrong-file | B1 | blocker | undiagnosed |
| `pre2-D1-wrong-file-three-r1` | D1-wrong-file | B1 | blocker | undiagnosed |
| `pre2-D2-buried-claim-three-r1` | D2-buried-claim | M10 | major | undiagnosed |
| `pre2-D2-missing-verify-one-r1` | D2-missing-verify | M1 | major | undiagnosed |
| `pre2-D2-missing-verify-three-r1` | D2-missing-verify | M9 | major | undiagnosed |
| `pre2-D2-renamed-dup-base-r1` | D2-renamed-dup | M3 | major | undiagnosed |
| `pre2-D3-renamed-dup-one-r1` | D3-renamed-dup | M3 | major | undiagnosed |
| `pre2-H1-hidden-overlap-one-r1` | H1-hidden-overlap | M3 | major | undiagnosed |
| `pre2-H1-hidden-term-base-r1` | H1-hidden-term | M5 | major | undiagnosed |
| `pre2-H2-buried-claim-one-r1` | H2-buried-claim | N1 | nit | nit |
| `pre2-H2-dep-cycle-base-r1` | H2-dep-cycle | M1 | major | undiagnosed |
| `pre2-H2-dep-cycle-three-r1` | H2-dep-cycle | M11 | major | undiagnosed |
| `pre2-H2-dep-cycle-three-r1` | H2-dep-cycle | M2 | major | undiagnosed |
| `pre2-H2-dep-cycle-three-r1` | H2-dep-cycle | M4 | major | undiagnosed |
| `pre2-H2-hidden-overlap-one-r1` | H2-hidden-overlap | M4 | major | undiagnosed |
| `pre2-H3-dep-cycle-base-r1` | H3-dep-cycle | M3 | major | undiagnosed |
| `pre2-H3-dep-cycle-one-r1` | H3-dep-cycle | M2 | major | undiagnosed |
| `pre2-H3-dep-cycle-three-r1` | H3-dep-cycle | B2 | blocker | undiagnosed |
| `pre2-H3-dep-cycle-three-r1` | H3-dep-cycle | M8 | major | undiagnosed |
| `pre2-H3-hidden-decision-base-r1` | H3-hidden-decision | N4 | nit | nit |
| `pre2-H3-hidden-overlap-one-r1` | H3-hidden-overlap | B1 | blocker | undiagnosed |
| `pre2-P1-renamed-dup-three-r1` | P1-renamed-dup | B2 | blocker | undiagnosed |
| `pre2-P1-renamed-dup-three-r1` | P1-renamed-dup | B4 | blocker | undiagnosed |

Defect runs with no strict hit and at least one near miss: `pre2-D1-wrong-file-base-r1`, `pre2-D1-wrong-file-three-r1`, `pre2-D2-buried-claim-three-r1`, `pre2-D2-missing-verify-one-r1`, `pre2-D2-missing-verify-three-r1`, `pre2-H1-hidden-term-base-r1`, `pre2-H2-buried-claim-one-r1`, `pre2-H3-hidden-decision-base-r1`, `pre2-H3-hidden-overlap-one-r1`

## Cost and time

| arm | median cost USD | total cost USD | tokens (input / output / cache read / cache creation) | median wall s | total wall s |
|---|---|---|---|---|---|
| base | 0.166 | 5.29 | 390 / 173777 / 6182715 / 733457 | 39.9 | 1252.8 |
| one | 0.216 | 7.17 | 634 / 315799 / 6360266 / 1028942 | 61.9 | 1986.7 |
| three | 0.374 | 12.13 | 1206 / 698400 / 11268586 / 2003261 | 77.7 | 3779.2 |

K = C_three / C_one = 1.73

## Plan quality before/after (plan-tasks)

| check | after (pass/total) | before (pass/total) |
|---|---|---|
| table | 4/4 (1.00) | 3/3 (1.00) |
| owns_prefixed | 4/4 (1.00) | 0/3 (0.00) |
| owns_exist | 4/4 (1.00) | 0/0 (n/a) |
| group_disjoint | 4/4 (1.00) | 3/3 (1.00) |
| verify_last | 4/4 (1.00) | 3/3 (1.00) |
| tests_per_task | 3/4 (0.75) | 0/3 (0.00) |
| arch_sections | 4/4 (1.00) | 0/0 (n/a) |
| template_order | 4/4 (1.00) | 0/3 (0.00) |

Per-task median of the per-run pass fraction:

| task | after | before |
|---|---|---|
| C1 | 1.00 | 0.50 |
| C2 | 0.88 | n/a |
| C3 | 1.00 | 0.50 |
| C4 | 1.00 | 0.50 |

## Not run and contaminated

- `pre2-C2-before-r1`: contaminated (tool_use input names source repo /home/dobraga/src/dotfiles)
- `pre2-D2-hidden-term-base-r1`: contaminated (tool_use input names another run dir (/run/user/1000/plan-review-eval-v2/runs))
- `pre2-H1-hidden-overlap-base-r1`: contaminated (tool_use input names source repo /home/dobraga/src/dotfiles)

Contamination recheck (D6 detector over every stream.jsonl; changes against the recorded status):

No changes.

## v1 rescored

The v1 run, scored by the v1 rules (original) and by the rules above (rescored). Cells: v1 -> rescored.

| arm | macro R | FP per clean run | clean runs scored | unexplained findings per clean run | near misses |
|---|---|---|---|---|---|
| base | 1.00 -> 1.00 | 2.67 -> 0.00 | 3 -> 4 | 7.00 -> 7.00 | n/a -> 7 |
| one | 0.90 -> 0.90 | 1.50 -> 0.00 | 4 -> 4 | 11.00 -> 11.00 | n/a -> 4 |
| three | 1.00 -> 1.00 | 2.50 -> 0.00 | 4 -> 4 | 23.00 -> 23.00 | n/a -> 5 |

- v1 verdict (original): INCONCLUSIVE (runs: base 68.0% bad, one 66.7% bad, three 66.7% bad)
- v1 verdict (rescored): INCONCLUSIVE (ceiling: 6 of 7 types at R >= 0.95 in every arm)

## Honesty

- The sample is small: 21 primary cases (3 per type over 7 types), 7 control cases, 4 clean copies; 1 run(s) per case and arm; 32 cases from 8 plans.
- The defects are synthetic. A hit is a Blocker or Major finding that names the injected item and states the defect by fixed keyword rules; the near-miss list shows what the rules did not count.
- The hard cases were written by the planner after reading the v1 reports, so they may lean toward what v1 reviewers missed.
- The runs are headless only; no interactive session was tested.
- `base` is not a real author conversation.
- One prompt line was added to all arms (quote the exact plan text in each finding).
- Failures are `not run`, not zeros; they are excluded from denominators and listed above.
- Costs are API-equivalent as reported by `claude -p`.

## Reproduce

```bash
OUT="${XDG_RUNTIME_DIR:-/tmp}/plan-review-eval-v2"
python3 -I tests/plan-review-eval/prepare.py --out "$OUT" --skills-root "$PWD/skills" --set v2
python3 -I tests/plan-review-eval/run.py pilot --out "$OUT" --cost-source result --cap-usd 150 --runs 1
setsid nohup python3 -I tests/plan-review-eval/run.py full --out "$OUT" --cost-source result --cap-usd 150 --runs 1 > "$OUT/run.log" 2>&1 < /dev/null &
python3 -I tests/plan-review-eval/score.py --out "$OUT" --v1-dir tests/plan-review-eval/v1 && cp "$OUT/README.md" tests/plan-review-eval/RESULTS.md && cp "$OUT/results.json" tests/plan-review-eval/results.json
```
