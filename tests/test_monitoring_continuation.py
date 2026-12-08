from pathlib import Path
import runpy

import pandas as pd
import pytest


ROOT = Path(__file__).resolve().parents[1]
TARGET = "churn_next_quarter_simulated"


@pytest.fixture(scope="module")
def inputs():
    transactions = pd.read_csv(ROOT / "data/clean/synthetic_transactions_monthly.csv")
    behavior = pd.read_csv(ROOT / "data/clean/synthetic_behavior_monthly.csv")
    profiles = pd.read_csv(ROOT / "data/Bank Customer Churn Prediction.csv")
    q1_targets = pd.read_csv(ROOT / "04_model_development/output/targets/simulated_q1_2025.csv")
    return transactions, behavior, profiles, q1_targets


@pytest.fixture(scope="module")
def continuation():
    path = ROOT / "06_model_monitoring/continuation.py"
    assert path.is_file(), "The scenario continuation is not implemented"
    return runpy.run_path(str(path))


@pytest.fixture(scope="module")
def histories(inputs, continuation):
    return continuation["simulate_extension"](*inputs)


@pytest.fixture(scope="module")
def build_features():
    return runpy.run_path(str(ROOT / "03_feature_engineering/build_features.py"))["build_features"]


def test_march_snapshot_uses_rolling_windows_and_fixed_incident(inputs, build_features):
    transactions, behavior, profiles, _ = inputs
    customer = 15565701
    transactions = transactions.loc[transactions.customer_id.eq(customer)].copy()
    behavior = behavior.loc[behavior.customer_id.eq(customer)].copy()
    profiles = profiles.loc[profiles.customer_id.eq(customer)]
    canonical = build_features(transactions, behavior, profiles).iloc[0]
    added_txn = transactions.tail(4).assign(
        month=["2025-01", "2025-02", "2025-03", "2025-04"],
        last_txn_date=["2025-01-15", "2025-02-15", "2025-03-15", "2025-04-15"],
        txn_count=[11, 12, 13, 999], monthly_inflow=[100, 200, 300, 99999],
    )
    added_behavior = behavior.tail(4).assign(month=added_txn.month.to_numpy())
    row = build_features(pd.concat([transactions, added_txn]), pd.concat([behavior, added_behavior]),
                         profiles, as_of="2025-03-31").iloc[0]
    baseline = transactions.loc[transactions.month.ge("2024-10")]
    assert row.as_of_date == "2025-03-31"
    assert row.recency_days == 16
    assert row.transaction_count_3m == 36
    assert row.transaction_change == pytest.approx(36 / baseline.txn_count.sum() - 1)
    assert row.inflow_change == pytest.approx(600 / baseline.monthly_inflow.sum() - 1)
    assert row.incident_failure_rate == canonical.incident_failure_rate
    assert row.recovery_status == canonical.recovery_status


def test_default_snapshot_matches_saved_canonical_artifact(inputs, build_features):
    transactions, behavior, profiles, _ = inputs
    expected_path = ROOT / "03_feature_engineering/output/customer_features.csv"
    result = build_features(transactions, behavior, profiles)
    expected = pd.read_csv(expected_path, dtype={"salary_loss_flag": "Int64"})
    pd.testing.assert_frame_equal(result, expected, check_dtype=False, rtol=1e-12, atol=1e-12)


def test_exit_month_is_last_observation_and_q1_survivors_are_q2_cohort(inputs, histories):
    original_transactions, original_behavior, _, q1 = inputs
    normal = histories["normal"]
    pd.testing.assert_frame_equal(normal.transactions.loc[normal.transactions.month.lt("2025"), :]
                                  .reset_index(drop=True), original_transactions)
    pd.testing.assert_frame_equal(normal.behavior.loc[normal.behavior.month.lt("2025"), :]
                                  .reset_index(drop=True), original_behavior)
    survivors = q1.loc[q1[TARGET].eq(0), "customer_id"]
    assert set(normal.q2_targets.customer_id) == set(survivors)
    assert normal.q2_targets[TARGET].sum() > 0
    events = pd.concat([q1, normal.q2_targets]).dropna(subset=["event_month"])
    last = normal.transactions.groupby("customer_id").month.max()
    assert last.loc[events.customer_id].tolist() == events.event_month.tolist()


def test_telemetry_only_masks_april_may_for_fixed_cohort(histories):
    normal = histories["normal"]
    telemetry = histories["telemetry"]
    assert len(telemetry.exposed_ids) == round(0.20 * len(normal.q2_targets))
    pd.testing.assert_frame_equal(telemetry.transactions, normal.transactions)
    pd.testing.assert_frame_equal(telemetry.q2_targets, normal.q2_targets)
    pd.testing.assert_frame_equal(telemetry.behavior.drop(columns=["app_logins", "app_logins_missing"]),
                                  normal.behavior.drop(columns=["app_logins", "app_logins_missing"]))
    mask = telemetry.behavior.month.isin(["2025-04", "2025-05"]) & telemetry.behavior.customer_id.isin(telemetry.exposed_ids)
    expected_missing = (normal.behavior.app_logins_missing | mask).rename("app_logins_missing")
    pd.testing.assert_series_equal(telemetry.behavior.app_logins_missing, expected_missing)
    pd.testing.assert_series_equal(telemetry.behavior.app_logins, normal.behavior.app_logins.mask(mask))


def test_financial_shock_stops_payroll_with_matched_other_customers(histories):
    normal = histories["normal"]
    financial = histories["financial"]
    assert financial.exposed_ids
    exposed = financial.transactions.customer_id.isin(financial.exposed_ids)
    assert not financial.transactions.loc[exposed & financial.transactions.month.ge("2025-04"), "salary_received"].any()
    assert normal.transactions.loc[normal.transactions.customer_id.isin(financial.exposed_ids)
                                   & normal.transactions.month.eq("2025-04"), "salary_received"].any()
    pd.testing.assert_frame_equal(financial.transactions.loc[~exposed].reset_index(drop=True),
                                  normal.transactions.loc[~normal.transactions.customer_id.isin(financial.exposed_ids)]
                                  .reset_index(drop=True))
    pd.testing.assert_frame_equal(financial.transactions.loc[financial.transactions.month.le("2025-03")].reset_index(drop=True),
                                  normal.transactions.loc[normal.transactions.month.le("2025-03")].reset_index(drop=True))
    assert not financial.q2_targets.event_month.eq("2025-04").ne(normal.q2_targets.event_month.eq("2025-04")).any()


def test_interrupted_payroll_stays_inactive(inputs, histories):
    transactions, _, _, _ = inputs
    observed_payroll_count = transactions.groupby("customer_id").salary_received.sum()
    december = transactions.loc[transactions.month.eq("2024-12")]
    interrupted = december.loc[~december.salary_received & december.txn_count.gt(0)
                                & december.customer_id.map(observed_payroll_count).ge(2), "customer_id"]
    assert len(interrupted) > 0
    continued = histories["normal"].transactions
    risk = continued.customer_id.isin(interrupted) & continued.month.ge("2025-01")
    assert not continued.loc[risk, "salary_received"].any()


def test_validation_reconciles_each_scenario_and_rejects_a_cent_added_to_the_close(inputs, histories, continuation):
    _, _, profiles, q1_targets = inputs
    validate = continuation["validate_continuation"]
    for history in histories.values():
        validate(history, profiles, q1_targets)
    normal = histories["normal"]
    broken = normal.transactions.copy()
    row = broken.index[broken.month.eq("2025-01")][0]
    broken.loc[row, "ending_balance"] += 0.01
    with pytest.raises(ValueError, match="Closing balances"):
        validate(continuation["ScenarioHistory"](broken, normal.behavior, normal.q2_targets), profiles, q1_targets)
