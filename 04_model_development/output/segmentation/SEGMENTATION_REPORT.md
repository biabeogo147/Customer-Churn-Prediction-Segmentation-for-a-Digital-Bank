# Customer Segmentation

K-means selected **5 segments** with seed 42. The selected K is the smallest accepted candidate within 0.02 of the best accepted silhouette.

## Fitting and selection

The split contains 7,000 training, 1,500 validation, and 1,500 test customers. The model uses ten customer features from the December 2024 snapshot. Its inputs are recency, transaction count and amount, average ending balance, app share and its change, inflow change, salary loss, transaction change, and unresolved issues.

Median imputation, log1p for the five nonnegative recency, count, amount, balance and backlog fields, and standardization were fitted on training customers. Each K from 2 through 8 used five seeds from 42 through 46 with ten K-means initializations per seed.

Validation silhouette is the median across seeds. Stability is the median adjusted Rand index over the ten pairs of validation assignments. Minimum share is the smallest cluster share across training and validation predictions for all five seeds. Accepted candidates have at least 3% minimum share and at least 0.75 median adjusted Rand index. Among runs for the selected K, the seed has the highest validation silhouette, using the lowest seed for identical scores.

| K | Validation silhouette | Median pairwise ARI | Minimum cluster share | Accepted |
|---:|---:|---:|---:|---|
| 2 | 0.195 | 0.992 | 34.2% | Yes |
| 3 | 0.229 | 0.980 | 6.3% | Yes |
| 4 | 0.235 | 0.625 | 3.7% | No |
| 5 | 0.260 | 0.998 | 3.7% | Yes |
| 6 | 0.261 | 0.997 | 3.6% | Yes |
| 7 | 0.245 | 0.993 | 3.7% | Yes |
| 8 | 0.179 | 0.996 | 3.7% | Yes |

![Validation selection plot](cluster_selection.png)

The chosen pipeline's test silhouette was 0.264. The held-out test partition was evaluated after selecting the pipeline, without refitting. Reloading the saved pipeline reproduced all assignments.

## Hierarchical comparison

Ward linkage used a fixed seed-42 sample of 2,000 transformed training customers and was cut at K=5. On that sample, Ward silhouette was 0.277, K-means silhouette was 0.260, and the adjusted Rand index between them was 0.602.

![Truncated Ward dendrogram](hierarchical_dendrogram.png)

## Segment profiles

Persona names use the largest qualifying training mean shift among the listed behaviors. The regular-use description applies when no directional shift exceeds 0.20 training standard deviations. Counts and native means and medians in `profiles.csv` describe assigned customers across all three partitions. A salary-loss mean is the share among observed, eligible customers. Actions are hypotheses for follow-up in the simulated data.

| Cluster | Persona | Customers | Share | Proposed action |
|---:|---|---:|---:|---|
| 0 | Payroll interruption | 620 | 6.2% | Check whether payroll routing changed and offer help restoring direct deposit. |
| 1 | Established active customers | 5,225 | 52.2% | Maintain service quality and offer card or savings features aligned to observed use. |
| 2 | Regular account use | 1,460 | 14.6% | Continue standard service and monitor changes in account usage. |
| 3 | Low recent engagement | 2,326 | 23.3% | Ask about recent usage barriers and offer a short guided reactivation. |
| 4 | Support backlog | 369 | 3.7% | Assign open cases for follow-up and contact customers after resolution. |

![Training profile mean shifts](cluster_profiles.png)

`assignments.csv` gives one cluster per customer. `selection.csv` summarizes candidates and `seed_runs.csv` records scores by seed. `segmentation_pipeline.joblib` accepts the ten named model fields for prediction.
