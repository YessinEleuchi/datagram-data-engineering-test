{{ config(
    materialized='view'
) }}

with raw as (

    select
        rd.id as raw_id,
        rd.run_id,
        rd.product_id,
        trim(rd.name) as name,
        rd.price::numeric(12, 2) as price,
        rd.price_old::numeric(12, 2) as price_old,
        trim(rd.brand) as brand_raw,
        rd.rank,
        rd.image_url,
        rd.product_url,
        rd.created,
        rd.loaded_at

    from {{ source('scraping', 'raw_data') }} rd

    inner join {{ source('scraping', 'scrape_runs') }} sr
        on rd.run_id = sr.run_id

    where sr.status = 'success'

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