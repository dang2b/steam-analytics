import logging
import sys
import time

import extract_achievements
import extract_friends
import extract_steamspy
import load
from config import STEAM_USER_ID

logger = logging.getLogger("pipeline")


def run():
    # games first: they feed the marts and the history snapshot, so a
    # friends API problem (private list, expired key) shouldn't block them
    raw_games = extract_steamspy.get_top100_2weeks()
    games = extract_steamspy.parse_games(raw_games)
    load.load_games(games)

    ids = extract_friends.get_friend_ids()
    players = extract_friends.get_player_summaries(ids)
    load.load_friends(players)

    # libraries and recent games for the user and every friend: two
    # requests per player
    steamids = [player[0] for player in players]
    statuses, owned_rows, recent_rows = extract_friends.get_player_games(steamids)
    load.load_player_games(statuses, owned_rows, recent_rows)

    # achievements and review scores for the user's own games only: one
    # request per game, too many to repeat for every friend
    my_appids = [appid for steamid, appid, *_ in owned_rows if steamid == STEAM_USER_ID]
    load.load_store_reviews(extract_achievements.get_reviews(my_appids))
    load.load_achievements(extract_achievements.get_achievements(my_appids))


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
    )

    start = time.monotonic()
    logger.info("pipeline started")
    try:
        run()
    except Exception:
        logger.exception("pipeline failed after %.1fs", time.monotonic() - start)
        sys.exit(1)
    logger.info("pipeline finished in %.1fs", time.monotonic() - start)
