import pytest

from fut.evaluation import (apply_temperature_scaling, chronological_split, evaluate_1x2, fit_temperature_scaling)


def test_chronological_split_never_shuffles():
    records = [{"kickoff_at": day} for day in [5, 1, 4, 2, 3, 6, 7, 8, 9, 10]]
    train, validation, test = chronological_split(records)
    assert [r["kickoff_at"] for r in train] == sorted(r["kickoff_at"] for r in train)
    assert max(r["kickoff_at"] for r in train) < min(r["kickoff_at"] for r in validation)
    assert max(r["kickoff_at"] for r in validation) < min(r["kickoff_at"] for r in test)


def test_1x2_metrics_are_computed():
    result = evaluate_1x2([[0.7, 0.2, 0.1], [0.1, 0.8, 0.1]], [0, 1])
    assert result["sample_size"] == 2
    assert result["accuracy"] == 1
    assert result["mean_log_loss"] > 0
    assert result["mean_brier_score"] >= 0
    assert result["ranked_probability_score"] >= 0
    assert sum(bucket["count"] for bucket in result["calibration_by_top_class_confidence"]) == 2


def test_invalid_probability_sum_is_rejected():
    with pytest.raises(ValueError):
        evaluate_1x2([[0.5, 0.5, 0.5]], [0])


def test_non_finite_probabilities_are_rejected():
    with pytest.raises(ValueError):
        evaluate_1x2([[float("nan"), 0.3, 0.7]], [0])


def test_outcome_out_of_range_is_rejected():
    with pytest.raises(ValueError):
        evaluate_1x2([[0.5, 0.3, 0.2]], [3])


def test_accuracy_confidence_interval_contains_point_estimate():
    result = evaluate_1x2([[0.6, 0.3, 0.1]] * 100, [0] * 60 + [1] * 25 + [2] * 15)
    lower, upper = result["accuracy_ci95"]
    assert lower <= result["accuracy"] <= upper
    assert upper - lower < 0.2



def test_temperature_scaling_fits_only_with_sufficient_validation_data():
    predictions = [[0.8, 0.1, 0.1] for _ in range(100)]
    outcomes = [0] * 50 + [1] * 25 + [2] * 25
    fitted = fit_temperature_scaling(predictions, outcomes, minimum_samples=100)
    calibrated = apply_temperature_scaling(predictions, fitted["temperature"])
    assert fitted["fit_split"] == "validation_only"
    assert fitted["temperature"] > 1
    assert all(abs(sum(row) - 1.0) < 1e-9 for row in calibrated)


def test_temperature_scaling_refuses_small_validation_sample():
    with pytest.raises(ValueError):
        fit_temperature_scaling([[0.6, 0.3, 0.1]] * 10, [0] * 10, minimum_samples=100)
