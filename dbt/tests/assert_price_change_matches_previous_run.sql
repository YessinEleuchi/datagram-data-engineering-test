-- price_change must equal the difference with the product's previous
-- run in raw_data, whatever the order in which the runs were loaded.
with expected as (

    select
        md5(run_id::text || '|' || product_id::text) as id,

        price - lag(price) over (
            partition by product_id
            order by created, run_id
        ) as price_change

    from {{ source('scraping', 'raw_data') }}

)

select
    e.id,
    e.price_change as expected_price_change,
    p.price_change

from expected e

left join {{ ref('price') }} p
    on p.id = e.id

where p.id is null
   or p.price_change is distinct from e.price_change
