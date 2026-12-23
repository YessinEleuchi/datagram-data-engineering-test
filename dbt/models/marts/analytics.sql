{{ config(
    materialized='table'
) }}

with latest_run as (

    select run_id

    from {{ ref('stg_raw_data') }}

    order by created desc, loaded_at desc

    limit 1

),

latest_products as (

    select
        s.product_id,
        s.brand,
        s.price,
        s.price_old,
        s.rank

    from {{ ref('stg_raw_data') }} s

    inner join latest_run lr
        on s.run_id = lr.run_id

),

ranked as (

    select
        *,
        count(*) over () as total_products

    from latest_products

),

filtered as (

    select
        *

    from ranked

    where price_old is not null
      and price_old > price

      and rank <= ceil(
          total_products * 0.50
      )

)

select
    brand,
    round(avg(price), 2) as average_price,

    percentile_cont(0.5)
        within group (
            order by rank
        ) as median_rank,

    count(*) as product_count

from filtered

group by brand

having avg(price) > 300

order by average_price desc