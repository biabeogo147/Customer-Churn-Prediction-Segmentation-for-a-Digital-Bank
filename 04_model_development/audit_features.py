"""Audit feature coverage, redundancy, and ablations on the saved customer splits."""

import argparse
from itertools import combinations
from pathlib import Path

import matplotlib
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import Pipeline
from threadpoolctl import threadpool_limits

from train_classifiers import ABLATION, GROUPS, SIMULATED_TARGET, preprocess

matplotlib.use("Agg")
import matplotlib.pyplot as plt


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
FEATURE_DIR = ROOT / "03_feature_engineering" / "output"
DEFAULT_DICTIONARY = FEATURE_DIR / "FEATURE_DICTIONARY.md"
MODEL_DIR = HERE / "output"
EXPERIMENTS = (("A", "churn"), ("B", SIMULATED_TARGET))
CV_SEEDS = (42, 43, 44)
CV_SPLITS = 5
MIN_OVERLAP = 500
MIN_ABS_RHO = 0.90
VALIDATION_TOLERANCE = 0.005

# Definitions come from the feature dictionary. These descriptors annotate the audit.
FEATURE_METADATA = {
    # feature: (unit, observation window, business meaning)
    "age": ("years", "Kaggle profile", "Customer life stage"),
    "tenure": ("years", "Kaggle profile", "Length of the customer relationship"),
    "credit_score": ("score points", "Kaggle profile", "Credit standing"),
    "products_number": ("products", "Kaggle profile", "Breadth of the banking relationship"),
    "credit_card": ("binary flag", "Kaggle profile", "Credit card ownership"),
    "active_member": ("binary flag", "Kaggle profile", "Membership activity recorded in Kaggle"),
    "balance": ("EUR", "Kaggle profile / January initialization", "Balance at the start of the simulation"),
    "estimated_salary": ("EUR", "Kaggle profile", "Estimated income"),
    "recency_days": ("days", "Jan–Dec through 31 Dec 2024", "Time since the last successful transaction"),
    "transaction_count_3m": ("transactions", "Oct–Dec 2024", "Quarterly usage frequency"),
    "transaction_amount_3m": ("EUR", "Oct–Dec 2024", "Gross quarterly transaction volume"),
    "avg_transaction_value_3m": ("EUR per transaction", "Oct–Dec 2024", "Typical transaction size"),
    "transaction_count_1m": ("transactions", "Dec 2024", "Usage frequency in the latest month"),
    "transaction_trend_6m": ("transactions per month", "Jul–Dec 2024", "Direction and pace of activity change"),
    "inactive_months_3m": ("months", "Oct–Dec 2024", "Months with no successful transactions"),
    "transaction_change": ("relative change as a fraction", "Oct–Dec vs Jun–Aug 2024",
                           "Change in activity against the pre-incident baseline"),
    "login_change": ("relative change as a fraction", "Oct–Dec vs Jun–Aug 2024", "Change in app engagement"),
    "app_share_3m": ("fraction", "Oct–Dec 2024", "Reliance on the app as a transaction channel"),
    "app_share_change": ("fractional difference; 0.10 = 10 pp", "Oct–Dec vs Jun–Aug 2024",
                         "Shift in app channel usage"),
    "incident_failure_rate": ("fraction", "Sep 2024", "Share of app attempts that failed during the incident"),
    "app_failure_rate_3m": ("fraction", "Oct–Dec 2024", "App friction after the incident"),
    "tickets_opened_3m": ("tickets", "Oct–Dec 2024", "Demand for customer support"),
    "unresolved_issues": ("tickets", "31 Dec 2024", "Support backlog at the cutoff"),
    "recovery_status": ("category", "Jun–Aug baseline, Sep eligibility, Oct–Dec recovery, 2024",
                        "Whether an eligible customer returned to baseline activity"),
    "monthly_inflow_sum_3m": ("EUR", "Oct–Dec 2024", "Money entering the account during the quarter"),
    "inflow_change": ("relative change as a fraction", "Oct–Dec vs Jun–Aug 2024",
                      "Change in funding activity against the pre-incident baseline"),
    "avg_ending_balance_3m": ("EUR", "Oct–Dec 2024", "Typical month-end account balance in Q4"),
    "ending_balance_delta": ("EUR", "Dec vs Aug month-end 2024", "Change in account holdings since baseline"),
    "salary_loss_flag": ("binary flag", "Jun–Aug eligibility, Oct–Dec check, 2024",
                         "Interrupted salary deposits among previously regular recipients"),
}
MISSING_MEANINGS = {
    "recency_days": "No successful transaction date observed in 2024",
    "avg_transaction_value_3m": "No successful transactions in Oct–Dec",
    "transaction_change": "Zero successful transactions in the Jun–Aug baseline",
    "login_change": "Fewer than two observed login counts in either window or zero mean baseline logins",
    "app_share_3m": "No successful transactions in Oct–Dec",
    "app_share_change": "No successful transactions in at least one comparison window",
    "incident_failure_rate": "Zero app attempts in Sep",
    "app_failure_rate_3m": "Zero app attempts in Oct–Dec",
    "inflow_change": "Zero total inflow in the Jun–Aug baseline",
    "salary_loss_flag": "Ineligible with fewer than two salary receipts in Jun–Aug",
}

DROPS = {
    "transaction_count_1m": (
        "transaction_count_3m",
        "The three-month window measures recent activity with less dependence on December alone.",
    ),
    "monthly_inflow_sum_3m": (
        "transaction_amount_3m",
        "Gross Q4 amount represents monetary activity, and `inflow_change` captures funding direction and magnitude.",
    ),
    "avg_ending_balance_3m": (
        "balance",
        "The profile balance supplies a starting level, and `ending_balance_delta` captures the August-to-December change.",
    ),
}
E5_CANDIDATES = ("E5_full", *(f"E5_drop_{name}" for name in DROPS), "E5_pruned")
COMPARISONS = (
    *((design, "E5_full") for design in E5_CANDIDATES[1:]),
    ("E5_pruned", "E4_pruned"),
    ("E5_full", "E1"),
)
COMPARISON_LABELS = [
    "Drop December count",
    "Drop Q4 inflow sum",
    "Drop Q4 mean balance",
    "Drop all three",
    "Add pruned finance to E4",
]


def load_definitions(path):
    definitions = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("| `"):
            feature, definition, _ = line.strip("|").split("|")
            definitions[feature.strip().strip("`")] = definition.strip()
    missing = set(ABLATION[-1]) - definitions.keys()
    if missing:
        raise ValueError(f"Missing feature definitions in {path}: {', '.join(sorted(missing))}")
    return definitions


def inventory(train, definitions):
    rows = []
    families = ("Kaggle profile", "RFM", "Behavior", "Service", "Finance")
    for family, features in zip(families, GROUPS, strict=True):
        for feature in features:
            unit, window, meaning = FEATURE_METADATA[feature]
            missing = train[feature].isna()
            rows.append({
                "family": family, "feature": feature, "definition": definitions[feature], "unit": unit,
                "window": window, "business_meaning": meaning, "train_rows": len(train),
                "observed_rows": int((~missing).sum()), "missing_rows": int(missing.sum()),
                "missing_rate": missing.mean(),
                "missing_meaning": MISSING_MEANINGS.get(feature, "No structural missingness in the feature definition"),
            })
    return pd.DataFrame(rows)


def redundant_pairs(train):
    numeric = train.select_dtypes(include="number")
    correlations = numeric.corr(method="spearman", min_periods=MIN_OVERLAP)
    observed = numeric.notna().astype("int64")
    overlap = observed.T @ observed
    columns = ("feature_a", "feature_b", "spearman_rho", "abs_spearman_rho", "overlap_rows")
    hits = []
    for left, right in combinations(numeric, 2):
        rho = correlations.at[left, right]
        if abs(rho) >= MIN_ABS_RHO:
            hits.append((left, right, rho, abs(rho), overlap.at[left, right]))
    return pd.DataFrame(hits, columns=columns).sort_values("abs_spearman_rho", ascending=False, ignore_index=True)


def feature_designs():
    full = ABLATION[-1]
    return {
        "E1": ABLATION[0],
        "E5_full": full,
        **{f"E5_drop_{drop}": [name for name in full if name != drop] for drop in DROPS},
        "E4_pruned": [name for name in ABLATION[-2] if name not in DROPS],
        "E5_pruned": [name for name in full if name not in DROPS],
    }


def audit_partitions(features, splits, simulated, customers):
    inputs = {"features": features, "splits": splits, "simulated target": simulated, "Kaggle": customers}
    for name, frame in inputs.items():
        if frame.customer_id.isna().any() or not frame.customer_id.is_unique:
            raise ValueError(f"{name} requires unique, nonmissing customer IDs.")
        if set(frame.customer_id) != set(features.customer_id):
            raise ValueError(f"{name} must match the feature table's customer IDs.")
    if set(splits.split) != {"train", "validation", "test"}:
        raise ValueError("The saved splits require train, validation, and test partitions.")
    analysis_ids = splits.loc[splits.split.isin(["train", "validation"])]
    analysis = analysis_ids.merge(features, on="customer_id", validate="one_to_one")
    for target_frame in (simulated, customers):
        analysis = analysis.merge(target_frame, on="customer_id", validate="one_to_one")
    analysis = analysis.sort_values("customer_id").reset_index(drop=True)
    for _, target in EXPERIMENTS:
        if not analysis[target].isin([0, 1]).all():
            raise ValueError(f"{target} must be binary on the train and validation partitions.")
    return analysis.loc[analysis.split.eq("train")], analysis.loc[analysis.split.eq("validation")]


def model_ap(train, evaluation, target, columns):
    model = Pipeline([
        ("preprocess", preprocess(columns, scale=True)),
        ("model", LogisticRegression(C=1, max_iter=1500)),
    ])
    model.fit(train[columns], train[target])
    return average_precision_score(evaluation[target], model.predict_proba(evaluation[columns])[:, 1])


def cross_validation(train, target, experiment, designs):
    rows = []
    for seed in CV_SEEDS:
        splitter = StratifiedKFold(n_splits=CV_SPLITS, shuffle=True, random_state=seed)
        for fold, (fit_idx, eval_idx) in enumerate(splitter.split(train, train[target]), start=1):
            fit, evaluation = train.iloc[fit_idx], train.iloc[eval_idx]
            for design, columns in designs.items():
                rows.append({
                    "experiment": experiment, "seed": seed, "fold": fold, "design": design,
                    "n_features": len(columns), "fold_fit_rows": len(fit), "fold_eval_rows": len(evaluation),
                    "fold_eval_positives": int(evaluation[target].sum()),
                    "fold_ap": model_ap(fit, evaluation, target, columns),
                })
    return pd.DataFrame(rows)


def compare_folds(folds, comparisons):
    paired = folds.pivot(index=["experiment", "seed", "fold"], columns="design", values="fold_ap")
    rows = []
    for experiment, scores in paired.groupby(level="experiment"):
        for design, reference in comparisons:
            scores_for_pair = scores[[design, reference]]
            if scores_for_pair.isna().any().any():
                raise ValueError(f"Folds must match for {experiment}, {design}, and {reference}.")
            delta = scores[design] - scores[reference]
            rows.append({
                "experiment": experiment, "design": design, "reference": reference, "paired_folds": len(delta),
                "design_mean_ap": scores[design].mean(), "reference_mean_ap": scores[reference].mean(),
                "mean_ap_delta": delta.mean(), "std_ap_delta": delta.std(),
                "min_ap_delta": delta.min(), "max_ap_delta": delta.max(),
                "wins": int(delta.gt(0).sum()), "ties": int(delta.eq(0).sum()), "losses": int(delta.lt(0).sum()),
            })
    return pd.DataFrame(rows)


def mark_validation_selection(validation):
    scores = validation.copy()
    scores["selection_candidate"] = scores.design.isin(E5_CANDIDATES)
    scores["best_candidate_ap"] = (
        scores.validation_ap.where(scores.selection_candidate).groupby(scores.experiment).transform("max")
    )
    scores["ap_below_best"] = scores.best_candidate_ap - scores.validation_ap
    scores["eligible"] = scores.selection_candidate & scores.ap_below_best.le(VALIDATION_TOLERANCE + 1e-12)
    preferred = scores.loc[scores.eligible].sort_values(
        ["n_features", "validation_ap", "design"], ascending=[True, False, True],
    )
    chosen = preferred.drop_duplicates("experiment").index
    return scores.assign(selected=scores.index.isin(chosen))


def plot_deltas(comparisons, path):
    figure, axes = plt.subplots(1, 2, figsize=(10.5, 3.9), sharey=True, layout="constrained")
    for ax, (experiment, _) in zip(axes, EXPERIMENTS, strict=True):
        data = comparisons.loc[comparisons.experiment.eq(experiment) & comparisons.reference.ne("E1")]
        positions = range(len(COMPARISON_LABELS))
        color = "#0E5B68" if experiment == "A" else "#9A4B21"
        ax.axvline(0, color="#63717B", linewidth=1, linestyle="--", zorder=1)
        ax.hlines(positions, data.min_ap_delta, data.max_ap_delta, color=color, alpha=0.45, linewidth=2)
        ax.scatter(data.mean_ap_delta, positions, color=color, s=39, zorder=2)
        ax.set_yticks(positions, COMPARISON_LABELS)
        ax.set_title("A · Kaggle benchmark" if experiment == "A" else "B · Simulated next-quarter churn")
        ax.set_xlabel("Average precision difference")
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.tick_params(axis="y", length=0)
        ax.grid(axis="x", alpha=0.16)
        ax.margins(y=0.18)
    axes[0].invert_yaxis()
    figure.suptitle(
        "Feature ablations across 15 paired folds\n"
        "Dots show means and lines show fold ranges. Horizontal scales differ."
    )
    figure.savefig(path, dpi=180)
    plt.close(figure)


def write_report(destination, train, validation, feature_inventory, pairs, comparisons, selection):
    lines = [
        "# Feature audit", "",
        f"The audit uses the 31 December 2024 snapshot and the saved customer partitions. "
        f"The feature inventory, redundancy screen, and cross-validation use {len(train):,} training customers. "
        f"The final ablation choice uses {len(validation):,} validation customers. Test customers stay held out.", "",
        "Experiment A uses the Kaggle churn label and simulated 2024 behavioral features. It measures how well "
        "the retrospective benchmark can recover the Kaggle label. Experiment B uses the simulated Q1 2025 churn "
        "label, whose generation uses selected financial and behavioral features.", "",
        "## Training coverage", "",
        f"The inventory covers all {len(feature_inventory)} candidate fields in five feature groups. It records "
        "the feature dictionary definition, unit, observation window, interpretation, and observed and missing "
        "counts in [feature_inventory.csv](feature_inventory.csv).", "",
        "Three structural causes of missing values are a zero denominator, insufficient observed login coverage, "
        "and lack of baseline salary eligibility. A failure rate is undefined when the customer made no attempts. "
        "Login change requires two observed months in each window and a positive baseline mean. "
        "The salary-loss flag requires salary deposits in at least two baseline months. "
        "The shared preprocessing handles these blanks with fold-fitted median imputation and missingness indicators. "
        "Observed zeros remain eligible inputs.", "",
        "| Feature with missing values | Training blanks | Rate | Condition |",
        "| --- | ---: | ---: | --- |",
    ]
    missing = feature_inventory.loc[feature_inventory.missing_rows.gt(0)].sort_values("missing_rows", ascending=False)
    for row in missing.itertuples(index=False):
        lines.append(f"| `{row.feature}` | {row.missing_rows:,} | {row.missing_rate:.2%} | {row.missing_meaning} |")
    lines.extend([
        "", "## Redundancy and pruning", "",
        f"The screen flags numeric pairs with absolute Spearman rho of at least {MIN_ABS_RHO:.2f} and "
        f"{MIN_OVERLAP} or more jointly observed training customers. "
        "The audit ranks the jointly observed values for each pair. "
        "Recovery status is categorical and the screen excludes it.", "",
        "| Field A | Field B | Spearman rho | Overlap |", "| --- | --- | ---: | ---: |",
    ])
    for row in pairs.itertuples(index=False):
        lines.append(f"| `{row.feature_a}` | `{row.feature_b}` | {row.spearman_rho:.6f} | {row.overlap_rows:,} |")
    lines.append("")
    for feature, (retained, reason) in DROPS.items():
        lines.append(f"- The proposed prune drops `{feature}` and retains `{retained}`. {reason}")
    lines.extend([
        "", "## Paired LR ablations", "",
        "Each experiment uses five stratified folds per seed (42, 43, and 44) from its own training labels. "
        "Every design uses identical fold membership within an experiment and fixed logistic regression "
        "(C = 1). Preprocessing is fitted inside each fold. E1 is the eight-field Kaggle profile reference. "
        "E4 pruned and E5 pruned share the same 23 profile, RFM, behavior, and service fields. "
        "E5 pruned adds inflow change, balance delta, and salary loss.", "",
        "Each delta is design AP minus reference AP for the same fold. The sample standard deviation, range, and "
        "win/tie/loss counts describe variation across the repeated folds. "
        "The folds reuse customers across seeds, so the ranges are descriptive.", "",
        "| Experiment | Design | Reference | Design mean AP | Reference mean AP | Mean delta | SD | Range | W/T/L |",
        "| --- | --- | --- | ---: | ---: | ---: | ---: | --- | ---: |",
    ])
    for row in comparisons.itertuples(index=False):
        lines.append(
            f"| {row.experiment} | `{row.design}` | `{row.reference}` | {row.design_mean_ap:.6f} | "
            f"{row.reference_mean_ap:.6f} | {row.mean_ap_delta:+.6f} | {row.std_ap_delta:.6f} | "
            f"{row.min_ap_delta:+.6f} to {row.max_ap_delta:+.6f} | {row.wins}/{row.ties}/{row.losses} |"
        )
    lines.extend([
        "", "![Paired fold AP differences, means and ranges](paired_ap_deltas.png)", "",
        "## Validation selection", "",
        "For each experiment, every design is fitted once on all training customers and scored on held-out "
        "validation customers. The selection considers full E5, each single drop, and the joint pruned E5. "
        f"It chooses the fewest fields within {VALIDATION_TOLERANCE:.3f} AP of the best candidate on validation. "
        "Ties in field count favor higher validation AP, then alphabetical design order. "
        "The context rows E1 and E4 pruned are excluded from selection.", "",
        "| Experiment | Design | Fields | Validation AP | Selection status |",
        "| --- | --- | ---: | ---: | --- |",
    ])
    for row in selection.itertuples(index=False):
        status = "Selected" if row.selected else "Eligible" if row.eligible else "Outside AP window"
        if not row.selection_candidate:
            status = "Context"
        lines.append(f"| {row.experiment} | `{row.design}` | {row.n_features} | {row.validation_ap:.6f} | {status} |")
    lines.append("")
    for row in selection.loc[selection.selected].itertuples(index=False):
        lines.append(
            f"- **{row.experiment} selects `{row.design}`** with {row.n_features} fields, validation AP "
            f"{row.validation_ap:.6f}, and a best candidate AP of {row.best_candidate_ap:.6f}."
        )
    lines.extend([
        "", "The choices apply to this fixed-LR feature audit. The primary classification runs use their "
        "original published feature sets.", "",
        "[Feature designs](feature_designs.csv) · [Redundancy pairs](spearman_pairs.csv) · "
        "[All CV folds](cv_folds.csv) · [Paired comparisons](paired_comparisons.csv) · "
        "[Validation scores and selection](validation_ap.csv)",
    ])
    (destination / "FEATURE_AUDIT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--features", type=Path, default=FEATURE_DIR / "customer_features.csv")
    parser.add_argument("--dictionary", type=Path, default=DEFAULT_DICTIONARY)
    parser.add_argument("--splits", type=Path, default=MODEL_DIR / "splits.csv")
    parser.add_argument("--targets", type=Path, default=MODEL_DIR / "targets" / "simulated_q1_2025.csv")
    parser.add_argument("--customers", type=Path, default=ROOT / "data" / "Bank Customer Churn Prediction.csv")
    parser.add_argument("--output-dir", type=Path, default=MODEL_DIR / "audit" / "features")
    args = parser.parse_args()

    train, validation = audit_partitions(
        pd.read_csv(args.features, usecols=["customer_id", *ABLATION[-1]]),
        pd.read_csv(args.splits, usecols=["customer_id", "split"]),
        pd.read_csv(args.targets, usecols=["customer_id", SIMULATED_TARGET]),
        pd.read_csv(args.customers, usecols=["customer_id", "churn"]),
    )
    feature_inventory = inventory(train, load_definitions(args.dictionary))
    pairs = redundant_pairs(train[ABLATION[-1]])
    designs = feature_designs()
    fold_rows, validation_rows = [], []
    with threadpool_limits(2):
        for experiment, target in EXPERIMENTS:
            fold_rows.append(cross_validation(train, target, experiment, designs))
            for design, columns in designs.items():
                validation_rows.append({
                    "experiment": experiment, "design": design, "n_features": len(columns),
                    "validation_rows": len(validation), "validation_positives": int(validation[target].sum()),
                    "validation_ap": model_ap(train, validation, target, columns),
                })
            print(f"Scored {experiment} across {len(designs)} designs.", flush=True)

    folds = pd.concat(fold_rows, ignore_index=True)
    comparisons = compare_folds(folds, COMPARISONS)
    selection = mark_validation_selection(pd.DataFrame(validation_rows))
    feature_lists = pd.DataFrame(
        {"design": design, "position": position, "feature": feature}
        for design, columns in designs.items()
        for position, feature in enumerate(columns, start=1)
    )
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for name, table in {
        "feature_inventory": feature_inventory, "spearman_pairs": pairs, "feature_designs": feature_lists,
        "cv_folds": folds, "paired_comparisons": comparisons, "validation_ap": selection,
    }.items():
        table.to_csv(args.output_dir / f"{name}.csv", index=False)
    plot_deltas(comparisons, args.output_dir / "paired_ap_deltas.png")
    write_report(args.output_dir, train, validation, feature_inventory, pairs, comparisons, selection)
    print(f"Wrote feature audit to {args.output_dir}")


if __name__ == "__main__":
    main()
