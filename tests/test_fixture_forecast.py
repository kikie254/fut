from fut.fixture_forecast import estimate_fixture_expected_goals


def _history(count=40):
    rows = []
    for index in range(count):
        rows.append({
            "competition_id": 1,
            "match_date": f"2026-01-{(index % 28) + 1:02d}",
            "home_team_id": 1 if index % 2 == 0 else 3,
            "away_team_id": 2 if index % 2 == 0 else 4,
            "home_score": 2,
            "away_score": 1,
        })
    return rows


def test_fixture_estimator_uses_only_prior_calendar_dates():
    history = _history()
    history.append({
        "competition_id": 1, "match_date": "2026-12-25",
        "home_team_id": 1, "away_team_id": 2,
        "home_score": 9, "away_score": 0,
    })
    history.append({
        "competition_id": 1, "match_date": "2026-12-26",
        "home_team_id": 1, "away_team_id": 2,
        "home_score": 10, "away_score": 0,
    })
    result = estimate_fixture_expected_goals(1, 2, 1, "2026-12-25", history)
    assert result["history_matches"] == 40
    assert result["target_date"] == "2026-12-25"
    assert result["leakage_policy"].startswith("Only completed matches")
    assert result["home_xg"] > 0
    assert result["away_xg"] > 0


def test_fixture_estimator_flags_insufficient_history():
    result = estimate_fixture_expected_goals(10, 11, 1, "2026-12-25", [])
    assert result["sufficient_sample"] is False
    assert result["history_matches"] == 0
    assert result["home_xg"] > 0
    assert result["away_xg"] > 0


def test_fixture_estimator_rejects_same_team():
    try:
        estimate_fixture_expected_goals(1, 1, 1, "2026-12-25", [])
    except ValueError as exc:
        assert "different" in str(exc)
    else:
        raise AssertionError("Expected same-team fixture to be rejected.")
