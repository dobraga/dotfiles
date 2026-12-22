# DS/ML Review Report Template

## Reference Checklist

After the findings, provide a compact checklist of what a production-grade version of this project would have. Mark each item as ✅ present, ❌ absent, or ⚠️ partially present:

```
Data Pipeline
  ❌ Preprocessing fitted only on training folds
  ❌ Data versioned (DVC / Delta Lake / LakeFS)
  ❌ Schema validated at ingestion (Pandera / Great Expectations)
  ❌ Reproducible data splits (fixed seed + stratification where appropriate)
  ❌ No temporal leakage (check time-series splits)
  ❌ All aggregated features use periods strictly prior to the prediction point (lag >= prediction horizon)
  ❌ Rolling/window features shifted to exclude target period data

Modeling
  ❌ Baseline model defined and beaten
  ❌ Cross-validation with proper fold strategy
  ❌ Metrics appropriate for problem type
  ❌ Hyperparameters tuned on validation set only
  ❌ Model calibration checked (for probabilistic outputs)
  ❌ Uncertainty quantification (confidence intervals on metrics)

MLOps
  ❌ Experiment tracking with parameters + metrics + artifacts
  ❌ Random seeds fixed globally
  ❌ Dependencies fully pinned (lockfile present)
  ❌ Model artifacts versioned and registered
  ❌ Pipeline orchestrated (not manually executed)
  ❌ Model evaluation gate before promotion

Serving & Monitoring
  ❌ Training and inference use the same serialized preprocessing pipeline
  ❌ Input schema validated at serving time
  ❌ Data drift and concept drift monitoring
  ❌ Prediction distribution monitoring

Code Quality
  ❌ No preprocessing logic duplicated between train and inference
  ❌ No row-wise loops on DataFrames
  ❌ Correct dtypes throughout
  ❌ Logging instead of print
  ❌ Unit tests for feature transforms
  ❌ Configuration externalized (not hardcoded)
```

---

## Prioritized Action Plan

List the top 7 changes ordered strictly by impact-to-effort ratio. Be specific about what to change, not generic about what category to improve.

```
1. [CRITICAL / LOW EFFORT]   ...
2. [CRITICAL / LOW EFFORT]   ...
3. [HIGH IMPACT / LOW EFFORT] ...
4. [HIGH IMPACT / MEDIUM EFFORT] ...
5. [HIGH IMPACT / MEDIUM EFFORT] ...
6. [MEDIUM IMPACT / LOW EFFORT] ...
7. [MEDIUM IMPACT / HIGH EFFORT] ...
```

---

## Verdict

One paragraph. Classify the project based on the evidence:

- **"Proof-of-concept masquerading as production"**: the code produces a number, but the methodology is broken and the number is not trustworthy.
- **"Prototype with a clear path to production"**: the modeling is sound but the engineering does not exist yet.
- **"Technically functional but operationally blind"**: correct methodology, no MLOps — works until it silently doesn't.
- **"Actually solid with fixable gaps"**: methodology and engineering are sound with minor, well-scoped gaps.
- **"Fundamental methodological failure"**: the reported results are not valid and the project needs to be restarted from the evaluation strategy.

State which category applies and why, citing specific findings from the review.
