{{ config(
    materialized='incremental',
    incremental_strategy='merge',
    unique_key='id',
    on_schema_change='fail'
) }}

-- depends_on: {{ ref('product') }}

with observations as (

    select
        md5(run_id::text || '|' || product_id::text) as id,
        product_id,
        price,
        price_old,

        (
            case
                when price_old > price then price_old - price
                else 0
            end
        )::numeric(12, 2) as discount,

        -- Null on the first observation: there is no previous run.
        (
            price - lag(price) over product_history
        )::numeric(12, 2) as price_change,

        created,

        -- The row depends on the previous run too, which can be loaded later.
        greatest(
            loaded_at,
            lag(loaded_at) over product_history
        ) as updated

    from {{ ref('stg_raw_data') }}

    window product_history as (
        partition by product_id
        order by created, run_id
    )

)

select o.*

from observations o

{% if is_incremental() %}

-- New observations, plus the existing ones whose previous run has changed
-- because an older run was loaded after them.
left join {{ this }} t
    on t.id = o.id

where t.id is null
   or t.price_change is distinct from o.price_change

{% endif %}
