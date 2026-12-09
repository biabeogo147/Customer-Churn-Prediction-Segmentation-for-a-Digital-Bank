# Module 7 · Monitoring evidence

Generate the complete evidence from `Capstone_Project` after building the local demo.

```sh
docker compose run --rm monitor
```

The equivalent host command is `python 06_model_monitoring/run_monitoring.py` with the API requirements installed. Seed 202504 generates the three scenarios. Twenty normal runs with seeds 202505–202524 establish the descriptive drift envelope. During development, `--output-dir` permits an alternative destination and `--normal-repeats` controls the number of reference runs.

After the standard run, open [the monitoring notebook](monitoring_report.ipynb) in Jupyter and run all cells with a Python kernel that has pandas and Matplotlib. With `nbclient` and `ipykernel` installed, `jupyter execute 06_model_monitoring/monitoring_report.ipynb` validates it from the project root without saving cell outputs. The notebook reads the standard output directory and refuses a run marked as failed.

## Time and cohort

The 31 December 2024 snapshot serves the original Q1 backtest. The Q2 forecast uses only the history through 31 March 2025 and the 1,307 original test customers with a Q1 negative label. June feature drift and transitions use customers who survived Q2. The monthly trends include each originally eligible customer through the month of their simulated Q2 event. The transition matrix uses IDs eligible at both dates. The Q2 scores and the predicted economic value at deployment share the same inputs across scenarios. The Q2 observed labels and June distributions can differ.

The drift table compares the current cohort with the December training snapshot, and separately checks whether it is unusual for a normal simulated Q2. A warning starts above the 95th percentile of absolute deviations from the normal-run median. This accounts for ordinary changes between seasons and cohorts.

The distribution export uses common intervals for changes in app logins, transactions and inflow. Interval boundaries are the distinct training deciles, with open-ended outer intervals. Counts use only finite values. Total, observed and missing customers are reported separately for training and each June cohort. The notebook uses the observed count to normalize each curve.

The normal and telemetry branches share the same underlying transactions and outcomes. The telemetry branch masks observed logins in April and May. The financial branch turns off payroll for selected recurring-salary customers from April and reruns their cash-flow mechanism. Shared random draws let the simulation trace the consequence of the changed financial mechanism independently of reseeding.

## Outputs

- `monitoring.json` feeds the dashboard. `metrics.csv`, `trends.csv`, `drift.csv`, `transitions.csv` and `alerts.csv` reproduce its figures.
- `q2_holdout_scores.csv` contains the fixed March forecasts, the observed outcome by scenario and the two contact indicators. `snapshot_scores.csv` records March and June scores and segments.
- `normal_drift_reference.csv` records the 20 normal comparisons by seed. `run_metadata.json` records the run seed and the hashes of the model files.
- `feature_distributions.csv` contains each common interval, the observation date, counts by cohort and coverage for the three monitored features. The June distribution cohorts use the same eligible customers as the June drift statistics.
- `histories/` holds the three scenario continuations and their Q2 outcomes. The 2025 monthly CSVs are compressed and generated locally. The reference 2024 months come from `data/clean/`.
- `run_failure.json` signals that the latest execution failed validation. The API surfaces that state before it serves an earlier result.

## Interpretation

The AP baseline is the observed churn rate in the same quarter and cohort. Recall uses the highest-ranked 10% of that cohort, rounded up. The economics retain the separate outreach capacity of 150 contacts and the Module 5 assumptions. The reported euro value is a modeled contribution and depends on the assumed effect of outreach. Both Q1 and Q2 outcomes in this workflow are synthetic.
