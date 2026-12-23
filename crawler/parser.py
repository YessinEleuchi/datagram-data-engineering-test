from __future__ import annotations

import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup


def parse_price(value: str | None) -> float | None:
    if not value:
        return None

    cleaned = (
        value
        .replace("\xa0", " ")
        .replace("DT", "")
        .strip()
    )

    cleaned = re.sub(r"\s+", "", cleaned)

    # Tunisianet format example:
    # 1 299,000 DT -> 1299.000
    cleaned = cleaned.replace(",", ".")

    match = re.search(
        r"\d+(?:\.\d+)?",
        cleaned,
    )

    if not match:
        return None

    return round(
        float(match.group()),
        2,
    )


def parse_product_id(card) -> int | None:
    product_id = card.get(
        "data-id-product"
    )

    if not product_id:
        return None

    try:
        return int(product_id)
    except ValueError:
        return None


def parse_products(
    html: str,
    base_url: str,
) -> list[dict]:

    soup = BeautifulSoup(
        html,
        "lxml",
    )

    products: list[dict] = []

    cards = soup.select(
        "article.product-miniature"
    )

    for card in cards:

        # -------------------------
        # Product URL + name
        # -------------------------

        link = card.select_one(
            ".product-title a"
        )

        # A card without a link is still returned, so that it is
        # reported in the reject file instead of being lost.
        href = link.get("href") if link else None

        product_url = (
            urljoin(base_url, href)
            if href
            else None
        )

        name = (
            link.get_text(" ", strip=True)
            if link
            else None
        )

        # -------------------------
        # ID
        # -------------------------

        product_id = parse_product_id(
            card
        )

        # -------------------------
        # Price
        # -------------------------

        price_element = card.select_one(
            ".product-price-and-shipping .price"
        )

        price = parse_price(
            price_element.get_text(
                " ",
                strip=True,
            )
            if price_element
            else None
        )

        # -------------------------
        # Old price
        # -------------------------

        old_price_element = (
            card.select_one(
                ".regular-price"
            )
        )

        price_old = parse_price(
            old_price_element.get_text(
                " ",
                strip=True,
            )
            if old_price_element
            else None
        )

        # -------------------------
        # Brand
        # -------------------------

        brand_element = card.select_one(
            ".product-manufacturer "
            "img.manufacturer-logo"
        )

        brand = None

        if brand_element:
            brand = brand_element.get(
                "alt"
            )

            if brand:
                brand = brand.strip()

        # -------------------------
        # Image
        # -------------------------

        image = card.select_one(
            "a.product-thumbnail img"
        )

        image_url = None

        if image:
            image_url = (
                image.get("data-src")
                or image.get("src")
            )

            if image_url:
                image_url = urljoin(
                    base_url,
                    image_url,
                )

        # -------------------------
        # Product result
        # -------------------------

        products.append(
            {
                "id": product_id,
                "name": name or None,
                "price": price,
                "priceOld": price_old,
                "brand": brand,
                "imageUrl": image_url,
                "productUrl": product_url,
            }
        )

    return products
