-- stg_steam__my_games has exactly the user's owned games: the joins to
-- achievements and reviews neither drop games nor let friends' games in
with expected as (

    select owned.appid
    from {{ source('raw', 'player_owned_games') }} as owned
    join {{ source('raw', 'friends') }} as friends on friends.steamid = owned.steamid
    where friends.is_self

),

actual as (

    select appid from {{ ref('stg_steam__my_games') }}

)

(select appid, 'missing' as problem from expected except all select appid, 'missing' from actual)
union all
(select appid, 'unexpected' from actual except all select appid, 'unexpected' from expected)
