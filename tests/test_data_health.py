from api.data_health import classify_freshness, classify_overall_status


def test_missing_import_is_never_synced():
    assert classify_freshness(None) == "never_synced"


def test_freshness_threshold_is_inclusive_at_36_hours():
    assert classify_freshness(0) == "fresh"
    assert classify_freshness(36) == "fresh"


def test_delayed_window_starts_after_36_and_includes_72_hours():
    assert classify_freshness(36.01) == "delayed"
    assert classify_freshness(72) == "delayed"


def test_stale_window_starts_after_72_hours():
    assert classify_freshness(72.01) == "stale"


def test_aggregate_health_requires_all_nine_configured_feeds_to_be_fresh():
    assert classify_overall_status(9, 9) == "healthy"
    assert classify_overall_status(9, 8) == "degraded"
    assert classify_overall_status(8, 8) == "degraded"


def test_no_competitions_is_no_data():
    assert classify_overall_status(0, 0) == "no_data"
