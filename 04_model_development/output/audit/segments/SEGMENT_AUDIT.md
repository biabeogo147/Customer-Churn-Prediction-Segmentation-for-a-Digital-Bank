# Module 5B segment audit

## Stability under training resampling

Each of 50 bootstrap runs draws the original number of training customers with replacement using a seed-42 random generator. The official preprocessing and K=5 K-means are fitted again with K-means seed 42 and 10 initializations. Every run predicts the same official validation customers. Cluster IDs are aligned by maximum total overlap using the Hungarian assignment. The empirical 2.5th and 97.5th percentiles describe variation across runs.

The median validation adjusted Rand index (ARI) versus the official assignments was **0.952** [0.904, 0.985].

| Cluster | Persona | Jaccard median [p2.5, p97.5] | Validation share median [p2.5, p97.5] |
|---:|---|---:|---:|
| 0 | Payroll interruption | 1.000 [1.000, 1.000] | 6.1% [6.1%, 6.1%] |
| 1 | Established active customers | 0.973 [0.951, 0.992] | 52.6% [51.3%, 54.2%] |
| 2 | Regular account use | 0.986 [0.908, 0.995] | 14.3% [14.0%, 15.0%] |
| 3 | Low recent engagement | 0.934 [0.862, 0.977] | 23.1% [22.1%, 24.9%] |
| 4 | Support backlog | 1.000 [1.000, 1.000] | 3.9% [3.9%, 3.9%] |

![Bootstrap overlap and cluster share on the fixed validation customers](cluster_stability.png)

## Sensitivity to simulated customer histories

The frozen seed-42 pipeline predicts the original and alternate histories. The comparison uses matching customer IDs in the official test partition. The same frozen model supplies both label sets, so its cluster IDs carry through directly.

| History seed | Matched / anchor | Switched | Switch rate | ARI |
|---:|---:|---:|---:|---:|
| 43 | 1,500 / 1,500 | 816 | 54.4% | 0.075 |
| 44 | 1,500 / 1,500 | 793 | 52.9% | 0.079 |

## Experiment B paired cluster ablation

E5 uses the behavioral and profile inputs from the original ablation. The old E6 adds the original K=4 one-hot features. The aligned E6 adds K=5 one-hot features computed with the exact official segment preprocessing and K-means settings. All preprocessing, clustering, encoding and logistic regression are fitted inside each training fold. Three shuffled five-fold stratified repetitions use the official training customers and split seeds 42, 43 and 44. Each validation fold is shared across the three variants. Average precision (AP) measures ranking performance on that fold.

| Metric | Mean AP or paired change | Median [p2.5, p97.5] | Folds with positive change |
|---|---:|---:|---:|
| E5 | 0.1733 | 0.1746 [0.1499, 0.1957] | — |
| E6 old K=4 | 0.1721 | 0.1740 [0.1491, 0.1950] | — |
| E6 aligned K=5 | 0.1732 | 0.1750 [0.1495, 0.1975] | — |
| Old K=4 vs. E5 | -0.0011 | -0.0005 [-0.0043, +0.0003] | 4 / 15 |
| Aligned K=5 vs. E5 | -0.0001 | -0.0005 [-0.0068, +0.0063] | 7 / 15 |
| Aligned K=5 vs. old K=4 | +0.0011 | +0.0037 [-0.0066, +0.0065] | 8 / 15 |

The percentile ranges are descriptive. The cross-validation folds reuse training customers.

![Paired AP change and concentration of Experiment B contacts](paired_e6_and_contacts.png)

Each circle shows a fold's AP change and each diamond shows the median change.

## Cluster profiles and contact budget

The raw-feature profile uses all baseline customers. Each cell gives the median [first quartile, third quartile] among observed values and the share of cluster members with a recorded value.

| Feature | Cluster 0 | Cluster 1 | Cluster 2 | Cluster 3 | Cluster 4 |
|---|---:|---:|---:|---:|---:|
| recency_days | 2.000 [0.000, 4.000] · 100.0% | 1.000 [0.000, 2.000] · 100.0% | 1.000 [0.000, 3.000] · 100.0% | 7.000 [3.000, 12.000] · 100.0% | 1.000 [0.000, 3.000] · 100.0% |
| transaction_count_3m | 30.000 [19.000, 45.000] · 100.0% | 38.000 [27.000, 51.000] · 100.0% | 30.000 [20.000, 44.000] · 100.0% | 13.000 [8.000, 19.000] · 100.0% | 34.000 [22.000, 48.000] · 100.0% |
| transaction_amount_3m | 3,756.060 [2,327.658, 5,879.390] · 100.0% | 8,609.500 [5,106.520, 12,416.310] · 100.0% | 1,589.420 [921.560, 2,619.000] · 100.0% | 1,945.440 [927.935, 5,528.470] · 100.0% | 5,880.860 [2,301.200, 10,228.970] · 100.0% |
| avg_ending_balance_3m | 114,877.530 [21,872.583, 146,636.878] · 100.0% | 115,138.097 [39,582.687, 145,364.653] · 100.0% | 0.000 [0.000, 24.015] · 100.0% | 114,145.497 [75,578.670, 138,424.122] · 100.0% | 111,079.167 [20,929.903, 141,019.917] · 100.0% |
| app_share_3m | 0.503 [0.396, 0.609] · 100.0% | 0.533 [0.426, 0.633] · 100.0% | 0.548 [0.441, 0.643] · 100.0% | 0.500 [0.368, 0.636] · 99.7% | 0.526 [0.419, 0.625] · 100.0% |
| app_share_change | -0.040 [-0.125, 0.040] · 100.0% | -0.020 [-0.103, 0.060] · 100.0% | -0.022 [-0.110, 0.070] · 100.0% | -0.038 [-0.181, 0.100] · 99.6% | -0.029 [-0.111, 0.066] · 100.0% |
| inflow_change | -0.839 [-0.952, -0.636] · 100.0% | 0.018 [-0.045, 0.093] · 100.0% | 0.120 [-0.228, 0.641] · 99.9% | 0.005 [-0.250, 0.490] · 95.7% | 0.009 [-0.103, 0.157] · 99.2% |
| salary_loss_flag | 1.000 [1.000, 1.000] · 100.0% | 0.000 [0.000, 0.000] · 69.6% | — · 0.0% | 0.000 [0.000, 0.000] · 34.4% | 0.000 [0.000, 0.000] · 55.3% |
| transaction_change | 0.028 [-0.173, 0.240] · 100.0% | 0.154 [-0.029, 0.382] · 100.0% | 0.167 [-0.064, 0.430] · 100.0% | 0.074 [-0.200, 0.440] · 100.0% | 0.150 [-0.083, 0.375] · 100.0% |
| unresolved_issues | 0.000 [0.000, 0.000] · 100.0% | 0.000 [0.000, 0.000] · 100.0% | 0.000 [0.000, 0.000] · 100.0% | 0.000 [0.000, 0.000] · 100.0% | 1.000 [1.000, 1.000] · 100.0% |

Experiment A uses Kaggle churn labels and Experiment B uses simulated Q1 2025 churn labels. Both score the same held-out test customers. Participant share uses all test customers in each experiment as its denominator. Chosen share uses the experiment's top-decile contact list. Captures count observed positives within that list.

In Experiment B, **102 of 150 contacts** (68.0%) came from the payroll-interruption cluster. It represented 7.0% of the test cohort and supplied 27 of 33 captured positives.

| Experiment | Cluster | Test customers | Participant share | Actual churn | Mean score | Chosen | Chosen share | Captured / all positives in cluster |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 0 | 105 | 7.0% | 19.0% | 15.9% | 5 | 3.3% | 4 / 20 |
| A | 1 | 767 | 51.1% | 19.3% | 18.3% | 61 | 40.7% | 52 / 148 |
| A | 2 | 218 | 14.5% | 16.1% | 13.7% | 13 | 8.7% | 10 / 35 |
| A | 3 | 358 | 23.9% | 25.7% | 26.3% | 66 | 44.0% | 49 / 92 |
| A | 4 | 52 | 3.5% | 19.2% | 18.6% | 5 | 3.3% | 3 / 10 |
| B | 0 | 105 | 7.0% | 25.7% | 19.6% | 102 | 68.0% | 27 / 27 |
| B | 1 | 767 | 51.1% | 11.2% | 12.2% | 5 | 3.3% | 0 / 86 |
| B | 2 | 218 | 14.5% | 12.8% | 12.1% | 5 | 3.3% | 0 / 28 |
| B | 3 | 358 | 23.9% | 13.4% | 12.5% | 29 | 19.3% | 4 / 48 |
| B | 4 | 52 | 3.5% | 7.7% | 14.7% | 9 | 6.0% | 2 / 4 |

## Data files

- [Bootstrap ARI per run](bootstrap_runs.csv), [bootstrap cluster metrics per run](bootstrap_cluster_runs.csv), and [bootstrap intervals](bootstrap_intervals.csv)
- [Alternate histories](history_switches.csv) and [full cluster transition tables](history_transitions.csv)
- [Paired fold AP and deltas](e6_paired_folds.csv) and [paired comparison summary](e6_summary.csv)
- [Raw feature profiles](raw_profiles.csv) and [test contact outcomes](test_contact_profiles.csv)
