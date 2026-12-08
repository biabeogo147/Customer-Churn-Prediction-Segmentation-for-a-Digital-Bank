from pathlib import Path
import runpy

import numpy as np
import pandas as pd
import pytest


MODULE_DIR = Path(__file__).resolve().parents[1] / "04_model_development"


@pytest.fixture(scope="module")
def audit():
    with pytest.MonkeyPatch.context() as patch:
        patch.syspath_prepend(str(MODULE_DIR))
        return runpy.run_path(str(MODULE_DIR / "audit_features.py"))


def test_inventory_covers_existing_model_fields_and_describes_missingness(audit):
    features = {name: [0, 0] for name in audit["ABLATION"][-1]}
    features["salary_loss_flag"] = [np.nan, 0]
    features["login_change"] = [0, np.nan]
    features["incident_failure_rate"] = [np.nan, 0]
    train = pd.DataFrame(features).assign(customer_id=[1, 2], country="France")
    definitions = audit["load_definitions"](audit["DEFAULT_DICTIONARY"])
    inventory = audit["inventory"](train, definitions).set_index("feature")
    assert len(inventory) == 29
    assert list(inventory.index) == audit["ABLATION"][-1]
    for field, meaning in {
        "salary_loss_flag": "fewer than two",
        "login_change": "observed",
        "incident_failure_rate": "attempts",
    }.items():
        assert inventory.loc[field, "missing_rows"] == 1
        assert inventory.loc[field, "missing_rate"] == 0.5
        assert meaning in inventory.loc[field, "missing_meaning"]
        assert inventory.loc[field, "definition"] == definitions[field]


def test_redundancy_requires_pairwise_overlap_and_uses_signed_ranks(audit):
    volume = np.arange(600, dtype=float)
    train = pd.DataFrame({
        "volume": volume,
        "overlap_500": np.where(volume < 500, -(volume ** 2), np.nan),
        "overlap_499": np.where(volume < 499, volume * 2, np.nan),
        "constant": 10,
        "category": "observed",
    })
    pairs = audit["redundant_pairs"](train)
    assert len(pairs) == 1
    assert pairs.iloc[0].to_dict() == {
        "feature_a": "volume", "feature_b": "overlap_500", "spearman_rho": -1.0,
        "abs_spearman_rho": 1.0, "overlap_rows": 500,
    }


def test_pruned_finance_comparison_uses_identical_non_finance_fields(audit):
    designs = audit["feature_designs"]()
    assert len(designs["E1"]) == 8
    assert len(designs["E5_full"]) == 29
    assert len(designs["E5_pruned"]) == 26
    assert len(designs["E4_pruned"]) == 23
    assert designs["E5_pruned"][:23] == designs["E4_pruned"]
    assert designs["E5_pruned"][23:] == ["inflow_change", "ending_balance_delta", "salary_loss_flag"]
    for name in audit["DROPS"]:
        assert set(designs["E5_full"]) - set(designs[f"E5_drop_{name}"]) == {name}


def test_audit_reads_saved_partitions_and_excludes_test_outcomes(audit):
    features = pd.DataFrame({"customer_id": [1, 2, 3], "age": [25, 65, 45]})
    splits = pd.DataFrame({"customer_id": [2, 3, 1], "split": ["test", "train", "validation"]})
    simulated = pd.DataFrame({"customer_id": [1, 2, 3], audit["SIMULATED_TARGET"]: [1, np.nan, 0]})
    customers = pd.DataFrame({"customer_id": [1, 2, 3], "churn": [0, np.nan, 1]})
    train, validation = audit["audit_partitions"](features, splits, simulated, customers)
    assert train.customer_id.tolist() == [3]
    assert validation.customer_id.tolist() == [1]
    with pytest.raises(ValueError, match="match the feature table"):
        audit["audit_partitions"](features, splits, simulated, customers.iloc[:-1])


def test_cv_uses_the_same_fold_rows_and_computes_paired_deltas(audit):
    train = pd.DataFrame({"age": np.arange(40), "churn": np.tile([0, 1], 20)})
    designs = {"E1": ["age"], "E5_full": ["age"]}
    folds = audit["cross_validation"](train, "churn", "A", designs)
    assert set(folds.groupby("design").size()) == {15}
    assert set(folds.seed) == {42, 43, 44}
    assert set(folds.fold) == {1, 2, 3, 4, 5}
    assert set(folds.fold_eval_rows) == {8}
    paired = folds.pivot(index=["experiment", "seed", "fold"], columns="design", values="fold_ap")
    assert paired["E1"].equals(paired["E5_full"])
    paired.iloc[0, paired.columns.get_loc("E5_full")] += 0.015
    paired.iloc[1, paired.columns.get_loc("E5_full")] -= 0.015
    compared = audit["compare_folds"](
        paired.reset_index().melt(
            id_vars=["experiment", "seed", "fold"], var_name="design", value_name="fold_ap"
        ),
        [("E5_full", "E1")],
    ).iloc[0]
    assert compared.paired_folds == 15
    assert compared.mean_ap_delta == pytest.approx(0)
    assert compared.wins == 1 and compared.losses == 1 and compared.ties == 13
    assert compared.min_ap_delta == pytest.approx(-0.015)
    assert compared.max_ap_delta == pytest.approx(0.015)


def test_validation_selects_smallest_eligible_e5_design_separately(audit):
    names = ["E5_full", "E5_drop_transaction_count_1m", "E5_pruned", "E4_pruned"]
    validation = pd.DataFrame({
        "experiment": ["A"] * 4 + ["B"] * 4,
        "design": names * 2,
        "n_features": [29, 28, 26, 23] * 2,
        "validation_ap": [0.5, 0.497, 0.495, 0.9, 0.6, 0.598, 0.594, 0.9],
    })
    selected = audit["mark_validation_selection"](validation)
    assert selected.loc[selected.selected].set_index("experiment").design.to_dict() == {
        "A": "E5_pruned", "B": "E5_drop_transaction_count_1m",
    }
    assert not selected.loc[selected.design.eq("E4_pruned"), "eligible"].any()
