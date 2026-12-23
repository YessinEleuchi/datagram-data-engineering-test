{{ config(
    materialized='table'
) }}

with latest_run as (

    select run_id

    from {{ ref('stg_raw_data') }}

    order by created desc, raw_id desc

    limit 1

),

latest_products as (

    select
        s.brand,
        s.price,
        s.price_old,
        s.rank,
        max(s.rank) over () as max_rank

    from {{ ref('stg_raw_data') }} s

    inner join latest_run lr
        on s.run_id = lr.run_id

)

select
    brand,

    round(avg(price), 2) as average_price,

    percentile_cont(0.5) within group (
        order by rank
    ) as median_rank

from latest_products

-- Products without a discount, in the first half of the ranking.
where (price_old is null or price_old <= price)
  and rank <= max_rank / 2.0

group by brand

having avg(price) > 300

order by average_price desc
