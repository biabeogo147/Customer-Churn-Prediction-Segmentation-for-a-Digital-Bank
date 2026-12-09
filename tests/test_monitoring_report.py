from pathlib import Path
import sys

import numpy as np
import pandas as pd
import pytest


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "06_model_monitoring"))
from run_monitoring import assess_drift, performance, transition_table


def test_performance_marks_outcomes_unavailable_before_quarter_end():
    frame = pd.DataFrame({"customer_id": [1, 2], "probability": [.1, .7]})
    metrics = performance(frame, "2025Q2")
    assert metrics["customers"] == 2
    assert metrics["positives"] is None
    assert metrics["ap"] is None
    assert metrics["recall_at_10"] is None


def test_recall_uses_fixed_customer_tie_break_and_ceil_budget():
    frame = pd.DataFrame({"customer_id": [9, 2, 5], "probability": [.7, .7, .1], "actual_churn": [0, 1, 0]})
    metrics = performance(frame, "2025Q2")
    assert metrics["recall_at_10"] == 1
    assert metrics["ap_baseline"] == 1 / 3


def test_transition_anchors_only_ids_eligible_at_both_dates():
    march = pd.DataFrame({"cluster_id": [0, 0, 1, 4]}, index=[1, 2, 3, 4])
    june = pd.DataFrame({"cluster_id": [2, 0, 3, 1]}, index=[1, 2, 4, 5])
    rows = transition_table(march, june, {i: str(i) for i in range(5)})
    assert len(rows) == 25
    assert sum(row["customers"] for row in rows) == 3
    assert np.isclose(sum(row["row_share"] for row in rows if row["from_cluster"] == 0), 1)
    assert all(row["row_share"] is None for row in rows if row["from_cluster"] == 1)


def test_drift_uses_normal_range_and_distinguishes_unavailable():
    reference = {"login_missing_rate": 0., "salary_loss_rate": .05, "transaction_change": .05}
    current = {"login_missing_rate": .1, "salary_loss_rate": .05, "transaction_change": None}
    limits = {"login_missing_rate": 0., "salary_loss_rate": .04, "transaction_change": .08}
    statuses = {row["metric"]: row["status"] for row in assess_drift(reference, current, limits, reference)}
    assert statuses["login_missing_rate"] == "warning"
    assert statuses["salary_loss_rate"] == "normal"
    assert statuses["transaction_change"] == "unavailable"


def test_financial_warning_when_shock_moves_toward_december_training_value():
    rows = assess_drift({"salary_loss_rate": .12}, {"salary_loss_rate": .13},
                        {"salary_loss_rate": .02}, {"salary_loss_rate": .004})
    assert rows[0]["status"] == "warning"
    assert np.isclose(rows[0]["change"], .01)
    assert np.isclose(rows[0]["deviation_from_normal"], .126)


def test_distributions_share_train_bins_and_track_missing_and_outside_values():
    from run_monitoring import distribution_table

    train = pd.DataFrame({"login_change": [0, 0, np.nan], "transaction_change": [-1, 0, 1],
                          "inflow_change": [np.nan] * 3})
    july = pd.DataFrame({"login_change": [-2, 3, np.inf], "transaction_change": [-5, 0, 5],
                         "inflow_change": [1, np.nan, 2]})
    rows = distribution_table(train, {"normal": july})
    for _, feature in rows.groupby("feature"):
        reference = feature.loc[feature.cohort.eq("train")]
        current = feature.loc[feature.cohort.eq("normal")]
        assert reference.bin.tolist() == current.bin.tolist()
        for sample in (reference, current):
            assert sample.customers.sum() == sample.observed.iloc[0]
            assert sample.observed.iloc[0] + sample.missing.iloc[0] == sample.total.iloc[0] == 3
    login = rows.loc[rows.feature.eq("login_change") & rows.cohort.eq("normal")]
    assert login.customers.tolist() == [1, 1]


def test_monitoring_endpoint_does_not_present_stale_evidence_as_current(tmp_path, monkeypatch):
    fastapi = pytest.importorskip("fastapi")
    pytest.importorskip("httpx")
    from fastapi.testclient import TestClient

    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "05_model_deployment"))
    from monitoring_endpoint import router

    monkeypatch.setenv("CAPSTONE_MONITORING_DIR", str(tmp_path))
    app = fastapi.FastAPI()
    app.include_router(router)
    with TestClient(app) as client:
        assert client.get("/monitoring").status_code == 503
        (tmp_path / "monitoring.json").write_text('{"normal": {"scenario": "normal"}}', encoding="utf-8")
        assert client.get("/monitoring?scenario=normal").json() == {"scenario": "normal"}
        assert client.get("/monitoring?scenario=invalid").status_code == 422
        (tmp_path / "run_failure.json").write_text('{"level":"critical"}', encoding="utf-8")
        assert client.get("/monitoring").status_code == 503
