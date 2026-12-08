import importlib
from pathlib import Path

import numpy as np
import pandas as pd


SCRIPTS = Path(__file__).resolve().parents[1] / "04_model_development"


def test_alignment_maximizes_overlap_across_all_clusters(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    audit = importlib.import_module("audit_segments")
    reference = np.array([0] * 9 + [1] * 4 + [2] * 3)
    candidate = np.array([1] * 5 + [2] * 4 + [1] * 4 + [0] * 3)

    expected = np.array([1] * 5 + [0] * 4 + [1] * 4 + [2] * 3)
    np.testing.assert_array_equal(audit.align_labels(reference, candidate, k=3), expected)


def test_repeat_folds_cover_each_customer_once_and_are_stratified(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    audit = importlib.import_module("audit_segments")
    outcomes = pd.Series([0, 0, 0, 1] * 10)

    folds = list(audit.paired_folds(outcomes))
    first_folds = {}
    assert len(folds) == 15
    for seed in (42, 43, 44):
        current = [(fold, train, validation) for repeat, fold, train, validation in folds if repeat == seed]
        assert [fold for fold, _, _ in current] == [1, 2, 3, 4, 5]
        for _, train, validation in current:
            assert len(train) == 32 and len(validation) == 8
            assert set(train).isdisjoint(validation)
            assert outcomes.iloc[validation].sum() == 2
        np.testing.assert_array_equal(np.sort(np.concatenate([val for _, _, val in current])), np.arange(40))
        first_folds[seed] = tuple(current[0][2])
    assert len(set(first_folds.values())) == 3
