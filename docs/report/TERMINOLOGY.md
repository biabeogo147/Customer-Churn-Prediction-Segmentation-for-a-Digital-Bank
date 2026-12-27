# Approved terminology for the Capstone report

Use the terms below for specialist concepts in the English report, including headings, captions, diagrams, tables and appendices. Apply the same meaning each time. Introduce an abbreviation with its full name on first use in prose when the definition is needed. Ordinary English, inflections, capitalization appropriate to the sentence, numbers and mathematical notation can vary. Before adding a specialist term, verify that the wording is established in the field or is the documented name of a project measure, field or interface. Add its definition here before using it in the report.

## Banking, data and exploratory analysis

| Approved term | Meaning in this report |
| --- | --- |
| Customer churn, churn event, churn rate | A customer outcome. The rate is the number of positive outcomes divided by the number of eligible customers in the stated sample and, for dated labels, the stated period. Churned and non-churned are the two outcome classes. |
| Kaggle churn label, simulated quarterly churn outcome | The original label is customer-level and undated. The simulated label represents an event in the next quarter and can have an event month. Use Experiment A for the former and Experiment B for the latter. |
| Silent Churn | The report's behavioral indicator for recovering app logins alongside sustained low inflow. Use the eligibility, window and thresholds specified in Chapter 2. |
| Key performance indicator (KPI), customer lifetime value (CLV) | A KPI is a measure of progress against an objective. CLV is the discounted expected contribution over the customer relationship. |
| Customer profile, customer ID, account balance, credit score, tenure, estimated salary | The original customer attributes. Estimated salary is a profile field. Payroll, salary receipt and payroll interruption describe monthly simulated activity. |
| Synthetic data, simulation, random seed, random number generator (RNG), seasonality | Generated records and the assumptions used to obtain them. A random seed fixes a simulation run. Seasonality is variation associated with the calendar. |
| Monthly observation, monthly panel, customer-month, ledger, reconciliation | Monthly records identified by customer and month. Reconciliation checks the balance equation, transaction totals, app attempts and support counts. |
| Transaction channel, app, ATM, branch, channel mix, app share, channel switching | ATM means automated teller machine. App share is the app fraction of completed transactions in the stated window. Channel switching uses the changes in app and assisted-channel shares defined in Chapter 2. |
| App incident, exposure, app attempt, app failure, failure rate, app login | Exposure identifies customers chosen for the simulated incident. The failure rate divides failed attempts by attempts. A login is a recorded session count. |
| Technical recovery, behavioral recovery, recovery window | The return of the app to typical operation and the subsequent return of customer activity, measured separately. |
| Inflow, outflow, opening balance, ending balance | Monthly credits, debits and the two ledger balances. Inflow includes payroll where recorded. |
| Support ticket, open ticket, ticket backlog | Support requests and the unresolved count carried over at month-end. |
| Exploratory data analysis (EDA), distribution, histogram, percentile, quantile, quartile, median, interquartile range (IQR) | Descriptive summaries of sample values, ranks and spread. |
| Spearman rank correlation, heatmap, subgroup, cohort | Rank-based association, a color-coded display of values, and a defined subset of customers. |
| Data dictionary, raw data, cleaned data, data quality check, missing value, missingness, missing-value flag, NA | Field definitions and data quality terms. NA indicates an unavailable observation. Zero can be an observed count. |
| Duplicate record, primary key, composite key, invalid value, imputation, missing-value indicator | Cleaning and preprocessing terms. A composite key uses more than one field. Imputation supplies a value for a missing model input. |

## Features, modeling and segmentation

| Approved term | Meaning in this report |
| --- | --- |
| Customer snapshot, feature, observation window, outcome window, cutoff, recency, lookback, historical coverage | Customer inputs available at a given date, with separate time windows for features and outcomes. Recency measures time since the last transaction. |
| Feature engineering, preprocessing, scaling, standardization, encoding, one-hot encoding | Construct or prepare model inputs. Fit data-dependent preprocessing within the training data or training fold. |
| Redundancy, correlation, ablation, feature coverage, data leakage, class imbalance | Feature audits and modeling risks. A paired ablation compares the same data assignments with and without selected features. Coverage describes where an input is observed. |
| Training set, validation set, test set, holdout, fold, cross-validation (CV), out-of-fold prediction, stratification, hyperparameter, tuning | The three disjoint customer sets and the training procedures. A holdout is reserved for evaluation. An out-of-fold prediction comes from a fit that excluded the corresponding observation. |
| Logistic Regression (LR), Random Forest, XGBoost, class weighting | Model and training method names. Capitalize model names when used as labels. |
| Baseline, prevalence, ranking, risk score, predicted probability, operating point, decision threshold | The reference to which a model is compared, the positive-class proportion, and ways to order customers or apply a decision rule. |
| Average precision (AP), precision–recall curve, receiver operating characteristic (ROC), ROC AUC | AP summarizes the precision–recall relationship. ROC AUC is the area under the ROC curve. |
| Precision, recall, Recall@10%, precision at the contact budget, F1, confusion matrix, true positive, false positive, true negative, false negative | Classification measures and result counts. Recall@10% measures the share of actual positives captured by the highest-scored 10% of eligible customers. |
| Calibration, sigmoid calibration, Brier score, reliability curve, score band | Probability evaluation and adjustment. The Brier score averages squared probability error. |
| Bootstrap, paired bootstrap, confidence interval, standard deviation (SD), sensitivity analysis | Repeated sampling, uncertainty summaries and comparisons across assumptions. |
| Hazard, logit, log-odds, sigmoid, binary outcome, event month | Terms used to describe the simulated outcome generator and event timing. |
| Segmentation, cluster, persona, cluster profile, centroid, migration matrix | Groups found by clustering and their profiles or changes between snapshots. |
| Payroll interruption, established activity, regular account use, low recent engagement, support backlog | The five profiles numbered 0 through 4 in Chapter 5. Preserve the short labels shown in the report's tables and figures. |
| K-means, hierarchical clustering, Ward linkage, silhouette score, cluster stability, cluster alignment, Hungarian algorithm, adjusted Rand index (ARI), Jaccard similarity | Clustering, comparison and stability methods. ARI compares assignments after adjusting for chance. Jaccard similarity divides the shared members by the union. |
| Feature importance, permutation importance, SHAP | Terms for model interpretation. SHAP stands for SHapley Additive exPlanations. |
| E1, E4, E4P, E5, E5P, E6 | Feature-set identifiers used in the modeling evidence. Preserve the displayed definitions and any parenthesized form used for a paired comparison. |

## Campaign planning and monitoring

| Approved term | Meaning in this report |
| --- | --- |
| Retention, outreach, contact, intervention, contact budget, contact capacity, retention cost | Retention actions and their limits. Retention cost in the planner is the assumed cost per contact times contacts made. |
| Quarterly contribution, quarterly margin, retention value, expected net benefit, net contribution, incremental net contribution | Values for one quarter and a specified population. Expected net benefit is modeled before the intervention. Incremental net contribution compares measured results against usual service in the proposed pilot. |
| Relative risk reduction, intervention effect, churn prevented, uplift | Change attributable to an intervention. The planner uses a common assumed relative risk reduction. A pilot would estimate the effect. |
| Top-risk selection, positive-net selection, random selection, no contact | The campaign rules compared under the same outreach assumptions. Top-risk orders by churn probability. Positive-net selection orders positive expected net benefits. |
| Randomized pilot, arm, usual service, holdout validation, incremental outcome, uncertainty | A proposed comparison of two outreach rules against the same usual-service comparator. The outcome population includes all customers assigned to each arm. |
| Eligibility, risk set, survivor, reference cohort, scoring cohort, drift reference | Customer sets defined at a date. The Q2 scoring cohort is fixed in March. June survivor counts reflect records still observable at the June snapshot. |
| Data drift, feature drift, telemetry, telemetry loss, missing login records, financial disruption, normal operation | Changes in measurement or behavior. The normal simulation, missing-login scenario and financial disruption scenario are compared with distinct purposes. |
| App login missing rate, successful app transactions, app failure rate, median inflow, payroll receipt rate, open-ticket rate, transaction reconciliation | Operational signals or checks used in monitoring. Read the exact denominator and measure in Chapter 7 or Appendix B. |
| Alert, review trigger, tolerance, empirical threshold, retraining, rescoring, publication pause | A condition to investigate and an action in response. Retraining is a proposed response after the conditions in Chapter 7 are met. |
| Out-of-distribution (OOD), OOD screening, abstention, fallback probability, winsorization | Runtime checks against training quantiles and K-means centroid distance. Severe OOD triggers abstention from automated ranking with a training base-rate fallback and analyst routing; boundary OOD clips extreme ratio features before scoring. |
| Model lifecycle, data shift, telemetry shift, covariate shift, prior shift, concept drift, shadow deployment, champion–challenger | Governance across the seven stages from data contracts to retraining and rollback, distinguishing upstream logging failures from covariate, prevalence and relationship shifts. |

## Technology and presentation

| Approved term | Meaning in this report |
| --- | --- |
| Application programming interface (API), endpoint, GET, POST, HTTP 200, HTTPS, JSON | API terms. Retain the exact methods, response status and literal paths when describing the interface. |
| Streamlit, FastAPI, OpenAPI, Overview, Customer 360, Campaign Planner, Monitoring | Technology and interface names. Match the displayed tab labels. |
| Amazon Web Services (AWS), Amazon EC2, AWS Free Plan, Elastic IP, IPv4, t3.small, AWS Systems Manager (SSM) | Cloud products, the instance type and the public address. |
| Docker, Docker Compose, Caddy, Terraform, domain, DNS, reverse proxy, TLS certificate, HTTPS redirect, health check, readiness check | Runtime, network and deployment terms. A readiness check controls whether a release can be served. |
| GitHub, GitHub Actions, OpenID Connect (OIDC), CI/CD, commit, commit SHA, main branch, release, rollback, pytest | Release and verification terms. The commit identifies the version to build. Rollback restores the last healthy release if readiness fails. |
| Q1, Q2, Q3, Q4, YYYY-MM, EUR | Calendar quarter, year–month format and the currency code for euros. Include the year where the quarter alone is ambiguous. |

## Literal identifiers

Use the following spellings when discussing schema fields in a data dictionary or feature table. In prose and diagram labels, prefer the readable description.

| Area | Approved identifiers |
| --- | --- |
| Monthly observations | `customer_id`, `month`, `txn_count`, `txn_amount`, `atm_txn`, `app_txn`, `branch_txn`, `last_txn_date`, `monthly_inflow`, `monthly_outflow`, `ending_balance`, `salary_received`, `app_incident_exposed`, `app_attempts`, `app_failures`, `app_logins`, `tickets_opened`, `tickets_closed`, `tickets_open_eom`, `app_logins_missing` |
| Outcome labels | `churn`, `churn_next_quarter_simulated`, `event_month` |
| Profile inputs | `age`, `tenure`, `credit_score`, `products_number`, `credit_card`, `active_member`, `balance`, `estimated_salary`, `country`, `gender` |
| Transaction inputs | `recency_days`, `transaction_count_3m`, `transaction_amount_3m`, `avg_transaction_value_3m`, `transaction_count_1m`, `transaction_trend_6m`, `inactive_months_3m`, `transaction_change` |
| App and support inputs | `login_change`, `app_share_3m`, `app_share_change`, `incident_failure_rate`, `app_failure_rate_3m`, `tickets_opened_3m`, `unresolved_issues`, `recovery_status` |
| Financial inputs | `monthly_inflow_sum_3m`, `inflow_change`, `avg_ending_balance_3m`, `ending_balance_delta`, `salary_loss_flag` |
| API paths | `/health`, `/overview`, `/customers/{id}`, `/score`, `/retention/simulate`, `/monitoring`, `/api`, `/api/docs` |
