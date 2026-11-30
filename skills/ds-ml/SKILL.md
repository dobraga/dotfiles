---
name: ds-ml
description: Data science and ML modeling workflow: baseline classifiers and regressors, feature engineering (sklearn Pipeline + feature-engine), model selection, Optuna tuning, cross-validation strategy (TimeSeriesSplit, time-based or month-boundary splits for entity by date data), evaluation; notebooks first, then train.py. TRIGGER when the user asks to build, train, baseline, tune or evaluate a model or classifier, add preprocessing, encoders or features to an sklearn pipeline, or set up cross-validation, time-based CV or train/test splits for modeling. Invoke this skill first, before any search or file lookup, even when the user points at an existing pipeline, model or dataset (the skill finds the code itself). Not for EDA or data profiling (use data-analyst), reviews (use ds-roast), PRDs (use prd-ml) or serving and deployment (use mlops).
requires: [data-analyst]
---

# Data Science and ML modeling

Shared guides: `~/.claude/rules/python.md` for scripts (AGY: `~/.gemini/rules/python.md`). Plotting and Polars: [plotting](../data-analyst/references/plotting.md), [polars](../data-analyst/references/polars.md).

Covers training pipelines with proper train/val/test splits, feature engineering with leakage prevention as a first-class concern, model selection, tuning, evaluation, statistical analysis, and experiment tracking.

## Artifact decision guide

| Task | Artifact |
|------|----------|
| EDA, profiling, schema checks, null/duplicate audits | Use the **data-analyst** skill first |
| Baseline model exploration | Notebook `notebooks/02_baseline.ipynb` |
| Feature layers | Notebook `notebooks/03_feature_engineering.ipynb` |
| Model iteration, hyperparameter search, comparison | Notebook `notebooks/04_model_iteration.ipynb` |
| Evaluation deep-dive (confusion matrix, calibration, SHAP) | Notebook `notebooks/05_evaluation.ipynb` |
| Final preprocessing + model (proven in a notebook) | Script `src/.../train.py`, `src/.../features.py` |

All data exploration before modeling belongs to the data-analyst skill. Start modeling only once data quality is confirmed.

## Standard notebook sequence

Create in this order, one per phase:

| Notebook | Purpose |
|----------|---------|
| `02_baseline.ipynb` | Simple model (logistic regression / mean predictor) on **raw features**, minimal preprocessing; sets the performance floor |
| `03_feature_engineering.ipynb` | Add complexity one layer at a time; record the metric at each step; keep only layers that improve it; leakage audit |
| `04_model_iteration.ipynb` | Model comparison, Optuna hyperparameter search |
| `05_evaluation.ipynb` | Confusion matrix, calibration, SHAP, error analysis |

Start with `02_baseline.ipynb`. Do not create the next notebook until the current one is fully executed and its summary saved to `reports/`.

If a date column exists, follow [temporal-split](references/temporal-split.md) and include a temporal coverage plot in `02_baseline.ipynb`.

## Notebook first, script last

- Every experiment (baseline, iteration, search, evaluation) lives in a notebook first. A script is a clean extraction of the proven, final logic, never the place to iterate.
- `train.py` and `features.py` hold only the winner's preprocessing and training code: no experiment loops, comparisons or exploration.
- Never run experiments with `uv run python` or bare `python` scripts.
- Always execute notebooks after creating or editing them:
  ```bash
  jupyter nbconvert --to notebook --execute --inplace <notebook>.ipynb
  ```

## Notebook standards

- First cell: imports + `logging.basicConfig(level=logging.INFO)`.
- Markdown cells as section headers (`## Data`, `## Features`, `## Model`, `## Results`).
- Metrics as a `pd.DataFrame` via `display()`, not raw dicts. No `print()` except progress messages with analytical meaning; never `print(df)`. Scalars go through `display(pd.DataFrame(...))` or a Markdown cell.
- Plots: chart selection, code patterns and saving conventions in [plotting](../data-analyst/references/plotting.md).
- No hard-coded paths: `pathlib.Path` relative to the notebook.
- Final cell: a Markdown summary of key findings. Also save it as `reports/<analysis>_summary.md` with figures embedded as base64 (`fig_to_base64` from [plotting](../data-analyst/references/plotting.md)) and the next recommended actions.
- Names are numbered snake_case following the standard sequence.

## Preprocessing and feature engineering

Full guide: [feature-engineering](references/feature-engineering.md) (transformer catalogue, pipeline skeleton, composition rules).

**Incremental complexity:** start from raw data with minimal preprocessing. Add one layer at a time and measure the metric before continuing. Never add complexity without a measured gain; if a layer adds nothing, drop it and document why.

Complexity ladder (in order, stop when gains plateau):
1. Raw features: minimal imputation, basic encoding (ordinal or one-hot), no transforms.
2. Outlier capping + numerical transforms (Yeo-Johnson) for linear/distance models.
3. Discretisation or interaction features with a clear domain hypothesis.
4. Aggregation or datetime-derived features.
5. Advanced encoders (MeanEncoder, WoEEncoder) or tree-generated features.

**Hard rule:** never write ad-hoc Python for encoding, scaling, imputation, binning or feature creation. Use `sklearn` Pipeline + `feature-engine` transformers only.

## Modelling

Full guide: [modelling](references/modelling.md) (model selection, Optuna tuning, class imbalance, regularization, ensembling).

**`eval_set` in Pipelines:** boosting models with early stopping (XGBoost, LightGBM, CatBoost) inside an `sklearn` Pipeline need the `eval_set` preprocessed by the same transformers. Use the `EvalPreprocessedClassifier` wrapper in [eval_preprocessed_classifier.py](references/eval_preprocessed_classifier.py).

## Methodology

- **Baseline first:** a mean predictor or logistic regression on raw features is the starting point.
- **Leakage vigilance:** scrutinize every feature for temporal leakage, target leakage and contamination. If in doubt, exclude.
- **Proper evaluation:** stratified splits for classification, time-based splits for temporal data; never shuffle time series.
- **Statistical rigor:** report confidence intervals, not just point estimates; use appropriate tests.
- **Reproducibility:** set random seeds, pin library versions, log all experiment parameters.

## Evaluation checklist

Before declaring a model done:
1. Is the evaluation metric aligned with the business objective?
2. Is there any risk of data leakage in the feature pipeline?
3. Is the baseline documented and compared?
4. Are results reproducible from a fixed seed/config?
5. Is class imbalance handled appropriately?
6. Are confidence intervals or uncertainty estimates reported?
7. Is exploration code in a notebook and stable logic extracted to a script?

## Long runs

Work that spans several notebooks or long executions (the full notebook sequence with `nbconvert --execute`, an Optuna search) runs in one `general-purpose` subagent: Claude `Agent`, tier `mid`; AGY `invoke_subagent`. Prompt: `Read <SKILL_DIR>/SKILL.md and follow it. Task: <task>. Project root: <root>. Return the paths you wrote and the key numbers.`
