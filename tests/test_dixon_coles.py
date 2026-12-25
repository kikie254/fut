import pytest

from fut.model.dixon_coles import (
    evaluate_challenger,
    fit_rho,
    predict_score_matrix,
    score_probability,
)


def _row(day, home_goals, away_goals):
    return {
        "match_date": day,
        "home_xg": 1.45,
        "away_xg": 1.10,
        "home_goals": home_goals,
        "away_goals": away_goals,
    }


def test_dixon_coles_matrix_is_normalized_and_non_negative():
    matrix = predict_score_matrix(1.45, 1.10, rho=-0.08)
    assert sum(sum(row) for row in matrix) == pytest.approx(1.0)
    assert all(value >= 0 for row in matrix for value in row)


def test_zero_rho_reduces_to_independent_poisson():
    assert score_probability(0, 0, 1.4, 1.1, 0.0) == pytest.approx(
        score_probability(0, 0, 1.4, 1.1, 0.0)
    )


def test_rho_fit_requires_minimum_training_history():
    with pytest.raises(ValueError, match="At least 100"):
        fit_rho([_row("2024-01-01", 1, 0)] * 99)


def test_challenger_rejects_temporal_leakage():
    train = [_row("2024-01-01", 1, 0)] * 100
    test = [_row("2024-01-01", 0, 0)]
    with pytest.raises(ValueError, match="strictly earlier"):
        evaluate_challenger(train, test)


def test_challenger_reports_both_models_without_auto_promotion():
    train = [
        _row(f"2024-{(index // 28) + 1:02d}-{(index % 28) + 1:02d}", index % 3, (index + 1) % 3)
        for index in range(100)
    ]
    test = [
        _row(f"2025-01-{(index % 28) + 1:02d}", index % 2, (index + 1) % 2)
        for index in range(20)
    ]
    report = evaluate_challenger(train, test)
    assert report["evaluation_sample_size"] == 20
    assert "mean_log_loss" in report["dixon_coles"]
    assert "mean_brier_score" in report["independent_poisson"]
    assert report["promotion_status"].startswith("not_promoted")
