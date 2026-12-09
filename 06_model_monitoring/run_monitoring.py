"""Produce the local Module 7 scenario evidence from the frozen Module 5 run."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile

import joblib
import matplotlib
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score
from threadpoolctl import threadpool_limits


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(ROOT / "03_feature_engineering"), str(ROOT / "04_model_development")]
from audit_retention import BASE, MAX_CONTACTS, RANDOM_SEED, RANDOM_TRIALS, evaluate_policies, make_random_draws
from build_features import build_features
from segment import FEATURES as SEGMENT_FEATURES
from train_classifiers import SIMULATED_TARGET, top_budget

matplotlib.use("Agg")
from matplotlib import pyplot as plt


MODEL = ROOT / "04_model_development/output"
REFERENCE = "2024-12-31"
DEPLOYMENT = "2025-03-31"
REVIEW = "2025-06-30"
SCENARIOS = ("normal", "telemetry", "financial")
DISTRIBUTION_FEATURES = ("login_change", "transaction_change", "inflow_change")
SCENARIO_NAMES = {"normal": "Normal operation", "telemetry": "Missing login telemetry",
                  "financial": "Financial disengagement"}
DRIFT = {
    "login_missing_rate": ("Tỷ lệ thiếu log đăng nhập", "fraction"),
    "salary_loss_rate": ("Tỷ lệ gián đoạn nhận lương", "fraction"),
    "inflow_change": ("Trung vị thay đổi dòng tiền vào", "fraction"),
    "transaction_change": ("Trung vị thay đổi giao dịch", "fraction"),
    "transaction_trend": ("Trung vị xu hướng giao dịch 6 tháng", "txn_per_month"),
    "app_failure_rate": ("Tỷ lệ lỗi app trên lượt thử", "fraction"),
    "open_ticket_rate": ("Tỷ lệ khách còn ticket mở", "fraction"),
}


def scalar(value):
    return None if pd.isna(value) else float(value)


def performance(scored, period):
    """Measure ranking only when the full quarter's outcomes are present."""
    stats = dict(period=period, customers=len(scored), positives=None, ap=None, ap_baseline=None, recall_at_10=None)
    if scored.empty or "actual_churn" not in scored or scored.actual_churn.isna().any():
        return stats
    labels = scored.actual_churn.to_numpy(dtype=int)
    if not np.isin(labels, [0, 1]).all():
        raise ValueError("Quarter outcomes must be binary.")
    positives = int(labels.sum())
    stats.update(positives=positives, ap_baseline=positives / len(labels))
    if 0 < positives < len(labels):
        selected = top_budget(scored.probability, scored.customer_id)
        stats.update(ap=float(average_precision_score(labels, scored.probability)),
                     recall_at_10=float(labels[selected].sum() / positives))
    return stats


def transition_table(march, june, personas):
    """Count transitions for the intersection of the two eligible snapshots."""
    matched = march[["cluster_id"]].join(june[["cluster_id"]], how="inner", lsuffix="_from", rsuffix="_to",
                                         validate="one_to_one")
    counts = pd.crosstab(matched.cluster_id_from, matched.cluster_id_to).reindex(
        index=list(personas), columns=list(personas), fill_value=0)
    rows = []
    for origin, row in counts.iterrows():
        total = row.sum()
        for destination, customers in row.items():
            rows.append(dict(from_cluster=int(origin), to_cluster=int(destination), from_persona=personas[origin],
                             to_persona=personas[destination], customers=int(customers),
                             row_share=float(customers / total) if total else None))
    return rows


def score_snapshot(features, classifier, segmenter):
    scored = features.set_index("customer_id", verify_integrity=True).sort_index()
    scored["probability"] = classifier["estimator"].predict_proba(scored[classifier["features"]])[:, 1]
    scored["cluster_id"] = segmenter.predict(scored[SEGMENT_FEATURES])
    return scored


def for_period(history, profiles, cutoff, ids):
    transactions = history.transactions.loc[history.transactions.customer_id.isin(ids)]
    behavior = history.behavior.loc[history.behavior.customer_id.isin(ids)]
    return build_features(transactions, behavior, profiles.loc[profiles.customer_id.isin(ids)], as_of=cutoff)


def scenario_trends(history, ids):
    behavior = history.behavior.query("month >= '2025-01' and customer_id in @ids")
    transactions = history.transactions.query("month >= '2025-01' and customer_id in @ids")
    monthly = transactions.merge(behavior, on=["customer_id", "month"], validate="one_to_one")
    monthly["login_missing"] = monthly.app_logins.isna()
    monthly["salary_received"] = monthly.salary_received.astype(str).str.lower().eq("true")
    return (monthly.groupby("month", as_index=False).agg(
        customers=("customer_id", "size"), login_missing_rate=("login_missing", "mean"),
        app_txn_per_customer=("app_txn", "mean"), median_inflow_eur=("monthly_inflow", "median"),
        salary_receipt_rate=("salary_received", "mean")).to_dict("records"))


def drift_values(features, behavior, months):
    observed_ids = features.customer_id
    rows = behavior.loc[behavior.month.isin(months) & behavior.customer_id.isin(observed_ids)]
    attempts = rows.app_attempts.sum()
    return dict(login_missing_rate=scalar(rows.app_logins.isna().mean()),
                salary_loss_rate=scalar(features.salary_loss_flag.mean()),
                inflow_change=scalar(features.inflow_change.median()),
                transaction_change=scalar(features.transaction_change.median()),
                transaction_trend=scalar(features.transaction_trend_6m.median()),
                app_failure_rate=scalar(rows.app_failures.sum() / attempts) if attempts else None,
                open_ticket_rate=scalar(features.unresolved_issues.gt(0).mean()))


def distribution_table(training, scenarios):
    rows = []
    for feature in DISTRIBUTION_FEATURES:
        finite = {}
        for cohort, frame in {"train": training, **scenarios}.items():
            values = frame[feature].to_numpy(dtype=float, na_value=np.nan)
            finite[cohort] = (values[np.isfinite(values)], len(values))
        reference, _ = finite["train"]
        cuts = np.unique(np.quantile(reference, np.arange(1, 10) / 10)) if len(reference) else []
        edges = [-np.inf, *cuts, np.inf]
        for cohort, (values, total) in finite.items():
            counts = np.histogram(values, bins=edges)[0]
            for index, (lower, upper, count) in enumerate(zip(edges, edges[1:], counts), 1):
                rows.append(dict(feature=feature, cohort=cohort, as_of=REFERENCE if cohort == "train" else REVIEW,
                                 bin=index, lower=scalar(lower), upper=scalar(upper), customers=int(count),
                                 observed=len(values), missing=total - len(values), total=total))
    return pd.DataFrame(rows)


def assess_drift(reference, current, limits, normal_expected):
    rows = []
    for metric, base in reference.items():
        label, unit = DRIFT[metric]
        value, limit, center = current[metric], limits[metric], normal_expected[metric]
        change = value - base if value is not None and base is not None else None
        deviation = value - center if value is not None and center is not None else None
        status = "unavailable" if deviation is None or limit is None else (
            "warning" if abs(deviation) > limit + 1e-12 else "normal")
        rows.append(dict(metric=metric, label=label, reference=base, current=value, change=change,
                         normal_expected=center, deviation_from_normal=deviation,
                         warning_threshold=limit, status=status, unit=unit))
    return rows


def normal_limits(reference, normal_runs):
    rows = []
    for seed, stats in normal_runs:
        for metric, base in reference.items():
            value = stats[metric]
            rows.append(dict(seed=seed, metric=metric, train_reference=base, current=value,
                             absolute_change=abs(value - base) if base is not None and value is not None else None))
    samples = pd.DataFrame(rows)
    medians = samples.groupby("metric").current.median()
    samples["normal_expected"] = samples.metric.map(medians)
    samples["absolute_deviation_from_normal"] = (samples.current - samples.normal_expected).abs()
    deviations = samples.groupby("metric").absolute_deviation_from_normal.quantile(.95)
    limits = {metric: scalar(limit) for metric, limit in deviations.items()}
    centers = {metric: scalar(center) for metric, center in medians.items()}
    return limits, centers, samples


def attach_policy(stats, scored):
    draws = make_random_draws(len(scored), MAX_CONTACTS, RANDOM_TRIALS, RANDOM_SEED)
    summary, _, outreach = evaluate_policies(scored, *BASE, MAX_CONTACTS, draws)
    value = summary.set_index("policy").loc["positive_expected_net"]
    ids = set(outreach["positive_expected_net"].customer_id)
    stats.update(expected_net_eur=float(value.net_expected_benefit_eur), selected_contacts=int(value.contacts))
    return ids


def scenario_alerts(drift, q2):
    alerts = []
    for row in drift:
        if row["status"] != "warning":
            continue
        if row["metric"] == "login_missing_rate":
            action = "Đối chiếu với giao dịch app và kiểm tra hệ thống ghi nhận trước khi liên hệ khách."
        elif row["metric"] in {"inflow_change", "salary_loss_rate"}:
            action = "Rà soát nhóm gián đoạn nhận lương và ưu tiên xác minh thay đổi dòng tiền."
        else:
            action = "Kiểm tra nhóm khách, mẫu số và dữ liệu nguồn của chỉ số này."
        alerts.append(dict(level="warning", metric=row["metric"], message=f'{row["label"]} vượt ngưỡng biến động bình thường.',
                           action=action))
    quality_status = "warning" if any(row["metric"] == "login_missing_rate" for row in alerts) else "normal"
    valid_outcomes = q2["ap"] is not None and min(q2["positives"], q2["customers"] - q2["positives"]) >= 20
    if (quality_status == "normal" and valid_outcomes and q2["ap"] <= q2["ap_baseline"]
            and q2["recall_at_10"] <= .10):
        alerts.append(dict(level="critical", metric="model_performance",
                           message="AP không vượt tỷ lệ churn và Recall@10% không vượt 10%.",
                           action="Kiểm tra nhãn, tập khách và nguyên nhân suy giảm trước khi cân nhắc huấn luyện lại."))
    return quality_status, alerts


def write_json(path, value):
    """Publish a complete monitoring payload in one replacement."""
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as staging:
        source = Path(staging.name)
        try:
            json.dump(value, staging, ensure_ascii=False, indent=2, allow_nan=False)
        except Exception:
            staging.close()
            source.unlink()
            raise
    source.replace(path)


def save_continuation(output, scenario, history):
    folder = output / "histories" / scenario
    folder.mkdir(parents=True, exist_ok=True)
    for name, frame in (("transactions", history.transactions), ("behavior", history.behavior)):
        frame.loc[frame.month.ge("2025-01")].to_csv(folder / f"{name}.csv.gz", index=False,
                                                   compression={"method": "gzip", "mtime": 0})
    history.q2_targets.to_csv(folder / "q2_outcomes.csv", index=False)


def write_figure(payload, output):
    fig, axes = plt.subplots(1, 3, figsize=(14, 4.2), layout="constrained")
    colors = dict(normal="#437393", telemetry="#c78226", financial="#1767ab")
    for scenario in SCENARIOS:
        trends = pd.DataFrame(payload[scenario]["trends"])
        months = pd.to_datetime(trends.month).dt.strftime("%b")
        axes[0].plot(months, 100 * trends.login_missing_rate, marker="o", color=colors[scenario],
                     label=SCENARIO_NAMES[scenario])
        axes[1].plot(months, 100 * trends.salary_receipt_rate, marker="o", color=colors[scenario])
    axes[0].set(title="Missing login records", xlabel="2025", ylabel="Customer months (%)")
    axes[0].legend(fontsize=8)
    axes[1].set(title="Salary receipts", xlabel="2025", ylabel="Customers with salary (%)")
    table = pd.DataFrame(payload["financial"]["transitions"]).pivot(
        index="from_cluster", columns="to_cluster", values="customers")
    image = axes[2].imshow(table, cmap="Blues")
    for row, values in enumerate(table.to_numpy()):
        for col, value in enumerate(values):
            axes[2].text(col, row, f"{value}", ha="center", va="center",
                         color="white" if image.norm(value) > .55 else "#14233e")
    axes[2].set(title="Financial scenario transitions", xlabel="June cluster", ylabel="March cluster",
                xticks=range(5), yticks=range(5))
    for axis in axes[:2]:
        axis.grid(axis="y", alpha=.25)
    fig.savefig(output / "q2_monitoring.png", dpi=160)
    plt.close(fig)


def run(output, seed, normal_repeats):
    from continuation import simulate_extension, validate_continuation

    profiles = pd.read_csv(ROOT / "data/Bank Customer Churn Prediction.csv")
    transactions = pd.read_csv(ROOT / "data/clean/synthetic_transactions_monthly.csv")
    behavior = pd.read_csv(ROOT / "data/clean/synthetic_behavior_monthly.csv")
    splits = pd.read_csv(MODEL / "splits.csv").set_index("customer_id", verify_integrity=True)
    q1_targets = pd.read_csv(MODEL / "targets/simulated_q1_2025.csv").set_index("customer_id", verify_integrity=True)
    test_ids = splits.index[splits.split.eq("test")]
    active = q1_targets.loc[test_ids, SIMULATED_TARGET].eq(0)
    march_ids = active.index[active]
    classifier_path = MODEL / "classification/model_B.joblib"
    segmenter_path = MODEL / "segmentation/segmentation_pipeline.joblib"
    classifier, segmenter = joblib.load(classifier_path), joblib.load(segmenter_path)
    personas = pd.read_csv(MODEL / "segmentation/profiles.csv").set_index("cluster_id").persona.to_dict()
    reference = pd.read_csv(ROOT / "03_feature_engineering/output/customer_features.csv")
    training = reference.loc[reference.customer_id.isin(splits.index[splits.split.eq("train")])]
    train_stats = drift_values(training, behavior, ["2024-10", "2024-11", "2024-12"])
    q1 = score_snapshot(reference.loc[reference.customer_id.isin(test_ids)], classifier, segmenter)
    q1["actual_churn"] = q1_targets[SIMULATED_TARGET]
    q1_frame = q1.join(pd.Series(personas, name="persona"), on="cluster_id").reset_index()
    q1_metrics = performance(q1_frame, "2025Q1")
    attach_policy(q1_metrics, q1_frame)
    source = (transactions, behavior, profiles, q1_targets.reset_index())
    histories = simulate_extension(*source, seed=seed)
    q2_months = ["2025-04", "2025-05", "2025-06"]
    normal_runs = []
    for reference_seed in range(seed + 1, seed + 1 + normal_repeats):
        history = simulate_extension(*source, seed=reference_seed, scenarios=("normal",))["normal"]
        labels = history.q2_targets.set_index("customer_id").loc[march_ids, SIMULATED_TARGET]
        features = for_period(history, profiles, REVIEW, labels.index[labels.eq(0)])
        normal_runs.append((reference_seed, drift_values(features, history.behavior, q2_months)))
    limits, centers, normal_samples = normal_limits(train_stats, normal_runs)
    baseline = histories["normal"]
    march = score_snapshot(for_period(baseline, profiles, DEPLOYMENT, march_ids), classifier, segmenter)
    np.testing.assert_array_equal(march.index, march_ids.sort_values())
    payload, scored_rows, snapshot_rows, june_snapshots = {}, [], [], {}
    for scenario, history in histories.items():
        validate_continuation(history, profiles, q1_targets.reset_index())
        for name in ("transactions", "behavior"):
            original = getattr(baseline, name).query("month <= '2025-03'")
            branch = getattr(history, name).query("month <= '2025-03'")
            pd.testing.assert_frame_equal(original.reset_index(drop=True), branch.reset_index(drop=True), check_dtype=False)
        labels = history.q2_targets.set_index("customer_id", verify_integrity=True).loc[march.index]
        june_features = for_period(history, profiles, REVIEW, labels.index[labels[SIMULATED_TARGET].eq(0)])
        june_snapshots[scenario] = june_features
        june = score_snapshot(june_features, classifier, segmenter)
        scored = march.assign(actual_churn=labels[SIMULATED_TARGET], event_month=labels.event_month).join(
            pd.Series(personas, name="persona"), on="cluster_id").reset_index()
        stats = performance(scored, "2025Q2")
        selected = attach_policy(stats, scored)
        ranked = scored.iloc[top_budget(scored.probability, scored.customer_id)].customer_id
        scored_rows.append(scored[["customer_id", "as_of_date", "probability", "cluster_id", "actual_churn", "event_month"]]
                           .assign(scenario=scenario, top_10=scored.customer_id.isin(ranked),
                                   positive_net=scored.customer_id.isin(selected)))
        for snapshot in (march, june):
            snapshot_rows.append(snapshot[["as_of_date", "probability", "cluster_id"]].reset_index().assign(scenario=scenario))
        drift = assess_drift(train_stats, drift_values(june_features, history.behavior, q2_months), limits, centers)
        quality_status, alerts = scenario_alerts(drift, stats)
        payload[scenario] = dict(scenario=scenario, reference_as_of=REFERENCE, score_as_of=DEPLOYMENT, review_as_of=REVIEW,
                                 quality_status=quality_status, alerts=alerts, metrics=[q1_metrics, stats],
                                 trends=scenario_trends(history, march_ids), drift=drift,
                                 transitions=transition_table(march, june, personas), transition_customers=len(june),
                                 q2_outcomes_available=True, affected_customers=len(set(history.exposed_ids) & set(march_ids)))
        save_continuation(output, scenario, history)
    pd.testing.assert_frame_equal(histories["telemetry"].transactions, baseline.transactions)
    pd.testing.assert_frame_equal(histories["telemetry"].q2_targets, baseline.q2_targets)
    snapshots = pd.concat(snapshot_rows, ignore_index=True)
    june_scores = snapshots.loc[snapshots.as_of_date.eq(REVIEW)].pivot(index="customer_id", columns="scenario", values="probability")
    change = (june_scores.telemetry - june_scores.normal).abs().dropna()
    payload["telemetry"]["june_score_effect"] = dict(matched_customers=len(change), changed_customers=int(change.gt(1e-12).sum()),
                                                     mean_abs_change=float(change.mean()), max_abs_change=float(change.max()))
    for field in ("metrics", "trends", "drift", "transitions", "alerts"):
        records = [dict(scenario=scenario, **row) for scenario, entry in payload.items() for row in entry[field]]
        pd.DataFrame(records).to_csv(output / f"{field}.csv", index=False)
    normal_samples.to_csv(output / "normal_drift_reference.csv", index=False)
    pd.concat(scored_rows, ignore_index=True).to_csv(output / "q2_holdout_scores.csv", index=False)
    snapshots.to_csv(output / "snapshot_scores.csv", index=False)
    distribution_table(training, june_snapshots).to_csv(output / "feature_distributions.csv", index=False)
    write_json(output / "run_metadata.json", dict(seed=seed, normal_repeats=normal_repeats,
               classifier_sha256=sha256(classifier_path.read_bytes()).hexdigest(),
               segmenter_sha256=sha256(segmenter_path.read_bytes()).hexdigest()))
    write_figure(payload, output)
    write_json(output / "monitoring.json", payload)
    return payload


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=HERE / "output")
    parser.add_argument("--seed", type=int, default=202504)
    parser.add_argument("--normal-repeats", type=int, default=20)
    args = parser.parse_args()
    if args.normal_repeats < 2:
        parser.error("Use at least two normal runs to estimate the variability envelope.")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    failed = args.output_dir / "run_failure.json"
    try:
        with threadpool_limits(limits=2):
            payload = run(args.output_dir, args.seed, args.normal_repeats)
    except (AssertionError, ValueError, OSError) as error:
        write_json(failed, {"level": "critical", "reason": str(error), "action": "Check the scenario and data pipeline."})
        raise
    failed.unlink(missing_ok=True)
    for scenario, result in payload.items():
        stats = result["metrics"][-1]
        print(f'{scenario}: {stats["positives"]}/{stats["customers"]} Q2 events, AP {stats["ap"]}, '
              f'{result["transition_customers"]} transitions, {len(result["alerts"])} alerts')


if __name__ == "__main__":
    main()
