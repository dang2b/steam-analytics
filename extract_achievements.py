import json
import logging
from concurrent.futures import ThreadPoolExecutor

import requests

from config import STEAM_API_KEY, STEAM_USER_ID
from http_client import get_json

ACHIEVEMENTS_URL = 'https://api.steampowered.com/ISteamUserStats/GetPlayerAchievements/v1/'
STORE_ITEMS_URL = 'https://api.steampowered.com/IStoreBrowseService/GetItems/v1/'

# Steam has no batch endpoint for achievements that accepts an API key, so
# it's one request per game: a few at a time keeps a big library quick
WORKERS = 8
REVIEWS_BATCH_SIZE = 100

logger = logging.getLogger(__name__)


def get_game_achievements(appid, steamid=STEAM_USER_ID):
    """Return (unlocked, total) for one game, (0, 0) when it has no achievements."""
    try:
        data = get_json(ACHIEVEMENTS_URL, params={
            'key': STEAM_API_KEY, 'steamid': steamid, 'appid': appid,
        })
    except requests.HTTPError as e:
        # a game without achievements is a 400, not an empty list
        if e.response is not None and has_no_stats(e.response):
            return 0, 0
        raise
    return parse_achievements(data)


def has_no_stats(response):
    if response.status_code != 400:
        return False
    try:
        return response.json()["playerstats"]["error"] == "Requested app has no stats"
    except (ValueError, KeyError, TypeError):
        return False


def parse_achievements(data):
    achievements = data["playerstats"].get("achievements", [])
    return sum(a["achieved"] for a in achievements), len(achievements)


def get_achievements(appids, steamid=STEAM_USER_ID, fetch=get_game_achievements):
    """Return (steamid, appid, unlocked, total) rows, ready for load.load_achievements.

    A game whose request fails is skipped, so it keeps its last loaded row.
    If every request fails, the problem isn't the games (bad key, private
    profile, Steam down), so the last error is raised.
    """
    def fetch_one(appid):
        try:
            return (steamid, appid, *fetch(appid)), None
        except requests.RequestException as e:
            logger.warning("no achievements fetched for app %d: %s", appid, e)
            return None, e

    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        results = list(pool.map(fetch_one, appids))

    rows = [row for row, _ in results if row]
    if results and not rows:
        raise results[-1][1]
    logger.info("fetched achievements for %d of %d games", len(rows), len(results))
    return rows


def get_store_items(appids):
    request = {
        'ids': [{'appid': appid} for appid in appids],
        'context': {'language': 'english', 'country_code': 'US'},
        'data_request': {'include_reviews': True},
    }
    return get_json(STORE_ITEMS_URL, params={'input_json': json.dumps(request)})


def parse_reviews(data):
    # delisted games come back without reviews: no row, rather than a fake 0
    rows = []
    for item in data["response"].get("store_items", []):
        summary = item.get("reviews", {}).get("summary_filtered", {})
        if summary.get("review_count"):
            rows.append((
                item["appid"], summary.get("percent_positive", 0), summary["review_count"],
            ))
    return rows


def get_reviews(appids, fetch=get_store_items):
    """Return (appid, percent_positive, review_count) rows for games with reviews."""
    rows = []
    for start in range(0, len(appids), REVIEWS_BATCH_SIZE):
        rows += parse_reviews(fetch(appids[start:start + REVIEWS_BATCH_SIZE]))
    logger.info("fetched reviews for %d of %d games", len(rows), len(appids))
    return rows
