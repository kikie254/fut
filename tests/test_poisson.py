from fut.model.poisson import predict_score_matrix


def test_three_way_probabilities_sum_to_one():
    result = predict_score_matrix(1.45, 1.05)
    markets = result["markets"]
    assert abs(
        markets["home_win"] + markets["draw"] + markets["away_win"] - 1
    ) < 1e-10


def test_binary_markets_are_complements():
    markets = predict_score_matrix(1.3, 1.1)["markets"]
    assert abs(markets["btts_yes"] + markets["btts_no"] - 1) < 1e-10
    assert abs(markets["over_2_5"] + markets["under_2_5"] - 1) < 1e-10


def test_score_matrix_is_normalized():
    matrix = predict_score_matrix(1.8, 0.9)["score_matrix"]
    assert abs(sum(sum(row) for row in matrix) - 1) < 1e-10


def test_top_scores_are_sorted():
    scores = predict_score_matrix(1.2, 0.8)["top_scores"]
    probabilities = [item["probability"] for item in scores]
    assert probabilities == sorted(probabilities, reverse=True)


def test_invalid_xg_is_rejected():
    try:
        predict_score_matrix(-0.1, 1.0)
    except ValueError:
        pass
    else:
        raise AssertionError("Negative xG must be rejected.")
