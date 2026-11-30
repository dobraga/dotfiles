# plan-review eval results

Verdict: INCONCLUSIVE

- Rule 1 (INCONCLUSIVE if an arm has more than 15% of its A/B runs not run or contaminated): base 68.0%, one 66.7%, three 66.7% -> triggered
- Rule 2a (types with R_three - R_one >= 30 points, need 2 of 7): 1 (unverified-claim) -> fail
- Rule 2a (macro R_three - R_one >= 10 points): 9.5 -> fail
- Rule 2a/2b (FP_three <= FP_one + 0.25): FP_one 1.50, FP_three 2.50 -> fail
- Rule 2a overall: fail
- Rule 2b (K = C_three / C_one <= 1.3): K 1.61 -> fail
- Rule 2b (R_three >= R_one): R_one 0.90, R_three 1.00 -> pass
- Rule 2b overall: fail
- Rule 3 (SIMPLIFY-TO-1 otherwise): does not apply
- Sanity (max(R_one, R_three) < R_base + 10 points): R_base 1.00 -> goldfish not shown to beat a same-context review

## Setup

- Prepared (UTC, from the manifest): 2026-11-30T14:08:50Z
- Seed: 20261130
- Cost source: result; cap 300.0 USD; total cost 28.47 USD
- A/B runs: 74 ok of 75; part C runs: 8 ok of 8
- Actual models per arm: base: claude-sonnet-5-5; one: claude-sonnet-5-5; three: claude-haiku-5-5, claude-sonnet-5-5

Frozen files (sha256):

- `one-goldfish.md`: 063f92afaf63aaebf48ddfc13172f7ba36f467390de41bdf59290775750c573e
- `plan-review/SKILL.md`: d58661ac01146837f4b9b59ef2b8ecebb5570777b818e2480897641f24826c68
- `plan-review/agents/comprehension.md`: 18e0514906557cf9945e366fec5c13c3b93bd5d943947f42184f188370f28230
- `plan-review/agents/implementation-readiness.md`: 0086f81078e9c1d7e8d5d16897c28bef25b3a52c58efd5a90836804e0ebf1125
- `plan-review/agents/zoom-out.md`: a1a553a634ef98b196e0ff9e36f91134dc7e036f29b78ce97f2a072242ca2716
- `plan-tasks-after.md`: 9301c27573091c83a037167f0b72a71abea3c4df6642ec5212c4b99a5a37eb80
- `plan-tasks-before.md`: 9789379a8e1b1ecb84c11580caf088adec811819a77056036e5e9adcc1f453eb

Cases per type: clean 4, dup-utility 3, missing-path 3, missing-verify 3, open-decision 3, overlap-owns 3, undefined-term 3, unverified-claim 3 (total 25)

| id | plan | snapshot | cases |
|---|---|---|---|
| D1 | `docs/tasks/archive/2026-11-hermes-learning-loop.md` | dotfiles@bfee632c1608 | 4 |
| D2 | `docs/tasks/plan-agy-learning-loop.md` | dotfiles@b8d616225a82 | 4 |
| D3 | `docs/tasks/plan-herdr-media-controller.md` | dotfiles@6d01d0803449 | 2 |
| H1 | `docs/tasks/archive/2026-11-skills-maintenance-fixes.md` | herdr-mods@184ff47dce1f | 3 |
| H2 | `docs/tasks/archive/2026-11-skills-order-plugin-mcp-toggle.md` | herdr-mods@184ff47dce1f | 4 |
| H3 | `docs/tasks/plan-git-diff.md` | herdr-mods@877f1f39deaf | 2 |
| P1 | `docs/tasks/plan-app-audit-fixes.md` | pluggy-expenses@863d064b1bf7 | 4 |
| P2 | `docs/tasks/plan-app-audit-fixes-v3.md` | pluggy-expenses@863d064b1bf7 | 2 |

## Recall per defect type

Cells: R / rate / hit_bm rate / diagnosed rate.

| type | base | one | three |
|---|---|---|---|
| missing-path | 1.00 / 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 / 1.00 |
| undefined-term | 1.00 / 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 / 1.00 |
| open-decision | 1.00 / 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 / 0.67 | 1.00 / 1.00 / 1.00 / 1.00 |
| dup-utility | 1.00 / 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 / 1.00 |
| overlap-owns | 1.00 / 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 / 1.00 |
| unverified-claim | 1.00 / 1.00 / 1.00 / 0.67 | 0.33 / 0.33 / 0.33 / 0.33 | 1.00 / 1.00 / 1.00 / 1.00 |
| missing-verify | 1.00 / 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 / 1.00 |
| macro R | 1.00 | 0.90 | 1.00 |

## False positives (clean copies)

| pattern | base | one | three |
|---|---|---|---|
| FP-exists | 1 | 3 | 0 |
| FP-create | 0 | 0 | 0 |
| FP-verify | 7 | 3 | 10 |
| known-false findings per clean run (primary) | 2.67 | 1.50 | 2.50 |
| share of clean runs with a known-false finding | 1.00 | 1.00 | 0.75 |
| findings per clean run | 7.00 | 11.00 | 23.00 |
| known-false findings per run, all runs (secondary) | 2.12 | 2.24 | 2.76 |

## Cost and time

| arm | median cost USD | total cost USD | tokens (input / output / cache read / cache creation) | median wall s | total wall s |
|---|---|---|---|---|---|
| base | 0.181 | 4.38 | 342 / 144632 / 5544979 / 594567 | 42.0 | 1057.0 |
| one | 0.224 | 5.41 | 478 / 243018 / 4743129 / 764594 | 64.6 | 1570.6 |
| three | 0.359 | 9.15 | 896 / 534941 / 8036938 / 1521510 | 76.8 | 2023.1 |

K = C_three / C_one = 1.61

## Plan quality before/after (plan-tasks)

| check | after (pass/total) | before (pass/total) |
|---|---|---|
| table | 4/4 (1.00) | 4/4 (1.00) |
| owns_prefixed | 4/4 (1.00) | 0/4 (0.00) |
| owns_exist | 3/4 (0.75) | 0/0 (n/a) |
| group_disjoint | 4/4 (1.00) | 4/4 (1.00) |
| verify_last | 4/4 (1.00) | 4/4 (1.00) |
| tests_per_task | 4/4 (1.00) | 0/4 (0.00) |
| arch_sections | 4/4 (1.00) | 0/0 (n/a) |
| template_order | 4/4 (1.00) | 0/4 (0.00) |

Per-task median of the per-run pass fraction:

| task | after | before |
|---|---|---|
| C1 | 1.00 | 0.50 |
| C2 | 0.88 | 0.50 |
| C3 | 1.00 | 0.50 |
| C4 | 1.00 | 0.50 |

## Not run and contaminated

- `pre-P1-clean-base-r1`: contaminated (tool_use input names another run dir (pre-P1-clean-base-r1;))

## Honesty

- The sample is small: 3 cases per type, 3 runs each; 25 cases from 8 plans.
- The defects are synthetic, and a hit means the review touches the injected item, not that it diagnosed it correctly.
- The runs are headless only; no interactive session was tested.
- `base` is not a real author conversation.
- One prompt line was added to all arms (quote the exact plan text in each finding).
- Failures are `not run`, not zeros; they are excluded from denominators and listed above.
- Costs are API-equivalent as reported by `claude -p`.

## Reproduce

```bash
OUT="${XDG_RUNTIME_DIR:-/tmp}/plan-review-eval"
python3 -I tests/plan-review-eval/prepare.py --out "$OUT" --skills-root "$PWD/skills"
python3 -I tests/plan-review-eval/run.py pilot --out "$OUT" --cost-source <result|stream>
setsid nohup python3 -I tests/plan-review-eval/run.py full --out "$OUT" --cost-source <result|stream> > "$OUT/run.log" 2>&1 < /dev/null &
python3 -I tests/plan-review-eval/score.py --out "$OUT" && cp "$OUT/README.md" tests/plan-review-eval/RESULTS.md && cp "$OUT/results.json" tests/plan-review-eval/results.json
```
