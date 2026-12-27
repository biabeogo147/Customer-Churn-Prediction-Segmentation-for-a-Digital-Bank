# Customer Churn Prediction & Segmentation for a Digital Bank

An end-to-end Business Analytics capstone project covering synthetic banking data generation, exploratory data analysis, data cleaning, behavioral feature engineering, churn classification, customer segmentation, retention campaign economics, cloud deployment with runtime out-of-distribution (OOD) guardrails, and post-deployment monitoring.

**Live Production Deployment (AWS + Caddy HTTPS):**
- **Interactive Dashboard (Streamlit):** [https://churn.recruitai.io.vn/](https://churn.recruitai.io.vn/)
- **Scoring & Retention API (FastAPI OpenAPI):** [https://churn.recruitai.io.vn/api/docs](https://churn.recruitai.io.vn/api/docs)

---

## Business Question & Core Results (Seed 42)

> *Which customers are likely to churn in the next quarter, which behavioral segment do they belong to, and how should a fixed retention budget be allocated?*

| Area | Key Verified Finding |
|---|---|
| **Silent Churn (EDA)** | 319 / 5,238 incident-exposed customers (**6.1%**) vs. 112 / 4,261 comparison (**2.6%**) recover app logins while sustaining $\le 60\%$ inflow. |
| **Data Cleaning** | Removed 120 duplicate October transaction records (which inflated affected volume by +2.1%); preserved 502 missing logins as `NA` + `app_logins_missing` flag (distinguished from 2,992 observed zeros). |
| **Experiment A (Kaggle Benchmark)** | Tuned, calibrated **Random Forest** achieves **AP 0.661** (prevalence 0.203), **ROC-AUC 0.843**, **Lift@10% 3.87×**. |
| **Experiment B (Simulated Q1 2025)** | Calibrated **Logistic Regression** achieves **AP 0.177** (prevalence 0.129), **ROC-AUC 0.545** (near the simulation Bayes ceiling of 0.549), **Lift@10% 1.71×**; financial features add **+0.0293 AP** in 15/15 paired folds. |
| **Segmentation (K-Means, $K=5$)** | Bootstrap ARI **0.952**. *Payroll interruption* accounts for 105 / 1,500 test customers and **102 / 150** top-risk contacts (25.7% churn rate). |
| **Retention Economics (150 contacts, €6/contact)** | **Positive-net selection** yields **€1,139.84** expected net benefit (24 observed churners) vs. **€505.54** for top-risk selection (33 churners) and **−€12.26** for random selection; wins in 24 / 27 sensitivity scenarios. |
| **Runtime OOD Guardrails (`POST /api/score`)** | 4-tier screening fitted strictly on the 7,000-customer training split: `in_distribution`, `warning_ood` (winsorized ratios + review flag), `degraded_telemetry` (abstain on missing telemetry), and `severe_ood` (abstain + base-rate fallback + analyst routing). |
| **Q2 Monitoring (1,307 eligible holdout)** | Separates telemetry outages (21.2% missing April logins, identical app transactions) from real financial disruption (71 migrations into *Payroll interruption* vs. 2 under normal operation). |

---

## Repository Structure (8 Modules)

| Module | Directory / Artifact | Purpose |
|---|---|---|
| **1. Business & Data Gen** | [00_data_generation/](00_data_generation/), [data/](data/) | Silent Churn v2 generator (`generate_synthetic.py`), raw/clean panels, [data_dictionary.md](data/data_dictionary.md), [data_dictionary.xlsx](data/data_dictionary.xlsx) |
| **2. EDA** | [01_eda/](01_eda/) | Kaggle profile EDA ([EDA_KAGGLE.md](01_eda/kaggle/EDA_KAGGLE.md)) and incident / Silent Churn EDA ([EDA_RAW.md](01_eda/pilot/EDA_RAW.md)) |
| **3. Data Cleaning** | [02_data_cleaning/](02_data_cleaning/) | Deduplication, ledger reconciliation, `QUALITY.md`, and before/after comparison ([EDA_BEFORE_AFTER.md](02_data_cleaning/eda/EDA_BEFORE_AFTER.md)) |
| **4. Feature Engineering** | [03_feature_engineering/](03_feature_engineering/) | 29 cutoff-safe predictors ([FEATURE_DICTIONARY.md](03_feature_engineering/output/FEATURE_DICTIONARY.md)), redundancy & paired fold ablation |
| **5. Model Development** | [04_model_development/](04_model_development/) | Experiment A/B classifiers, K-Means segmentation, 27-scenario retention policy audit ([audit index](04_model_development/output/audit/README.md)) |
| **6. Model Deployment** | [05_model_deployment/](05_model_deployment/), [infra/aws/](infra/aws/) | FastAPI + OOD guardrails (`ood.py`), Streamlit 4-tab app, Docker Compose, Caddy HTTPS, Terraform EC2, GitHub OIDC CI/CD |
| **7. Model Monitoring** | [06_model_monitoring/](06_model_monitoring/) | Q2 continuation simulator, drift & migration checks, executed [monitoring_report.ipynb](06_model_monitoring/monitoring_report.ipynb) |
| **8. Report & Slides** | [docs/report/](docs/report/), [docs/presentation/](docs/presentation/) | Standalone LaTeX report ([main.pdf](docs/report/main.pdf)) and presentation slides ([slides.pptx](docs/presentation/slides.pptx), [slides_v2.pdf](docs/presentation/slides_v2.pdf)) |

---

## Quickstart & Reproduction

### Prerequisites
- **Python 3.12** (tested on **Python 3.12.3**). The pinned packages in [requirements.txt](requirements.txt) (`numpy==1.26.4`, `scikit-learn==1.4.2`, `numba==0.60.0`, `pyarrow==15.0.2`, `xgboost-cpu==2.1.4`) target **Python 3.12** and match the production Docker image and CI environment. Do not use Python 3.13+.
- **Docker Desktop / Docker Engine** *(optional)* — for running the containerized API, Dashboard, and monitoring job locally.
- **TeX Live (`xelatex`, `latexmk`)** *(optional)* — for recompiling the LaTeX report and Beamer slides from source.

### 1. Environment Setup (Python 3.12)
```bash
# Clone the repository (skip if working from the unzipped archive)
git clone https://github.com/biabeogo147/Customer-Churn-Prediction-Segmentation-for-a-Digital-Bank.git
cd Customer-Churn-Prediction-Segmentation-for-a-Digital-Bank

# Create and activate a dedicated Python 3.12 virtual environment
python3.12 -m venv .venv
source .venv/bin/activate              # Linux / macOS
# .venv\Scripts\Activate.ps1           # Windows PowerShell

# Install all pipeline, API, dashboard, and test dependencies
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### 2. Reproduce Full Data, Modeling & Monitoring Pipeline (Seed 42)
Run all commands from the repository root with the Python 3.12 environment active:
```bash
# Modules 1–3: Synthetic data generation, EDA, data cleaning, and before/after comparison
python 00_data_generation/generate_synthetic.py --seed 42
python 01_eda/analyze_raw_pilot.py
python 01_eda/analyze_kaggle_profiles.py
python 02_data_cleaning/clean_data.py
python 01_eda/analyze_raw_pilot.py --compare-with data/clean --output-dir 02_data_cleaning/eda

# Modules 4–5: Feature engineering, classification (Exp A & B), segmentation, and retention policy
python 03_feature_engineering/build_features.py
python 04_model_development/train_classifiers.py
python 04_model_development/segment.py
python 04_model_development/build_retention.py

# Module 7: Q2 post-deployment continuation & drift monitoring
python 06_model_monitoring/run_monitoring.py

# Verification: Run full automated test suite
python -m pytest -q
```

*(Optional)* Reproduce the deep statistical & sensitivity audits (feature ablation, multi-seed histories 43/44, bootstrap ARI, 27-scenario retention sensitivity):
```bash
python 04_model_development/audit_features.py
python 04_model_development/audit_classification.py
python 04_model_development/audit_segments.py \
  --history-43 04_model_development/output/audit/history/seed_43/customer_features.csv \
  --history-44 04_model_development/output/audit/history/seed_44/customer_features.csv
python 04_model_development/audit_retention.py
python docs/report/build_audit_evidence.py
```

### 3. Run Local API & Dashboard

**Option A — Docker Compose (Recommended):**
```bash
docker compose up --build -d --wait
docker compose run --rm monitor
```

**Option B — Local Python 3.12 (without Docker):**
```bash
# Terminal 1: FastAPI scoring & monitoring backend
python -m uvicorn api:app --app-dir 05_model_deployment --host 127.0.0.1 --port 8000

# Terminal 2: Streamlit 4-tab dashboard
CAPSTONE_API_URL=http://127.0.0.1:8000 python -m streamlit run 05_model_deployment/dashboard.py --server.address=127.0.0.1 --server.port=8501
```
- Local Dashboard: `http://localhost:8501`
- Local API Docs: `http://localhost:8000/docs` (includes `POST /score` for live OOD testing)

### 4. Build Report & Presentation Slides (XeLaTeX / latexmk)
```bash
(cd docs/report && latexmk -xelatex -interaction=nonstopmode -halt-on-error main.tex)
(cd docs/presentation && latexmk -xelatex -interaction=nonstopmode -halt-on-error -outdir=build slides_v2.tex && cp build/slides_v2.pdf slides_v2.pdf)
```

---

## Team Members & Responsibilities (Group 17 · IT4063E — HUST / SoICT)

**Faculty Advisor:** Bùi Quốc Trung

| Member | Student ID | Role | Owned Deliverables |
|---|---|---|---|
| **Lê Nguyễn Phước Thành** | 20235561 | ML Modeling & MLOps | Classification pipeline & deep audit (`MOD-01`, `MOD-03`), FastAPI + OOD guardrails, Docker/AWS/CI-CD deployment (`DEP-01`, `DEP-02`), final report integration (`DOC-02`) |
| **Trần Quang Hưng** | 20235502 | Feature Engineering & Monitoring | 29-feature snapshot & paired ablation (`FE-01`, `FE-02`), Q2 monitoring, data-shift triggers & notebook (`MON-01`), defense presentation slides (`DOC-03`) |
| **Nguyễn Hải Dương** | 20235492 | Data Analysis & Retention Economics | Incident/Silent Churn EDA (`EDA-01`), Kaggle profile EDA (`EDA-02`), 27-scenario retention simulation (`MOD-05`), diagrams & terminology QA (`DOC-04`) |
| **Trương Minh Phúc** | 20235545 | Data Engineering & Cleaning | Silent Churn v2 generator & data dictionary (`DATA-01`), KPI specification (`BA-01`), cleaning & ledger reconciliation (`CLN-01`) |
| **Đỗ Hoàng Nam Khánh** | 20235511 | Segmentation & Report Structure | K-Means/Ward segmentation & persona profiling (`MOD-02`), cluster stability & E6 audit (`MOD-04`), LaTeX report structure & draft (`DOC-01`) |
