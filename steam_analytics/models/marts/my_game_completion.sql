with games as (

    select * from {{ ref('stg_steam__my_games') }}
    where is_in_library

)

select
    appid,
    game_name,
    round(playtime_minutes / 60.0, 1) as playtime_hours,
    last_played_at,

    unlocked_count,
    achievement_count,
    round(unlocked_count::numeric / nullif(achievement_count, 0), 4) as completion_ratio,

    case
        when achievement_count is null then 'unknown'
        when achievement_count = 0 then 'no achievements'
        when unlocked_count = achievement_count then 'finished'
        when unlocked_count = 0 and playtime_minutes = 0 then 'not started'
        else 'in progress'
    end as completion_status,

    positive_review_pct,
    review_count,
    coalesce(positive_review_pct >= {{ var('min_positive_review_pct') }}, false)
        as is_well_reviewed,

    loaded_at

from games
