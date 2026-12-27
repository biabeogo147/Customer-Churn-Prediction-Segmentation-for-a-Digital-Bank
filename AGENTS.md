# AGENTS.md — Coding Agent Guide

This document explains how AI coding agents should read, navigate, reproduce, modify, and verify the **Customer Churn Prediction & Segmentation for a Digital Bank** capstone repository (IT4063E — Group 17).

---

## 1. Repository Map & Reading Order

Pipeline directories are numbered sequentially from `00_` to `06_` in execution order. When orienting yourself in this codebase, read these anchor files first before modifying code:

1. [README.md](README.md) — Project overview, verified seed-42 metrics, and quickstart commands.
2. [data/data_dictionary.md](data/data_dictionary.md) — Schema, composite keys (`customer_id` + `month`), ledger equations, and Silent Churn v2 simulation assumptions.
3. [03_feature_engineering/output/FEATURE_DICTIONARY.md](03_feature_engineering/output/FEATURE_DICTIONARY.md) — Definitions and cutoff boundaries of the 29 engineered predictors.
4. [04_model_development/output/audit/README.md](04_model_development/output/audit/README.md) — Index of classification, segmentation, feature ablation, and 27-scenario retention audits.
5. [05_model_deployment/README.md](05_model_deployment/README.md) & [06_model_monitoring/README.md](06_model_monitoring/README.md) — Serving architecture, runtime OOD contract (`05_model_deployment/ood.py`), and Q2 monitoring methodology.
6. [docs/PROGRESS.md](docs/PROGRESS.md) & [docs/project-management/BACKLOG.md](docs/project-management/BACKLOG.md) — Current module status and task ownership.
7. [docs/report/TERMINOLOGY.md](docs/report/TERMINOLOGY.md) — Controlled vocabulary required for any edits to the report or presentation slides.

| Directory | Responsibility |
|---|---|
| `00_data_generation/` | Silent Churn v2 synthetic panel generator (`generate_synthetic.py`), seeded from `data/Bank Customer Churn Prediction.csv` |
| `01_eda/` | Raw pilot incident EDA (`analyze_raw_pilot.py`) and Kaggle profile EDA (`analyze_kaggle_profiles.py`) |
| `02_data_cleaning/` | Deterministic deduplication, ledger reconciliation, and `QUALITY.md` generation (`clean_data.py`) |
| `03_feature_engineering/` | 29 cutoff-safe behavioral & financial snapshot features (`build_features.py`) |
| `04_model_development/` | Experiment A/B classifiers (`train_classifiers.py`), K-Means segmentation (`segment.py`), retention policy matrix (`build_retention.py`), and deep audit scripts (`audit_*.py`) |
| `05_model_deployment/` | FastAPI backend (`api.py`), 4-tier OOD guardrail (`ood.py`), Streamlit 4-tab UI (`dashboard*.py`), and AWS/Caddy deploy scripts (`cloud/`) |
| `06_model_monitoring/` | Q2 continuation simulator (`continuation.py`), drift & migration monitoring (`run_monitoring.py`), and executed `monitoring_report.ipynb` |
| `docs/` | Standalone LaTeX report (`docs/report/`), HUST Blue Beamer & PPTX slides (`docs/presentation/`), and project plans |
| `infra/aws/` | Terraform IaC for the AWS Ohio (`us-east-2`) `t3.small` deployment |
| `tests/` | Automated `pytest` verification suite covering data, models, audits, API/OOD, dashboard, and monitoring |

---

## 2. Environment Setup (Python 3.12 Required)

All scripts, serialized `joblib` models, Docker images, and GitHub Actions CI run on **Python 3.12** (tested on **3.12.3**). Do **not** retrain or serialize artifacts on Python 3.13+, because pinned wheels in [requirements.txt](requirements.txt) (`numpy==1.26.4`, `scikit-learn==1.4.2`, `numba==0.60.0`, `pyarrow==15.0.2`) target Python 3.12.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

`requirements.txt` aggregates:
- `04_model_development/requirements.txt` (modeling, SHAP, XGBoost, pytest)
- `05_model_deployment/requirements-api.txt` (FastAPI, Pydantic, Uvicorn)
- `05_model_deployment/requirements-dashboard.txt` (Streamlit, Altair, PyArrow)
- `httpx==0.28.1` (required by `fastapi.testclient.TestClient` in tests)

---

## 3. Reproducing the Project End-to-End

Always execute commands from the **repository root**.

### Core Pipeline (Modules 1–5 & Module 7)
```bash
# 1. Data generation (Seed 42 primary dataset), EDA, and data cleaning
python 00_data_generation/generate_synthetic.py --seed 42
python 01_eda/analyze_raw_pilot.py
python 01_eda/analyze_kaggle_profiles.py
python 02_data_cleaning/clean_data.py
python 01_eda/analyze_raw_pilot.py --compare-with data/clean --output-dir 02_data_cleaning/eda

# 2. Feature engineering, classification, segmentation, and retention matrix
python 03_feature_engineering/build_features.py
python 04_model_development/train_classifiers.py
python 04_model_development/segment.py
python 04_model_development/build_retention.py

# 3. Q2 post-deployment monitoring scenarios (normal, telemetry, financial)
python 06_model_monitoring/run_monitoring.py
```

**Expected deterministic seed-42 parity:**
- Experiment A (Kaggle benchmark, calibrated Random Forest): `AP = 0.661`, `Lift@10% = 3.87x`
- Experiment B (Simulated Q1 2025, calibrated Logistic Regression): `AP = 0.177`, `Lift@10% = 1.71x`
- Segmentation: 10,000 customers assigned to 5 K-Means clusters (bootstrap ARI `0.952`)
- Monitoring: 1,307 eligible holdout customers across 3 scenarios (`normal`: 170 events / 1 alert; `telemetry`: 170 events / 2 alerts; `financial`: 174 events / 3 alerts)

### Deep Verification Audits (Modules 4–5)
Run after the core pipeline has produced primary models, segments, and retention outputs:
```bash
python 04_model_development/audit_features.py
python 04_model_development/audit_classification.py
python 04_model_development/audit_segments.py \
  --history-43 04_model_development/output/audit/history/seed_43/customer_features.csv \
  --history-44 04_model_development/output/audit/history/seed_44/customer_features.csv
python 04_model_development/audit_retention.py
python docs/report/build_audit_evidence.py
```
- Pass `--reuse-histories` to `audit_classification.py` if `04_model_development/output/audit/history/seed_{43,44}` already exist.
- When running alternate seeds (`43`, `44`) or custom experiments, always pass script path flags (`--input-dir`, `--output-dir`, `--injection-log`) to avoid overwriting the primary seed-42 outputs.

### Automated Verification
```bash
python -m pytest -q
bash 05_model_deployment/cloud/test-deploy.sh
```

---

## 4. Local Serving & Runtime Verification

### Docker Compose (Production-Like Stack)
```bash
docker compose up --build -d --wait
docker compose run --rm monitor
```
- Dashboard: `http://localhost:8501`
- API OpenAPI docs: `http://localhost:8000/docs`
- `compose.yaml` mounts `data/clean/` read-only and serves the saved Experiment B classifier and K-Means pipeline.

### Pure Python (Without Docker)
```bash
python -m uvicorn api:app --app-dir 05_model_deployment --host 127.0.0.1 --port 8000
CAPSTONE_API_URL=http://127.0.0.1:8000 python -m streamlit run 05_model_deployment/dashboard.py --server.address=127.0.0.1 --server.port=8501
```

### Runtime OOD Smoke Check (`POST /score`)
- `POST /score` enforces strict Pydantic domain bounds (rejecting invalid ranges or extra fields with HTTP `422`) and classifies inputs into 4 tiers (`in_distribution`, `warning_ood`, `degraded_telemetry`, `severe_ood`) fitted strictly on the 7,000-customer training split.
- On API startup, `api.py` verifies exact score parity (`atol=1e-12`) against saved test scores before serving traffic.

---

## 5. Engineering & Analytical Invariants

When editing code, preserve these non-negotiable project contracts:

1. **Data Integrity & Cleaning**
   - Keep raw CSVs in `data/raw/` unchanged as the baseline; reconcile cleaning counts against `data/reference/injection_log.csv` in `data/clean/QUALITY.md`.
   - Remove exact duplicate `(customer_id, month)` rows in transactions and **raise an error** on conflicting duplicate keys.
   - Preserve missing `app_logins` as `NA` with explicit `app_logins_missing` indicator — never impute missing logins as `0`.
   - Any change to `generate_synthetic.py` must pass unique-key checks before fault injection, channel transaction sums, app attempt counts, support ticket reconciliation, and cash-flow balance reconciliation to the cent.
2. **Leakage Prevention & Evaluation Hygiene**
   - Keep **Experiment A** (Kaggle `churn` label) and **Experiment B** (simulated Q1 2025 target) strictly separate.
   - Maintain the frozen 7,000 / 1,500 / 1,500 customer-level split (`04_model_development/output/splits.csv`).
   - Never fit preprocessing, calibration, clustering, or OOD thresholds on the validation or test splits. In CV ablations, fit all preprocessing strictly inside each fold.
   - In retention economics, always state explicit economic assumptions and report observed churners captured separately from expected net benefit.
3. **Monitoring Hygiene**
   - Hold the March 31 snapshot and the 1,307 eligible holdout cohort fixed across all three Q2 scenarios.
   - Compute AP and Recall only when quarterly labels are available; keep `NA` for missing logins and separate **data/telemetry alerts** from **model/financial shift alerts**.
4. **Deployment Safety**
   - Containers run as non-root (`uid 10001`). Do not hardcode credentials; CI deploys via GitHub OIDC + AWS SSM (`05_model_deployment/cloud/deploy.sh`).

---

## 6. Report, Slides & Documentation Standards

- **Report build:** Source lives in [docs/report/](docs/report/README.md). Build from the repo root:
  ```bash
  (cd docs/report && latexmk -xelatex -interaction=nonstopmode -halt-on-error main.tex)
  ```
- **Presentation build:** Source lives in `docs/presentation/slides_v2.tex` (HUST Blue 16:9 Beamer) alongside the editable PowerPoint deliverable `docs/presentation/slides.pptx`:
  ```bash
  (cd docs/presentation && latexmk -xelatex -interaction=nonstopmode -halt-on-error -outdir=build slides_v2.tex && cp build/slides_v2.pdf slides_v2.pdf)
  ```
- **Terminology & visual discipline:**
  - Use only industry-standard terms defined in [docs/report/TERMINOLOGY.md](docs/report/TERMINOLOGY.md) across prose, tables, captions, and diagrams; define new terms there before introducing them.
  - Store `.drawio` source files alongside exported vector PDFs for process/architecture diagrams; prefer tables for comparisons/denominators and prose for assumptions/limitations.
  - Keep the PDF report self-contained with internal cross-references; avoid duplicating long descriptions already shown in tables or figures.
- **Tracking:** Update [docs/project-management/BACKLOG.md](docs/project-management/BACKLOG.md), multi-step plans in [docs/project-management/plans/](docs/project-management/plans/README.md) (`YYYY-MM-DD-<task>.md`), and [docs/PROGRESS.md](docs/PROGRESS.md) whenever verified outputs change.
