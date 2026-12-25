from api.performance import build_live_settlement_report


def test_live_report_scores_only_stored_settled_forecasts():
    rows = [
        {
            "model_name": "fut_form_elo_poisson",
            "model_version": "0.2.0",
            "markets": {"home_win": 0.7, "draw": 0.2, "away_win": 0.1},
            "actual_result": "H",
        },
        {
            "model_name": "fut_form_elo_poisson",
            "model_version": "0.2.0",
            "markets": {"home_win": 0.1, "draw": 0.8, "away_win": 0.1},
            "actual_result": "D",
        },
    ]
    report = build_live_settlement_report(rows)
    assert report["settled_forecasts"] == 2
    metrics = report["models"][0]["metrics"]
    assert metrics["sample_size"] == 2
    assert metrics["accuracy"] == 1.0


def test_live_report_keeps_model_versions_separate():
    rows = [
        {
            "model_name": "fut_model",
            "model_version": version,
            "markets": {"home_win": 0.6, "draw": 0.3, "away_win": 0.1},
            "actual_result": "H",
        }
        for version in ("0.2.0", "0.3.0")
    ]
    report = build_live_settlement_report(rows)
    assert len(report["models"]) == 2
    assert report["settled_forecasts"] == 2


def test_malformed_settlement_rows_are_excluded_and_reported():
    rows = [
        {
            "model_name": "fut_model",
            "model_version": "0.2.0",
            "markets": {"home_win": 0.6, "draw": 0.3, "away_win": 0.1},
            "actual_result": "UNKNOWN",
        }
    ]
    report = build_live_settlement_report(rows)
    assert report["settled_forecasts"] == 0
    assert report["invalid_settlement_rows_excluded"] == 1
    assert report["models"] == []


def test_empty_settlement_history_returns_zero_samples():
    report = build_live_settlement_report([])
    assert report["settled_forecasts"] == 0
    assert report["models"] == []
