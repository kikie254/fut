import pytest

from fut.model.odds import (
    compare_model_to_bookmaker,
    price_probability_markets,
    remove_overround,
)


def test_power_de_vig_recovers_fair_probabilities_for_equal_margin():
    result = remove_overround([2.10, 3.60, 3.80])
    assert sum(result["fair_probabilities"]) == pytest.approx(1.0)
    assert result["overround"] > 0


def test_proportional_de_vig_normalizes():
    result = remove_overround([2.0, 3.5, 4.0], method="proportional")
    assert sum(result["fair_probabilities"]) == pytest.approx(1.0)


def test_priced_group_has_requested_overround():
    markets = {"home": 0.5, "draw": 0.25, "away": 0.25}
    result = price_probability_markets(markets, {"1x2": ["home", "draw", "away"]}, 0.06)
    group = result["markets"]["1x2"]
    assert group["overround"] == pytest.approx(0.06)
    assert group["selections"]["home"]["fair_decimal_odds"] == pytest.approx(2.0)


def test_rejects_incomplete_or_invalid_odds_book():
    with pytest.raises(ValueError):
        remove_overround([2.0])
    with pytest.raises(ValueError):
        remove_overround([1.0, 2.0])
    with pytest.raises(ValueError):
        remove_overround([2.0, 2.0], method="unknown")


def test_rejects_invalid_probability_group():
    with pytest.raises(ValueError):
        price_probability_markets(
            {"home": 0.6, "away": 0.6}, {"1x2": ["home", "away"]}
        )


def test_model_market_comparison_calculates_edge_and_expected_value():
    result = compare_model_to_bookmaker(
        [0.55, 0.25, 0.20], [2.0, 3.5, 4.5]
    )
    assert len(result["selections"]) == 3
    assert result["selections"][0]["expected_value_per_unit"] == pytest.approx(0.10)
    assert result["selections"][0]["probability_edge"] > 0


def test_model_market_comparison_rejects_mismatched_selections():
    with pytest.raises(ValueError):
        compare_model_to_bookmaker([0.6, 0.4], [2.0, 3.0, 4.0])
