{{ config(
    materialized='incremental',
    incremental_strategy='merge',
    unique_key='ranking_id'
) }}

with source_data as (

    select
        run_id,
        product_id,
        rank,
        max(rank) over (
            partition by run_id
        ) as max_rank,
        created,
        loaded_at

    from {{ ref('stg_raw_data') }}

    {% if is_incremental() %}

        where loaded_at > (
            select coalesce(
                max(updated),
                timestamp '1900-01-01'
            )
            from {{ this }}
        )

    {% endif %}

)

select
    md5(
        run_id::text
        || '|'
        || product_id::text
    ) as ranking_id,

    run_id,
    product_id,
    rank,
    max_rank,
    created,
    loaded_at as updated

from source_data