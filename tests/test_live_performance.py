from datetime import datetime, timedelta, timezone

from api.performance import build_live_settlement_report


def _row(index, *, prediction=(0.7, 0.2, 0.1), outcome="H", competition="Premier League", version="0.2.0"):
    return {
        "forecast_id": index + 1,
        "model_name": "fut_form_elo_poisson",
        "model_version": version,
        "markets": {
            "home_win": prediction[0],
            "draw": prediction[1],
            "away_win": prediction[2],
        },
        "actual_result": outcome,
        "competition_name": competition,
        "settled_at": datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(days=index),
    }


def test_live_report_scores_forecasts_and_breaks_down_competitions():
    rows = [
        _row(0, competition="Premier League"),
        _row(1, competition="La Liga", outcome="D", prediction=(0.2, 0.7, 0.1)),
    ]
    report = build_live_settlement_report(rows)
    assert report["settled_forecasts"] == 2
    model = report["models"][0]
    assert model["metrics"]["accuracy"] == 1.0
    assert len(model["competition_breakdown"]) == 2
    assert model["calibration_gap"] is not None


def test_live_report_keeps_model_versions_separate():
    rows = [_row(0, version="0.2.0"), _row(1, version="0.3.0")]
    report = build_live_settlement_report(rows)
    assert len(report["models"]) == 2
    assert report["settled_forecasts"] == 2


def test_malformed_settlement_rows_are_excluded_without_poisoning_group():
    rows = [
        _row(0),
        {
            **_row(1),
            "actual_result": "UNKNOWN",
        },
        {
            **_row(2),
            "markets": {"home_win": 0.6, "draw": 0.6, "away_win": -0.2},
        },
    ]
    report = build_live_settlement_report(rows)
    assert report["settled_forecasts"] == 1
    assert report["invalid_settlement_rows_excluded"] == 2


def test_empty_settlement_history_returns_zero_samples():
    report = build_live_settlement_report([])
    assert report["settled_forecasts"] == 0
    assert report["models"] == []


def test_trend_detects_large_recent_log_loss_degradation():
    previous = [
        _row(index, prediction=(0.9, 0.05, 0.05), outcome="H")
        for index in range(100)
    ]
    recent = [
        _row(index + 100, prediction=(0.9, 0.05, 0.05), outcome="A")
        for index in range(100)
    ]
    report = build_live_settlement_report(previous + recent)
    trend = report["models"][0]["trend"]
    assert trend["status"] == "degradation_watch"
    assert trend["recent_sample_size"] == 100
    assert trend["previous_sample_size"] == 100


def test_trend_refuses_to_claim_drift_with_small_sample():
    report = build_live_settlement_report([_row(index) for index in range(80)])
    trend = report["models"][0]["trend"]
    assert trend["status"] == "insufficient_history"
    assert trend["recent_sample_size"] == 80
    assert trend["previous_sample_size"] == 0


def test_competition_breakdown_keeps_small_samples_visible_but_exploratory():
    report = build_live_settlement_report([_row(index) for index in range(3)])
    assert report["models"][0]["competition_breakdown"][0]["metrics"]["sample_size"] == 3
    assert report["intelligence_rules"]["minimum_competition_sample"] == 30



def test_competition_diagnostics_require_sample_before_review_flag():
    rows = [_row(index, competition="Small League") for index in range(10)]
    report = build_live_settlement_report(rows)
    diagnostic = report["models"][0]["competition_breakdown"][0]
    assert diagnostic["diagnostic_status"] == "insufficient_sample"


def test_competition_review_flag_uses_worse_log_loss_threshold():
    rows = [
        _row(index, competition="Strong League", prediction=(0.8, 0.1, 0.1), outcome="H")
        for index in range(40)
    ] + [
        _row(index + 40, competition="Weak League", prediction=(0.8, 0.1, 0.1), outcome="A")
        for index in range(40)
    ]
    report = build_live_settlement_report(rows)
    statuses = {item["competition"]: item["diagnostic_status"] for item in report["models"][0]["competition_breakdown"]}
    assert statuses["Weak League"] == "review"
    assert statuses["Strong League"] == "within_model_range"
