{{ config(
    materialized='table'
) }}

with ordered_prices as (

    select
        product_id,
        price,
        created,

        lag(price) over (
            partition by product_id
            order by created
        ) as previous_price,

        row_number() over (
            partition by product_id
            order by created asc
        ) as first_row,

        row_number() over (
            partition by product_id
            order by created desc
        ) as last_row

    from {{ ref('price') }}

),

aggregated as (

    select
        product_id,

        max(
            case
                when first_row = 1
                then price
            end
        ) as first_price,

        max(
            case
                when last_row = 1
                then price
            end
        ) as latest_price,

        max(
            case
                when previous_price is not null
                then previous_price - price
                else 0
            end
        ) as largest_price_drop,

        count(*) filter (
            where previous_price is not null
              and previous_price <> price
        ) as price_change_count

    from ordered_prices

    group by product_id

)

select
    p.product_id,
    p.name,
    p.brand,

    a.first_price,
    a.latest_price,
    a.largest_price_drop,
    a.price_change_count

from aggregated a

inner join {{ ref('product') }} p
    on a.product_id = p.product_id