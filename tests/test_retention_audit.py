from pathlib import Path
import runpy

import numpy as np
import pandas as pd
import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "04_model_development" / "audit_retention.py"


@pytest.fixture(scope="module")
def audit():
    return runpy.run_path(str(SCRIPT))


@pytest.fixture
def saved_inputs():
    scores = pd.DataFrame({
        "customer_id": [4, 2, 1, 3, 1], "experiment": ["B", "B", "B", "B", "A"],
        "probability": [.5, .8, .8 + 1e-14, .5, .01], "actual_churn": [1, 0, 1, 0, 0],
    })
    splits = pd.DataFrame({"customer_id": [1, 2, 3, 4, 6], "split": ["test"] * 4 + ["train"]})
    assignments = pd.DataFrame({"customer_id": [1, 2, 3, 4, 6], "cluster_id": [0, 0, 2, 2, 0]})
    profiles = pd.DataFrame({"cluster_id": [0, 2], "persona": ["Regular", "Low activity"]})
    features = pd.DataFrame({
        "customer_id": [4, 2, 1, 3, 6], "avg_ending_balance_3m": [0, 4400, 3600, 12000, 0],
    })
    retention = scores.merge(assignments, on="customer_id").merge(profiles, on="cluster_id")
    return scores, splits, assignments, profiles, features, retention


def test_join_uses_only_saved_b_test_scores(audit, saved_inputs):
    customers = audit["join_audit_customers"](*saved_inputs)
    assert customers.customer_id.tolist() == [1, 2, 3, 4]
    assert customers.probability.tolist() == [.8 + 1e-14, .8, .5, .5]
    assert customers.avg_ending_balance_3m.tolist() == [3600, 4400, 12000, 0]
    assert customers.persona.tolist() == ["Regular", "Regular", "Low activity", "Low activity"]


@pytest.mark.parametrize(("file_index", "change", "message"), [
    (0, lambda data: data.iloc[1:], "score IDs"),
    (0, lambda data: pd.concat([data, data.iloc[:1]]), "score IDs"),
    (4, lambda data: data.iloc[1:], "balance"),
    (5, lambda data: data.assign(probability=data.probability + .1), "probabilities"),
    (5, lambda data: data.assign(cluster_id=99), "segment"),
])
def test_join_rejects_unmatched_saved_rows(audit, saved_inputs, file_index, change, message):
    inputs = list(saved_inputs)
    inputs[file_index] = change(inputs[file_index])
    with pytest.raises(ValueError, match=message):
        audit["join_audit_customers"](*inputs)


def test_policy_totals_follow_hand_calculation(audit, saved_inputs):
    customers = audit["join_audit_customers"](*saved_inputs)
    draws = np.array([[0, 3], [1, 2]])
    summary, clusters, selected = audit["evaluate_policies"](customers, .0025, .20, 3, 2, draws)
    summary = summary.set_index("policy")

    assert selected["top_risk"].customer_id.tolist() == [1, 2]
    assert selected["positive_expected_net"].customer_id.tolist() == [3, 2]
    assert selected["positive_expected_net"].quarter_value_eur.tolist() == [42, 23]
    assert summary.loc["top_risk", "gross_expected_benefit_eur"] == pytest.approx(7.04)
    assert summary.loc["top_risk", "observed_churn_count"] == 1
    assert summary.loc["top_risk", "main_cluster_share"] == 1
    assert summary.loc["positive_expected_net", "net_expected_benefit_eur"] == pytest.approx(1.88)
    assert summary.loc["positive_expected_net", "observed_churn_count"] == 0
    assert summary.loc["random", "gross_expected_benefit_eur"] == pytest.approx(6.22)
    assert summary.loc["random", "contact_cost_eur"] == 6
    assert summary.loc["random", "observed_churn_count"] == 1
    assert summary.loc["random", "random_net_sd_eur"] == pytest.approx(3.32 / np.sqrt(2))
    random_clusters = clusters.loc[clusters.policy.eq("random")].set_index("cluster_id")
    assert random_clusters.contacts.to_dict() == {0: 1, 2: 1}
    assert random_clusters.observed_churn_count.to_dict() == {0: .5, 2: .5}


def test_policy_zero_budget_and_nonpositive_customers(audit, saved_inputs):
    customers = audit["join_audit_customers"](*saved_inputs)
    for cap, margin, effect, cost in [(0, .005, .35, 3), (4, 0, .5, 3), (4, .0025, .20, 12)]:
        draws = audit["make_random_draws"](len(customers), cap, 3, 14)
        summary, _, selected = audit["evaluate_policies"](customers, margin, effect, cost, cap, draws)
        assert selected["no_contact"].empty
        assert summary.loc[summary.policy.eq("random"), "contacts"].item() == cap
        expected = [1, 2] if cost == 3 and cap == 4 else []
        assert selected["positive_expected_net"].customer_id.tolist() == expected
        assert summary.loc[summary.policy.eq("no_contact"), "net_expected_benefit_eur"].item() == 0
        assert np.isnan(summary.loc[summary.policy.eq("no_contact"), "observed_churn_rate"].item())


def test_draws_and_grid_use_common_random_customers(audit, saved_inputs):
    draws = audit["make_random_draws"](4, 2, 7, 14)
    np.testing.assert_array_equal(draws, audit["make_random_draws"](4, 2, 7, 14))
    assert draws.shape == (7, 2)
    assert all(len(set(draw)) == 2 for draw in draws)

    customers = audit["join_audit_customers"](*saved_inputs)
    grid, winners, switches, _, _ = audit["evaluate_grid"](customers, 2, draws)
    assert len(grid) == 27 * 4
    assert len(winners) == 27
    assert set(winners.preferred_policy) == {"no_contact", "positive_expected_net"}
    assert set(switches.changed_parameter).issubset({"margin", "relative_effect", "cost_eur"})
    assert not switches.empty
    random = grid.loc[grid.policy.eq("random")]
    assert random.observed_churn_count.nunique() == 1
    assert random.gross_expected_benefit_eur.groupby([random.margin, random.relative_effect]).nunique().eq(1).all()


def test_fixed_draws_respect_population_and_budget_bounds(audit):
    draws = audit["make_random_draws"](2, 150, 3, 14)
    assert sorted(draws[0].tolist()) == [0, 1]
    with pytest.raises(ValueError, match="budget"):
        audit["make_random_draws"](2, -1, 3, 14)
    with pytest.raises(ValueError, match="budget"):
        audit["make_random_draws"](2, 151, 3, 14)
