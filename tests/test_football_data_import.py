from api.import_football_data import normalize_name, season_label


def test_team_name_normalization_matches_provider_suffixes():
    assert normalize_name("Manchester City FC") == normalize_name("Manchester City")
    assert normalize_name("Bayern München") == normalize_name("Bayern Munchen")


def test_season_label_from_provider_dates():
    assert season_label("2026-08-01", "2027-05-30") == "2026-27"
    assert season_label(None, "2027-05-30") is None
