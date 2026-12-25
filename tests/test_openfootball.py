from api.openfootball import extract_full_time_score


def test_extracts_object_full_time_score():
    assert extract_full_time_score({"score": {"ht": [1, 0], "ft": [2, 1]}}) == [2, 1]


def test_extracts_direct_score_array():
    assert extract_full_time_score({"score": [0, 0]}) == [0, 0]


def test_ignores_missing_or_malformed_score():
    assert extract_full_time_score({}) is None
    assert extract_full_time_score({"score": {"ht": [1, 0]}}) is None
    assert extract_full_time_score({"score": [1]}) is None
    assert extract_full_time_score({"score": [-1, 0]}) is None
    assert extract_full_time_score({"score": [True, 0]}) is None
