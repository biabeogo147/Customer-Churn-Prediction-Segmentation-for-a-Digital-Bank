from pathlib import Path
import runpy

import numpy as np
import pandas as pd


SCRIPT = Path(__file__).resolve().parents[1] / "04_model_development" / "audit_classification.py"


def test_paired_bootstrap_reproducibility(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPT.parent))
    module = runpy.run_path(str(SCRIPT))
    labels = np.tile([0, 1], 30)
    ids = np.arange(len(labels))
    scores = np.linspace(.02, .95, len(labels))
    score_sets = {"model": scores, "baseline": scores.copy()}
    first = module["paired_bootstrap"](labels, ids, score_sets, draws=30, seed=42)
    second = module["paired_bootstrap"](labels, ids, score_sets, draws=30, seed=42)
    pd.testing.assert_frame_equal(first, second)
    delta = first.loc[first.series.eq("model_minus_baseline")]
    assert len(delta) == 4
    assert (delta[["estimate", "lower", "upper"]] == 0).all().all()


def test_subgroup_report_suppresses_small_groups_and_keeps_global_priority(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPT.parent))
    module = runpy.run_path(str(SCRIPT))
    frame = pd.DataFrame({
        "customer_id": np.arange(130), "experiment": "A",
        "country": ["France"] * 110 + ["Spain"] * 20, "gender": ["Female", "Male"] * 65,
        "actual_churn": np.tile([0, 1], 65), "probability": np.linspace(.01, .99, 130),
        "top_10": [False] * 117 + [True] * 13,
    })
    groups = module["group_audit"](frame).query("dimension == 'country'").set_index("group")
    assert groups.loc["France", "priority_contacts"] == 0
    assert groups.loc["Spain", "priority_contacts"] == 13
    assert groups.loc["Spain", "positives"] == 10
    assert pd.isna(groups.loc["Spain", "roc_auc"])
    assert pd.notna(groups.loc["France", "roc_auc"])


def test_calibration_bands_keep_counts_when_scores_are_tied(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPT.parent))
    module = runpy.run_path(str(SCRIPT))
    labels = np.tile([0, 1], 10)
    bins = module["calibration_bins"](labels, np.full(len(labels), .3))
    assert bins.customers.sum() == len(labels)
    assert len(bins) == 1
    assert bins.observed_rate.iloc[0] == .5
