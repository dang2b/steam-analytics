with source as (

    select * from {{ source('raw', 'catalog_runs') }}

),

renamed as (

    select
        run_id,
        started_at,
        finished_at,
        finished_at is not null as is_finished,
        -- SteamSpy sometimes serves only a small part of its list, so a run can
        -- finish without covering the catalogue. list_size is null for runs
        -- finished before it was recorded
        finished_at is not null
            and coalesce(list_size, games_loaded) >= {{ var('min_catalog_games') }}
            as is_complete,
        last_page + 1 as pages_loaded,
        list_size,
        -- counts every upsert, so a game seen on two pages counts twice
        games_loaded as games_upserted,
        round(extract(epoch from finished_at - started_at) / 3600, 2) as run_hours

    from source

)

select * from renamed
