# Module 4–5 audit evidence

The four audits use the reference v2 snapshot dated 31 December 2024 and the saved 7,000/1,500/1,500 customer split. Alternate histories retain the same customer IDs. The reference classification and clustering artifacts live one level above this directory.

| Audit | Evidence |
|---|---|
| Feature coverage and redundancy | [Protocol and findings](features/FEATURE_AUDIT.md) · [29-field inventory](features/feature_inventory.csv) · [Spearman screen](features/spearman_pairs.csv) · [Fold scores](features/cv_folds.csv) · [Paired differences](features/paired_comparisons.csv) · [Validation choices](features/validation_ap.csv) |
| Classification | [Model and constant baseline](classification/metrics.csv) · [Paired bootstrap intervals](classification/bootstrap.csv) · [Subgroups](classification/subgroups.csv) · [Calibration bins](classification/calibration_bins.csv) · [Calibration chart](classification/calibration_audit.png) · [Nine B scenarios](classification/sensitivity_B.csv) · [Sensitivity chart](classification/sensitivity_B.png) |
| Customer segmentation | [Protocol and findings](segments/SEGMENT_AUDIT.md) · [Bootstrap intervals](segments/bootstrap_intervals.csv) · [Assignment transitions](segments/history_transitions.csv) · [E5 versus E6 by fold](segments/e6_paired_folds.csv) · [Raw profiles](segments/raw_profiles.csv) · [Test contact profiles](segments/test_contact_profiles.csv) |
| Retention economics | [Protocol and findings](retention/REPORT.md) · [Base policies](retention/base_policy_summary.csv) · [Scenario grid](retention/sensitivity_grid.csv) · [Preferred policies](retention/sensitivity_winners.csv) · [Policy changes](retention/sensitivity_switches.csv) |

Training AP changes describe ablation performance on repeated folds of one customer pool. Paired test bootstrap intervals condition on the saved models. Seed sensitivity measures variation within simulation, and retention economics depends on an assumed relative risk reduction. [Report methods and build guide](../../../docs/report/README.md)
