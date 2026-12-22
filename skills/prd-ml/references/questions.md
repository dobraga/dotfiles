# Clarifying Questions

Ask only critical questions where the initial prompt is ambiguous. Adjust per project type.

## Universal Questions

```
1. What is the primary objective?
   A. Validate a hypothesis / explore feasibility
   B. Build a model for production use
   C. Improve an existing model or pipeline
   D. Create infrastructure for future ML work

2. Who consumes the output?
   A. Downstream ML model (training dataset / features)
   B. Internal analysts or data scientists
   C. End users via a product/API
   D. Automated systems / other pipelines
```

## Experiment / Research Questions

```
3. What is the success criterion for this experiment?
   A. Quantitative metric threshold (e.g., F1 > 0.85)
   B. Directional improvement over baseline
   C. Feasibility assessment (yes/no answer)
   D. Exploratory — no strict criteria yet

4. What is the expected output?
   A. Notebook + findings report
   B. Trained model artifact
   C. Labeled / processed dataset
   D. Decision recommendation document
```

## Model Development Questions

```
3. What type of task is this?
   A. Binary / multi-class classification
   B. Regression
   C. Sequence labeling / NLP
   D. Ranking, clustering, or other

4. What is the evaluation strategy?
   A. Hold-out test set
   B. Cross-validation
   C. Temporal split (time-series)
   D. Human evaluation / annotation

5. Is ground truth / labeled data available?
   A. Yes, fully labeled
   B. Partially labeled — active learning or weak supervision needed
   C. No labels — must be created (annotation task)
   D. Proxy labels from production signals
```

## Data Pipeline Questions

```
3. What is the data source?
   A. Internal database / data warehouse
   B. External API or third-party feed
   C. Raw files (CSV, Parquet, logs)
   D. Real-time stream

4. What is the expected data volume and freshness?
   A. Batch, daily or less frequent
   B. Batch, hourly
   C. Near real-time (minutes)
   D. Real-time streaming
```

## MLOps / Deployment Questions

```
3. What is the serving pattern?
   A. Batch scoring (scheduled job)
   B. Online inference (REST API / gRPC)
   C. Embedded in application logic
   D. Edge / device deployment

4. What are the latency / throughput requirements?
   A. Offline — no latency constraint
   B. Soft real-time (< 1 second)
   C. Hard real-time (< 100 ms)
   D. Unknown / TBD

5. What monitoring is needed?
   A. Data drift only
   B. Model performance / concept drift
   C. Full observability (data + model + infrastructure)
   D. Not required initially
```

Format responses with lettered options. Let users respond with "1A, 2C, 3B" for quick iteration.
