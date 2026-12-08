# Retention policy economics on the Experiment B test set

The audit uses 1,500 held-out customers with 193 observed simulated Q1 churn labels (12.9%). Each ID occurs exactly once in the Experiment B score file and the Experiment B retention matrix and belongs to the saved test split. The saved probabilities agree to an absolute tolerance of 1e-15 for CSV roundoff. Each customer also matches a saved cluster and profile and has a 3-month average ending balance.

## Quarterly scenario

Modeled contribution per retained customer is **€12 + quarterly margin × `avg_ending_balance_3m`**. Gross expected outreach benefit for a customer is their calibrated churn probability × assumed relative churn-risk reduction × modeled contribution. Net expected benefit subtracts the cost of each contact. The balance is a proxy in this contribution model. The resulting value is a quarterly scenario estimate and the assumed outreach effect has no causal estimate in these data. Observed churn describes the simulated outcomes among the customers a policy would select. Prevented churn remains unmeasured.

The budget allows up to 150 contacts. Random and highest-risk outreach use the available capacity. Random outreach averages 200 samples without replacement per draw, using NumPy's seeded generator (seed 42) and the same draws across all scenarios. Highest-risk outreach ranks on probabilities rounded to 12 decimals, using ascending customer ID for ties. The economic policy ranks on net expected benefit, uses ascending customer ID for ties, and contacts only customers with a strictly positive expected net benefit. Under the model, summing those contact-level gains gives the maximum expected net benefit within the cap. No contact costs €0 and yields €0 incremental benefit.

## Base case

Margin is 0.25% per quarter, assumed relative churn-risk reduction is 20%, and contact cost is €6. **Positive expected net** has the highest modeled net benefit (€1,139.84). The economic policy adds €634.29 in modeled net benefit compared with ranking by churn risk alone.

| Policy | Contacts | Cost | Gross expected benefit | Net expected benefit | Observed churn count (rate) | Largest cluster (share) |
|---|---:|---:|---:|---:|---:|---|
| No contact | 0 | €0.00 | €0.00 | €0.00 | 0 (—) | — |
| Random contacts | 150 | €900.00 | €887.74 | −€12.26 | 18.81 (12.5%) | 1 · Established active customers (51.1%) |
| Highest churn risk | 150 | €900.00 | €1,405.54 | €505.54 | 33 (22.0%) | 0 · Payroll interruption (68.0%) |
| Positive expected net | 150 | €900.00 | €2,039.84 | €1,139.84 | 24 (16.0%) | 1 · Established active customers (42.7%) |

The random-policy churn count and cluster shares summarize the average contacts across draws.

Random outreach's expected net benefit varies across draws with a sample SD of €51.40.

[Base policy totals](base_policy_summary.csv) · [Base breakdown by cluster](base_cluster_breakdown.csv) · [Base deterministic outreach lists](base_selected_customers.csv)

## Sensitivity across 27 scenarios

Margins range over 0.125%, 0.25%, and 0.50%. Assumed relative risk reductions are 5%, 20%, and 35%. Contact costs are €3, €6, and €12.

The preferred policy is positive expected net in **24** scenarios and no contact in **3**. Random or highest-risk outreach shares first place in 0 scenarios. Among adjacent settings with the other two inputs fixed, the preferred policy switches in 7 comparisons (2 when varying cost, 2 when varying margin, 3 when varying effect). The winner CSV lists all ties within €1e-09, with preference given to no contact at zero and to the positive-expected-net policy for other ties.

[All 108 policy–scenario results](sensitivity_grid.csv) · [Scenario winners and ties](sensitivity_winners.csv) · [Adjacent scenarios that switch policy](sensitivity_switches.csv)

![Expected quarterly net benefit and outreach count for the preferred policy in each scenario](retention_sensitivity.png)

[Vector figure](retention_sensitivity.pdf)

## Reproduce the audit

From the Capstone Project root, run `python 04_model_development/audit_retention.py`.
