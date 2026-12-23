{{ config(
    materialized='incremental',
    incremental_strategy='merge',
    unique_key='price_id'
) }}

with source_data as (

    select
        run_id,
        product_id,
        price,
        price_old,
        created,
        loaded_at

    from {{ ref('stg_raw_data') }}

),

new_rows as (

    select *

    from source_data

    {% if is_incremental() %}

        where loaded_at > (
            select coalesce(
                max(updated),
                timestamp '1900-01-01'
            )
            from {{ this }}
        )

    {% endif %}

),

affected_products as (

    select distinct product_id
    from new_rows

),

history_to_recalculate as (

    select s.*

    from source_data s

    inner join affected_products a
        on s.product_id = a.product_id

),

with_previous_price as (

    select
        run_id,
        product_id,
        price,
        price_old,
        created,
        loaded_at,

        lag(price) over (
            partition by product_id
            order by created, run_id
        ) as previous_price

    from history_to_recalculate

)

select
    md5(
        run_id::text
        || '|'
        || product_id::text
    ) as price_id,

    product_id,

    price,

    price_old,

    case
        when price_old is not null
         and price_old > price
        then price_old - price
        else 0
    end as discount,

    case
        when previous_price is null
        then 0
        else price - previous_price
    end as price_change,

    created,

    loaded_at as updated

from with_previous_price