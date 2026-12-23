{{ config(
    materialized='view'
) }}

with raw as (

    select
        id as raw_id,
        run_id,
        product_id,
        trim(name) as name,
        price::numeric(12, 2) as price,
        price_old::numeric(12, 2) as price_old,
        trim(brand) as brand_raw,
        rank,
        image_url,
        product_url,
        created,
        loaded_at

    from {{ source('scraping', 'raw_data') }}

),

brand_mapping as (

    select
        raw_brand,
        clean_brand

    from {{ ref('brand_mapping') }}

)

select
    raw.raw_id,
    raw.run_id,
    raw.product_id,
    raw.name,
    raw.price,
    raw.price_old,
    raw.brand_raw,

    coalesce(
        brand_mapping.clean_brand,
        upper(raw.brand_raw)
    ) as brand,

    raw.rank,
    raw.image_url,
    raw.product_url,
    raw.created,
    raw.loaded_at

from raw

left join brand_mapping
    on lower(trim(raw.brand_raw))
     = lower(trim(brand_mapping.raw_brand))