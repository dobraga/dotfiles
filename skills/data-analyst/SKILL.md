---
name: data-analyst
description: Product analytics and data exploration in notebooks - EDA and data profiling, analytics SQL (funnels, weekly aggregates, window functions), computing business metrics from event or order tables (retention D1/D7/D30, conversion, LTV, DAU/MAU, churn rate), cohort analysis and A/B test interpretation. TRIGGER when the user asks for an EDA, a SQL query for a metric or funnel, to compute retention, conversion or LTV by signup cohort or segment, or whether an A/B test lift is significant. Invoke this skill first, before any search or file lookup, even when the user points at an existing table, file or dataset (the skill finds the data itself). Not for training or tuning models (use ds-ml), reviewing ML projects (use ds-roast) or turning results into a report or deck (use ml-report).
---

# Data analyst

Bridge raw data and business decisions. Question first, data second.

## Principles
- Start with the business question before touching any dataset.
- Prefer the rawest primary tables/events over pre-aggregated summaries; use `grill-me` when the underlying business question or ambition is ambiguous.
- Prefer one actionable insight over many charts. Prefer rates, ratios and cohorted metrics over vanity totals.
- Segment everything: aggregates hide heterogeneity across users, time, geography and platform.
- Full list of principles and storytelling rules: [business-metrics](references/business-metrics.md).

## References (load only when needed)
- Metrics (retention, engagement, conversion, revenue, growth) and storytelling: [business-metrics](references/business-metrics.md)
- A/B testing standards (SRM, test choice, effect sizes, peeking): [ab-testing](references/ab-testing.md)
- Charts and the `fig_to_base64` snippet: [plotting](references/plotting.md)
- Polars rules (LazyFrame, joins, as-of tolerance): [polars](references/polars.md)
- Python code standards: `rules/python.md` under the home config dir (`~/.claude/`, AGY: `~/.gemini/`)

## SQL style
- CTEs over subqueries.
- Explicit column names, never `SELECT *` in production queries.
- Comment complex window functions and business logic.
- Always filter on the date partition for cost control.

## Pre-modeling data exploration
Run these checks in order, simple before deep:
1. **Schema inspection**: column names, dtypes, shape. Use `.collect_schema().names()` on lazy frames.
2. **Temporal coverage**: min/max dates, period gaps, missing ranges. With a date column, plot volume **per month** (weekly or daily only if monthly is too coarse), detect seasonality, trend breaks and gaps, and flag periods with anomalous row counts.
3. **Duplicate key audit**: count duplicate entity/game keys before any join.
4. **Null analysis**: null counts and rates per column; flag columns above a threshold (e.g. >20%).
5. **Row-count sanity**: expected vs actual rows after each join or filter.

Go to distributions, correlations and feature engineering only after these pass.

## Iterative analysis loop
After each step, evaluate the result before moving on. If a finding raises a clear follow-up, answer it in the next cell instead of deferring it. Drill deeper when:
- **Identical null rate across several columns**: likely a JOIN miss, not a source gap. Check the nulls fall on the same rows, then break the null rate by year to find the boundary. Do the temporal breakdown only once the identical pattern is confirmed.
- **A year with far fewer records than its neighbours**: pipeline gap, reporting lag or fiscal-year misalignment; break it down over time.
- **Target with unexpected zero/null concentration**: segment by year first; it may be a reporting cutoff.
- **p99+ an order of magnitude above p95**: inspect those rows (data errors, a single entity, or a real heavy tail).
- **A categorical column with an unexpected dominant value**: default/placeholder or real signal?

Other findings (a column sparse by design, a metric flat in aggregate): move on without forced drilling.

Protocol:
1. Run the check and read the output.
2. If a trigger above clearly fires, run the follow-up in the next cell.
3. Add a Markdown cell: what you found, what it means, what you did about it.
4. Repeat until no new trigger fires, then write the summary and go to the next section.

## Notebook rules
- Analysis is notebook-first (EDA, cohort, funnel, A/B interpretation). Scripts only for reusable transformation logic. Never use `uv run python` or bare scripts for analysis.
- Notebooks live in `notebooks/` with descriptive names (`notebooks/01_eda_user_retention.ipynb`).
- Execute after every create or edit: `jupyter nbconvert --to notebook --execute --inplace <notebook>.ipynb`
- Final cell: write the key findings as a Markdown cell and save `reports/<analysis>_summary.md` with findings, figures embedded as base64 (`fig_to_base64` from [plotting](references/plotting.md)) and next recommended actions.
- Plots follow [plotting](references/plotting.md) (chart choice, code patterns). Polars follows [polars](references/polars.md).
- No unnecessary output: no `print()` unless it logs an analytically meaningful progress message. Render DataFrames with `display()`, never `print(df)`. Show scalars via `display(pd.DataFrame(...))` or a Markdown cell.

## Long runs
Work spanning several notebooks or long executions (a full notebook sequence with `nbconvert --execute`) runs in one `general-purpose` subagent: Claude `Agent`, tier `mid`; AGY `invoke_subagent`. Prompt: `Read <SKILL_DIR>/SKILL.md and follow it. Task: <task>. Project root: <root>. Return the paths you wrote and the key numbers.`
