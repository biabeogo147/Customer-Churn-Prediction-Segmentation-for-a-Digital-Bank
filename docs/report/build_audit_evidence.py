"""Render the Module 4–5 audit CSV evidence as LaTeX tables."""

import csv
from pathlib import Path
import re


HERE = Path(__file__).resolve().parent
AUDIT = HERE.parents[1] / "04_model_development/output/audit"
DESTINATION = HERE / "assets/audit"
ESCAPES = {"&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#", "_": r"\_"}
DESIGNS = {
    "E1": "E1 profile", "E4_pruned": "E4 pruned", "E5_full": "E5 full", "E5_pruned": "E5 joint prune",
    "E5_drop_transaction_count_1m": "Drop Dec count", "E5_drop_monthly_inflow_sum_3m": "Drop Q4 inflow",
    "E5_drop_avg_ending_balance_3m": "Drop Q4 balance",
}
METRICS = {"average_precision": "AP", "roc_auc": "ROC AUC", "brier": "Brier", "recall_at_10": "Recall@10%"}
POLICIES = {"no_contact": "No contact", "random": "Random", "top_risk": "Top risk",
            "positive_expected_net": "Positive net"}
E6 = {"e5": "E5", "e6_old_k4": "E6 original K=4", "e6_aligned_k5": "E6 aligned K=5",
      "old_k4_minus_e5": "Original minus E5", "aligned_k5_minus_e5": "Aligned minus E5",
      "aligned_k5_minus_old_k4": "Aligned minus original"}
EN_DASH = "–"


def read(path):
    with (AUDIT / f"{path}.csv").open(newline="", encoding="utf-8-sig") as source:
        return list(csv.DictReader(source))


def escape(value):
    return re.sub(r"[&%$#_]", lambda match: ESCAPES[match[0]], str(value))


def number(value, places=3, delta=False):
    sign = "+" if delta else ""
    return f"{float(value):{sign}.{places}f}" if value != "" else EN_DASH


def percent(value, places=1):
    return f"{100 * float(value):.{places}f}%" if value != "" else EN_DASH


def span(row, keys, places=3, delta=False):
    return "[" + ", ".join(number(row[key], places, delta) for key in keys) + "]"


def table(filename, caption, label, layout, headers, rows, *, column_spacing=5):
    def line(row):
        return " & ".join(escape(value) for value in row) + r" \\"

    header = line(headers)
    lines = [rf"\begingroup\small\setlength{{\tabcolsep}}{{{column_spacing}pt}}", rf"\begin{{longtable}}{{{layout}}}",
             rf"\caption{{{escape(caption)}}}\label{{tab:{label}}}\\", r"\toprule", header, r"\midrule",
             r"\endfirsthead", r"\toprule", header, r"\midrule", r"\endhead", r"\midrule", r"\endfoot",
             r"\bottomrule", r"\endlastfoot", *(line(row) for row in rows), r"\end{longtable}", r"\endgroup"]
    (DESTINATION / f"{filename}.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")


def feature_tables():
    table("spearman", "Flagged Spearman correlations on the 7,000 training customers.", "audit-spearman", "llrr",
          ("First feature", "Second feature", "Spearman", "Overlap"),
          ((row["feature_a"], row["feature_b"], number(row["spearman_rho"], 4), row["overlap_rows"])
           for row in read("features/spearman_pairs")))
    table("feature_comparisons", "Paired AP differences across three five-fold repeats.", "audit-fe-cv", "cllrrrl",
          ("Exp.", "Design", "Reference", "Mean delta", "SD", "Wins", "Min and max"),
          ((row["experiment"], DESIGNS[row["design"]], DESIGNS[row["reference"]], number(row["mean_ap_delta"], 4, True),
            number(row["std_ap_delta"], 4), f'{row["wins"]}/{row["paired_folds"]}',
            span(row, ("min_ap_delta", "max_ap_delta"), 4, True)) for row in read("features/paired_comparisons")))
    table("feature_selection", "Validation AP and the selected fixed-LR feature design.", "audit-fe-val", "clrrl",
          ("Exp.", "Design", "Fields", "AP", "Decision"),
          ((row["experiment"], DESIGNS[row["design"]], row["n_features"], number(row["validation_ap"], 6),
            "Selected" if row["selected"] == "True" else "Context" if row["selection_candidate"] == "False"
            else "Eligible" if row["eligible"] == "True" else "Outside band") for row in read("features/validation_ap")))
    inventory = read("features/feature_inventory")
    table("feature_coverage", "Training-only coverage for the 29 candidate predictors.", "audit-fe-cov", "lrrr",
          ("Feature", "Observed", "Missing", "Missing share"),
          ((row["feature"], row["observed_rows"], row["missing_rows"], percent(row["missing_rate"], 2)) for row in inventory))
    folds = read("features/cv_folds")
    values = {(row["experiment"], row["seed"], row["fold"], row["design"]): row["fold_ap"] for row in folds}
    keys = sorted({(row["experiment"], row["seed"], row["fold"]) for row in folds})
    table("feature_folds", "Fixed-LR AP by experiment, seed, fold and feature design.", "audit-fe-folds", "crrrrrrrrr",
          ("Exp.", "Seed", "Fold", "E1", "E4P", "E5", "Dec", "Inflow", "Balance", "E5P"),
          ((*key, *(number(values[(*key, design)], 4) for design in
                    ("E1", "E4_pruned", "E5_full", "E5_drop_transaction_count_1m", "E5_drop_monthly_inflow_sum_3m",
                     "E5_drop_avg_ending_balance_3m", "E5_pruned"))) for key in keys))


def classification_tables():
    metrics = read("classification/metrics")
    table("class_metrics", "Ranking and calibration on the fixed 1,500-customer test set.", "audit-clf", "clrrrrrr",
          ("Exp.", "Score", "AP", "ROC AUC", "Brier", "Recall@10%", "Lift@10%", "Cases@10%"),
          ((row["experiment"], row["series"].title(), *(number(row[k], 4) for k in ("average_precision", "roc_auc", "brier")),
            percent(row["recall_at_10"]), number(row["lift_at_10"], 2), row["top_10_positives"]) for row in metrics))
    table("threshold_metrics", "Threshold and fixed-budget operating points on the test set.", "audit-threshold", "clrrrrrr",
          ("Exp.", "Score", "Threshold", "Contacted", "Precision", "Recall", "F1", "Prec.@10%"),
          ((row["experiment"], row["series"].title(), number(row["threshold"], 4),
            *(percent(row[k]) for k in ("contact_rate_at_threshold", "precision", "recall")), number(row["f1"]),
            percent(row["precision_at_10"])) for row in metrics))
    rows = read("classification/bootstrap")
    values = {(row["experiment"], row["metric"], row["series"]): row for row in rows}
    table("bootstrap", "Paired test bootstrap estimates and 95% percentile intervals.", "audit-bootstrap", "clrrr",
          ("Exp.", "Metric", "Model [interval]", "Baseline [interval]", "Difference [interval]"),
          ((exp, METRICS[metric], *(number(values[(exp, metric, series)]["estimate"], 4, delta) + " " +
              span(values[(exp, metric, series)], ("lower", "upper"), 4, delta)
              for series, delta in (("model", False), ("baseline", False), ("model_minus_baseline", True))))
           for exp in ("A", "B") for metric in METRICS))
    table("subgroups", "Test outcomes, mean predicted churn probability, global priority list and ranking metrics by group.",
          "audit-groups", "clrrrrrrrr",
          ("Exp.", "Group", "Size", "Cases", "Rate", "Mean score", "Priority", "AP", "ROC AUC", "Brier"),
          ((row["experiment"], row["group"], row["customers"], row["positives"], percent(row["observed_rate"]),
            percent(row["mean_score"]),
            f'{row["priority_contacts"]} ({percent(row["priority_rate"])})',
            *(number(row[k]) for k in ("average_precision", "roc_auc", "brier"))) for row in read("classification/subgroups")),
          column_spacing=4)
    table("calibration", "Observed and estimated churn probability within each score bin.", "audit-bins", "clrrrrr",
          ("Exp.", "Series", "Bin", "Customers", "Cases", "Observed", "Mean score"),
          ((row["experiment"], row["series"].title(), row["bin"], row["customers"], row["positives"],
            percent(row["observed_rate"], 2), percent(row["mean_score"], 2)) for row in read("classification/calibration_bins")))
    table("class_sensitivity", "Frozen B pipeline scored on the same test IDs in all nine scenarios.", "audit-seeds", "rrrrrrrr",
          ("History", "Target", "Cases", "AP", "ROC AUC", "Brier", "Cases@10%", "Recall@10%"),
          ((row["history_seed"], row["target_seed"], row["positives"],
            *(number(row[k], 4) for k in ("average_precision", "roc_auc", "brier")), row["top_10_positives"],
            percent(row["recall_at_10"])) for row in read("classification/sensitivity_B")))


def segment_tables():
    intervals = {(row["metric"], row["cluster_id"]): row for row in read("segments/bootstrap_intervals")}
    table("segment_bootstrap", "Cluster overlap and size over 50 bootstrap fits on a fixed validation cohort.",
          "audit-seg-stability", "crrrr", ("Cluster", "Jaccard", "Jaccard percentiles", "Size share", "Size percentiles"),
          ((cluster, number(intervals[("jaccard", cluster)]["median"]),
            span(intervals[("jaccard", cluster)], ("p025", "p975")), percent(intervals[("validation_share", cluster)]["median"]),
            "[" + ", ".join(percent(intervals[("validation_share", cluster)][k]) for k in ("p025", "p975")) + "]")
           for cluster in "01234"))
    table("segment_histories", "Changes in the frozen K=5 segmentation after resimulating history.",
          "audit-seg-history", "rrrrr", ("History seed", "Matched test IDs", "Switched IDs", "Switch rate", "ARI"),
          ((row["seed"], row["matched_n"], row["switched_n"], percent(row["switch_rate"]), number(row["ari"]))
           for row in read("segments/history_switches")))
    table("segment_e6", "Experiment B ablation with and without fold-local cluster features.", "audit-e6", "lrrr",
          ("Design or difference", "Mean AP or delta", "Empirical percentiles", "Positive folds"),
          ((E6[row["metric"]], number(row["mean"], 4, "minus" in row["metric"]), span(row, ("p025", "p975"), 4),
            f'{row["positive_delta_folds"]}/{row["folds"]}' if row["positive_delta_folds"] else EN_DASH)
           for row in read("segments/e6_summary")))
    table("segment_folds", "Matched Experiment B fold scores and AP differences after adding cluster IDs.",
          "audit-e6-folds", "rrrrrrr", ("Seed", "Fold", "E5", "Original K=4", "Aligned K=5", "K=4 minus E5", "K=5 minus E5"),
          ((row["seed"], row["fold"], *(number(row[k], 4) for k in ("e5", "e6_old_k4", "e6_aligned_k5")),
            *(number(row[k], 4, True) for k in ("old_k4_minus_e5", "aligned_k5_minus_e5")))
           for row in read("segments/e6_paired_folds")))
    table("segment_contacts", "Churn outcomes and the highest-risk outreach list by test segment.", "audit-seg-contact",
          "ccrrrrrr", ("Exp.", "Cluster", "Customers", "Churn rate", "Mean score", "Contacts", "Contact share", "Cases"),
          ((row["experiment"], row["cluster_id"], row["participants_n"], percent(row["test_churn_rate"]),
            percent(row["mean_score"]), row["chosen_n"], percent(row["chosen_share"]),
            f'{row["captured_n"]}/{row["positives_n"]}') for row in read("segments/test_contact_profiles")))
    table("segment_profiles", "Raw distributions and coverage of the ten clustering inputs by cluster.",
          "audit-seg-profiles", "clrrrrr", ("Cluster", "Feature", "Observed", "Coverage", "Median", "Q1", "Q3"),
          ((row["cluster_id"], row["feature"], row["observed_n"], percent(row["coverage"]),
            *(number(row[k], 2) for k in ("median", "q25", "q75"))) for row in read("segments/raw_profiles")))


def retention_tables():
    rows = read("retention/base_policy_summary")
    table("retention_base", "Base-case policy comparison. Monetary amounts are in euros per quarter.", "audit-retention",
          "lrrrrrr", ("Policy", "Contacts", "Cost", "Gross", "Net", "Cases", "Largest share"),
          ((POLICIES[row["policy"]], row["contacts"], *(number(row[k], 2) for k in
              ("contact_cost_eur", "gross_expected_benefit_eur", "net_expected_benefit_eur", "observed_churn_count")),
            f'{row["main_cluster_id"]} ({percent(row["main_cluster_share"])})' if row["main_cluster_id"] else EN_DASH) for row in rows))
    table("retention_sensitivity", "Preferred policy, outreach and expected net contribution in all 27 scenarios.",
          "audit-retention-grid", "rrrlrr", ("Margin", "Effect", "Cost (EUR)", "Policy", "Contacts", "Net (EUR)"),
          ((percent(row["margin"], 3), percent(row["relative_effect"], 0), number(row["cost_eur"], 0),
            POLICIES[row["preferred_policy"]], row["positive_contacts"], number(row["best_net_expected_benefit_eur"], 2))
           for row in read("retention/sensitivity_winners")))


if __name__ == "__main__":
    DESTINATION.mkdir(parents=True, exist_ok=True)
    feature_tables()
    classification_tables()
    segment_tables()
    retention_tables()
