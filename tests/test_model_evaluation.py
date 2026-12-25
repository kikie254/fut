import pytest

from fut.model.evaluation import evaluate_1x2
from fut.model.backtest import run_walk_forward_backtest


def test_evaluation_rewards_confident_correct_forecast():
    result = evaluate_1x2([
        {"actual": "H", "probabilities": {"H": 0.8, "D": 0.1, "A": 0.1}},
        {"actual": "A", "probabilities": {"H": 0.1, "D": 0.1, "A": 0.8}},
    ])
    assert result["sample_size"] == 2
    assert result["top_class_accuracy"] == 1
    assert result["log_loss"] == pytest.approx(-__import__("math").log(0.8))
    assert result["multiclass_brier_score"] > 0


def test_evaluation_rejects_invalid_probability_sum():
    with pytest.raises(ValueError):
        evaluate_1x2([{"actual": "H", "probabilities": {"H": 0.8, "D": 0.1, "A": 0.2}}])


def test_walk_forward_backtest_excludes_same_day_history_and_reports_no_roi():
    matches = []
    from datetime import date, timedelta
    start = date(2025, 1, 1)
    for index in range(42):
        day = start + timedelta(days=index)
        matches.append({
            "match_date": day.isoformat(),
            "competition_id": 1,
            "home_team_id": 10 if index % 2 == 0 else 11,
            "away_team_id": 11 if index % 2 == 0 else 10,
            "home_score": 2 if index % 3 else 1,
            "away_score": 0 if index % 3 else 1,
        })
    result = run_walk_forward_backtest(matches, minimum_history=30)
    assert result["forecasts_evaluated"] > 0
    assert result["betting_roi"] is None
    assert result["closing_line_value"] is None
    assert all(item["history_matches"] < index + 1
               for index, item in enumerate(result["predictions"]))
