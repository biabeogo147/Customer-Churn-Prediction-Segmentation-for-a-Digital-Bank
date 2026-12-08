"""Serve the frozen December snapshot and the Experiment B retention demo."""

from contextlib import asynccontextmanager
from dataclasses import dataclass
from importlib import import_module
from math import isfinite
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
import joblib
import numpy as np
import pandas as pd
from pydantic import BaseModel, ConfigDict, Field, model_validator
from threadpoolctl import threadpool_limits

from monitoring_endpoint import router as monitoring_router


ROOT = Path(__file__).resolve().parents[1]
retention = import_module("04_model_development.audit_retention")
TRANSACTION_FIELDS = ["txn_count", "monthly_inflow", "app_txn", "salary_received"]
BEHAVIOR_FIELDS = ["app_logins", "app_attempts", "app_failures", "tickets_opened", "tickets_closed", "tickets_open_eom"]
METRIC_FIELDS = ["average_precision", "roc_auc", "brier", "precision_at_10", "recall_at_10", "lift_at_10"]


@dataclass(frozen=True)
class Snapshot:
    customers: pd.DataFrame
    holdout: pd.DataFrame
    monthly: pd.DataFrame
    metrics: pd.Series
    as_of_date: str


class CampaignParameters(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    margin: float = Field(retention.BASE[0], strict=True, ge=0, le=1, description="Quarterly margin as a fraction")
    relative_effect: float = Field(retention.BASE[1], strict=True, ge=0, le=1,
                                   description="Assumed relative churn-risk reduction as a fraction")
    cost_eur: float = Field(retention.BASE[2], strict=True, ge=0, description="EUR per outreach")
    budget: int = Field(retention.MAX_CONTACTS, strict=True, ge=0, le=retention.MAX_CONTACTS,
                        description="Maximum number of customers to contact")

    @model_validator(mode="after")
    def validate_total_cost(self):
        if not isfinite(self.cost_eur * self.budget):
            raise ValueError("The contact cost times the budget must be finite.")
        return self


def keyed(frame, keys, source):
    if frame[keys].isna().any().any() or frame.duplicated(keys).any():
        raise ValueError(f"{source} requires a unique, complete key: {', '.join(keys)}.")
    return frame.set_index(keys).sort_index()


def load_monthly(root, customer_ids):
    clean = root / "data/clean"
    keys = ["customer_id", "month"]
    transactions = keyed(pd.read_csv(clean / "synthetic_transactions_monthly.csv",
                                      usecols=[*keys, *TRANSACTION_FIELDS]), keys, "Monthly transactions")
    behavior = keyed(pd.read_csv(clean / "synthetic_behavior_monthly.csv", usecols=[*keys, *BEHAVIOR_FIELDS],
                                 dtype={"app_logins": "Int64"}), keys, "Monthly behavior")
    counts = transactions.groupby(level="customer_id").size()
    months = transactions.index.get_level_values("month").nunique()
    if not transactions.index.equals(behavior.index) or not counts.index.equals(customer_ids) or not counts.eq(months).all():
        raise ValueError("The cleaned monthly grids must cover the same months for every snapshot customer.")
    return transactions.join(behavior)


def load_snapshot(root):
    features = keyed(pd.read_csv(root / "03_feature_engineering/output/customer_features.csv"),
                     ["customer_id"], "Feature snapshot")
    as_of_dates = features.as_of_date.unique()
    if len(as_of_dates) != 1 or pd.isna(as_of_dates[0]):
        raise ValueError("The feature snapshot requires one common as-of date.")

    output = root / "04_model_development/output"
    classification = output / "classification"
    segmentation = output / "segmentation"
    splits = keyed(pd.read_csv(output / "splits.csv"), ["customer_id"], "Saved customer splits")
    if not splits.index.equals(features.index) or set(splits.split) != {"train", "validation", "test"}:
        raise ValueError("The saved train, validation and test splits must cover the feature snapshot.")
    test_ids = splits.index[splits.split.eq("test")]

    artifacts = joblib.load(classification / "model_B.joblib")
    classifier = artifacts["estimator"]
    clusters = joblib.load(segmentation / "segmentation_pipeline.joblib")
    with threadpool_limits(limits=1):
        probabilities = classifier.predict_proba(features[artifacts["features"]])[:, 1]
        assignments = clusters.predict(features[clusters.feature_names_in_])
    customers = features.assign(split=splits.split, probability=probabilities, cluster_id=assignments)

    saved = pd.read_csv(classification / "test_scores.csv", float_precision="round_trip")
    saved = keyed(saved.loc[saved.experiment.eq("B")], ["customer_id"], "Saved Experiment B scores")
    if not saved.index.equals(test_ids) or not np.allclose(customers.loc[test_ids, "probability"], saved.probability,
                                                          rtol=0, atol=1e-12):
        raise ValueError("The frozen model's holdout probabilities differ from the saved Experiment B scores.")
    labels = saved.get("actual_churn", pd.Series(pd.NA, index=saved.index, dtype="Int64"))
    if not labels.dropna().isin([0, 1]).all():
        raise ValueError("Saved Experiment B outcomes must be binary when observed.")
    customers["actual_churn"] = labels.astype("Int64")

    profiles = keyed(pd.read_csv(segmentation / "profiles.csv", usecols=["cluster_id", "persona", "action"]),
                     ["cluster_id"], "Saved segment profiles")
    customers = customers.join(profiles, on="cluster_id", validate="many_to_one")
    if customers[["persona", "action"]].isna().any().any():
        raise ValueError("Each predicted cluster requires a saved persona and action.")

    metrics = keyed(pd.read_csv(classification / "metrics.csv"), ["experiment"], "Saved model metrics").loc["B"]
    return Snapshot(customers, customers.loc[test_ids].reset_index(), load_monthly(root, customers.index), metrics,
                    as_of_dates[0])


def records(frame):
    """Convert missing numeric or observed values to JSON null."""
    return frame.astype(object).where(frame.notna(), None).to_dict("records")


def customer_insights(row):
    insights = []

    def add(signal, evidence, action):
        insights.append({"signal": signal, "evidence": evidence, "action": action})

    if row.unresolved_issues > 0:
        add("Yêu cầu hỗ trợ còn mở", f"Có {int(row.unresolved_issues)} yêu cầu hỗ trợ còn mở cuối tháng 12.",
            "Phân công xử lý và liên hệ lại sau khi giải quyết.")
    if row.salary_loss_flag == 1:
        add("Gián đoạn nhận lương",
            "Có lương về trong ít nhất hai tháng của giai đoạn tháng 6–8, sau đó vắng hai tháng liên tiếp trong giai đoạn tháng 10–12.",
            "Hỏi khách có đổi tài khoản nhận lương và đề nghị hỗ trợ thiết lập lại.")
    if row.inflow_change <= -.25:
        add("Dòng tiền vào suy giảm",
            f"Tổng tiền vào từ tháng 10 đến tháng 12 giảm {abs(row.inflow_change):.0%} so với giai đoạn tháng 6–8.",
            "Hỏi về nhu cầu nạp tiền và đề nghị rà soát các giao dịch chuyển tiền vào.")
    if row.transaction_change <= -.25:
        add("Giao dịch suy giảm",
            f"Số giao dịch trung bình mỗi tháng trong giai đoạn tháng 10–12 giảm {abs(row.transaction_change):.0%} so với tháng 6–8.",
            "Hỏi khách về thay đổi trong nhu cầu thanh toán và khó khăn khi giao dịch gần đây.")
    if row.app_failure_rate_3m >= .15:
        add("Lỗi trên ứng dụng", f"{row.app_failure_rate_3m:.0%} lượt thử giao dịch qua ứng dụng thất bại trong tháng 10–12.",
            "Kiểm tra lỗi gần đây và hướng dẫn khách khắc phục.")
    if row.app_share_change <= -.15:
        add("Tỷ trọng giao dịch qua ứng dụng giảm",
            f"Tỷ trọng giao dịch thành công qua ứng dụng giảm {abs(row.app_share_change) * 100:.0f} điểm phần trăm từ tháng 6–8 đến tháng 10–12.",
            "Hỏi khách về khó khăn khi dùng ứng dụng và hỗ trợ trên kênh khách ưu tiên.")
    if row.recovery_status == "not_recovered":
        add("Chưa phục hồi sau sự cố tháng 9",
            "Không có tháng nào từ tháng 10 đến tháng 12 đạt 90% số giao dịch trung bình tháng trong giai đoạn tháng 6–8.",
            "Xác minh vấn đề còn tồn tại sau sự cố và hẹn thời điểm liên hệ lại.")
    if not insights:
        add("Hoạt động tài khoản gần đây", f"Có {int(row.transaction_count_3m)} giao dịch thành công từ tháng 10 đến tháng 12.",
            "Tiếp tục theo dõi biến động giao dịch và dòng tiền vào.")
    return insights


def simulate_campaign(cohort, parameters):
    draws = retention.make_random_draws(len(cohort), parameters.budget, retention.RANDOM_TRIALS, retention.RANDOM_SEED)
    summary, clusters, selections = retention.evaluate_policies(
        cohort, parameters.margin, parameters.relative_effect, parameters.cost_eur, parameters.budget, draws,
    )
    preferred, tied, _ = retention.policy_preference(summary)
    return {
        "parameters": parameters.model_dump(), "test_customers": len(cohort), "random_trials": len(draws),
        "labels_available": retention.labels_available(cohort), "preferred_policy": preferred, "tied_best_policies": tied,
        "policies": records(summary.assign(name=summary.policy.map(retention.POLICY_NAMES))),
        "cluster_breakdown": records(clusters),
        "selected_customers": {policy: selections[policy].customer_id.tolist()
                               for policy in ("top_risk", "positive_expected_net")},
    }


def create_app(root: Path = ROOT):
    @asynccontextmanager
    async def lifespan(application):
        application.state.snapshot = load_snapshot(root)
        yield

    application = FastAPI(title="Digital Bank Retention Demo", version="1.0.0", lifespan=lifespan)
    application.include_router(monitoring_router)

    @application.exception_handler(RequestValidationError)
    async def invalid_parameters(_request, error):
        # Avoid echoing back arbitrary invalid input, including non-finite numbers.
        details = [{key: item[key] for key in ("loc", "msg", "type")} for item in error.errors()]
        return JSONResponse(status_code=422, content={"detail": details})

    @application.get("/health")
    def health(request: Request):
        snapshot = request.app.state.snapshot
        return {"status": "ok", "model": "B", "snapshot_customers": len(snapshot.customers),
                "test_customers": len(snapshot.holdout)}

    @application.get("/overview")
    def overview(request: Request):
        snapshot = request.app.state.snapshot
        cohort = snapshot.holdout
        observed = retention.labels_available(cohort)
        personas = (snapshot.customers.groupby(["cluster_id", "persona", "action"], as_index=False)
                    .size().rename(columns={"size": "snapshot_customers"}))
        grouped = cohort.groupby("cluster_id", as_index=False).agg(
            test_customers=("customer_id", "size"), mean_probability=("probability", "mean"),
            observed_churn_count=("actual_churn", "sum"), observed_churn_rate=("actual_churn", "mean"),
        )
        if not observed:
            grouped = grouped.assign(observed_churn_count=None, observed_churn_rate=None)
        personas = personas.merge(grouped, on="cluster_id", how="left", validate="one_to_one")
        personas["test_customers"] = personas.test_customers.fillna(0).astype(int)
        return {
            "as_of_date": snapshot.as_of_date, "snapshot_customers": len(snapshot.customers),
            "test_customers": len(cohort), "observed_churn_count": int(cohort.actual_churn.sum()) if observed else None,
            "observed_churn_rate": float(cohort.actual_churn.mean()) if observed else None,
            "model": snapshot.metrics.model, "metrics": {metric: float(snapshot.metrics[metric]) for metric in METRIC_FIELDS},
            "personas": records(personas), "example_customer_ids": [int(snapshot.metrics.shap_example_customer_id),
                                                                   int(cohort.customer_id.iloc[0]),
                                                                   int(snapshot.customers.index[0])],
        }

    @application.get("/customers/{customer_id}")
    def customer(customer_id: int, request: Request):
        snapshot = request.app.state.snapshot
        if customer_id not in snapshot.customers.index:
            raise HTTPException(status_code=404, detail="Customer not found in the December snapshot.")
        row = snapshot.customers.loc[customer_id]
        return {
            "customer_id": customer_id, "as_of_date": snapshot.as_of_date, "split": row.split,
            "probability": float(row.probability), "actual_churn": None if pd.isna(row.actual_churn) else int(row.actual_churn),
            "cluster_id": int(row.cluster_id), "persona": row.persona, "action": row.action,
            "profile": {"country": row.country, "gender": row.gender, "age": int(row.age), "tenure": int(row.tenure),
                        "products_number": int(row.products_number), "credit_card": bool(row.credit_card),
                        "active_member": bool(row.active_member)},
            "insights": customer_insights(row), "monthly": records(snapshot.monthly.loc[customer_id].reset_index()),
        }

    @application.post("/retention/simulate")
    def campaign(parameters: CampaignParameters, request: Request):
        return simulate_campaign(request.app.state.snapshot.holdout, parameters)

    return application


app = create_app()
