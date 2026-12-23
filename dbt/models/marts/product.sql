{{ config(
    materialized='table'
) }}

with ranked_products as (

    select
        product_id,
        name,
        brand,
        brand_raw,
        image_url,
        product_url,
        created,
        loaded_at,

        row_number() over (
            partition by product_id
            order by created desc, loaded_at desc, raw_id desc
        ) as row_num

    from {{ ref('stg_raw_data') }}

)

select
    product_id,
    name,
    brand,
    brand_raw,
    image_url,
    product_url,
    created,
    loaded_at as updated

from ranked_products

where row_num = 1