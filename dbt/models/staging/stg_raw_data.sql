{{ config(
    materialized='view'
) }}

-- raw_data only contains runs that passed the pre-load checks.
with raw as (

    select
        id as raw_id,
        run_id,
        product_id,

        -- 1. non-breaking and repeated spaces -> single space
        -- 2. two single quotes used as the inch sign -> "
        -- 3. draft prefix left by the site's back office -> removed
        trim(
            regexp_replace(
                replace(
                    regexp_replace(
                        replace(name, chr(160), ' '),
                        '\s+', ' ', 'g'
                    ),
                    '''''', '"'
                ),
                '^\s*copie de\s+', '', 'i'
            )
        ) as name,

        price,
        price_old,
        trim(brand) as brand_raw,
        rank,
        image_url,
        product_url,
        created,
        loaded_at

    from {{ source('scraping', 'raw_data') }}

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

left join {{ ref('brand_mapping') }} brand_mapping
    on lower(raw.brand_raw) = lower(brand_mapping.raw_brand)
