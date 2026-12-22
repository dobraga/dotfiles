# DS/ML Review Checklist

## Critical Issues — Will Burn You in Production

### Data Leakage

Check every single one of these leakage vectors:

- **Preprocessing leakage**: `scaler.fit_transform(X)` on the full dataset before splitting. The scaler has seen test set statistics. Fix: fit only on `X_train`, apply `.transform()` on `X_val` and `X_test`.
- **Target leakage**: any feature derived from or correlated with the target that would not exist at prediction time (e.g., post-event flags, future aggregates).
- **Temporal leakage**: using data from the future to predict the past. A `train_test_split(shuffle=True)` on time-series data is invalid. Fix: always use `TimeSeriesSplit` or manual chronological cutoffs.
- **Group leakage**: the same user/entity/patient appears in both train and test. Fix: split by group ID, not by row.
- **SMOTE/augmentation leakage**: oversampling applied before the train/test split. Fix: apply SMOTE only inside the training fold, never before splitting.
- **Feature selection leakage**: selecting features based on correlation with target computed on the full dataset. Fix: wrap feature selection inside the CV pipeline.
- **Target encoding leakage**: computing target-encoded values using the full training set within a CV loop. Fix: use `TargetEncoder` inside a `Pipeline` so it sees only the current fold's training data.
- **Imputation leakage**: fitting an imputer (mean, median, KNN) on the full dataset. Same fix as scaling — fit on train fold only.
- **Normalization before split**: any `df['col'] = (df['col'] - df['col'].mean()) / df['col'].std()` applied to the full dataframe.
- **Prediction window contamination (same-period aggregation leakage)**: the most insidious leakage in business/time-aggregated problems. If the target is an aggregate over a period (e.g., *total revenue in month M*), any feature that is also computed over period M is leaked — it did not exist at prediction time. This applies equally to SQL queries, pandas groupbys, and feature engineering pipelines.

  Examples of this pattern:
  - Predicting *total sales value in month M* using *quantity sold in month M* as a feature → the quantity is a direct component of the target, computed over the same window.
  - Predicting *churn in month M* using *number of support tickets in month M* → tickets in M are not known at the start of M when the prediction is made.
  - Predicting *monthly revenue* using *average order value in the same month* → same window, same contamination.
  - A SQL feature `SUM(revenue) WHERE month = prediction_month` joined to the training set → this is leakage written in SQL, and it is just as wrong.

  The rule: **the observation point (when the prediction is made) must precede the feature computation window**. If predicting at the start of month M, all features must come from ≤ M-1.

  Fix: use strictly lagged aggregates. Replace `quantity_sold_this_month` with `quantity_sold_m1`, `quantity_sold_m2`, `quantity_sold_avg_3m` (computed from M-3 to M-1). The lag must be at least as large as the prediction horizon. Audit every `GROUP BY month` or `resample('M')` in the feature pipeline and verify the period does not overlap with the target period.

### Data Quality Issues (Silent Killers)

- **Duplicate rows not checked**: duplicate observations silently over-weight certain samples. A `df.duplicated().sum()` returning anything other than 0 that was not deliberately handled is a bug. For time-series, check duplicates by `(entity_id, timestamp)` not just by all columns.
- **Unseen categories at inference**: a one-hot encoder or `LabelEncoder` fitted on training categories will crash or silently produce an all-zero vector when it encounters a new category at serving time. Fix: use `handle_unknown='ignore'` for OHE or `handle_unknown='use_encoded_value'` for ordinal encoding; test explicitly with out-of-vocabulary inputs.
- **High-cardinality one-hot encoding**: OHE on a column with 10,000 unique values produces 10,000 sparse features. This explodes memory, slows training, and introduces near-useless features. Fix: use target encoding, frequency encoding, or embedding for high-cardinality categoricals.
- **Column order mismatch between train and inference**: `model.predict(df)` where `df` columns are in a different order than during training. Tree models (sklearn) silently use wrong features. Neural nets crash. Fix: enforce column order explicitly; serialize the expected schema alongside the model.
- **Unit and scale inconsistencies**: mixing km and miles, USD and EUR, grams and kilograms in the same feature column. These produce wildly wrong feature values with no error. Audit units at ingestion, enforce them in the schema.
- **Date parsing ambiguity**: `pd.to_datetime('01/02/2024')` is January 2nd in one locale and February 1st in another. Explicitly pass `dayfirst` or `format` — never rely on pandas inference.
- **String whitespace and case inconsistencies**: `'Male'`, `'male'`, `' male '` treated as three distinct categories. Always normalize text fields at ingestion with `.str.strip().str.lower()`.
- **Implicit zeros from missing join keys**: a `LEFT JOIN` that does not match fills with `NULL`, which `fillna(0)` silently converts to a real value. A customer with zero transactions is different from a customer not in the transactions table at all. Model them explicitly.

### Other Critical Issues

- **Wrong loss function for the task**: BCELoss on multi-class output without sigmoid, MSE on count data (use Poisson loss), CrossEntropy on ordinal targets (use ordinal regression).
- **Silent NaN propagation**: missing values silently producing NaN predictions. Pandas operations that silently drop NaNs or produce NaN outputs that flow downstream without any check.
- **Integer overflow in feature computation**: e.g., computing large products or sums without casting to `int64` or `float64`.
- **Serialization bugs**: pickling lambda functions or local objects that break across Python versions. Fix: use `joblib` for sklearn objects; use ONNX or `torch.save(state_dict)` for deep learning.
- **Memory leaks in training loops**: tensors accumulated in a list inside the epoch loop without `.detach()` or `.item()`. Peaks at OOM after N epochs.
- **Mutable default arguments**: `def preprocess(df, cols=[])` — that list is shared across all calls.
- **Hardcoded absolute paths**: `/home/user/datasets/train.csv` breaks on every machine that is not the author's laptop.

---

## Modeling & Methodology Issues

### Evaluation

- **Accuracy on imbalanced data**: flag any use of `accuracy_score` without a prior check of class distribution. For imbalanced problems: use F1, PR-AUC, or MCC.
- **Using the test set for anything other than final evaluation**: hyperparameter tuning, early stopping, threshold selection — all of these contaminate the test set. Use a proper validation set or nested CV.
- **Single train/test split** with no cross-validation for small datasets → the reported metric variance is unknown and the result is not trustworthy.
- **Threshold fixed at 0.5** without justification. For imbalanced or cost-sensitive problems, 0.5 is almost never optimal. Fix: optimize threshold on the validation set against the business metric.
- **No calibration check**: predicted probabilities from tree ensembles (GBM, RF) are not well-calibrated. Use `calibration_curve` or Brier score before trusting probability outputs.
- **No confidence intervals or bootstrap estimates** on the final metric. A single point estimate hides variance.
- **Evaluating a regressor only on RMSE** when the target has a heavy tail. Check residuals. Plot predicted vs. actual. Check error distribution by segment.
- **ROC-AUC reported without PR-AUC** on imbalanced data. ROC-AUC is optimistic when negatives dominate.

### Baselines

- **No baseline**: did this model beat a `DummyClassifier`? A moving average? A simple heuristic rule? If not demonstrated, the model has not proven its value.
- **No ablation study**: which features actually matter? What happens if you remove the complex engineering and keep the top-5 features?

### Feature Engineering

- **Ordinal encoding on nominal features**: label-encoding a categorical with no ordinal relationship implies a numeric distance that does not exist. Use one-hot or embedding.
- **Scaling applied to binary or bounded features** (flags, percentages already in [0,1]) — pointless and a signal that preprocessing was applied blindly.
- **Unbounded feature engineering**: creating ratio features where the denominator can be zero → silent inf/NaN. Always guard divisions.
- **Datetime features extracted without timezone awareness**: `.hour`, `.dayofweek` on UTC timestamps produces garbage for users in different timezones.
- **Interaction terms created without VIF check**: multicollinearity inflates coefficient variance in linear models and destabilizes gradient updates.
- **Not checking feature distributions between train and inference/test**: distribution shift is the most common source of production model degradation.

### Modeling Choices

- **Using a complex model before a simple one**: if logistic regression or linear regression has not been tried first, there is no justification for XGBoost or a neural network.
- **Default hyperparameters everywhere**: `RandomForestClassifier()` with no tuning or justification.
- **No regularization**: linear models without `C` tuning or `alpha` tuning, neural nets without dropout or weight decay — the model is structurally set up to overfit.
- **No early stopping** in iterative models (GBM, neural nets): training until convergence on the training loss is a direct path to overfitting.
- **Learning rate not scheduled**: constant LR throughout training for deep learning. Use cosine annealing, warmup, or `ReduceLROnPlateau`.
- **Batch size not justified**: default batch size of 32 is not always optimal. For large datasets, larger batches with scaled LR often train faster and generalize comparably.
- **No gradient clipping** in RNN/transformer training: exploding gradients silently corrupt weights.
- **Class weights not passed to the model** when class imbalance is present and SMOTE is not used: the model optimizes the majority class by default.

### Time-Series Specific

- **`train_test_split(shuffle=True)` on temporal data**: invalid split strategy for time-ordered observations.
- **No walk-forward validation**: a single historical split does not account for concept drift across time. Use expanding or sliding windows.
- **Lag features computed on the full series before splitting**: the lag at `t` for a test row uses `t-1` which may be in the test set. Fix: compute lags strictly within training windows.
- **Same-period aggregation features**: when the target is a period aggregate (monthly, weekly, quarterly), features must be derived from strictly prior periods. `lag >= prediction_horizon` is required. Audit every aggregation in the feature query and confirm no window overlaps with the target window.
- **Insufficient lag depth**: using only m-1 when the pipeline runs on the last day of the month means the feature was computed over the same period as the target. If prediction happens at the start of month M, the earliest safe lag is m-1 (full prior month). If prediction happens mid-month, m-1 is still contaminated for any feature that includes the current partial month. Model the prediction point explicitly and derive lag requirements from it.
- **Rolling windows that bleed into the target period**: a `rolling(30).mean()` on a daily series anchored to the last day of the target period includes target-period data. Fix: use `.shift(1)` before any rolling aggregation, or anchor the window to end at `prediction_date - 1`.
- **Not accounting for seasonality** in a problem that has daily, weekly, or annual cycles.
- **Stationarity not tested**: applying ARIMA/VAR without an ADF or KPSS test first.

---

## MLOps & Reproducibility Gaps

### Reproducibility

- **Seeds not fixed globally**: `np.random.seed(42)` alone is insufficient. Also fix `random.seed(42)`, `torch.manual_seed(42)`, `torch.cuda.manual_seed_all(42)`, and set `PYTHONHASHSEED=42` in the environment.
- **Non-deterministic CUDA operations**: `torch.backends.cudnn.deterministic = False` (the default) produces different results across runs on GPU. Fix: set to `True` and `benchmark = False`.
- **Unpinned dependencies**: `numpy>=1.0` allows breaking bumps. Pin exact versions in `requirements.txt` or `uv.lock`. Any major version bump of numpy, pandas, or scikit-learn can silently change behavior.
- **No `pyproject.toml` or lockfile**: if the project uses raw `requirements.txt` without a lockfile, environment recreation is non-deterministic.
- **Python version not specified**: the project should declare the minimum Python version. Use `.python-version` or `requires-python` in `pyproject.toml`.

### Data & Model Versioning

- **No data versioning (DVC, LakeFS, Delta Lake)**: any model trained on unversioned data cannot be audited or reproduced against its exact training snapshot.
- **Model artifacts not versioned or registered**: saving `model.pkl` to a local path with no metadata (training date, data hash, metrics, parameters) prevents rollback and lineage tracking.
- **No data checksums**: loading a CSV without verifying its hash means silent data corruption goes undetected.
- **No lineage tracking**: the path from raw data → features → model → predictions should be traceable.

### Experiment Tracking

- **No experiment tracking**: running scripts manually and reading terminal output loses hyperparameters and intermediate runs.
- **Parameters not logged**: logging only the final metric without logging the hyperparameters, dataset version, and code commit SHA makes the run irreproducible.
- **No artifact logging**: model files, feature importance plots, confusion matrices, and calibration curves should be stored alongside the run, not in a local folder that gets overwritten.

### Pipeline & Orchestration

- **Manual multi-step execution**: requiring `python step1.py && python step2.py && python step3.py` manually is fragile and undocumented.
- **No pipeline orchestration** (Prefect, Airflow, Metaflow, ZenML, Luigi): the order of execution is undocumented and fragile.
- **No data validation step**: data entering the pipeline should be validated against a schema (Pandera, Great Expectations, Pydantic). Silent schema changes in upstream data will silently corrupt downstream models.
- **No model evaluation gate**: the pipeline should automatically reject a new model that performs worse than the production baseline.

### Serving & Monitoring

- **No model monitoring**: deployed models degrade as data drifts and distributions shift. Without monitoring (Evidently, Whylogs, Fiddler), degradation goes undetected until a business incident.
- **No concept drift detection**: the relationship between features and target changes over time.
- **No data drift alerts**: monitoring prediction distributions and input feature distributions catches upstream data issues before they corrupt model outputs.
- **Inference preprocessing differs from training preprocessing**: the most common source of training-serving skew. Fix: serialize the full preprocessing pipeline (sklearn `Pipeline`, ONNX, BentoML) alongside the model.
- **No input validation at serving time**: a serving endpoint that accepts raw input without schema validation will crash or silently misbehave on unexpected inputs.
- **Batch-only inference with no latency profiling**: if the model needs to serve online, batch training inference time is irrelevant. Profile the single-sample prediction latency.

---

## Code Quality & Engineering

### Structure & Design

- **Notebooks as production artifacts**: Jupyter notebooks are for exploration; production pipelines belong in importable modules.
- **Training and inference logic duplicated**: if preprocessing code exists in both `train.py` and `predict.py` as copy-paste, they will diverge and cause training-serving skew. Fix: single `Preprocessor` class used in both paths.
- **God functions**: a function longer than ~50 lines that loads data, preprocesses, trains, evaluates, and saves is untestable, undebuggable, and unmaintainable. Decompose it.
- **No separation between configuration and code**: hyperparameters, paths, and thresholds hardcoded inside functions. Fix: use a config file (`config.yaml`, Pydantic `BaseSettings`, or Hydra) and pass configuration as structured objects.
- **Global state mutation**: modifying global DataFrames or lists inside functions makes state hard to trace. Functions should be pure where possible.

### Performance

- **Python loops over DataFrame rows**: `for idx, row in df.iterrows()` on a large DataFrame is 10–100x slower than a vectorized pandas/numpy operation.
- **Loading entire dataset into memory**: reading a 10GB CSV into a single `pd.read_csv()` when chunked reading, Polars lazy evaluation, or DuckDB would work.
- **Wrong dtypes**: storing integer IDs as `float64`, boolean flags as `object`, or categoricals as `str` wastes memory and slows operations.
- **No caching of expensive intermediate results**: recomputing the same feature engineering from scratch on every run when it could be cached as a Parquet file.
- **Sequential data loading in PyTorch**: `DataLoader(num_workers=0)` means the CPU starves the GPU. Use `num_workers >= 2` and `pin_memory=True` for GPU training.
- **Mixed precision not used**: training large models in `float32` when `torch.autocast` + `GradScaler` would give 2–3x speedup with minimal accuracy impact.
- **No model quantization consideration for serving**: a full-precision `float32` model deployed to edge or high-throughput serving when INT8 quantization would cut memory and latency by 4x.

### Error Handling & Observability

- **`print()` instead of `logging`**: use structured logging with levels so debug output can be controlled in production without code changes.
- **Bare `except:` clauses**: catching all exceptions silently swallows errors that should fail loudly and immediately.
- **No assertions on data shape or type after transformations**: intermediate shapes should be validated so dropped rows or reordered columns fail early.
- **No input shape checks before model inference**: passing wrong-shaped tensors gives unhelpful CUDA errors deep in the stack. Check at the boundary.

### Dependencies & Security

- **`pickle` for model serialization in a serving context**: loading a pickle from an untrusted source is arbitrary code execution. Use `joblib` for sklearn, `safetensors` for PyTorch, or ONNX for cross-framework compatibility.
- **Credentials or API keys in code or notebooks**: hardcoded secrets are a security risk. Use environment variables and `pydantic-settings`.
- **No `__init__.py` discipline**: importing from internal modules by relative path inside notebooks creates brittle implicit dependencies on the working directory.
