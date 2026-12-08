from pathlib import Path
import runpy

import numpy as np
import pandas as pd
import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "04_model_development" / "train_classifiers.py"


def test_simulation_is_reproducible_and_ignores_kaggle_churn():
    module = runpy.run_path(str(SCRIPT))
    customers = pd.DataFrame({
        "customer_id": np.arange(500), "transaction_change": np.tile([-.5, np.nan], 250),
        "inflow_change": -.2, "unresolved_issues": 2, "churn": 0,
    })
    observed = module["simulate_q1"](customers)
    changed = module["simulate_q1"](customers.iloc[::-1].assign(churn=1))
    pd.testing.assert_frame_equal(observed, changed)
    assert set(observed.event_month.dropna()).issubset({"2025-01", "2025-02", "2025-03"})
    assert observed.churn_next_quarter_simulated.eq(observed.event_month.notna()).all()
    assert 0 < observed.churn_next_quarter_simulated.sum() < len(customers)


def test_joint_split_has_exact_sizes_and_no_shared_customer():
    module = runpy.run_path(str(SCRIPT))
    labels = pd.DataFrame({
        "customer_id": np.arange(200), "churn": np.tile([0, 0, 1, 1], 50),
        "churn_next_quarter_simulated": np.tile([0, 1, 0, 1], 50),
    })
    observed = module["make_splits"](labels)
    assert observed.customer_id.is_unique and set(observed.customer_id) == set(labels.customer_id)
    assert observed.split.value_counts().to_dict() == {"train": 140, "validation": 30, "test": 30}
    for _, group in observed.merge(labels).groupby("split"):
        assert group.groupby(["churn", "churn_next_quarter_simulated"]).size().max() - group.groupby(["churn", "churn_next_quarter_simulated"]).size().min() <= 1


def test_budget_metrics_use_stable_customer_ties():
    module = runpy.run_path(str(SCRIPT))
    scores = np.array([.8 + 1e-14, .8] + [.1] * 8)
    ids = np.array([10, 2, *range(3, 10), 11])
    outcome = np.array([0, 1, 1, *([0] * 7)])
    threshold, tie_id = module["budget_threshold"](scores, ids)
    assert (threshold, tie_id) == (.8, 2)
    metrics = module["evaluate"](outcome, scores, ids, threshold, tie_id)
    assert metrics["precision"] == 1
    assert metrics["recall"] == .5
    assert metrics["precision_at_10"] == 1
    assert metrics["recall_at_10"] == .5
    assert metrics["lift_at_10"] == 5


def test_retention_requires_matching_keys_and_summarizes_each_experiment(tmp_path):
    module = runpy.run_path(str(SCRIPT.parent / "build_retention.py"))
    scores = pd.DataFrame({
        "experiment": ["A", "A", "B", "B"], "customer_id": [1, 2, 1, 2],
        "actual_churn": [0, 1, 1, 1], "probability": [.2, .8, .7, .9], "top_10": [0, 1, 0, 1],
    })
    assignments = pd.DataFrame({"customer_id": [1, 2], "cluster_id": [0, 0]})
    profiles = pd.DataFrame({"cluster_id": [0], "persona": ["Digital"], "action": ["Support"]})
    splits = pd.DataFrame({"customer_id": [1, 2, 3], "split": ["test", "test", "train"]})
    joined, summary = module["combine"](scores, assignments, profiles, splits)
    assert len(joined) == 4
    assert summary.set_index("experiment").observed_churn_rate.to_dict() == {"A": .5, "B": 1.0}
    with pytest.raises(ValueError, match="test partition"):
        module["combine"](scores, assignments, profiles, splits.assign(split=["test", "train", "test"]))
