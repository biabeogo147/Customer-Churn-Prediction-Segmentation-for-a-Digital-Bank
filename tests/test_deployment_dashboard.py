import json
from io import BytesIO
from pathlib import Path
from urllib import request
from urllib.error import HTTPError

import pytest

pytest.importorskip("streamlit")
pytest.importorskip("altair")
from streamlit.testing.v1 import AppTest


DASHBOARD = Path(__file__).resolve().parents[1] / "05_model_deployment" / "dashboard.py"


def test_campaign_hides_outcomes_while_labels_are_unavailable(monkeypatch):
    monkeypatch.syspath_prepend(str(DASHBOARD.parent))
    requests = []
    policies = [
        {
            "policy": policy,
            "contacts": contacts,
            "contact_cost_eur": contacts * 6.0,
            "gross_expected_benefit_eur": 0.0,
            "net_expected_benefit_eur": -contacts * 6.0,
            "observed_churn_count": None,
            "observed_churn_rate": None,
            "main_cluster_id": None,
            "main_cluster_persona": None,
            "main_cluster_share": None,
            "random_net_sd_eur": None,
        }
        for policy, contacts in [
            ("no_contact", 0),
            ("random", 150),
            ("top_risk", 150),
            ("positive_expected_net", 0),
        ]
    ]

    def fake_urlopen(api_request, *, timeout):
        if api_request.full_url.endswith("/retention/simulate"):
            parameters = json.loads(api_request.data)
            requests.append(parameters)
            payload = {
                "parameters": parameters,
                "test_customers": 1500,
                "random_trials": 200,
                "labels_available": False,
                "preferred_policy": "no_contact",
                "policies": policies,
                "cluster_breakdown": [],
                "selected_customers": {"top_risk": [], "positive_expected_net": []},
            }
        else:
            payload = {}
        return BytesIO(json.dumps(payload).encode())

    monkeypatch.setattr(request, "urlopen", fake_urlopen)
    app = AppTest.from_file(str(DASHBOARD))
    app.session_state["dashboard_view"] = "campaign"
    app.run()
    assert not app.exception
    assert requests == [{"margin": 0.0025, "relative_effect": 0.20, "cost_eur": 6.0, "budget": 150}]
    assert "Lợi ích ròng kỳ vọng (EUR)" in app.dataframe[0].value.columns
    assert not any("Ca quan sát" in frame.value.columns for frame in app.dataframe)
    assert any("Chưa có nhãn" in box.value for box in app.info)

    app.number_input(key="campaign_budget").set_value(100)
    app.button(key="FormSubmitter:campaign_parameters-Chạy mô phỏng").click().run()
    assert not app.exception
    assert requests[-1]["budget"] == 100

    app.number_input(key="campaign_budget").set_value(20)
    app.button(key="FormSubmitter:campaign_parameters-Chạy mô phỏng").click().run()
    assert not app.exception
    assert requests[-1]["budget"] == 20


def test_customer_lookup_uses_each_consecutive_submission(monkeypatch):
    monkeypatch.syspath_prepend(str(DASHBOARD.parent))
    looked_up = []

    def fake_urlopen(api_request, *, timeout):
        customer_id = int(api_request.full_url.rsplit("/", 1)[-1])
        looked_up.append(customer_id)
        if customer_id == 1:
            raise HTTPError(api_request.full_url, 404, "Not found", {}, None)
        return BytesIO(json.dumps({
            "customer_id": customer_id,
            "as_of_date": "2024-12-31",
            "split": "train",
            "probability": 0.15,
            "actual_churn": None,
            "cluster_id": 0,
            "persona": "Payroll interruption",
            "monthly": [],
            "insights": [],
            "action": None,
        }).encode())

    monkeypatch.setattr(request, "urlopen", fake_urlopen)
    app = AppTest.from_file(str(DASHBOARD))
    app.session_state["dashboard_view"] = "customer"
    app.run()
    for customer_id in ("15565701", "1"):
        app.text_input(key="customer_search").set_value(customer_id).run()

    assert not app.exception
    assert not any(button.label == "Tra cứu" for button in app.button)
    assert looked_up == [15619343, 15565701, 1]
    assert app.warning
