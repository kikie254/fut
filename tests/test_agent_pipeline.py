import pytest

from fut.agent.pipeline import run_analysis_pipeline


def test_pipeline_returns_auditable_agent_trace():
    result = run_analysis_pipeline("Home FC", "Away FC", 1.4, 1.0)
    assert result["quality"]["can_publish"] is False
    assert result["quality"]["critic_status"] == "passed"
    assert len(result["agent_trace"]) == 4
    assert result["explanation"]
    assert "draw_no_bet" in result["odds_maker"]["markets"]
    assert result["odds_maker"]["correct_scores"]["selections"]["0-0"]["modelled_book_odds"] > 1
    assert result["odds_maker"]["markets"]["1x2"]["overround"] == pytest.approx(0.05)
    assert result["odds_maker"]["markets"]["goal_bands"]["overround"] == pytest.approx(0.05)
    assert result["odds_maker"]["markets"]["exact_goals"]["overround"] == pytest.approx(0.05)
    assert result["odds_maker"]["markets"]["asian_handicap_home_m0_5"]["overround"] == pytest.approx(0.05)
    assert result["odds_maker"]["markets"]["win_margin"]["overround"] == pytest.approx(0.05)


def test_pipeline_rejects_same_team():
    with pytest.raises(ValueError):
        run_analysis_pipeline("Same FC", "same fc", 1.2, 0.8)


def test_pipeline_rejects_invalid_expected_goals():
    with pytest.raises(ValueError):
        run_analysis_pipeline("Home FC", "Away FC", float("nan"), 0.8)
