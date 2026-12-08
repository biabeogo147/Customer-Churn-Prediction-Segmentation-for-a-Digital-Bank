from pathlib import Path
import runpy

import pandas as pd
import pytest


ROOT = Path(__file__).resolve().parents[1]
MONTHS = [f"2024-{month:02}" for month in range(1, 13)]


@pytest.fixture
def feature_inputs():
    transactions = pd.DataFrame({
        "customer_id": [1] * 12,
        "month": MONTHS,
        "txn_count": [10, 10, 10, 10, 10, 10, 10, 10, 8, 9, 12, 15],
        "app_txn": [5] * 9 + [3, 3, 3],
        "txn_amount": [50] * 9 + [90, 120, 150],
        "last_txn_date": [f"{month}-20" for month in MONTHS],
        "monthly_inflow": [30] * 9 + [10, 15, 20],
        "ending_balance": [40] * 9 + [55, 70, 80],
        "salary_received": [True] * 10 + [False, False],
    })
    behavior = pd.DataFrame({
        "customer_id": [1] * 12,
        "month": MONTHS,
        "app_incident_exposed": [True] * 12,
        "app_attempts": [5] * 8 + [10, 4, 4, 2],
        "app_failures": [0] * 8 + [5, 1, 1, 0],
        "app_logins": [20] * 6 + [None, 20, 10, None, 6, 10],
        "tickets_opened": [0] * 8 + [3, 0, 2, 2],
        "tickets_open_eom": [0] * 8 + [3, 2, 3, 1],
    })
    profile = pd.DataFrame({
        "customer_id": [1], "country": ["Germany"], "gender": ["Female"],
        "age": [36], "tenure": [4], "credit_score": [600], "products_number": [2],
        "credit_card": [1], "active_member": [1], "balance": [30],
        "estimated_salary": [100.20], "churn": [1],
    })
    return transactions, behavior, profile


@pytest.fixture
def build_features():
    return runpy.run_path(str(ROOT / "03_feature_engineering" / "build_features.py"))["build_features"]


def test_features_apply_cutoff_windows_and_exclude_target(build_features, feature_inputs):
    features = build_features(*feature_inputs)
    assert "churn" not in features.columns
    row = features.iloc[0]
    assert row.as_of_date == "2024-12-31"
    assert row.recency_days == 11
    assert row.transaction_count_3m == 36
    assert row.transaction_amount_3m == 360
    assert row.avg_transaction_value_3m == 10
    assert row.transaction_count_1m == 15
    assert row.transaction_trend_6m == pytest.approx(16.0 / 17.5)
    assert row.inactive_months_3m == 0
    assert row.transaction_change == pytest.approx(0.2)
    assert row.login_change == pytest.approx(-0.6)
    assert row.login_months_baseline == row.login_months_3m == 2
    assert row.app_share_3m == pytest.approx(0.25)
    assert row.app_share_change == pytest.approx(-0.25)
    assert row.incident_failure_rate == pytest.approx(0.5)
    assert row.app_failure_rate_3m == pytest.approx(0.2)
    assert row.tickets_opened_3m == 4
    assert row.unresolved_issues == 1
    assert row.recovery_status == "recovered"
    assert row.monthly_inflow_sum_3m == 45
    assert row.inflow_change == pytest.approx(-0.5)
    assert row.avg_ending_balance_3m == pytest.approx(205 / 3)
    assert row.ending_balance_delta == 40
    assert row.salary_loss_flag == 1


def test_missing_history_and_zero_denominators_stay_missing(build_features, feature_inputs):
    transactions, behavior, profile = feature_inputs
    transactions = transactions.assign(
        txn_count=0, txn_amount=0, app_txn=0, last_txn_date=None, monthly_inflow=0, salary_received=False,
    )
    behavior = behavior.assign(app_attempts=0, app_failures=0, app_logins=None)
    row = build_features(transactions, behavior, profile).iloc[0]
    for name in ["recency_days", "avg_transaction_value_3m", "transaction_change", "login_change",
                 "app_share_3m", "app_share_change", "incident_failure_rate", "app_failure_rate_3m",
                 "inflow_change", "salary_loss_flag"]:
        assert pd.isna(row[name]), name
    assert row.inactive_months_3m == 3
    assert row.recovery_status == "not_eligible"


def test_observed_login_zero_and_interrupted_salary_loss(build_features, feature_inputs):
    transactions, behavior, profile = feature_inputs
    transactions.loc[9:, "salary_received"] = [False, True, False]
    behavior.loc[9:, "app_logins"] = [0, float("nan"), 0]
    row = build_features(transactions, behavior, profile).iloc[0]
    assert row.login_months_3m == 2
    assert row.login_change == -1
    assert row.salary_loss_flag == 0
    behavior.loc[9, "app_logins"] = None
    assert pd.isna(build_features(transactions, behavior, profile).iloc[0].login_change)


def test_mismatched_duplicate_and_out_of_window_rows_are_rejected(build_features, feature_inputs):
    transactions, behavior, profile = feature_inputs
    with pytest.raises(ValueError, match="unique"):
        build_features(pd.concat([transactions, transactions.iloc[:1]]), behavior, profile)
    with pytest.raises(ValueError, match="keys"):
        build_features(transactions, behavior.iloc[:-1], profile)
    with pytest.raises(ValueError, match="January.*December"):
        build_features(transactions.iloc[:-1], behavior.iloc[:-1], profile)
    transactions.loc[11, "last_txn_date"] = "2025-01-01"
    with pytest.raises(ValueError, match="date.*month"):
        build_features(transactions, behavior, profile)


def test_cluster_selection_uses_smallest_accepted_k_near_optimum():
    select_k = runpy.run_path(str(ROOT / "04_model_development" / "segment.py"))["select_k"]
    diagnostics = pd.DataFrame({
        "k": [2, 3, 4, 5, 6],
        "validation_silhouette": [0.31, 0.33, 0.34, 0.50, 0.44],
        "median_pairwise_ari": [0.90, 0.80, 0.75, 0.70, 0.90],
        "minimum_cluster_share": [0.15, 0.10, 0.03, 0.12, 0.02],
    })
    assert select_k(diagnostics) == (3, False)
    assert select_k(diagnostics.assign(minimum_cluster_share=0)) == (5, True)
