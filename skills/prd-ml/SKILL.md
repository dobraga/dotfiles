---
name: prd-ml
description: "Generate a Product Requirements Document (PRD) for a data science, machine learning, or MLOps feature/project. Use when planning an ML experiment, model deployment, data pipeline, or MLOps process. Triggers on: create a prd for ml, write prd for model, plan this ml feature, spec out pipeline, mlops prd."
---

# ML/DS/MLOps PRD Generator

Create detailed Product Requirements Documents for data science, machine learning, and MLOps initiatives covering data acquisition, experimentation, model development, evaluation, deployment, and monitoring.

## The Job

1. Receive a feature/project description from the user
2. Identify whether this is primarily a **DS experiment**, **ML model**, **data pipeline**, or **MLOps infrastructure** task
3. Ask 4-6 essential clarifying questions (with lettered options)
4. Generate a structured PRD based on answers `docs/prd/[feature-name]/prd.md`
5. Save to `docs/prd/[feature-name]/tasks.md`

**Important:** Do NOT start implementing. Just create the PRD.

## Step 1: Identify Project Type

Classify the request into one or more types before asking questions:

| Project Type | Focus |
|---|---|
| **Experiment/Research** | Exploratory analysis, hypothesis testing, prototyping |
| **Model Development** | Building, training, and evaluating a supervised/unsupervised model |
| **Data Pipeline** | ETL/ELT, feature engineering, data quality |
| **MLOps/Deployment** | Serving, monitoring, CI/CD for models, retraining pipelines |
| **Evaluation Framework** | Metrics, ground truth, benchmarking |

## Step 2: Clarify & Sharpen

- Load [references/questions.md](references/questions.md) and ask only critical questions where the prompt is ambiguous (Universal + matching project-type bank, lettered options so users can reply `"1A, 2C, 3B"`).
- If problem framing, ambition, or success criteria are still open (Altitude / Depth / Range), sharpen them first with `grill-me` before drafting.

## Step 3: Generate PRD & Tasks

Load [references/prd-template.md](references/prd-template.md) for the 15-section PRD structure, implementer guidelines, and pre-save checklist, then write `docs/prd/[feature-name]/prd.md` and `docs/prd/[feature-name]/tasks.md`.

## References (load only when needed)

- [references/questions.md](references/questions.md) — Universal and project-type clarifying question banks
- [references/prd-template.md](references/prd-template.md) — 15-section PRD structure, implementer guidelines, and checklist
- [references/example-prd.md](references/example-prd.md) — Excerpt example (Automated Clinical Note Tagging)
