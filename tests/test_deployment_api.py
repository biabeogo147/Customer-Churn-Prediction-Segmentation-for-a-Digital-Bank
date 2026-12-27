from importlib import import_module
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient


ROOT = Path(__file__).resolve().parents[1]
MODEL_OUTPUT = ROOT / "04_model_development/output"


@pytest.fixture(scope="module")
def api():
    with pytest.MonkeyPatch.context() as patch:
        patch.syspath_prepend(str(ROOT / "05_model_deployment"))
        yield import_module("api")


@pytest.fixture(scope="module")
def client(api):
    with TestClient(api.create_app(ROOT)) as app_client:
        yield app_client


def test_overview_describes_the_frozen_b_test_set(client):
    assert client.get("/health").json() == {
        "status": "ok", "model": "B", "snapshot_customers": 10_000, "test_customers": 1_500,
    }
    response = client.get("/overview")
    assert response.status_code == 200
    overview = response.json()
    assert overview["as_of_date"] == "2024-12-31"
    assert overview["model"] == "Logistic Regression"
    assert overview["snapshot_customers"] == 10_000
    assert overview["test_customers"] == 1_500
    assert overview["observed_churn_count"] == 193
    assert overview["metrics"]["average_precision"] == pytest.approx(0.17703720369430687)
    assert sum(persona["test_customers"] for persona in overview["personas"]) == 1500
    assert sum(persona["snapshot_customers"] for persona in overview["personas"]) == 10_000


def test_all_frozen_scores_and_assignments_reproduce(client):
    saved_scores = pd.read_csv(MODEL_OUTPUT / "classification/test_scores.csv", float_precision="round_trip")
    saved_scores = saved_scores.loc[saved_scores.experiment.eq("B")].set_index("customer_id").sort_index()
    saved_clusters = pd.read_csv(MODEL_OUTPUT / "segmentation/assignments.csv").set_index("customer_id")
    snapshot = client.app.state.snapshot
    holdout = snapshot.holdout.set_index("customer_id")
    assert holdout.index.equals(saved_scores.index)
    np.testing.assert_allclose(holdout.probability, saved_scores.probability, rtol=0, atol=1e-12)
    np.testing.assert_array_equal(holdout.actual_churn, saved_scores.actual_churn)
    np.testing.assert_array_equal(snapshot.customers.cluster_id, saved_clusters.loc[snapshot.customers.index, "cluster_id"])


def test_customer_uses_monthly_history_and_limits_observed_labels(client):
    response = client.get("/customers/15565706")
    assert response.status_code == 200
    tested = response.json()
    assert tested["split"] == "test"
    assert tested["actual_churn"] in (0, 1)
    assert tested["profile"]["country"] == "Spain"
    assert [month["month"] for month in tested["monthly"]] == [f"2024-{month:02d}" for month in range(1, 13)]
    assert all("tickets_open_eom" in month and "app_txn" in month and "salary_received" in month
               for month in tested["monthly"])
    assert any(insight["signal"] == "Gián đoạn nhận lương" and insight["action"] for insight in tested["insights"])
    trained = client.get("/customers/15565701").json()
    assert trained["split"] == "train"
    assert trained["actual_churn"] is None
    assert 0 <= trained["probability"] <= 1
    assert client.get("/customers/1").status_code == 404
    assert client.get("/customers/invalid").status_code == 422


def test_campaign_matches_frozen_baseline_and_selected_lists(client):
    response = client.post("/retention/simulate", json={})
    assert response.status_code == 200
    campaign = response.json()
    saved = pd.read_csv(MODEL_OUTPUT / "audit/retention/base_selected_customers.csv")
    policies = {row["policy"]: row for row in campaign["policies"]}
    assert set(policies) == {"no_contact", "random", "top_risk", "positive_expected_net"}
    assert campaign["preferred_policy"] == "positive_expected_net"
    assert campaign["test_customers"] == 1500
    assert campaign["random_trials"] == 200
    assert campaign["labels_available"] is True
    assert round(policies["top_risk"]["net_expected_benefit_eur"], 2) == 505.54
    assert policies["top_risk"]["observed_churn_count"] == 33
    payroll_outreach = next(row for row in campaign["cluster_breakdown"]
                            if row["policy"] == "top_risk" and row["persona"] == "Payroll interruption")
    assert payroll_outreach["contacts"] == 102
    assert round(policies["positive_expected_net"]["net_expected_benefit_eur"], 2) == 1139.84
    assert policies["positive_expected_net"]["observed_churn_count"] == 24
    assert policies["random"]["observed_churn_count"] == pytest.approx(18.81)
    assert policies["random"]["random_net_sd_eur"] == pytest.approx(51.403331112655586)
    for policy in ("top_risk", "positive_expected_net"):
        assert campaign["selected_customers"][policy] == saved.loc[saved.policy.eq(policy), "customer_id"].tolist()


def test_campaign_allows_leaving_the_budget_unused(client):
    response = client.post("/retention/simulate", json={"budget": 0})
    assert response.status_code == 200
    campaign = response.json()
    assert campaign["preferred_policy"] == "no_contact"
    assert all(row["contacts"] == 0 and row["net_expected_benefit_eur"] == 0 for row in campaign["policies"])
    assert all(row["observed_churn_rate"] is None for row in campaign["policies"])
    assert campaign["selected_customers"] == {"top_risk": [], "positive_expected_net": []}


@pytest.mark.parametrize("parameters", [
    {"budget": -1}, {"budget": 151}, {"budget": 100.0}, {"budget": True}, {"budget": "150"},
    {"margin": -0.1}, {"margin": 1.1}, {"relative_effect": -0.1}, {"relative_effect": 1.1}, {"cost_eur": -1},
])
def test_campaign_rejects_invalid_parameters(client, parameters):
    assert client.post("/retention/simulate", json=parameters).status_code == 422


def test_campaign_rejects_numeric_overflow(client):
    response = client.post("/retention/simulate", content='{"cost_eur": 1e309}',
                           headers={"Content-Type": "application/json"})
    assert response.status_code == 422


def test_campaign_keeps_economics_when_outcomes_are_unavailable(api):
    cohort = pd.DataFrame({
        "customer_id": [1, 2], "probability": [0.5, 0.25], "cluster_id": [0, 0], "persona": ["Active", "Active"],
        "avg_ending_balance_3m": [0., 0.],
    })
    result = api.simulate_campaign(cohort, api.CampaignParameters(budget=1, margin=0, relative_effect=1, cost_eur=1))
    assert result["labels_available"] is False
    assert all(row["observed_churn_count"] is None and row["observed_churn_rate"] is None for row in result["policies"])
    economic = next(row for row in result["policies"] if row["policy"] == "positive_expected_net")
    assert economic["net_expected_benefit_eur"] == 5
    assert result["selected_customers"]["positive_expected_net"] == [1]


def test_app_startup_fails_when_frozen_inputs_are_missing(api, tmp_path):
    with pytest.raises(FileNotFoundError, match="customer_features.csv"):
        with TestClient(api.create_app(tmp_path)):
            pytest.fail("A missing snapshot must prevent the API from becoming ready.")


def test_customer_lookup_includes_ood_diagnostics(client):
    response = client.get("/customers/15565706")
    assert response.status_code == 200
    ood = response.json()["ood"]
    assert ood["status"] in {"in_distribution", "warning_ood", "severe_ood"}
    assert ood["centroid_distance"] >= 0
    assert ood["centroid_distance_p995"] >= ood["centroid_distance_p95"] > 0


def test_score_endpoint_handles_in_distribution_and_ood_tiers(client):
    in_dist = client.post("/score", json={})
    assert in_dist.status_code == 200
    body = in_dist.json()
    assert body["ood_status"] == "in_distribution"
    assert body["automated_action_allowed"] is True
    assert body["decision"] == "automated_scoring"
    assert 0.0 <= body["served_probability"] <= 1.0
    assert body["cluster_id"] is not None

    warning = client.post("/score", json={"age": 74.0})
    assert warning.status_code == 200
    warn_body = warning.json()
    assert warn_body["ood_status"] == "warning_ood"
    assert warn_body["decision"] == "score_with_review_flag"
    assert warn_body["automated_action_allowed"] is True
    assert warn_body["served_probability"] is not None
    assert any(item["feature"] == "age" for item in warn_body["ood_features"])

    degraded = client.post("/score", json={
        "login_change": None,
        "inflow_change": None,
        "transaction_change": None,
        "salary_loss_flag": None,
    })
    assert degraded.status_code == 200
    deg_body = degraded.json()
    assert deg_body["ood_status"] == "degraded_telemetry"
    assert deg_body["automated_action_allowed"] is False
    assert deg_body["served_probability"] is None
    assert 0.0 < deg_body["fallback_probability"] < 1.0

    severe = client.post("/score", json={
        "inflow_change": 25.0,
        "transaction_amount_3m": 5_000_000.0,
        "unresolved_issues": 50.0,
    })
    assert severe.status_code == 200
    sev_body = severe.json()
    assert sev_body["ood_status"] == "severe_ood"
    assert sev_body["decision"] == "abstain_route_to_analyst"
    assert sev_body["automated_action_allowed"] is False
    assert sev_body["served_probability"] is None
    assert sev_body["cluster_id"] is None
    assert sev_body["persona"] == "Out-of-distribution (unassigned)"
    assert 0.0 < sev_body["fallback_probability"] < 1.0

    # Hard domain violation must be rejected with HTTP 422 before reaching the model.
    assert client.post("/score", json={"age": 12}).status_code == 422
    assert client.post("/score", json={"app_share_3m": 1.5}).status_code == 422
    assert client.post("/score", json={"recovery_status": "unknown_state"}).status_code == 422
