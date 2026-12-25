import pytest

from fut.model.elo import expected_home_score, update_ratings


def test_home_advantage_increases_expected_home_score():
    neutral = expected_home_score(1500, 1500, home_advantage=0)
    home = expected_home_score(1500, 1500, home_advantage=65)
    assert home > neutral


def test_home_win_increases_home_rating():
    new_home, new_away = update_ratings(1500, 1500, 2, 0)
    assert new_home > 1500
    assert new_away < 1500


def test_away_win_increases_away_rating():
    new_home, new_away = update_ratings(1500, 1500, 0, 2)
    assert new_away > 1500
    assert new_home < 1500


def test_rating_update_is_zero_sum():
    home, away = update_ratings(1610, 1475, 3, 1)
    assert home + away == pytest.approx(1610 + 1475)


def test_negative_goals_rejected():
    with pytest.raises(ValueError):
        update_ratings(1500, 1500, -1, 0)
