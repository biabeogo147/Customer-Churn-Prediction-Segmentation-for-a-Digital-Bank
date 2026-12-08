"""Audit frozen A/B models and rerun the synthetic Q1 experiment across seeds."""

import argparse
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score

from train_classifiers import HERE, ROOT, SIMULATED_TARGET, evaluate, simulate_q1, top_budget
from matplotlib import pyplot as plt


OUTPUT = HERE / "output"
AUDIT = OUTPUT / "audit"
FEATURES = ROOT / "03_feature_engineering/output/customer_features.csv"
CUSTOMERS = ROOT / "data/Bank Customer Churn Prediction.csv"
HISTORY_SEEDS = (42, 43, 44)
TARGET_SEEDS = (202501, 202502, 202503)
BOOTSTRAP_METRICS = ("average_precision", "roc_auc", "brier", "recall_at_10")


def ranking_metrics(labels, scores):
    return {
        "average_precision": average_precision_score(labels, scores),
        "roc_auc": roc_auc_score(labels, scores),
        "brier": brier_score_loss(labels, scores),
    }


def paired_bootstrap(labels, ids, score_sets, draws=2000, seed=42):
    """Use common customer draws and rerank each sample at the same budget fraction."""
    labels, ids = np.asarray(labels), np.asarray(ids)
    score_sets = {name: np.asarray(scores) for name, scores in score_sets.items()}

    def estimates(sample):
        outcomes, customers = labels[sample], ids[sample]
        result = {}
        for name, values in score_sets.items():
            scores = values[sample]
            metrics = ranking_metrics(outcomes, scores)
            metrics["recall_at_10"] = outcomes[top_budget(scores, customers)].sum() / outcomes.sum()
            result[name] = np.array([metrics[key] for key in BOOTSTRAP_METRICS])
        result["model_minus_baseline"] = result["model"] - result["baseline"]
        return result

    observed = estimates(np.arange(len(labels)))
    samples = {name: [] for name in observed}
    rng = np.random.default_rng(seed)
    for _ in range(draws):
        sample = rng.integers(len(labels), size=len(labels))
        if np.unique(labels[sample]).size < 2:
            continue
        for name, values in estimates(sample).items():
            samples[name].append(values)
    rows = []
    for name, estimate in observed.items():
        lower, upper = np.percentile(samples[name], [2.5, 97.5], axis=0)
        for index, metric in enumerate(BOOTSTRAP_METRICS):
            rows.append({"series": name, "metric": metric, "estimate": estimate[index],
                         "lower": lower[index], "upper": upper[index], "valid_draws": len(samples[name])})
    return pd.DataFrame(rows)


def group_audit(frame):
    rows = []
    for experiment, cohort in frame.groupby("experiment", sort=True):
        dimensions = {
            "country": cohort.country,
            "gender": cohort.gender,
            "country_gender": cohort.country.astype(str) + " / " + cohort.gender.astype(str),
        }
        for dimension, values in dimensions.items():
            for group, selection in cohort.groupby(values, sort=True, dropna=False):
                customers = len(selection)
                positives = selection.actual_churn.sum()
                negatives = customers - positives
                priority = selection.top_10.sum()
                priority_positives = selection.loc[selection.top_10, "actual_churn"].sum()
                eligible = customers >= 100 and min(positives, negatives) >= 20
                metrics = (ranking_metrics(selection.actual_churn, selection.probability) if eligible
                           else dict.fromkeys(BOOTSTRAP_METRICS[:3], np.nan))
                rows.append({"experiment": experiment, "dimension": dimension, "group": group,
                             "customers": customers, "positives": positives, "negatives": negatives,
                             "observed_rate": positives / customers, "mean_score": selection.probability.mean(),
                             "priority_contacts": priority, "priority_rate": priority / customers,
                             "priority_positives": priority_positives,
                             "priority_recall": priority_positives / positives if positives else np.nan,
                             "metric_eligible": eligible, **metrics})
    return pd.DataFrame(rows)


def calibration_bins(labels, scores):
    scores = np.asarray(scores)
    bins = np.zeros(len(scores), dtype=int) if np.unique(scores).size <= 1 else pd.qcut(
        scores, q=8, labels=False, duplicates="drop")
    return (pd.DataFrame({"bin": bins + 1, "label": labels, "score": scores})
            .groupby("bin", sort=True, as_index=False).agg(
                customers=("label", "size"), positives=("label", "sum"), observed_rate=("label", "mean"),
                mean_score=("score", "mean"), min_score=("score", "min"), max_score=("score", "max")))


def history_path(destination, seed):
    return destination / f"seed_{seed}" / "customer_features.csv"


def prepare_histories(destination):
    for seed in HISTORY_SEEDS[1:]:
        feature_output = history_path(destination, seed).parent
        with TemporaryDirectory(prefix=f"capstone-history-{seed}-") as temp:
            scratch = Path(temp)
            commands = (
                ("00_data_generation/generate_synthetic.py", "--seed", str(seed), "--output-dir", scratch),
                ("02_data_cleaning/clean_data.py", "--input-dir", scratch / "raw", "--output-dir", scratch / "clean",
                 "--injection-log", scratch / "reference/injection_log.csv"),
                ("03_feature_engineering/build_features.py", "--input-dir", scratch / "clean",
                 "--output-dir", feature_output),
            )
            for command in commands:
                subprocess.run([sys.executable, "-B", *map(str, command)], cwd=ROOT, check=True)


def read_history(path, expected_ids):
    features = pd.read_csv(path, dtype={"as_of_date": str}).sort_values("customer_id").reset_index(drop=True)
    if (not features.as_of_date.eq("2024-12-31").all()
            or {"split", "churn", SIMULATED_TARGET, "event_month"}.intersection(features)):
        raise ValueError(f"Unexpected snapshot date or label columns in {path}")
    np.testing.assert_array_equal(features.customer_id, expected_ids)
    return features


def audited_scores(output, features, splits):
    test_ids = splits.loc[splits.split.eq("test"), "customer_id"]
    train_ids = splits.loc[splits.split.eq("train"), "customer_id"]
    holdout = features.set_index("customer_id", drop=False).loc[test_ids].reset_index(drop=True)
    stored = pd.read_csv(output / "classification/test_scores.csv")
    targets = {
        "A": pd.read_csv(CUSTOMERS, usecols=["customer_id", "churn"]).set_index("customer_id").churn,
        "B": pd.read_csv(output / "targets/simulated_q1_2025.csv").set_index("customer_id")[SIMULATED_TARGET],
    }
    score_frames, metrics, intervals, calibration = [], [], [], []
    bundles = {}
    for experiment, target in targets.items():
        saved = stored.loc[stored.experiment.eq(experiment)].set_index("customer_id").sort_index()
        np.testing.assert_array_equal(saved.index, test_ids)
        labels = target.loc[test_ids].to_numpy()
        if not np.isin(target.loc[splits.customer_id], [0, 1]).all():
            raise ValueError(f"Expected binary targets in experiment {experiment}")
        np.testing.assert_array_equal(saved.actual_churn, labels)
        bundle = joblib.load(output / f"classification/model_{experiment}.joblib")
        model_scores = bundle["estimator"].predict_proba(holdout)[:, 1]
        np.testing.assert_allclose(model_scores, saved.probability, rtol=0, atol=1e-12)
        prevalence = target.loc[train_ids].mean()
        scores_by_policy = {"model": model_scores, "baseline": np.full(len(holdout), prevalence)}
        np.testing.assert_array_equal(np.flatnonzero(saved.top_10), np.sort(top_budget(model_scores, test_ids)))
        score_frames.append(holdout[["customer_id", "country", "gender"]].assign(
            experiment=experiment, actual_churn=labels, probability=model_scores, top_10=saved.top_10.to_numpy()))
        for series, scores in scores_by_policy.items():
            # The constant-probability rule predicts a positive at 0.5. Its fixed-budget rule uses ID ties.
            threshold = bundle["threshold"] if series == "model" else .5
            tie_id = bundle["threshold_tie_customer_id"] if series == "model" else int(splits.customer_id.max())
            metrics.append({"experiment": experiment, "series": series, "customers": len(labels),
                            "positives": labels.sum(), "train_prevalence": prevalence, "threshold": threshold,
                            "threshold_tie_customer_id": tie_id, "mean_score": scores.mean(),
                            "top_10_positives": labels[top_budget(scores, test_ids)].sum(),
                            **evaluate(labels, scores, test_ids, threshold, tie_id)})
            calibration.append(calibration_bins(labels, scores).assign(experiment=experiment, series=series))
        intervals.append(paired_bootstrap(labels, test_ids, scores_by_policy).assign(experiment=experiment))
        bundles[experiment] = bundle
    return (pd.DataFrame(metrics), pd.concat(intervals, ignore_index=True),
            group_audit(pd.concat(score_frames, ignore_index=True)), pd.concat(calibration, ignore_index=True),
            bundles["B"])


def sensitivity(features, splits, baseline, bundle, histories):
    rows = []
    ids = splits.loc[splits.split.eq("test"), "customer_id"].to_numpy()
    for history_seed in HISTORY_SEEDS:
        history = features if history_seed == 42 else read_history(history_path(histories, history_seed), splits.customer_id)
        holdout = history.set_index("customer_id", drop=False).loc[ids].reset_index(drop=True)
        scores = bundle["estimator"].predict_proba(holdout)[:, 1]
        for target_seed in TARGET_SEEDS:
            simulated = simulate_q1(history, seed=target_seed).set_index("customer_id")
            labels = simulated.loc[ids, SIMULATED_TARGET].to_numpy()
            if (history_seed, target_seed) == (42, 202501):
                np.testing.assert_array_equal(simulated[SIMULATED_TARGET], baseline[SIMULATED_TARGET])
                np.testing.assert_array_equal(simulated.event_month.fillna(""), baseline.event_month.fillna(""))
            rows.append({"history_seed": history_seed, "target_seed": target_seed, "customers": len(ids),
                         "positives": labels.sum(), "prevalence": labels.mean(), "mean_score": scores.mean(),
                         "top_10_positives": labels[top_budget(scores, ids)].sum(),
                         **evaluate(labels, scores, ids, bundle["threshold"], bundle["threshold_tie_customer_id"])})
    return pd.DataFrame(rows)


def save_figures(calibration, scenarios, destination):
    fig, axes = plt.subplots(1, 2, figsize=(9, 4.2), layout="constrained")
    for axis, (experiment, cohort) in zip(axes, calibration.groupby("experiment")):
        limit = 1 if experiment == "A" else .25
        axis.plot([0, limit], [0, limit], linestyle="--", color="0.55", label="Perfect calibration")
        for name, series in cohort.groupby("series"):
            axis.plot(series.mean_score, series.observed_rate, marker="o", label=name.title())
        axis.set(title=f"Experiment {experiment}", xlabel="Mean predicted probability",
                 xlim=(0, limit), ylim=(0, limit), aspect="equal")
        axis.legend(loc="upper left", fontsize=8)
    axes[0].set_ylabel("Observed churn proportion")
    fig.savefig(destination / "calibration_audit.png", dpi=160)
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(8.5, 3.7), layout="constrained")
    for axis, (metric, title) in zip(axes, [("average_precision", "Average precision"), ("recall_at_10", "Recall at 10%")]):
        table = scenarios.pivot(index="history_seed", columns="target_seed", values=metric)
        picture = axis.imshow(table, cmap="Blues", vmin=0, vmax=max(.25, table.max().max()))
        for row, values in enumerate(table.to_numpy()):
            for column, value in enumerate(values):
                axis.text(column, row, f"{value:.3f}", ha="center", va="center",
                          color="white" if picture.norm(value) > .56 else "black")
        axis.set(title=title, xlabel="Target seed", ylabel="History seed",
                 xticks=range(len(table.columns)), xticklabels=table.columns,
                 yticks=range(len(table.index)), yticklabels=table.index)
    fig.savefig(destination / "sensitivity_B.png", dpi=160)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline-dir", type=Path, default=OUTPUT)
    parser.add_argument("--output-dir", type=Path, default=AUDIT / "classification")
    parser.add_argument("--history-dir", type=Path, default=AUDIT / "history")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--reuse-histories", action="store_true")
    group.add_argument("--histories-only", action="store_true")
    args = parser.parse_args()
    if not args.reuse_histories:
        prepare_histories(args.history_dir.resolve())
    if args.histories_only:
        return
    splits = pd.read_csv(args.baseline_dir / "splits.csv").sort_values("customer_id").reset_index(drop=True)
    if not splits.customer_id.is_unique or splits.split.value_counts().to_dict() != {
        "train": 7000, "validation": 1500, "test": 1500,
    }:
        raise ValueError("Expected one saved split assignment per customer with counts 7000/1500/1500")
    features = read_history(FEATURES, splits.customer_id)
    metrics, intervals, groups, calibration, bundle = audited_scores(args.baseline_dir, features, splits)
    baseline = pd.read_csv(args.baseline_dir / "targets/simulated_q1_2025.csv").set_index("customer_id").sort_index()
    scenarios = sensitivity(features, splits, baseline, bundle, args.history_dir)
    reference = scenarios.iloc[0]
    canonical = metrics.query("experiment == 'B' and series == 'model'").iloc[0]
    np.testing.assert_allclose(reference[list(BOOTSTRAP_METRICS)].astype(float),
                               canonical[list(BOOTSTRAP_METRICS)].astype(float), rtol=0, atol=1e-12)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    for name, frame in [("metrics", metrics), ("bootstrap", intervals), ("subgroups", groups),
                        ("calibration_bins", calibration), ("sensitivity_B", scenarios)]:
        frame.to_csv(args.output_dir / f"{name}.csv", index=False)
    save_figures(calibration, scenarios, args.output_dir)
    print(metrics[["experiment", "series", "average_precision", "roc_auc", "brier", "recall_at_10"]].to_string(index=False))
    print(scenarios[["history_seed", "target_seed", "positives", "average_precision", "recall_at_10"]].to_string(index=False))


if __name__ == "__main__":
    main()
