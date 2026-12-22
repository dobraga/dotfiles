---
name: ds-roast
description: Deep technical review of data science, MLOps, and machine learning projects. Surfaces bugs, modeling issues, leakage, train/inference skew, calibration gaps, bad practices, and improvement opportunities.
---

# DS/ML Technical Review

Perform an evidence-backed technical review of data science, modeling, and MLOps codebases. Cite exact file paths, line numbers (or notebook cell indices), and concrete downstream consequences.

---

## 1. Reconnaissance

Explore relevant files before writing findings:
- **Structure**: map `*.ipynb`, `*.py`, `*.sql`, `pyproject.toml`, `requirements.txt`, `uv.lock`, `Makefile`, `Dockerfile`, `dvc.yaml`, `*.yaml`/`*.toml` configs, and `tests/` (note explicitly if absent).
- **Data pipeline**: trace raw source → preprocessing → feature engineering → model input across training and serving paths.
- **Modeling**: inspect model definitions, training loops, CV/split logic, hyperparameter configs, and evaluation code; verify loss/metric match the task.
- **MLOps & testing**: check experiment tracking, seed fixing, dependency pinning, artifact versioning, serving/monitoring, and transform/schema/integration tests.

---

## 2. Concrete Verification Instruments

Run programmatic, read-only checks whenever code, SQL, data, or model artifacts are accessible rather than relying on visual inspection alone:

1. **Leakage & lag overlap**: trace every SQL `GROUP BY`/window and pandas/polars `groupby`/`resample`/`rolling`/`shift` against the prediction timestamp and target horizon. Where data or SQL is accessible, run a read-only check verifying `max(feature_ts) < prediction_ts <= target_ts` and confirm lags are at least as large as the prediction horizon.
2. **Train-vs-inference skew**: diff preprocessing and feature transforms between training and serving paths, or verify that a single serialized pipeline artifact (e.g., sklearn `Pipeline`, ONNX, BentoML) is used in both.
3. **Held-out metric & calibration**: verify reported metrics come from an untouched held-out or temporal split, compare against a simple baseline (`DummyClassifier`, moving average, or heuristic), and verify probability calibration (`calibration_curve`, Brier score, or ECE) for probabilistic outputs—or cite its absence at `file:line`.
4. **Reproducibility & tests**: inspect lockfiles (`uv.lock`, pinned `requirements.txt`), global seed configuration, and existing transform/pipeline tests directly in repo files; run existing read-only test/lint checks if available.

---

## 3. Findings Format

Deliver findings grouped by severity (`Critical`, `Modeling & Methodology`, `MLOps & Reproducibility`, `Code Quality & Engineering`). Every cited issue **must** include:
- **Location**: `file:line` (or notebook cell index).
- **Problem**: exact technical defect backed by observed code or check output.
- **Consequence**: concrete downstream failure (e.g., inflated backtest metric, silent serving skew, OOM, runtime crash).
- **Fix**: specific, actionable code-level change or pattern.

---

## 4. Reporting Flow

Follow this sequence in the final review:
1. **Reconnaissance**: brief summary of inspected files, entrypoints, and accessible data/artifacts.
2. **Instruments**: exact checks executed (or skipped due to inaccessible data/artifacts) and their observed results.
3. **Findings**: severity-ordered issues using the required four-field format.
4. **Checklist, Action Plan & Verdict**: production-readiness checklist, top-7 impact/effort action plan, and one-paragraph evidence-based verdict.

---

## References (load only when needed)

- [references/review-checklist.md](references/review-checklist.md) — detailed anti-pattern checklists for data leakage, data quality, modeling, time-series, MLOps, and code quality.
- [references/report-template.md](references/report-template.md) — production-readiness reference checklist, 7-item prioritized action plan format, and verdict categories.
