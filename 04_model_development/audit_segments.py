"""Audit seed-42 segment stability, segment inputs and the Experiment B cluster ablation."""

import argparse
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from scipy.optimize import linear_sum_assignment
from sklearn.cluster import KMeans
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import adjusted_rand_score, average_precision_score
from sklearn.model_selection import StratifiedKFold
from sklearn.preprocessing import OneHotEncoder
from threadpoolctl import threadpool_limits

import segment
import train_classifiers as classification
from build_retention import combine

from matplotlib import pyplot as plt
from matplotlib.ticker import PercentFormatter


FEATURES_PATH = segment.ROOT / "03_feature_engineering" / "output" / "customer_features.csv"
BOOTSTRAP_RUNS = 50
FOLD_SEEDS = (42, 43, 44)
CANDIDATES = ("e5", "e6_old_k4", "e6_aligned_k5")
DELTAS = ("old_k4_minus_e5", "aligned_k5_minus_e5", "aligned_k5_minus_old_k4")
INTERVALS = (.025, .50, .975)
INTERVAL_NAMES = ("p025", "median", "p975")
TEAL = "#146e69"
RUST = "#ac503b"


def align_labels(reference, candidate, k):
    overlap = np.zeros((k, k), dtype=int)
    np.add.at(overlap, (reference, candidate), 1)
    official_labels, resampled_labels = linear_sum_assignment(-overlap)
    mapping = np.empty(k, dtype=int)
    mapping[resampled_labels] = official_labels
    return mapping[candidate]


def paired_folds(y):
    for seed in FOLD_SEEDS:
        folds = StratifiedKFold(n_splits=5, shuffle=True, random_state=seed)
        for fold, (fit_indices, score_indices) in enumerate(folds.split(np.zeros(len(y)), y), start=1):
            yield seed, fold, fit_indices, score_indices


def bootstrap_segments(train, validation, reference, frozen):
    rng = np.random.default_rng(42)
    k = frozen.n_clusters
    runs, cluster_runs = [], []
    for run in range(1, BOOTSTRAP_RUNS + 1):
        sample = train.iloc[rng.integers(0, len(train), size=len(train))]
        transform = segment.preprocessor()
        model = KMeans(n_clusters=k, n_init=frozen.n_init, random_state=frozen.random_state)
        model.fit(transform.fit_transform(sample))
        predicted = model.predict(transform.transform(validation))
        aligned = align_labels(reference, predicted, k)
        runs.append({"run": run, "anchor_n": len(validation),
                     "ari": adjusted_rand_score(reference, predicted)})
        for cluster in range(k):
            official = reference == cluster
            current = aligned == cluster
            union = (official | current).sum()
            cluster_runs.append({
                "run": run, "cluster_id": cluster, "official_anchor_n": official.sum(),
                "validation_n": current.sum(), "validation_share": current.mean(),
                "jaccard": (official & current).sum() / union if union else np.nan,
            })
    return pd.DataFrame(runs), pd.DataFrame(cluster_runs)


def interval(values):
    return dict(zip(INTERVAL_NAMES, values.quantile(INTERVALS)))


def bootstrap_intervals(runs, cluster_runs):
    rows = [{"metric": "ari", "cluster_id": pd.NA, **interval(runs.ari)}]
    for cluster, values in cluster_runs.groupby("cluster_id"):
        for metric in ("jaccard", "validation_n", "validation_share"):
            rows.append({"metric": metric, "cluster_id": cluster, **interval(values[metric])})
    return pd.DataFrame(rows)


def score_histories(test_anchor, histories, frozen):
    counts, transitions = [], []
    k = frozen.named_steps["kmeans"].n_clusters
    for seed, path in histories.items():
        alternate = pd.read_csv(path, usecols=["customer_id", *segment.FEATURES])
        if alternate.customer_id.isna().any() or not alternate.customer_id.is_unique:
            raise ValueError(f"Seed {seed} history requires unique, observed customer IDs.")
        matched = test_anchor.merge(alternate, on="customer_id", validate="one_to_one")
        if matched.empty:
            raise ValueError(f"Seed {seed} history matches no test anchor customer IDs.")
        predicted = frozen.predict(matched[segment.FEATURES])
        switched = matched.cluster_id.ne(predicted)
        counts.append({"seed": seed, "anchor_n": len(test_anchor), "matched_n": len(matched),
                       "switched_n": switched.sum(), "switch_rate": switched.mean(),
                       "ari": adjusted_rand_score(matched.cluster_id, predicted)})
        for (official, current), count in (
            pd.crosstab(matched.cluster_id, predicted)
            .reindex(index=range(k), columns=range(k), fill_value=0)
            .stack().items()
        ):
            transitions.append({"seed": seed, "seed42_cluster_id": official,
                                "alternate_cluster_id": current, "customer_n": count})
    return (
        pd.DataFrame(counts, columns=["seed", "anchor_n", "matched_n", "switched_n", "switch_rate", "ari"]),
        pd.DataFrame(transitions, columns=["seed", "seed42_cluster_id", "alternate_cluster_id", "customer_n"]),
    )


def official_cluster_features(fit, score, frozen):
    transform = segment.preprocessor()
    cluster = KMeans(n_clusters=frozen.n_clusters, n_init=frozen.n_init, random_state=frozen.random_state)
    cluster.fit(transform.fit_transform(fit))
    encoder = OneHotEncoder(handle_unknown="ignore", sparse_output=False)
    encoded_fit = encoder.fit_transform(cluster.labels_.reshape(-1, 1))
    encoded_score = encoder.transform(cluster.predict(transform.transform(score)).reshape(-1, 1))
    return encoded_fit, encoded_score


def compare_classifier_variants(train, frozen):
    outcomes = train[classification.SIMULATED_TARGET]
    rows = []
    for seed, fold, fit_idx, score_idx in paired_folds(outcomes):
        fit = train.iloc[fit_idx]
        score = train.iloc[score_idx]
        y_fit = outcomes.iloc[fit_idx]
        y_score = outcomes.iloc[score_idx]
        prep = classification.preprocess(classification.ABLATION[-1], scale=True)
        baseline = prep.fit_transform(fit), prep.transform(score)
        old = classification.ClusterLabels()
        old_columns = fit[classification.CLUSTER_COLUMNS], score[classification.CLUSTER_COLUMNS]
        old_features = old.fit_transform(old_columns[0]), old.transform(old_columns[1])
        aligned_features = official_cluster_features(fit[segment.FEATURES], score[segment.FEATURES], frozen)
        designs = {
            "e5": baseline,
            "e6_old_k4": tuple(np.column_stack(parts) for parts in zip(baseline, old_features)),
            "e6_aligned_k5": tuple(np.column_stack(parts) for parts in zip(baseline, aligned_features)),
        }
        row = {"seed": seed, "fold": fold, "fit_n": len(fit), "score_n": len(score), "score_positives": y_score.sum()}
        for variant, (x_fit, x_score) in designs.items():
            model = LogisticRegression(C=1, max_iter=1500).fit(x_fit, y_fit)
            row[variant] = average_precision_score(y_score, model.predict_proba(x_score)[:, 1])
        row["old_k4_minus_e5"] = row["e6_old_k4"] - row["e5"]
        row["aligned_k5_minus_e5"] = row["e6_aligned_k5"] - row["e5"]
        row["aligned_k5_minus_old_k4"] = row["e6_aligned_k5"] - row["e6_old_k4"]
        rows.append(row)
    return pd.DataFrame(rows)


def summarize_classifier_variants(folds):
    rows = []
    for metric in (*CANDIDATES, *DELTAS):
        values = folds[metric]
        rows.append({"metric": metric, "folds": len(values), "mean": values.mean(),
                     "positive_delta_folds": values.gt(0).sum() if metric in DELTAS else pd.NA,
                     **interval(values)})
    return pd.DataFrame(rows)


def profile_raw_features(data, personas):
    rows = []
    for cluster, subset in data.groupby("cluster_id"):
        for feature in segment.FEATURES:
            values = subset[feature]
            q25, median, q75 = values.quantile([.25, .5, .75])
            coverage = values.count()
            rows.append({"cluster_id": cluster, "persona": personas.loc[cluster], "feature": feature,
                         "cluster_n": len(subset), "observed_n": coverage, "coverage": coverage / len(subset),
                         "median": median, "q25": q25, "q75": q75, "iqr": q75 - q25})
    return pd.DataFrame(rows)


def summarize_contacts(customers):
    customers = customers.assign(captured=customers.actual_churn * customers.top_10)
    summary = customers.groupby(["experiment", "cluster_id", "persona"], as_index=False).agg(
        participants_n=("customer_id", "size"), positives_n=("actual_churn", "sum"),
        test_churn_rate=("actual_churn", "mean"), mean_score=("probability", "mean"),
        chosen_n=("top_10", "sum"), captured_n=("captured", "sum"),
    )
    totals = summary.groupby("experiment")
    summary["participant_share"] = summary.participants_n / totals.participants_n.transform("sum")
    summary["chosen_share"] = summary.chosen_n / totals.chosen_n.transform("sum")
    summary["within_cluster_chosen_rate"] = summary.chosen_n / summary.participants_n
    summary["within_cluster_capture_rate"] = summary.captured_n / summary.positives_n.replace(0, np.nan)
    summary["captured_event_share"] = summary.captured_n / totals.captured_n.transform("sum").replace(0, np.nan)
    return summary


def save_stability_plot(summary, cluster_names, path):
    figure, axes = plt.subplots(1, 2, figsize=(10.5, 3.25), layout="constrained")
    for axis, metric, label in zip(
        axes, ("jaccard", "validation_share"), ("Validation Jaccard overlap", "Validation cluster share")
    ):
        values = summary.loc[summary.metric.eq(metric)]
        positions = np.arange(len(cluster_names))
        axis.errorbar(positions, values["median"],
                      yerr=[values["median"] - values.p025, values.p975 - values["median"]],
                      fmt="o", capsize=3, color=TEAL)
        axis.set(xlabel="Official cluster ID", ylabel=label, xticks=positions, xticklabels=cluster_names.index)
        axis.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
        axis.grid(axis="y", alpha=.2)
    figure.savefig(path, dpi=180)
    plt.close(figure)


def save_ablation_plot(folds, profiles, path):
    figure, axes = plt.subplots(1, 2, figsize=(10.5, 3.5), layout="constrained")
    variants = ("old_k4_minus_e5", "aligned_k5_minus_e5")
    offsets = np.linspace(-.14, .14, len(folds))
    for position, (variant, color) in enumerate(zip(variants, (RUST, TEAL))):
        values = 100 * folds[variant]
        axes[0].scatter(values, position + offsets, color=color, alpha=.55, s=22)
        axes[0].scatter(values.median(), position, marker="D", edgecolor="white", color=color, s=50)
    axes[0].axvline(0, color="0.45", linewidth=1)
    axes[0].set(xlabel="Fold AP change from E5 (percentage points)", yticks=[0, 1],
                yticklabels=["Old K=4", "Aligned K=5"], ylim=(-.45, 1.45))
    axes[0].grid(axis="x", alpha=.2)

    b = profiles.loc[profiles.experiment.eq("B")]
    positions = np.arange(len(b))
    axes[1].bar(positions - .18, b.participant_share, .36, label="Test customers", color="#899999")
    axes[1].bar(positions + .18, b.chosen_share, .36, label="Chosen contacts", color=TEAL)
    axes[1].set(xlabel="Official cluster ID", ylabel="Share in Experiment B", xticks=positions,
                xticklabels=b.cluster_id)
    axes[1].yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    axes[1].legend(frameon=False)
    axes[1].grid(axis="y", alpha=.2)
    figure.savefig(path, dpi=180)
    plt.close(figure)


def write_report(output, names, bootstrap, histories, e6, raw, contacts, kmeans):
    ari = bootstrap.loc[bootstrap.metric.eq("ari")].iloc[0]
    b = contacts.loc[contacts.experiment.eq("B")]
    payroll = b.loc[b.persona.eq("Payroll interruption")]
    lines = [
        "# Module 5B segment audit", "",
        "## Stability under training resampling", "",
        f"Each of {BOOTSTRAP_RUNS} bootstrap runs draws the original number of training customers with replacement "
        f"using a seed-42 random generator. The official preprocessing and K={kmeans.n_clusters} K-means are fitted "
        f"again with K-means seed {kmeans.random_state} and {kmeans.n_init} initializations. Every run predicts the "
        "same official validation customers. Cluster IDs are aligned by maximum total overlap using the Hungarian "
        "assignment. The empirical 2.5th and 97.5th percentiles describe variation across runs.", "",
        f"The median validation adjusted Rand index (ARI) versus the official assignments was **{ari['median']:.3f}** "
        f"[{ari.p025:.3f}, {ari.p975:.3f}].", "",
        "| Cluster | Persona | Jaccard median [p2.5, p97.5] | Validation share median [p2.5, p97.5] |",
        "|---:|---|---:|---:|",
    ]
    for cluster, name in names.items():
        values = bootstrap.loc[bootstrap.cluster_id.eq(cluster)].set_index("metric")
        j = values.loc["jaccard"]
        s = values.loc["validation_share"]
        lines.append(f"| {cluster} | {name} | {j['median']:.3f} [{j.p025:.3f}, {j.p975:.3f}] | "
                     f"{s['median']:.1%} [{s.p025:.1%}, {s.p975:.1%}] |")
    lines.extend(["", "![Bootstrap overlap and cluster share on the fixed validation customers](cluster_stability.png)", "",
                  "## Sensitivity to simulated customer histories", "",
                  "The frozen seed-42 pipeline predicts the original and alternate histories. The comparison uses "
                  "matching customer IDs in the official test partition. The same frozen model supplies both label "
                  "sets, so its cluster IDs carry through directly.", ""])
    if histories.empty:
        lines.append("No alternate feature tables were supplied for this run.")
    else:
        lines.extend(["| History seed | Matched / anchor | Switched | Switch rate | ARI |", "|---:|---:|---:|---:|---:|"])
        for row in histories.itertuples(index=False):
            lines.append(f"| {row.seed} | {row.matched_n:,} / {row.anchor_n:,} | {row.switched_n:,} | "
                         f"{row.switch_rate:.1%} | {row.ari:.3f} |")
    lines.extend(["", "## Experiment B paired cluster ablation", "",
                  "E5 uses the behavioral and profile inputs from the original ablation. The old E6 adds the original "
                  "K=4 one-hot features. The aligned E6 adds K=5 one-hot features computed with the exact official "
                  "segment preprocessing and K-means settings. All preprocessing, clustering, encoding and logistic "
                  "regression are fitted inside each training fold. Three shuffled five-fold stratified repetitions "
                  "use the official training customers and split seeds 42, 43 and 44. Each validation fold is shared "
                  "across the three variants. Average precision (AP) measures ranking performance on that fold.", "",
                  "| Metric | Mean AP or paired change | Median [p2.5, p97.5] | Folds with positive change |",
                  "|---|---:|---:|---:|"])
    pretty = ("E5", "E6 old K=4", "E6 aligned K=5", "Old K=4 vs. E5", "Aligned K=5 vs. E5",
              "Aligned K=5 vs. old K=4")
    for index, (label, row) in enumerate(zip(pretty, e6.itertuples(index=False))):
        display = "+.4f" if index >= len(CANDIDATES) else ".4f"
        positives = f"{row.positive_delta_folds} / {row.folds}" if index >= len(CANDIDATES) else "—"
        lines.append(f"| {label} | {row.mean:{display}} | "
                     f"{row.median:{display}} [{row.p025:{display}}, {row.p975:{display}}] | {positives} |")
    lines.extend(["", "The percentile ranges are descriptive. The cross-validation folds reuse training customers.",
                  "", "![Paired AP change and concentration of Experiment B contacts](paired_e6_and_contacts.png)", "",
                  "Each circle shows a fold's AP change and each diamond shows the median change.", "",
                  "## Cluster profiles and contact budget", "",
                  "The raw-feature profile uses all baseline customers. Each cell gives the median [first quartile, "
                  "third quartile] among observed values and the share of cluster members with a recorded value.", "",
                  "| Feature | " + " | ".join(f"Cluster {cluster}" for cluster in names.index) + " |",
                  "|---|" + "---:|" * len(names)])
    for feature, group in raw.groupby("feature", sort=False):
        values = group.set_index("cluster_id").loc[names.index]
        cells = [f"{row.median:,.3f} [{row.q25:,.3f}, {row.q75:,.3f}] · {row.coverage:.1%}"
                 if row.observed_n else "— · 0.0%"
                 for row in values.itertuples(index=False)]
        lines.append(f"| {feature} | " + " | ".join(cells) + " |")
    lines.extend(["", "Experiment A uses Kaggle churn labels and Experiment B uses simulated Q1 2025 churn labels. "
                  "Both score the same held-out test customers. Participant share uses all "
                  "test customers in each experiment as its denominator. Chosen share uses the experiment's top-decile "
                  "contact list. Captures count observed positives within that list.", ""])
    if not payroll.empty:
        row = payroll.iloc[0]
        lines.extend([
            f"In Experiment B, **{row.chosen_n} of {b.chosen_n.sum()} contacts** "
            f"({row.chosen_share:.1%}) came from the payroll-interruption cluster. It represented "
            f"{row.participant_share:.1%} of the test cohort and supplied "
            f"{row.captured_n} of {b.captured_n.sum()} captured positives.", "",
        ])
    lines.extend([
        "| Experiment | Cluster | Test customers | Participant share | Actual churn | Mean score | Chosen | "
        "Chosen share | Captured / all positives in cluster |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ])
    for row in contacts.itertuples(index=False):
        lines.append(f"| {row.experiment} | {row.cluster_id} | {row.participants_n:,} | {row.participant_share:.1%} | "
                     f"{row.test_churn_rate:.1%} | {row.mean_score:.1%} | {row.chosen_n:,} | "
                     f"{row.chosen_share:.1%} | {row.captured_n} / {row.positives_n} |")
    lines.extend([
        "", "## Data files", "",
        "- [Bootstrap ARI per run](bootstrap_runs.csv), [bootstrap cluster metrics per run](bootstrap_cluster_runs.csv), "
        "and [bootstrap intervals](bootstrap_intervals.csv)",
        "- [Alternate histories](history_switches.csv) and [full cluster transition tables](history_transitions.csv)",
        "- [Paired fold AP and deltas](e6_paired_folds.csv) and [paired comparison summary](e6_summary.csv)",
        "- [Raw feature profiles](raw_profiles.csv) and [test contact outcomes](test_contact_profiles.csv)", "",
    ])
    (output / "SEGMENT_AUDIT.md").write_text("\n".join(lines), encoding="utf-8")


def run_audit(features_path, input_dir, output, history_paths):
    splits_path = input_dir / "splits.csv"
    segment_data = segment.load_partitions(features_path, splits_path)
    assignments = pd.read_csv(input_dir / "segmentation" / "assignments.csv")
    profiles = pd.read_csv(input_dir / "segmentation" / "profiles.csv")
    frozen = joblib.load(input_dir / "segmentation" / "segmentation_pipeline.joblib")
    kmeans = frozen.named_steps["kmeans"]
    if kmeans.n_clusters != 5 or kmeans.random_state != 42:
        raise ValueError("The audit requires the official seed-42 K=5 segmentation model.")
    if set(segment_data.customer_id) != set(assignments.customer_id):
        raise ValueError("The official segment assignments must cover the feature customer IDs.")
    segment_data = segment_data.merge(assignments, on="customer_id", validate="one_to_one")
    reference = segment_data.cluster_id.to_numpy()
    if not np.array_equal(reference, frozen.predict(segment_data[segment.FEATURES])):
        raise ValueError("The frozen segmentation pipeline does not reproduce the official assignments.")
    personas = profiles.set_index("cluster_id").persona.sort_index()
    train = segment_data.loc[segment_data.split.eq("train")]
    validation = segment_data.loc[segment_data.split.eq("validation")]
    test = segment_data.loc[segment_data.split.eq("test"), ["customer_id", "cluster_id"]]

    target = classification.SIMULATED_TARGET
    targets = pd.read_csv(input_dir / "targets" / "simulated_q1_2025.csv", usecols=["customer_id", target])
    features = pd.read_csv(features_path, usecols=["customer_id", *classification.ABLATION[-1]])
    ablation_train = train[["customer_id"]].merge(features, on="customer_id", validate="one_to_one")
    ablation_train = ablation_train.merge(targets, on="customer_id", how="left", validate="one_to_one")
    if not ablation_train[target].isin([0, 1]).all():
        raise ValueError("Every official training customer requires a binary Experiment B target.")
    scores = pd.read_csv(input_dir / "classification" / "test_scores.csv")
    scores, _ = combine(scores, assignments, profiles, segment_data[["customer_id", "split"]])

    runs, cluster_runs = bootstrap_segments(train[segment.FEATURES], validation[segment.FEATURES],
                                            validation.cluster_id.to_numpy(), kmeans)
    bootstrap = bootstrap_intervals(runs, cluster_runs)
    histories, transitions = score_histories(test, history_paths, frozen)
    e6_folds = compare_classifier_variants(ablation_train, kmeans)
    e6 = summarize_classifier_variants(e6_folds)
    raw = profile_raw_features(segment_data, personas)
    contacts = summarize_contacts(scores)

    output.mkdir(parents=True, exist_ok=True)
    for name, frame in {
        "bootstrap_runs": runs, "bootstrap_cluster_runs": cluster_runs, "bootstrap_intervals": bootstrap,
        "history_switches": histories, "history_transitions": transitions, "e6_paired_folds": e6_folds,
        "e6_summary": e6, "raw_profiles": raw, "test_contact_profiles": contacts,
    }.items():
        frame.to_csv(output / f"{name}.csv", index=False)
    save_stability_plot(bootstrap, personas, output / "cluster_stability.png")
    save_ablation_plot(e6_folds, contacts, output / "paired_e6_and_contacts.png")
    write_report(output, personas, bootstrap, histories, e6, raw, contacts, kmeans)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--features", type=Path, default=FEATURES_PATH, help="Official customer feature CSV")
    parser.add_argument("--input-dir", type=Path, default=segment.MODEL_OUTPUT, help="Official Module 5 output folder")
    parser.add_argument("--output-dir", type=Path, help="Audit destination, defaulting to audit/segments under input-dir")
    parser.add_argument("--history-43", type=Path, help="Customer feature CSV built from history seed 43")
    parser.add_argument("--history-44", type=Path, help="Customer feature CSV built from history seed 44")
    args = parser.parse_args()
    output = args.output_dir or args.input_dir / "audit" / "segments"
    history_paths = {seed: path for seed, path in ((43, args.history_43), (44, args.history_44)) if path is not None}
    with threadpool_limits(limits=1):
        run_audit(args.features, args.input_dir, output, history_paths)
    print(f"Wrote the segment audit to {output}")


if __name__ == "__main__":
    main()
