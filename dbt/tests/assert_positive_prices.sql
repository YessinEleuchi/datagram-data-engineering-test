select
    price_id,
    product_id,
    price

from {{ ref('price') }}

where price <= 0