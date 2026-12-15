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


def table_row(row):
    return " & ".join(escape(value) for value in row)


def write_table_rows(filename, rows):
    # The enclosing LaTeX table ends the final row before drawing the bottom rule.
    row_separator = r" \\" + "\n"
    (DESTINATION / f"{filename}.tex").write_text(
        row_separator.join(map(table_row, rows)) + "\n", encoding="utf-8", newline="\n"
    )


def feature_tables():
    write_table_rows(
        "spearman",
        ((row["feature_a"], row["feature_b"], number(row["spearman_rho"], 4), f'{int(row["overlap_rows"]):,}')
         for row in read("features/spearman_pairs")),
    )
    write_table_rows(
        "feature_comparisons",
        ((row["experiment"], DESIGNS[row["design"]], DESIGNS[row["reference"]], number(row["mean_ap_delta"], 4, True),
          number(row["std_ap_delta"], 4), f'{row["wins"]}/{row["paired_folds"]}',
          span(row, ("min_ap_delta", "max_ap_delta"), 4, True)) for row in read("features/paired_comparisons")),
    )
    write_table_rows(
        "feature_selection",
        ((row["experiment"], DESIGNS[row["design"]], row["n_features"], number(row["validation_ap"], 6),
          "Selected" if row["selected"] == "True" else "Reference" if row["selection_candidate"] == "False"
          else "Eligible" if row["eligible"] == "True" else "Outside threshold")
         for row in read("features/validation_ap")),
    )
    inventory = read("features/feature_inventory")
    write_table_rows(
        "feature_coverage",
        ((row["feature"], row["observed_rows"], row["missing_rows"], percent(row["missing_rate"], 2)) for row in inventory),
    )
    folds = read("features/cv_folds")
    values = {(row["experiment"], row["seed"], row["fold"], row["design"]): row["fold_ap"] for row in folds}
    keys = sorted({(row["experiment"], row["seed"], row["fold"]) for row in folds})
    write_table_rows(
        "feature_folds",
        ((*key, *(number(values[(*key, design)], 4) for design in
                  ("E1", "E4_pruned", "E5_full", "E5_drop_transaction_count_1m", "E5_drop_monthly_inflow_sum_3m",
                   "E5_drop_avg_ending_balance_3m", "E5_pruned"))) for key in keys),
    )


def classification_tables():
    metrics = read("classification/metrics")
    write_table_rows(
        "class_metrics",
        ((row["experiment"], row["series"].title(), *(number(row[k], 4) for k in ("average_precision", "roc_auc", "brier")),
          percent(row["recall_at_10"]), number(row["lift_at_10"], 2), row["top_10_positives"]) for row in metrics),
    )
    write_table_rows(
        "threshold_metrics",
        ((row["experiment"], row["series"].title(), number(row["threshold"], 4),
          *(percent(row[k]) for k in ("contact_rate_at_threshold", "precision", "recall")), number(row["f1"]),
          percent(row["precision_at_10"])) for row in metrics),
    )
    rows = read("classification/bootstrap")
    values = {(row["experiment"], row["metric"], row["series"]): row for row in rows}
    write_table_rows(
        "bootstrap",
        ((exp, METRICS[metric], *(number(values[(exp, metric, series)]["estimate"], 4, delta) + " " +
            span(values[(exp, metric, series)], ("lower", "upper"), 4, delta)
            for series, delta in (("model", False), ("baseline", False), ("model_minus_baseline", True))))
         for exp in ("A", "B") for metric in METRICS),
    )
    write_table_rows(
        "subgroups",
        ((row["experiment"], row["group"], row["customers"], row["positives"], percent(row["observed_rate"]),
          percent(row["mean_score"]),
          f'{row["priority_contacts"]} ({percent(row["priority_rate"])})',
          *(number(row[k]) for k in ("average_precision", "roc_auc", "brier"))) for row in read("classification/subgroups")),
    )
    write_table_rows(
        "calibration",
        ((row["experiment"], row["series"].title(), row["bin"], row["customers"], row["positives"],
          percent(row["observed_rate"], 2), percent(row["mean_score"], 2)) for row in read("classification/calibration_bins")),
    )
    write_table_rows(
        "class_sensitivity",
        ((row["history_seed"], row["target_seed"], row["positives"],
          *(number(row[k], 4) for k in ("average_precision", "roc_auc", "brier")), row["top_10_positives"],
          percent(row["recall_at_10"])) for row in read("classification/sensitivity_B")),
    )


def segment_tables():
    intervals = {(row["metric"], row["cluster_id"]): row for row in read("segments/bootstrap_intervals")}
    write_table_rows(
        "segment_bootstrap",
        ((cluster, number(intervals[("jaccard", cluster)]["median"]),
          span(intervals[("jaccard", cluster)], ("p025", "p975")), percent(intervals[("validation_share", cluster)]["median"]),
          "[" + ", ".join(percent(intervals[("validation_share", cluster)][k]) for k in ("p025", "p975")) + "]")
         for cluster in "01234"),
    )
    write_table_rows(
        "segment_histories",
        ((row["seed"], row["matched_n"], row["switched_n"], percent(row["switch_rate"]), number(row["ari"]))
         for row in read("segments/history_switches")),
    )
    write_table_rows(
        "segment_e6",
        ((E6[row["metric"]], number(row["mean"], 4, "minus" in row["metric"]), span(row, ("p025", "p975"), 4),
          f'{row["positive_delta_folds"]}/{row["folds"]}' if row["positive_delta_folds"] else EN_DASH)
         for row in read("segments/e6_summary")),
    )
    write_table_rows(
        "segment_folds",
        ((row["seed"], row["fold"], *(number(row[k], 4) for k in ("e5", "e6_old_k4", "e6_aligned_k5")),
          *(number(row[k], 4, True) for k in ("old_k4_minus_e5", "aligned_k5_minus_e5")))
         for row in read("segments/e6_paired_folds")),
    )
    write_table_rows(
        "segment_contacts",
        ((row["experiment"], row["cluster_id"], row["participants_n"], percent(row["test_churn_rate"]),
          percent(row["mean_score"]), row["chosen_n"], percent(row["chosen_share"]),
          f'{row["captured_n"]}/{row["positives_n"]}') for row in read("segments/test_contact_profiles")),
    )
    write_table_rows(
        "segment_profiles",
        ((row["cluster_id"], row["feature"], row["observed_n"], percent(row["coverage"]),
          *(number(row[k], 2) for k in ("median", "q25", "q75"))) for row in read("segments/raw_profiles")),
    )


def retention_tables():
    rows = read("retention/base_policy_summary")
    write_table_rows(
        "retention_base",
        ((POLICIES[row["policy"]], row["contacts"], *(number(row[k], 2) for k in
            ("contact_cost_eur", "gross_expected_benefit_eur", "net_expected_benefit_eur", "observed_churn_count")),
          f'{row["main_cluster_id"]} ({percent(row["main_cluster_share"])})' if row["main_cluster_id"] else EN_DASH) for row in rows),
    )
    write_table_rows(
        "retention_sensitivity",
        ((percent(row["margin"], 3), percent(row["relative_effect"], 0), number(row["cost_eur"], 0),
          POLICIES[row["preferred_policy"]], row["positive_contacts"], number(row["best_net_expected_benefit_eur"], 2))
         for row in read("retention/sensitivity_winners")),
    )


if __name__ == "__main__":
    DESTINATION.mkdir(parents=True, exist_ok=True)
    feature_tables()
    classification_tables()
    segment_tables()
    retention_tables()
