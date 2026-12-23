{{ config(
    materialized='incremental',
    incremental_strategy='merge',
    unique_key='ranking_id'
) }}

with source_data as (

    select
        md5(
            run_id::text
            || '|'
            || product_id::text
        ) as ranking_id,

        run_id,
        product_id,
        rank,
        created,
        loaded_at

    from {{ ref('stg_raw_data') }}

    {% if is_incremental() %}

        where loaded_at > (
            select coalesce(
                max(loaded_at),
                timestamp '1900-01-01'
            )
            from {{ this }}
        )

    {% endif %}

)

select
    ranking_id,
    run_id,
    product_id,
    rank,
    created,
    loaded_at

from source_data