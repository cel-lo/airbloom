import warnings

import numpy as np
import pytest

from airbloom.metrics import accuracy, choose_threshold, confusion, coverage_curve, macro_f1, per_class_prf


def test_confusion_and_accuracy_small_example():
    cm = confusion(np.array([0, 0, 1, 2, 2]), np.array([0, 1, 1, 2, 0]), 3)
    assert cm.tolist() == [[1, 1, 0], [0, 1, 0], [1, 0, 1]]
    assert accuracy(cm) == pytest.approx(3 / 5)
    p, r, f = per_class_prf(cm)[0]
    assert (p, r, f) == pytest.approx((0.5, 0.5, 0.5))


def test_macro_f1_zero_division_is_zero():
    cm = confusion(np.array([0, 1]), np.array([0, 0]), 2)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert per_class_prf(cm)[1] == (0.0, 0.0, 0.0)
        assert macro_f1(cm) == pytest.approx((2 / 3 + 0) / 2)


def test_macro_f1_subset_labels():
    cm = confusion(np.array([0, 1, 2]), np.array([0, 1, 0]), 3)
    assert macro_f1(cm, labels=[1]) == 1.0
    assert macro_f1(cm, labels=[0, 1]) == pytest.approx((2 / 3 + 1) / 2)


def test_coverage_curve_monotonic_coverage():
    conf = np.array([0.9, 0.8, 0.6, 0.4])
    correct = np.array([1, 1, 0, 0])
    curve = coverage_curve(conf, correct, [0.0, 0.5, 0.7, 0.95])
    assert [c for _, c, _ in curve] == [1.0, 0.75, 0.5, 0.0]
    assert curve[2][2] == 1.0 and curve[3][2] == 0.0


def test_choose_threshold_prefers_net_correct():
    conf = np.array([0.9, 0.8, 0.6, 0.4])
    assert choose_threshold(conf, np.array([1, 1, 0, 0]), [0.0, 0.5, 0.7]) == 0.7
    assert choose_threshold(conf, np.array([1, 1, 1, 0]), [0.0, 0.5, 0.7]) == 0.5


def test_precision_and_ndcg_known_values():
    from airbloom.metrics import ndcg_at_k, precision_at_k
    ranked, labels = ["a", "b", "c"], {"a": 2, "c": 1}
    assert precision_at_k(ranked, labels, 3) == pytest.approx(2 / 3)
    assert ndcg_at_k(ranked, labels, 3) == pytest.approx((2 + 1 / np.log2(4)) / (2 + 1 / np.log2(3)))
    assert ndcg_at_k(["c", "a"], {"a": 2, "c": 1}, 5) < 1 == ndcg_at_k(["a", "c"], {"a": 2, "c": 1}, 5)
    assert ndcg_at_k(["x"], {}, 5) == 0.0 and precision_at_k([], {"a": 1}, 5) == 0.0
