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
        rank,
        max(rank) over (partition by run_id) as max_rank,
        created,
        loaded_at as updated

    from {{ ref('stg_raw_data') }}

)

select o.*

from observations o

{% if is_incremental() %}

where not exists (
    select 1
    from {{ this }} t
    where t.id = o.id
)

{% endif %}
