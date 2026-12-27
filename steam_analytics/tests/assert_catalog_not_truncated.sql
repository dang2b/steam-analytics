{{ config(severity='warn') }}

-- The full catalogue is tens of thousands of games. A finished run with far
-- fewer means SteamSpy served a cut-down list, or pagination stopped early,
-- e.g. because pages became smaller than the 1,000 games catalog.py treats as
-- a full page. Only a warning: the models keep using the latest complete run,
-- so the catalogue gets old rather than wrong. CI loads a handful of fixture
-- games, so it lowers min_catalog_games.
select run_id, list_size, games_upserted
from {{ ref('stg_steamspy__catalog_runs') }}
where run_id = (
    select max(run_id)
    from {{ ref('stg_steamspy__catalog_runs') }}
    where is_finished
)
and not is_complete
