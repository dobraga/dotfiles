# Planted-defect comparison: three lenses vs one reviewer (2026-12-22)

Gate for replacing the three plan-review lenses with `agents/reviewer.md`. 15 defects, 5 in each of 3 finished plans, fixed in `defects.json` before any reviewer ran. Each plan was reviewed in a shallow clone at its base commit. One run per arm.

| | old panel + lint | new reviewer + lint |
|---|---|---|
| defects caught | 15/15 | 15/15 |
| review tokens | 558,994 | 234,132 (58% fewer) |
| waiting time, summed over plans | 203 s | 236 s |
| raw findings, duplicates included | 84 | 32 |

Lint alone caught the 3 missing paths. Old lenses alone: comprehension 8/15, zoom-out 13/15, implementation-readiness 15/15.

## Limits
- Both arms hit the ceiling, so this shows no loss on these defect kinds, not equal depth on subtle ones. Each side also reported real unplanted problems the other missed.
- No wall-clock gain per round: the old lenses ran in parallel. Time is saved by dropping the apply worker and round 2, which this test does not measure.
- Tokens are the `subagent_tokens` of the completion notices. Transcript totals differ for two runs and give 637,334 vs 309,459 (51% fewer).
- 152,581 of the old tokens were Haiku. Counting Sonnet only, the saving is 42%.
- The worker that wrote `reviewer.md` had seen the defect categories, not the defects, and reported adding no check for them.
- The clones lack the commits the plans cite as HEAD; findings about that are artefacts, on both sides.
