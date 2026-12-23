{{ config(
    materialized='incremental',
    incremental_strategy='merge',
    unique_key='id',
    on_schema_change='fail'
) }}

with observations as (

    select
        product_id as id,
        name,
        brand,
        image_url,
        product_url,
        min(created) over (partition by product_id) as first_seen,
        created as last_seen,

        row_number() over (
            partition by product_id
            order by created desc, raw_id desc
        ) as row_num

    from {{ ref('stg_raw_data') }}

),

-- Current state of each product, based on the scrape time
-- and not on the order in which the runs were loaded.
current_state as (

    select
        id,
        name,
        brand,
        image_url as imageUrl,
        product_url as productUrl,
        first_seen as created,
        last_seen as updated

    from observations

    where row_num = 1

)

select c.*

from current_state c

{% if is_incremental() %}

left join {{ this }} t
    on t.id = c.id

where t.id is null
   or (c.name, c.brand, c.imageUrl, c.productUrl, c.created, c.updated)
      is distinct from
      (t.name, t.brand, t.imageUrl, t.productUrl, t.created, t.updated)

{% endif %}
