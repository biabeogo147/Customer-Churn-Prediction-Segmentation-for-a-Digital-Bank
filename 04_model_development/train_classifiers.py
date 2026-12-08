"""Train the Kaggle benchmark and the synthetic next-quarter churn experiment."""

import argparse
from itertools import accumulate
from math import ceil
from pathlib import Path

import joblib
import matplotlib
import numpy as np
import pandas as pd
from scipy.special import expit
from sklearn.base import BaseEstimator, TransformerMixin, clone
from sklearn.calibration import CalibratedClassifierCV, CalibrationDisplay
from sklearn.cluster import KMeans
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, f1_score, precision_score, recall_score, roc_auc_score
from sklearn.model_selection import RandomizedSearchCV, StratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler
from threadpoolctl import threadpool_limits

matplotlib.use("Agg")
import matplotlib.pyplot as plt


ROOT = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve().parent
SIMULATED_TARGET = "churn_next_quarter_simulated"
SEED = 42
GROUPS = (
    ["age", "tenure", "credit_score", "products_number", "credit_card", "active_member", "balance", "estimated_salary"],
    ["recency_days", "transaction_count_3m", "transaction_amount_3m", "avg_transaction_value_3m"],
    ["transaction_count_1m", "transaction_trend_6m", "inactive_months_3m", "transaction_change", "login_change",
     "app_share_3m", "app_share_change"],
    ["incident_failure_rate", "app_failure_rate_3m", "tickets_opened_3m", "unresolved_issues", "recovery_status"],
    ["monthly_inflow_sum_3m", "inflow_change", "avg_ending_balance_3m", "ending_balance_delta", "salary_loss_flag"],
)
ABLATION = list(accumulate(GROUPS))
CLUSTER_COLUMNS = [
    "recency_days", "transaction_count_3m", "transaction_amount_3m", "avg_ending_balance_3m",
    "app_share_3m", "app_share_change", "inflow_change", "salary_loss_flag", "transaction_change", "unresolved_issues",
]
LOG_COLUMNS = {
    "balance", "estimated_salary", "recency_days", "transaction_count_3m", "transaction_amount_3m",
    "avg_transaction_value_3m", "transaction_count_1m", "tickets_opened_3m", "unresolved_issues",
    "monthly_inflow_sum_3m", "avg_ending_balance_3m",
}


def simulate_q1(features, seed=202501):
    sorted_features = features.sort_values("customer_id").reset_index(drop=True)
    rng = np.random.default_rng(seed)
    inflow_loss = (-sorted_features.inflow_change).fillna(0).clip(0, 1).to_numpy()
    transaction_loss = (-sorted_features.transaction_change).fillna(0).clip(0, 1).to_numpy()
    backlog = (sorted_features.unresolved_issues / 3).clip(0, 1).to_numpy()
    customer_score = -3.6 + inflow_loss + .75 * transaction_loss + .5 * backlog
    customer_score += rng.normal(0, .75, len(sorted_features))
    event = np.full(len(sorted_features), None, dtype=object)
    for month in ("2025-01", "2025-02", "2025-03"):
        hazard = expit(customer_score + rng.normal(0, .4, len(event)))
        event[pd.isna(event) & (rng.random(len(event)) < hazard)] = month
    return pd.DataFrame({
        "customer_id": sorted_features.customer_id, SIMULATED_TARGET: pd.notna(event).astype(int), "event_month": event,
    })


def make_splits(labels):
    labels = labels.sort_values("customer_id").reset_index(drop=True)
    strata = labels.churn.astype(str) + "/" + labels[SIMULATED_TARGET].astype(str)
    train, holdout = train_test_split(labels.index, test_size=.30, random_state=SEED, stratify=strata)
    validation, test = train_test_split(holdout, test_size=.5, random_state=SEED, stratify=strata.loc[holdout])
    split = pd.Series("train", index=labels.index)
    split.loc[validation] = "validation"
    split.loc[test] = "test"
    return labels[["customer_id"]].assign(split=split)


def top_budget(scores, ids):
    return np.lexsort((np.asarray(ids), -np.round(scores, 12)))[:ceil(.10 * len(scores))]


def budget_threshold(scores, ids):
    last = top_budget(scores, ids)[-1]
    return float(np.round(scores[last], 12)), int(np.asarray(ids)[last])


def evaluate(outcomes, scores, ids, threshold, tie_id):
    outcomes, ids = np.asarray(outcomes), np.asarray(ids)
    rounded = np.round(scores, 12)
    contacts = (rounded > threshold) | ((rounded == threshold) & (ids <= tie_id))
    selected = outcomes[top_budget(scores, ids)]
    return {
        "average_precision": average_precision_score(outcomes, scores),
        "roc_auc": roc_auc_score(outcomes, scores),
        "brier": brier_score_loss(outcomes, scores),
        "f1": f1_score(outcomes, contacts, zero_division=0),
        "precision": precision_score(outcomes, contacts, zero_division=0),
        "recall": recall_score(outcomes, contacts, zero_division=0),
        "precision_at_10": selected.mean(),
        "recall_at_10": selected.sum() / outcomes.sum(),
        "lift_at_10": selected.mean() / outcomes.mean(),
        "contact_rate_at_threshold": contacts.mean(),
    }


def preprocess(columns, scale):
    categorical = [name for name in columns if name == "recovery_status"]
    logs = [name for name in columns if name in LOG_COLUMNS]
    other = [name for name in columns if name not in logs and name not in categorical]
    transforms = []
    for name, fields in (("log", logs), ("numeric", other)):
        if fields:
            steps = []
            if name == "log":
                steps.append(("log1p", FunctionTransformer(np.log1p, feature_names_out="one-to-one")))
            steps.append(("impute", SimpleImputer(strategy="median", add_indicator=True, keep_empty_features=True)))
            if scale:
                steps.append(("scale", StandardScaler()))
            transforms.append((name, Pipeline(steps), fields))
    if categorical:
        transforms.append(("category", OneHotEncoder(handle_unknown="ignore", sparse_output=False), categorical))
    return ColumnTransformer(transforms, verbose_feature_names_out=False)


class ClusterLabels(BaseEstimator, TransformerMixin):
    """Fit K=4 and one-hot encode its assignments inside the fold using this transformer."""

    def fit(self, features, y=None):
        self.scaler_ = preprocess(CLUSTER_COLUMNS, scale=True).fit(features)
        scaled = self.scaler_.transform(features)
        self.cluster_ = KMeans(n_clusters=4, n_init=10, random_state=SEED).fit(scaled)
        self.encoder_ = OneHotEncoder(handle_unknown="ignore", sparse_output=False)
        self.encoder_.fit(self.cluster_.labels_.reshape(-1, 1))
        return self

    def transform(self, features):
        clusters = self.cluster_.predict(self.scaler_.transform(features))
        return self.encoder_.transform(clusters.reshape(-1, 1))


def cv_folds():
    return StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)


def candidate_models():
    from xgboost import XGBClassifier

    return (
        ("Logistic Regression", LogisticRegression(max_iter=1500, random_state=SEED),
         {"C": [.1, 1, 10], "class_weight": [None, "balanced"]}, True),
        ("Random Forest", RandomForestClassifier(n_estimators=120, random_state=SEED, n_jobs=2),
         {"max_depth": [6, 12, None], "min_samples_leaf": [5, 20], "class_weight": [None, "balanced"]}, False),
        ("XGBoost", XGBClassifier(tree_method="hist", n_jobs=2, random_state=SEED, subsample=.8),
         {"n_estimators": [120, 240], "max_depth": [3, 5], "learning_rate": [.03, .08], "scale_pos_weight": [1, 3]}, False),
    )


def inspect_ablation(train, target, experiment):
    designs = [("E1", ABLATION[0]), ("E5", ABLATION[4])] if experiment == "A" else [
        (f"E{index}", columns) for index, columns in enumerate(ABLATION, start=1)
    ] + [("E6", ABLATION[-1])]
    rows = []
    for label, columns in designs:
        transform = preprocess(columns, scale=True)
        if label == "E6":
            transform.transformers.append(("cluster", ClusterLabels(), CLUSTER_COLUMNS))
        model = Pipeline([("preprocess", transform), ("model", LogisticRegression(C=1, max_iter=1500))])
        scores = cross_val_score(model, train, train[target], scoring="average_precision", cv=cv_folds())
        rows.append({"experiment": experiment, "features": label, "cv_ap_mean": scores.mean(), "cv_ap_std": scores.std(),
                     **{f"fold_{i}_ap": score for i, score in enumerate(scores, start=1)}})
    return rows


def save_explanations(pipeline, name, train, test, scores, experiment, destination):
    import shap

    transform, model = pipeline.named_steps["preprocess"], pipeline.named_steps["model"]
    fields = transform.get_feature_names_out()
    sample = test.sample(n=min(300, len(test)), random_state=SEED)
    example = test.iloc[[top_budget(scores, test.customer_id)[0]]]
    to_frame = lambda frame: pd.DataFrame(transform.transform(frame), columns=fields)
    if name == "Logistic Regression":
        background = to_frame(train.sample(n=min(100, len(train)), random_state=SEED))
        explainer = shap.LinearExplainer(model, background)
    else:
        explainer = shap.TreeExplainer(model)
    background_values = explainer(to_frame(sample))
    individual = explainer(to_frame(example))
    if background_values.values.ndim == 3:
        background_values = background_values[:, :, 1]
        individual = individual[:, :, 1]

    shap.plots.beeswarm(background_values, max_display=12, show=False)
    plt.savefig(destination / f"shap_{experiment}_global.png", dpi=140, bbox_inches="tight")
    plt.close()
    shap.plots.waterfall(individual[0], max_display=10, show=False)
    plt.savefig(destination / f"shap_{experiment}_customer.png", dpi=140, bbox_inches="tight")
    plt.close()
    return int(example.customer_id.iloc[0])


def train_experiment(data, target, experiment, columns, destination, calibration_ax):
    train = data.loc[data.split.eq("train")]
    validation = data.loc[data.split.eq("validation")]
    test = data.loc[data.split.eq("test")]
    comparisons, estimators = [], []
    for name, model, grid, scale in candidate_models():
        pipeline = Pipeline([("preprocess", preprocess(columns, scale)), ("model", model)])
        search = RandomizedSearchCV(
            pipeline, {f"model__{key}": values for key, values in grid.items()}, n_iter=6, cv=cv_folds(),
            scoring="average_precision", random_state=SEED, error_score="raise",
        ).fit(train, train[target])
        validation_scores = search.predict_proba(validation)[:, 1]
        validation_cutoff, validation_tie = budget_threshold(validation_scores, validation.customer_id.to_numpy())
        validation_metrics = evaluate(validation[target], validation_scores, validation.customer_id,
                                      validation_cutoff, validation_tie)
        validation_ap = validation_metrics["average_precision"]
        comparisons.append({"experiment": experiment, "model": name, "cv_ap": search.best_score_,
                            "validation_ap": validation_ap, "parameters": str(search.best_params_),
                            **{f"validation_{key}": validation_metrics[key] for key in ("roc_auc", "precision", "recall", "f1")}})
        estimators.append(search.best_estimator_)
        print(f"{experiment}: {name}, validation AP {validation_ap:.4f}", flush=True)

    best_ap = max(row["validation_ap"] for row in comparisons)
    selected = next(index for index, row in enumerate(comparisons) if best_ap - row["validation_ap"] <= .01)
    for index, row in enumerate(comparisons):
        row["selected"] = index == selected
    chosen = comparisons[selected]["model"]
    fitted = estimators[selected]
    calibrated = CalibratedClassifierCV(estimator=clone(fitted), method="sigmoid", cv=cv_folds(), ensemble=False)
    calibrated.fit(train, train[target])
    validation_scores = calibrated.predict_proba(validation)[:, 1]
    cutoff, tie_id = budget_threshold(validation_scores, validation.customer_id.to_numpy())
    raw_scores = fitted.predict_proba(test)[:, 1]
    test_scores = calibrated.predict_proba(test)[:, 1]
    metrics = {
        "experiment": experiment, "model": chosen, "target": target, "test_customers": len(test),
        "test_positives": int(test[target].sum()), "validation_threshold": cutoff, "threshold_tie_customer_id": tie_id,
        **evaluate(test[target], test_scores, test.customer_id, cutoff, tie_id),
        "uncalibrated_brier": brier_score_loss(test[target], raw_scores),
    }
    CalibrationDisplay.from_predictions(test[target], test_scores, n_bins=8, strategy="quantile",
                                        name=f"{experiment} (sigmoid)", ax=calibration_ax)
    selected_contacts = np.zeros(len(test), dtype=bool)
    selected_contacts[top_budget(test_scores, test.customer_id)] = True
    scores = test[["customer_id"]].assign(experiment=experiment, actual_churn=test[target],
                                         probability=test_scores, top_10=selected_contacts)

    model_path = destination / f"model_{experiment}.joblib"
    joblib.dump({"estimator": calibrated, "features": columns, "threshold": cutoff,
                 "threshold_tie_customer_id": tie_id, "target": target}, model_path, compress=3)
    reloaded = joblib.load(model_path)["estimator"]
    np.testing.assert_allclose(test_scores, reloaded.predict_proba(test)[:, 1], rtol=0, atol=1e-12)
    metrics["shap_example_customer_id"] = save_explanations(fitted, chosen, train, test, test_scores, experiment, destination)
    metrics["shap_scale"] = "raw class probability" if chosen == "Random Forest" else "raw log-odds"
    return comparisons, metrics, scores


def report_results(data, metrics, ablation, destination):
    prevalence = data[["churn", SIMULATED_TARGET]].mean()
    lines = [
        "# Hai thí nghiệm phân loại churn", "",
        f"- A sử dụng nhãn Kaggle với tỷ lệ dương {prevalence.churn:.2%}. Hồ sơ Kaggle là đầu vào cho mô hình chính.",
        f"- B sử dụng nhãn mô phỏng quý I/2025 với tỷ lệ dương {prevalence[SIMULATED_TARGET]:.2%}.",
        "- Hai mô hình dùng chung phân hoạch 70/15/15. Tập test mô phỏng tổng quát hóa sang khách chưa thấy tại cùng mốc quan sát.",
        "- Ngưỡng theo ngân sách được chọn trên validation. Các chỉ số @10% xếp hạng riêng đúng 10% khách test.",
        "", "## Kết quả trên test", "",
        "| Thí nghiệm | Mô hình | AP | ROC-AUC | Brier | Precision | Recall | F1 | Recall@10% | Lift@10% |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in metrics.itertuples(index=False):
        lines.append(f"| {row.experiment} | {row.model} | {row.average_precision:.3f} | {row.roc_auc:.3f} | "
                     f"{row.brier:.3f} | {row.precision:.3f} | {row.recall:.3f} | {row.f1:.3f} | "
                     f"{row.recall_at_10:.3f} | {row.lift_at_10:.2f} |")
    lines.extend(["", "## Ablation với Logistic Regression", "",
                  "| Thí nghiệm | Bộ đặc trưng | AP CV trung bình | Độ lệch chuẩn |",
                  "|---|---|---:|---:|"])
    for row in ablation.itertuples(index=False):
        lines.append(f"| {row.experiment} | {row.features} | {row.cv_ap_mean:.3f} | {row.cv_ap_std:.3f} |")
    lines.extend(["", "E6 thử một cấu hình K-Means bốn cụm được học riêng trong từng fold, với quy trình tiền xử lý của ablation.",
                  "Điểm của B phản ánh các giả định sinh nhãn và nhiễu của mô phỏng.",
                  "", "[So sánh mô hình](comparison.csv) · [Metrics](metrics.csv) · [Ablation](ablation.csv) · [Calibration](calibration.png)", ""])
    for row in metrics.itertuples(index=False):
        lines.append(f"- {row.experiment}: [SHAP tổng thể](shap_{row.experiment}_global.png) · "
                     f"[Khách {row.shap_example_customer_id}](shap_{row.experiment}_customer.png). Thang {row.shap_scale}.")
    (destination / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--features", type=Path, default=ROOT / "03_feature_engineering/output/customer_features.csv")
    parser.add_argument("--customers", type=Path, default=ROOT / "data/Bank Customer Churn Prediction.csv")
    parser.add_argument("--output-dir", type=Path, default=HERE / "output")
    parser.add_argument("--prepare-only", action="store_true", help="Generate targets and splits before training.")
    args = parser.parse_args()

    features = pd.read_csv(args.features, dtype={"as_of_date": str}).sort_values("customer_id").reset_index(drop=True)
    if not features.customer_id.is_unique or not features.as_of_date.eq("2024-12-31").all():
        parser.error("Feature table needs one row per customer on 2024-12-31.")
    if {"churn", SIMULATED_TARGET, "event_month", "split"}.intersection(features):
        parser.error("Targets and split metadata must be stored separately from the feature table.")
    kaggle = pd.read_csv(args.customers, usecols=["customer_id", "churn"])
    targets = simulate_q1(features)
    data = features.merge(kaggle, on="customer_id", how="outer", indicator=True, validate="one_to_one")
    if not data.pop("_merge").eq("both").all() or not data.churn.isin([0, 1]).all():
        parser.error("The feature table must match the Kaggle IDs and binary targets.")
    data = data.merge(targets[["customer_id", SIMULATED_TARGET]], on="customer_id", validate="one_to_one")
    splits = make_splits(data)
    data = data.merge(splits, on="customer_id", validate="one_to_one")
    target_dir = args.output_dir / "targets"
    target_dir.mkdir(parents=True, exist_ok=True)
    targets.to_csv(target_dir / "simulated_q1_2025.csv", index=False)
    splits.to_csv(args.output_dir / "splits.csv", index=False)
    if args.prepare_only:
        print(f"Prepared {len(splits):,} customers. Simulated Q1 events: {targets[SIMULATED_TARGET].sum():,}.")
        return

    destination = args.output_dir / "classification"
    destination.mkdir(parents=True, exist_ok=True)
    comparison_rows, metric_rows, scored, ablation_rows = [], [], [], []
    fig, ax = plt.subplots(figsize=(6, 5), layout="constrained")
    with threadpool_limits(2):
        for experiment, target, columns in [("A", "churn", ABLATION[0]), ("B", SIMULATED_TARGET, ABLATION[4])]:
            comparisons, metrics, scores = train_experiment(data, target, experiment, columns, destination, ax)
            comparison_rows.extend(comparisons)
            metric_rows.append(metrics)
            scored.append(scores)
            ablation_rows.extend(inspect_ablation(data.loc[data.split.eq("train")], target, experiment))
    fig.savefig(destination / "calibration.png", dpi=150)
    plt.close(fig)
    metrics = pd.DataFrame(metric_rows)
    ablation = pd.DataFrame(ablation_rows)
    pd.DataFrame(comparison_rows).to_csv(destination / "comparison.csv", index=False)
    metrics.to_csv(destination / "metrics.csv", index=False)
    ablation.to_csv(destination / "ablation.csv", index=False)
    pd.concat(scored, ignore_index=True).to_csv(destination / "test_scores.csv", index=False)
    report_results(data, metrics, ablation, destination)
    print(metrics[["experiment", "model", "average_precision", "recall_at_10", "lift_at_10"]].to_string(index=False))


if __name__ == "__main__":
    main()
