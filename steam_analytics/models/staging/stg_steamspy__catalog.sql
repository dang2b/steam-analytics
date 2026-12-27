with source as (

    select * from {{ source('raw', 'games_catalog') }}

),

latest_complete_run as (

    select max(started_at) as started_at
    from {{ ref('stg_steamspy__catalog_runs') }}
    where is_complete

),

renamed as (

    select
        {{ steamspy_game_columns() }},

        -- every page commits separately, so each has its own loaded_at and
        -- max(loaded_at) can't mark the latest load. Rows written since the
        -- latest complete run started are current, including any a later
        -- truncated run refreshed; games no longer in the catalogue keep an
        -- older loaded_at. False until a complete run exists
        coalesce(source.loaded_at >= latest_complete_run.started_at, false)
            as is_in_latest_catalog,

        source.loaded_at

    from source
    cross join latest_complete_run

)

select * from renamed
