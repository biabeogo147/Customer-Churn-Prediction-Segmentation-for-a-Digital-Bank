"""Fit and report customer segments using development partitions and label-free features."""

import argparse
from itertools import combinations
from pathlib import Path

import joblib
import matplotlib
import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import cut_tree, dendrogram, linkage
from sklearn.cluster import KMeans
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.metrics import adjusted_rand_score, pairwise_distances, silhouette_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler
from threadpoolctl import threadpool_limits

matplotlib.use("Agg")
import matplotlib.pyplot as plt


ROOT = Path(__file__).resolve().parents[1]
MODEL_OUTPUT = Path(__file__).resolve().parent / "output"
FEATURES = [
    "recency_days", "transaction_count_3m", "transaction_amount_3m", "avg_ending_balance_3m",
    "app_share_3m", "app_share_change", "inflow_change", "salary_loss_flag",
    "transaction_change", "unresolved_issues",
]
LOG_FEATURES = [*FEATURES[:4], "unresolved_issues"]
LINEAR_FEATURES = [column for column in FEATURES if column not in LOG_FEATURES]
PARTITIONS = ["train", "validation", "test"]
SEEDS = range(42, 47)
MIN_SHARE = 0.03
MIN_ARI = 0.75
SILHOUETTE_MARGIN = 0.02
PERSONA_ACTIONS = {
    "Established active customers": "Maintain service quality and offer card or savings features aligned to observed use.",
    "Low recent engagement": "Ask about recent usage barriers and offer a short guided reactivation.",
    "App-first customers": "Prioritize reliable self-service and communicate improvements through the app.",
    "Moving away from the app": "Offer guided support for returning to the app and retain alternative channels.",
    "Support backlog": "Assign open cases for follow-up and contact customers after resolution.",
    "Payroll interruption": "Check whether payroll routing changed and offer help restoring direct deposit.",
    "Declining inflows": "Check for changes in funding needs and offer an account or payments review.",
    "Declining transaction activity": "Ask about changing transaction needs and offer relevant service help.",
    "High balances": "Offer an optional savings or cash-management review.",
    "Regular account use": "Continue standard service and monitor changes in account usage.",
}


def load_partitions(features_path, splits_path):
    features = pd.read_csv(features_path, usecols=["customer_id", *FEATURES])
    splits = pd.read_csv(splits_path, usecols=["customer_id", "split"])
    for frame in (features, splits):
        if frame.customer_id.isna().any() or not frame.customer_id.is_unique:
            raise ValueError("Feature and split files each require unique, observed customer IDs.")
    data = features.merge(splits, on="customer_id", how="outer", indicator=True, validate="one_to_one")
    if not data["_merge"].eq("both").all():
        raise ValueError("Feature and split customer sets must match exactly.")
    if data["split"].isna().any() or set(data["split"]) != set(PARTITIONS):
        raise ValueError("The split file must populate train, validation, and test for every customer.")
    values = data[FEATURES].apply(pd.to_numeric, errors="raise")
    if np.isinf(values).any().any() or values[LOG_FEATURES].lt(0).any().any():
        raise ValueError("Model fields require finite observed values and nonnegative log-transform inputs.")
    data[FEATURES] = values
    return data.drop(columns="_merge").sort_values("customer_id", ignore_index=True)


def preprocessor():
    # Preserve columns even when a supplied training cohort has a completely missing feature.
    median = {"strategy": "median", "keep_empty_features": True}
    ordered = ColumnTransformer([
        ("log_counts_amounts", Pipeline([
            ("impute", SimpleImputer(**median)),
            ("log1p", FunctionTransformer(np.log1p, feature_names_out="one-to-one")),
        ]), LOG_FEATURES),
        ("linear", SimpleImputer(**median), LINEAR_FEATURES),
    ])
    return Pipeline([("feature_transforms", ordered), ("scale", StandardScaler())])


def minimum_share(labels, k):
    return np.bincount(labels, minlength=k).min() / len(labels)


def safe_silhouette(distances, labels):
    if 1 < np.unique(labels).size < len(labels):
        return float(silhouette_score(distances, labels, metric="precomputed"))
    return np.nan


def evaluate_candidates(train, validation):
    distances = pairwise_distances(validation)
    np.fill_diagonal(distances, 0)
    runs = []
    summaries = []
    models = {}
    for k in range(2, 9):
        predictions = []
        current = []
        for seed in SEEDS:
            model = KMeans(n_clusters=k, random_state=seed, n_init=10).fit(train)
            labels = model.predict(validation)
            scores = {
                "k": k, "seed": seed, "validation_silhouette": safe_silhouette(distances, labels),
                "minimum_train_cluster_share": minimum_share(model.labels_, k),
                "minimum_validation_cluster_share": minimum_share(labels, k),
            }
            scores["minimum_cluster_share"] = min(scores["minimum_train_cluster_share"],
                                                  scores["minimum_validation_cluster_share"])
            predictions.append(labels)
            current.append(scores)
            models[k, seed] = model
        candidate = pd.DataFrame(current)
        stability = np.median([adjusted_rand_score(a, b) for a, b in combinations(predictions, 2)])
        summaries.append({
            "k": k,
            "validation_silhouette": candidate.validation_silhouette.median(),
            "median_pairwise_ari": stability,
            "minimum_cluster_share": candidate.minimum_cluster_share.min(),
        })
        runs.extend(current)
    return pd.DataFrame(summaries), pd.DataFrame(runs), models


def select_k(diagnostics):
    scored = diagnostics.dropna(subset=["validation_silhouette"])
    if scored.empty:
        raise ValueError("No candidate formed valid clusters on the validation partition.")
    accepted = scored.loc[scored.minimum_cluster_share.ge(MIN_SHARE) & scored.median_pairwise_ari.ge(MIN_ARI)]
    if accepted.empty:
        highest = scored.validation_silhouette.max()
        return int(scored.loc[scored.validation_silhouette.eq(highest), "k"].min()), True
    threshold = accepted.validation_silhouette.max() - SILHOUETTE_MARGIN
    return int(accepted.loc[accepted.validation_silhouette.ge(threshold - 1e-12), "k"].min()), False


def build_profiles(data, labels):
    assigned = data.assign(cluster_id=labels)
    train = assigned.loc[assigned["split"].eq("train")]
    full_groups = assigned.groupby("cluster_id", sort=True)
    train_groups = train.groupby("cluster_id", sort=True)
    counts = pd.crosstab(assigned.cluster_id, assigned["split"]).reindex(columns=PARTITIONS, fill_value=0)
    profiles = counts.add_suffix("_count")
    profiles["customer_count"] = full_groups.size()
    profiles["customer_share"] = profiles.customer_count / len(assigned)
    for name in FEATURES:
        profiles[f"{name}_mean"] = full_groups[name].mean()
        profiles[f"{name}_median"] = full_groups[name].median()
        profiles[f"{name}_observed_count"] = full_groups[name].count()

    # Define personas from training data. Standardized shifts compare each cluster's
    # native feature means with the overall training mean and standard deviation.
    spread = train[FEATURES].std().replace(0, np.nan)
    shifts = train_groups[FEATURES].mean().sub(train[FEATURES].mean()).div(spread)
    persona_scores = pd.DataFrame({
        "Established active customers": shifts.transaction_count_3m,
        "Low recent engagement": shifts.recency_days,
        "App-first customers": shifts.app_share_3m,
        "Moving away from the app": -shifts.app_share_change,
        "Support backlog": shifts.unresolved_issues,
        "Payroll interruption": shifts.salary_loss_flag,
        "Declining inflows": -shifts.inflow_change,
        "Declining transaction activity": -shifts.transaction_change,
        "High balances": shifts.avg_ending_balance_3m,
        "Regular account use": 0.20,
    }).fillna(-np.inf)
    profiles["persona"] = persona_scores.idxmax(axis=1)
    profiles["action"] = profiles.persona.map(PERSONA_ACTIONS)
    profile_columns = ["persona", "action", *[col for col in profiles if col not in {"persona", "action"}]]
    return profiles[profile_columns].reset_index(), shifts


def save_candidate_plot(diagnostics, selected_k, path):
    figure, axes = plt.subplots(1, 3, figsize=(12, 3.6), layout="constrained")
    measures = [
        ("validation_silhouette", "Median validation silhouette", None),
        ("median_pairwise_ari", "Median pairwise validation ARI", MIN_ARI),
        ("minimum_cluster_share", "Minimum cluster share", MIN_SHARE),
    ]
    for axis, (field, label, threshold) in zip(axes, measures):
        axis.plot(diagnostics.k, diagnostics[field], marker="o", color="#126766")
        axis.axvline(selected_k, color="#a95236", linewidth=1)
        if threshold is not None:
            axis.axhline(threshold, color="0.35", linestyle="--", linewidth=1)
        axis.set(xlabel="Number of clusters (K)", ylabel=label, xticks=diagnostics.k)
        axis.grid(axis="y", alpha=0.2)
    figure.savefig(path, dpi=160)
    plt.close(figure)


def save_hierarchical_comparison(train, train_labels, k, path):
    sample_indices = np.sort(np.random.default_rng(42).choice(len(train), min(len(train), 2000), replace=False))
    sample = train[sample_indices]
    tree = linkage(sample, method="ward")
    labels = cut_tree(tree, n_clusters=k).ravel()
    distances = pairwise_distances(sample)
    np.fill_diagonal(distances, 0)
    figure, axis = plt.subplots(figsize=(9, 4), layout="constrained")
    dendrogram(tree, ax=axis, truncate_mode="lastp", p=30, leaf_font_size=8, color_threshold=0,
               above_threshold_color="#126766")
    axis.set(xlabel="Truncated branches (parentheses show customer counts)", ylabel="Ward merge distance")
    figure.savefig(path, dpi=160)
    plt.close(figure)
    return {
        "customers": len(sample),
        "ari_to_kmeans": adjusted_rand_score(train_labels[sample_indices], labels),
        "ward_silhouette": safe_silhouette(distances, labels),
        "kmeans_silhouette": safe_silhouette(distances, train_labels[sample_indices]),
    }


def save_profile_plot(shifts, path):
    figure, axis = plt.subplots(figsize=(12, 3.8), layout="constrained")
    finite_shifts = np.abs(shifts.to_numpy()[np.isfinite(shifts.to_numpy())])
    largest = max(1.0, finite_shifts.max()) if finite_shifts.size else 1.0
    image = axis.imshow(shifts, cmap="RdBu_r", vmin=-largest, vmax=largest, aspect="auto")
    axis.set(xticks=range(len(shifts.columns)), yticks=range(len(shifts)), ylabel="Cluster ID")
    axis.set_xticklabels(shifts.columns, rotation=35, ha="right")
    axis.set_yticklabels(shifts.index)
    figure.colorbar(image, ax=axis, label="Mean shift in training standard deviations")
    figure.savefig(path, dpi=160)
    plt.close(figure)


def write_report(output, data, diagnostics, profiles, seed, k, fallback, hierarchical, test_silhouette):
    selection_status = (
        "No candidate passed both thresholds, so the highest median validation silhouette determined K."
        if fallback else "The selected K is the smallest accepted candidate within 0.02 of the best accepted silhouette."
    )
    counts = data["split"].value_counts()
    lines = [
        "# Customer Segmentation", "",
        f"K-means selected **{k} segments** with seed {seed}. {selection_status}", "",
        "## Fitting and selection", "",
        f"The split contains {counts['train']:,} training, {counts['validation']:,} validation, and "
        f"{counts['test']:,} test customers. The model uses ten customer features from the December 2024 snapshot. "
        "Its inputs are recency, transaction count and amount, average ending balance, app share and its change, "
        "inflow change, salary loss, transaction change, and unresolved issues.", "",
        "Median imputation, log1p for the five nonnegative recency, count, amount, balance and backlog fields, "
        "and standardization were fitted on training customers. Each K from 2 through 8 used five seeds "
        "from 42 through 46 with ten K-means initializations per seed.", "",
        "Validation silhouette is the median across seeds. Stability is the median adjusted Rand index over the ten "
        "pairs of validation assignments. Minimum share is the smallest cluster share across training and validation "
        "predictions for all five seeds. Accepted candidates have at least 3% minimum share and at least 0.75 "
        "median adjusted Rand index. Among runs for the selected K, the seed has the highest validation silhouette, "
        "using the lowest seed for identical scores.", "",
        "| K | Validation silhouette | Median pairwise ARI | Minimum cluster share | Accepted |", "|---:|---:|---:|---:|---|",
    ]
    for row in diagnostics.itertuples(index=False):
        accepted = row.minimum_cluster_share >= MIN_SHARE and row.median_pairwise_ari >= MIN_ARI
        lines.append(f"| {row.k} | {row.validation_silhouette:.3f} | {row.median_pairwise_ari:.3f} | "
                     f"{row.minimum_cluster_share:.1%} | {'Yes' if accepted else 'No'} |")
    lines.extend([
        "", "![Validation selection plot](cluster_selection.png)", "",
        f"The chosen pipeline's test silhouette was {test_silhouette:.3f}. The held-out test partition was evaluated "
        "after selecting the pipeline, without refitting. Reloading the saved pipeline reproduced all assignments.", "",
        "## Hierarchical comparison", "",
        f"Ward linkage used a fixed seed-42 sample of {hierarchical['customers']:,} transformed training customers "
        f"and was cut at K={k}. On that sample, Ward silhouette was {hierarchical['ward_silhouette']:.3f}, "
        f"K-means silhouette was {hierarchical['kmeans_silhouette']:.3f}, and the adjusted Rand index between them "
        f"was {hierarchical['ari_to_kmeans']:.3f}.", "",
        "![Truncated Ward dendrogram](hierarchical_dendrogram.png)", "",
        "## Segment profiles", "",
        "Persona names use the largest qualifying training mean shift among the listed behaviors. The regular-use "
        "description applies when no directional shift exceeds 0.20 training standard deviations. Counts and native "
        "means and medians in `profiles.csv` describe assigned customers across all three partitions. A salary-loss "
        "mean is the share among observed, eligible customers. Actions are hypotheses for follow-up in the simulated data.", "",
        "| Cluster | Persona | Customers | Share | Proposed action |", "|---:|---|---:|---:|---|",
    ])
    for row in profiles.itertuples(index=False):
        lines.append(f"| {row.cluster_id} | {row.persona} | {row.customer_count:,} | {row.customer_share:.1%} | {row.action} |")
    lines.extend([
        "", "![Training profile mean shifts](cluster_profiles.png)", "",
        "`assignments.csv` gives one cluster per customer. `selection.csv` summarizes candidates and `seed_runs.csv` "
        "records scores by seed. `segmentation_pipeline.joblib` accepts the ten named model fields for prediction.", "",
    ])
    (output / "SEGMENTATION_REPORT.md").write_text("\n".join(lines), encoding="utf-8")


def run_segmentation(data, output):
    train = data.loc[data["split"].eq("train"), FEATURES]
    validation = data.loc[data["split"].eq("validation"), FEATURES]
    test = data.loc[data["split"].eq("test"), FEATURES]
    if len(train) < 8 or len(validation) < 3:
        raise ValueError("The train partition needs at least eight customers and validation needs at least three.")
    preprocessing = preprocessor()
    train_values = preprocessing.fit_transform(train)
    validation_values = preprocessing.transform(validation)
    diagnostics, seed_runs, models = evaluate_candidates(train_values, validation_values)
    k, fallback = select_k(diagnostics)
    chosen_runs = seed_runs.loc[seed_runs.k.eq(k)].sort_values(["validation_silhouette", "seed"], ascending=[False, True])
    seed = int(chosen_runs.iloc[0].seed)
    model = models[k, seed]
    pipeline = Pipeline([("preprocess", preprocessing), ("kmeans", model)])
    assigned = pipeline.predict(data[FEATURES])
    profiles, shifts = build_profiles(data, assigned)
    test_values = preprocessing.transform(test)
    test_distances = pairwise_distances(test_values)
    np.fill_diagonal(test_distances, 0)
    test_silhouette = safe_silhouette(test_distances, model.predict(test_values))

    output.mkdir(parents=True, exist_ok=True)
    pipeline_path = output / "segmentation_pipeline.joblib"
    joblib.dump(pipeline, pipeline_path)
    round_trip = joblib.load(pipeline_path).predict(data[FEATURES])
    np.testing.assert_array_equal(assigned, round_trip)
    data[["customer_id"]].assign(cluster_id=assigned).to_csv(output / "assignments.csv", index=False)
    profiles.to_csv(output / "profiles.csv", index=False)
    diagnostics["accepted"] = diagnostics.minimum_cluster_share.ge(MIN_SHARE) & diagnostics.median_pairwise_ari.ge(MIN_ARI)
    diagnostics["selected"] = diagnostics.k.eq(k)
    diagnostics.to_csv(output / "selection.csv", index=False)
    seed_runs.to_csv(output / "seed_runs.csv", index=False)
    save_candidate_plot(diagnostics, k, output / "cluster_selection.png")
    hierarchical = save_hierarchical_comparison(train_values, model.labels_, k, output / "hierarchical_dendrogram.png")
    save_profile_plot(shifts, output / "cluster_profiles.png")
    write_report(output, data, diagnostics, profiles, seed, k, fallback, hierarchical, test_silhouette)
    return k


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--features", type=Path, default=ROOT / "03_feature_engineering" / "output" / "customer_features.csv")
    parser.add_argument("--splits", type=Path, default=MODEL_OUTPUT / "splits.csv")
    parser.add_argument("--output-dir", type=Path, default=MODEL_OUTPUT / "segmentation")
    args = parser.parse_args()
    data = load_partitions(args.features, args.splits)
    with threadpool_limits(limits=1):
        k = run_segmentation(data, args.output_dir)
    print(f"Assigned {len(data):,} customers to {k} clusters in {args.output_dir}")


if __name__ == "__main__":
    main()
