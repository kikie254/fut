from api.settle_forecasts import result_code


def test_settlement_maps_home_win():
    assert result_code(2, 0) == "H"


def test_settlement_maps_draw():
    assert result_code(1, 1) == "D"


def test_settlement_maps_away_win():
    assert result_code(0, 3) == "A"
