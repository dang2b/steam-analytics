import pytest
import requests

import extract_achievements
from extract_achievements import (
    get_achievements,
    get_game_achievements,
    get_reviews,
    parse_achievements,
    parse_reviews,
)


def http_error(status, body):
    response = requests.Response()
    response.status_code = status
    response._content = body
    return requests.HTTPError(f"{status} error", response=response)


def fail_with(error):
    def fake_get_json(url, params=None):
        raise error
    return fake_get_json


def test_counts_unlocked_and_total():
    data = {"playerstats": {"success": True, "achievements": [
        {"apiname": "A", "achieved": 1}, {"apiname": "B", "achieved": 0},
    ]}}

    assert parse_achievements(data) == (1, 2)


def test_success_without_a_list_means_no_achievements():
    assert parse_achievements({"playerstats": {"success": True}}) == (0, 0)


def test_no_stats_error_means_no_achievements(monkeypatch):
    body = b'{"playerstats": {"error": "Requested app has no stats", "success": false}}'
    monkeypatch.setattr(extract_achievements, "get_json", fail_with(http_error(400, body)))

    assert get_game_achievements(1) == (0, 0)


@pytest.mark.parametrize("status, body", [
    (400, b'{"playerstats": {"error": "Something else", "success": false}}'),
    (400, b"<html>Bad Request</html>"),
    (403, b'{"playerstats": {"error": "Profile is not public", "success": false}}'),
])
def test_other_errors_are_raised(monkeypatch, status, body):
    monkeypatch.setattr(extract_achievements, "get_json", fail_with(http_error(status, body)))

    with pytest.raises(requests.HTTPError):
        get_game_achievements(1)


def test_failed_game_is_skipped():
    def fetch(appid):
        if appid == 2:
            raise requests.ConnectionError("down")
        return 1, 5

    assert get_achievements([1, 2, 3], "me", fetch) == [("me", 1, 1, 5), ("me", 3, 1, 5)]


def test_raises_when_every_game_fails():
    def fetch(appid):
        raise requests.ConnectionError("down")

    with pytest.raises(requests.ConnectionError):
        get_achievements([1, 2], "me", fetch)


def test_malformed_answers_are_skipped():
    answers = {1: {}, 2: {"playerstats": {"success": False}}, 3: {"playerstats": {"success": True}}}

    rows = get_achievements([1, 2, 3], "me", lambda appid: parse_achievements(answers[appid]))

    assert rows == [("me", 3, 0, 0)]


def test_gives_up_when_too_many_games_fail():
    calls = []

    def fetch(appid):
        calls.append(appid)
        if appid == 0:
            return 1, 5
        raise requests.ConnectionError("down")

    with pytest.raises(requests.ConnectionError):
        get_achievements(list(range(500)), "me", fetch)

    # requests already running when the limit is hit may still finish
    assert len(calls) <= 1 + extract_achievements.MAX_FAILURES + extract_achievements.WORKERS


def test_empty_library_fetches_nothing():
    assert get_achievements([], "me", None) == []
    assert get_reviews([], None) == []


def test_games_without_reviews_get_no_row():
    data = {"response": {"store_items": [
        {"appid": 1, "reviews": {"summary_filtered": {"review_count": 50, "percent_positive": 97}}},
        {"appid": 2, "reviews": {"summary_filtered": {"review_count": 0}}},
        {"appid": 3, "success": 8},
    ]}}

    assert parse_reviews(data) == [(1, 97, 50)]


def test_reviews_are_fetched_in_batches():
    batches = []

    def fetch(appids):
        batches.append(len(appids))
        return {"response": {}}

    get_reviews(list(range(250)), fetch)

    assert batches == [100, 100, 50]
