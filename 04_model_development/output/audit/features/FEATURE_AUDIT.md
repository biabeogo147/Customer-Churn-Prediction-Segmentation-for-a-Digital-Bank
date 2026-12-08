# Feature audit

The audit uses the 31 December 2024 snapshot and the saved customer partitions. The feature inventory, redundancy screen, and cross-validation use 7,000 training customers. The final ablation choice uses 1,500 validation customers. Test customers stay held out.

Experiment A uses the Kaggle churn label and simulated 2024 behavioral features. It measures how well the retrospective benchmark can recover the Kaggle label. Experiment B uses the simulated Q1 2025 churn label, whose generation uses selected financial and behavioral features.

## Training coverage

The inventory covers all 29 candidate fields in five feature groups. It records the feature dictionary definition, unit, observation window, interpretation, and observed and missing counts in [feature_inventory.csv](feature_inventory.csv).

Three structural causes of missing values are a zero denominator, insufficient observed login coverage, and lack of baseline salary eligibility. A failure rate is undefined when the customer made no attempts. Login change requires two observed months in each window and a positive baseline mean. The salary-loss flag requires salary deposits in at least two baseline months. The shared preprocessing handles these blanks with fold-fitted median imputation and missingness indicators. Observed zeros remain eligible inputs.

| Feature with missing values | Training blanks | Rate | Condition |
| --- | ---: | ---: | --- |
| `salary_loss_flag` | 3,324 | 47.49% | Ineligible with fewer than two salary receipts in Jun–Aug |
| `incident_failure_rate` | 352 | 5.03% | Zero app attempts in Sep |
| `inflow_change` | 75 | 1.07% | Zero total inflow in the Jun–Aug baseline |
| `app_failure_rate_3m` | 48 | 0.69% | Zero app attempts in Oct–Dec |
| `login_change` | 6 | 0.09% | Fewer than two observed login counts in either window or zero mean baseline logins |
| `app_share_change` | 6 | 0.09% | No successful transactions in at least one comparison window |
| `avg_transaction_value_3m` | 5 | 0.07% | No successful transactions in Oct–Dec |
| `app_share_3m` | 5 | 0.07% | No successful transactions in Oct–Dec |
| `transaction_change` | 1 | 0.01% | Zero successful transactions in the Jun–Aug baseline |

## Redundancy and pruning

The screen flags numeric pairs with absolute Spearman rho of at least 0.90 and 500 or more jointly observed training customers. The audit ranks the jointly observed values for each pair. Recovery status is categorical and the screen excludes it.

| Field A | Field B | Spearman rho | Overlap |
| --- | --- | ---: | ---: |
| `transaction_amount_3m` | `monthly_inflow_sum_3m` | 0.955789 | 7,000 |
| `balance` | `avg_ending_balance_3m` | 0.944209 | 7,000 |
| `transaction_count_3m` | `transaction_count_1m` | 0.916961 | 7,000 |

- The proposed prune drops `transaction_count_1m` and retains `transaction_count_3m`. The three-month window measures recent activity with less dependence on December alone.
- The proposed prune drops `monthly_inflow_sum_3m` and retains `transaction_amount_3m`. Gross Q4 amount represents monetary activity, and `inflow_change` captures funding direction and magnitude.
- The proposed prune drops `avg_ending_balance_3m` and retains `balance`. The profile balance supplies a starting level, and `ending_balance_delta` captures the August-to-December change.

## Paired LR ablations

Each experiment uses five stratified folds per seed (42, 43, and 44) from its own training labels. Every design uses identical fold membership within an experiment and fixed logistic regression (C = 1). Preprocessing is fitted inside each fold. E1 is the eight-field Kaggle profile reference. E4 pruned and E5 pruned share the same 23 profile, RFM, behavior, and service fields. E5 pruned adds inflow change, balance delta, and salary loss.

Each delta is design AP minus reference AP for the same fold. The sample standard deviation, range, and win/tie/loss counts describe variation across the repeated folds. The folds reuse customers across seeds, so the ranges are descriptive.

| Experiment | Design | Reference | Design mean AP | Reference mean AP | Mean delta | SD | Range | W/T/L |
| --- | --- | --- | ---: | ---: | ---: | ---: | --- | ---: |
| A | `E5_drop_transaction_count_1m` | `E5_full` | 0.430460 | 0.429714 | +0.000746 | 0.001398 | -0.000592 to +0.005111 | 11/0/4 |
| A | `E5_drop_monthly_inflow_sum_3m` | `E5_full` | 0.429659 | 0.429714 | -0.000055 | 0.001446 | -0.002317 to +0.003837 | 5/0/10 |
| A | `E5_drop_avg_ending_balance_3m` | `E5_full` | 0.429900 | 0.429714 | +0.000186 | 0.000464 | -0.000616 to +0.000926 | 10/0/5 |
| A | `E5_pruned` | `E5_full` | 0.430692 | 0.429714 | +0.000978 | 0.001946 | -0.002420 to +0.005675 | 11/0/4 |
| A | `E5_pruned` | `E4_pruned` | 0.430692 | 0.432577 | -0.001885 | 0.001978 | -0.005588 to +0.000623 | 4/0/11 |
| A | `E5_full` | `E1` | 0.429714 | 0.438732 | -0.009018 | 0.008853 | -0.027196 to +0.003689 | 3/0/12 |
| B | `E5_drop_transaction_count_1m` | `E5_full` | 0.172925 | 0.173276 | -0.000351 | 0.000993 | -0.001765 to +0.002298 | 4/0/11 |
| B | `E5_drop_monthly_inflow_sum_3m` | `E5_full` | 0.174530 | 0.173276 | +0.001254 | 0.004096 | -0.002874 to +0.011434 | 6/0/9 |
| B | `E5_drop_avg_ending_balance_3m` | `E5_full` | 0.173374 | 0.173276 | +0.000098 | 0.000604 | -0.001108 to +0.001357 | 9/0/6 |
| B | `E5_pruned` | `E5_full` | 0.174394 | 0.173276 | +0.001118 | 0.004712 | -0.003544 to +0.011572 | 7/0/8 |
| B | `E5_pruned` | `E4_pruned` | 0.174394 | 0.145082 | +0.029313 | 0.008589 | +0.016828 to +0.045168 | 15/0/0 |
| B | `E5_full` | `E1` | 0.173276 | 0.136257 | +0.037019 | 0.009201 | +0.022105 to +0.054806 | 15/0/0 |

![Paired fold AP differences, means and ranges](paired_ap_deltas.png)

## Validation selection

For each experiment, every design is fitted once on all training customers and scored on held-out validation customers. The selection considers full E5, each single drop, and the joint pruned E5. It chooses the fewest fields within 0.005 AP of the best candidate on validation. Ties in field count favor higher validation AP, then alphabetical design order. The context rows E1 and E4 pruned are excluded from selection.

| Experiment | Design | Fields | Validation AP | Selection status |
| --- | --- | ---: | ---: | --- |
| A | `E1` | 8 | 0.477745 | Context |
| A | `E5_full` | 29 | 0.477657 | Eligible |
| A | `E5_drop_transaction_count_1m` | 28 | 0.477578 | Eligible |
| A | `E5_drop_monthly_inflow_sum_3m` | 28 | 0.478370 | Eligible |
| A | `E5_drop_avg_ending_balance_3m` | 28 | 0.477058 | Eligible |
| A | `E4_pruned` | 23 | 0.479618 | Context |
| A | `E5_pruned` | 26 | 0.478380 | Selected |
| B | `E1` | 8 | 0.133124 | Context |
| B | `E5_full` | 29 | 0.179515 | Eligible |
| B | `E5_drop_transaction_count_1m` | 28 | 0.177201 | Eligible |
| B | `E5_drop_monthly_inflow_sum_3m` | 28 | 0.181993 | Selected |
| B | `E5_drop_avg_ending_balance_3m` | 28 | 0.178716 | Eligible |
| B | `E4_pruned` | 23 | 0.151438 | Context |
| B | `E5_pruned` | 26 | 0.176871 | Outside AP window |

- **A selects `E5_pruned`** with 26 fields, validation AP 0.478380, and a best candidate AP of 0.478380.
- **B selects `E5_drop_monthly_inflow_sum_3m`** with 28 fields, validation AP 0.181993, and a best candidate AP of 0.181993.

The choices apply to this fixed-LR feature audit. The primary classification runs use their original published feature sets.

[Feature designs](feature_designs.csv) · [Redundancy pairs](spearman_pairs.csv) · [All CV folds](cv_folds.csv) · [Paired comparisons](paired_comparisons.csv) · [Validation scores and selection](validation_ap.csv)
