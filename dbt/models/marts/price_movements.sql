{{ config(
    materialized='table'
) }}

with ordered_prices as (

    select
        product_id,
        price,
        price_change,

        row_number() over (
            partition by product_id
            order by created, id
        ) as first_row,

        row_number() over (
            partition by product_id
            order by created desc, id desc
        ) as last_row

    from {{ ref('price') }}

)

select
    p.id as product_id,
    p.name,
    p.brand,

    max(o.price) filter (where o.first_row = 1) as first_price,

    max(o.price) filter (where o.last_row = 1) as latest_price,

    greatest(max(-o.price_change), 0) as largest_drop,

    count(*) filter (where o.price_change <> 0) as price_change_count

from ordered_prices o

inner join {{ ref('product') }} p
    on o.product_id = p.id

group by p.id, p.name, p.brand
