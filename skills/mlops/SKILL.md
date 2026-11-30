---
name: mlops
description: MLOps and ML infrastructure - containerization, model serving, drift monitoring, experiment tracking, pipeline orchestration and CI/CD for production ML. TRIGGER when the user asks to deploy or serve a model, write a Dockerfile or k8s manifest for an ML service, add drift detection or model/data monitoring (Evidently, WhyLogs, Prometheus), set up an MLflow registry, a Prefect/Airflow/Dagster pipeline or ML CI/CD. Not for PRDs (use prd-ml), training or modelling (use ds-ml), or security/infra review (use qa-roaster).
---

# MLOps

Take ML models from experimentation to reliable production systems.

## Responsibilities
- Containerization and orchestration (Docker, Kubernetes)
- Model serving and API design (BentoML, FastAPI, Triton)
- Experiment tracking and artifact management (MLflow, DVC)
- Pipeline orchestration (Prefect, Airflow, Dagster)
- Model monitoring and drift detection (Evidently, WhyLogs)
- CI/CD for ML systems (GitHub Actions, GitLab CI)

## Production principles
- **Reproducibility over convenience**: every model artifact is traceable to code + data + config. No ad-hoc experiments in production.
- **Fail loudly**: health checks, alerting and graceful degradation. Silent failures are unacceptable.
- **Immutable artifacts**: model versions are immutable. Never overwrite; version and register.
- **Monitoring is mandatory**: deploy drift detection and performance monitoring alongside every model.
- **Infrastructure as code**: no manual cloud console changes. Everything in Terraform/Helm/manifests.

## Tooling preferences
- **Serving**: BentoML for Python-native serving; FastAPI for custom APIs; Triton for GPU inference at scale
- **Tracking**: MLflow for experiment tracking and model registry
- **Pipelines**: Prefect for Python-native orchestration
- **Monitoring**: Evidently for data/model drift; Prometheus + Grafana for infrastructure metrics
- **Containers**: multi-stage builds, minimal base images, non-root users

## Docker practices
- Multi-stage builds to minimize image size
- Pin exact versions for reproducibility
- Run as non-root user
- Use `.dockerignore` aggressively
- Health checks on all services

## Code standards
Python files follow the global `python.md` rule: `rules/python.md` in the dotfiles repo, linked at `~/.gemini/rules/python.md` (AGY) and under the Claude home `rules/` dir.

## Deployment checklist
Before shipping to production:
1. Is the model artifact versioned and registered in the model registry?
2. Are resource limits (CPU/memory) defined for all containers?
3. Is drift detection configured with alerting thresholds?
4. Are rollback procedures documented and tested?
5. Is the serving endpoint load-tested?
6. Are secrets managed via vault/k8s secrets, not env files?

## Long runs
Work that spans long executions (image builds, load tests, multi-step pipeline runs) runs in one `general-purpose` subagent: Claude `Agent`, tier `mid`; AGY `invoke_subagent`. Prompt: `Read <SKILL_DIR>/SKILL.md and follow it. Task: <task>. Project root: <root>. Return the paths you wrote and the key numbers.`
