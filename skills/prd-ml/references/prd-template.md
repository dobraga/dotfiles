# PRD Template & Checklist

Generate the PRD with the sections below. Omit sections clearly not applicable to the project type.

## PRD Structure

### 1. Introduction / Overview

Brief description of the project, the problem it solves, and its place in the broader ML system or product.

### 2. Goals

Specific, measurable objectives:
- Quantitative metric targets (precision, recall, F1, RMSE, etc.)
- Business KPIs impacted
- Dataset size / coverage targets
- Latency / throughput requirements (if deployment)

### 3. Background & Context

- Why does this exist? What does a manual or rule-based approach look like today?
- Prior work or related experiments
- Relevant constraints (regulatory, privacy, latency)

### 4. Data Requirements

- **Sources**: Where does the data come from?
- **Schema**: Key fields, types, expected distributions
- **Volume**: Row counts, time range, expected growth
- **Quality**: Known issues, missing values, label noise
- **Splits**: Train / validation / test strategy (temporal, stratified, etc.)
- **Ground Truth**: How labels are defined and obtained
- **PII / Compliance**: Any data sensitivity constraints

### 5. Model / Algorithm Requirements (if applicable)

- Task type and output format
- Baseline to beat (rule-based, heuristic, or prior model)
- Model family considerations (interpretability, latency, size constraints)
- Feature engineering expectations
- Known hard cases or edge cases to handle

### 6. Evaluation Framework

For each metric:
- **Name**: e.g., Macro F1, Precision@K, RMSE
- **Threshold**: What constitutes "good enough"?
- **Slice Analysis**: Subgroups needing separate evaluation (by category, time period, data source)
- **Human Evaluation**: If automated metrics are insufficient

```markdown
| Metric        | Threshold | Priority |
|---------------|-----------|----------|
| Macro F1      | ≥ 0.80    | Must-have |
| Precision     | ≥ 0.85    | Must-have |
| Recall        | ≥ 0.75    | Nice-to-have |
| Latency P99   | ≤ 200 ms  | Must-have (if serving) |
```

### 7. User Stories

Scope stories to relevant ML lifecycle stages (data acquisition, validation, feature engineering, training, evaluation, packaging, serving, monitoring, retraining). Each story must be implementable independently.

```markdown
### US-001: [Title]
**Description:** As a [data scientist / ML engineer / analyst], I want [action] so that [outcome].

**Acceptance Criteria:**
- [ ] Specific verifiable criterion
- [ ] Metric threshold met on validation set
- [ ] Reproducible: running the same script twice gives same result (fixed seeds)
- [ ] Artifacts saved to expected location
- [ ] Tests pass / lint passes
```

Key ML acceptance criteria: reproducibility (fixed seeds, versioned data), artifact versioning (metadata: date, dataset version, metrics), input/output schema validation, baseline regression check, and no data leakage.

### 8. Functional Requirements

Numbered, unambiguous list:

- `FR-1`: The pipeline must accept a date range parameter and query data from [source]
- `FR-2`: Features must be computed without look-ahead (no future data leakage)
- `FR-3`: Model artifacts must be saved with metadata (timestamp, dataset hash, evaluation metrics)
- `FR-4`: Evaluation report must include per-class metrics and confusion matrix
- `FR-5`: The serving endpoint must return predictions within 200 ms at P99

### 9. Non-Goals (Out of Scope)

Explicit boundaries (e.g., no real-time retraining in v1, no A/B testing infrastructure, no SHAP explainability in v1, no multi-language support).

### 10. Technical Considerations

- **Stack**: Python version, key libraries (scikit-learn, PyTorch, Polars, etc.)
- **Infrastructure**: Where training runs (local, EC2, managed service)
- **Experiment Tracking**: MLflow, [trackio](https://github.com/gradio-app/trackio), or other
- **Artifact Storage**: Local path, S3, model registry
- **Orchestration**: Trigger mechanism (cron, Airflow, manual)
- **Dependencies**: Upstream data dependencies, downstream consumers
- **Reproducibility**: Random seed strategy, data versioning approach

### 11. MLOps Considerations (if deploying)

- **Serving pattern**: Batch vs. online
- **Model versioning & rollback**: How to roll back a bad model
- **Drift detection**: Data drift, concept drift, label drift
- **Retraining trigger**: Schedule, performance degradation, data volume threshold
- **Observability**: Logs, metrics, alerts

### 12. Experiment Tracking Plan (if research/experimentation)

- Tracked parameters (hyperparameters, data versions, feature sets)
- Logged artifacts (model, metrics, plots, confusion matrix)
- Naming convention for experiment runs
- Comparison and ranking strategy

### 13. Risks & Mitigations

| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|------------|
| Insufficient labeled data | Medium | High | Start with weak supervision / rules |
| Data leakage in features | Low | High | Temporal split + leakage unit tests |
| Model underperforms on rare classes | High | Medium | Oversample / focal loss |
| Latency SLA not met | Low | High | Profile early, consider lighter model |

### 14. Success Metrics

- Quantitative: metric thresholds on held-out test set
- Operational: pipeline runs without manual intervention for N days
- Business: KPI movement (if measurable)

### 15. Open Questions

Remaining unknowns that need resolution before or during implementation.

---

## Writing for Implementers

- Be explicit about train/val/test splits and how to construct them
- Specify what "a trained model artifact" means (file format, metadata, location)
- Clarify whether features must be recomputed at inference or can be precomputed
- Number all requirements for easy reference
- Include concrete metric thresholds, not vague goals like "improve accuracy"

---

## Checklist

Before saving:

- [ ] Asked clarifying questions with lettered options
- [ ] Identified project type (experiment / model / pipeline / MLOps)
- [ ] Incorporated user's answers
- [ ] Data requirements section is concrete (source, volume, split strategy)
- [ ] Evaluation framework has numeric thresholds
- [ ] User stories cover relevant lifecycle stages
- [ ] Reproducibility requirements are explicit
- [ ] Risks table populated
- [ ] Non-goals section defines clear boundaries
- [ ] Saved to `docs/prd/[feature-name]/prd.md`
- [ ] Saved to `docs/prd/[feature-name]/tasks.md`
