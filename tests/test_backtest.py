from fut.backtest import run_chronological_backtest


def _match(day, fixture_id, home, away, hg, ag):
    return {
        "fixture_id": fixture_id,
        "match_date": day,
        "competition_id": 1,
        "home_team_id": home,
        "away_team_id": away,
        "home_score": hg,
        "away_score": ag,
        "season_label": "2024-25",
    }


def test_backtest_returns_metrics_for_validation_period():
    matches = [
        _match("2024-07-01", "1", 1, 2, 2, 0),
        _match("2024-07-08", "2", 2, 1, 1, 1),
        _match("2024-07-15", "3", 1, 2, 1, 0),
    ]
    report = run_chronological_backtest(matches)
    result = report["metrics"]["validation_2024_25"]
    assert result["sample_size"] == 3
    assert "mean_log_loss" in result["model"]
    assert "league_frequency_baseline" in result


def test_same_day_results_do_not_leak_between_predictions():
    first = _match("2024-07-01", "a", 1, 2, 5, 0)
    second = _match("2024-07-01", "b", 3, 4, 0, 4)
    changed_second = _match("2024-07-01", "b", 3, 4, 0, 9)
    original = run_chronological_backtest([first, second])
    changed = run_chronological_backtest([first, changed_second])
    assert original["validation_and_test_matches"] == 2
    assert original["metrics"]["validation_2024_25"]["sample_size"] == 2
    # The first fixture's forecast must not depend on another result from the same date.
    assert original["sample_forecasts"][0]["model_probs"] == changed["sample_forecasts"][0]["model_probs"]


def test_empty_history_is_rejected():
    try:
        run_chronological_backtest([])
    except ValueError as exc:
        assert "No completed fixtures" in str(exc)
    else:
        raise AssertionError("Empty backtest should be rejected.")


def test_backtest_fits_dixon_coles_only_on_warmup_and_reports_challenger():
    from datetime import date, timedelta

    matches = []
    start = date(2023, 1, 1)
    for index in range(100):
        day = start + timedelta(days=index)
        matches.append(_match(
            day.isoformat(), str(index), (index % 8) + 1,
            ((index + 3) % 8) + 1, index % 3, (index + 1) % 3,
        ))
    matches.append(_match("2024-07-01", "validation", 1, 4, 1, 0))

    report = run_chronological_backtest(matches)
    challenger = report["dixon_coles_challenger"]
    assert challenger["status"] == "evaluated_research_only"
    assert challenger["fit"]["training_sample_size"] == 100
    assert challenger["fit_split"] == "warmup_before_2024_07_01"
    assert challenger["periods"]["validation_2024_25"]["sample_size"] == 1
    assert challenger["promotion_status"].startswith("not_promoted")
