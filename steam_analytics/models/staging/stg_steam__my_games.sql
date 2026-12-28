with owned as (

    select
        *,
        -- the loader upserts but never deletes, so games that left a
        -- library keep an older loaded_at than the player's latest load. Per
        -- player, so a library Steam hides for a day keeps its last games
        loaded_at = max(loaded_at) over (partition by steamid) as is_in_library
    from {{ source('raw', 'player_owned_games') }}

),

me as (

    select steamid from {{ source('raw', 'friends') }} where is_self

),

joined as (

    select
        owned.appid,
        owned.name as game_name,
        owned.playtime_forever as playtime_minutes,
        to_timestamp(nullif(owned.rtime_last_played, 0)) as last_played_at,

        achievements.unlocked_count,
        achievements.achievement_count,

        reviews.percent_positive as positive_review_pct,
        reviews.review_count,

        owned.is_in_library,
        owned.loaded_at

    from owned
    join me on me.steamid = owned.steamid
    left join {{ source('raw', 'player_achievements') }} as achievements
        on achievements.steamid = owned.steamid
        and achievements.appid = owned.appid
    left join {{ source('raw', 'store_reviews') }} as reviews
        on reviews.appid = owned.appid

)

select * from joined
