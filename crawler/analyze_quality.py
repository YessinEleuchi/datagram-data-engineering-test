from __future__ import annotations

import glob
import json
from collections import Counter, defaultdict
from pathlib import Path


def load_latest_products() -> list[dict]:
    files = glob.glob(
        "data/runs/*/products.json"
    )

    if not files:
        raise FileNotFoundError(
            "No products.json found"
        )

    latest = max(
        files,
        key=lambda path: Path(path).stat().st_mtime,
    )

    print(f"Analyzing: {latest}")

    with open(
        latest,
        "r",
        encoding="utf-8",
    ) as file:
        return json.load(file)


def find_duplicates(
    products: list[dict],
    field: str,
):
    values = [
        product.get(field)
        for product in products
    ]

    counts = Counter(values)

    return {
        value: count
        for value, count in counts.items()
        if value is not None
        and count > 1
    }


def show_duplicate_name_details(
    products: list[dict],
):
    grouped = defaultdict(list)

    for product in products:
        grouped[
            product["name"]
        ].append(product)

    duplicates = {
        name: items
        for name, items in grouped.items()
        if len(items) > 1
    }

    for name, items in list(
        duplicates.items()
    )[:10]:
        print()
        print(f"Name: {name}")

        for product in items:
            print(
                f"  id={product['id']} "
                f"price={product['price']} "
                f"brand={product['brand']} "
                f"url={product['productUrl']}"
            )


def analyze_brands(
    products: list[dict],
):
    groups = defaultdict(set)

    for product in products:
        brand = product.get("brand")

        if not brand:
            continue

        key = brand.strip().lower()

        groups[key].add(
            brand.strip()
        )

    return {
        key: sorted(values)
        for key, values in groups.items()
        if len(values) > 1
    }


def analyze_name_formatting(
    products: list[dict],
):
    issues = []

    for product in products:
        name = (
            product.get("name")
            or ""
        )

        if (
            name.startswith("Écran")
            or name.startswith("Ecran")
            or name.startswith("ECRAN")
        ):
            issues.append(
                {
                    "id": product["id"],
                    "name": name,
                }
            )

    return issues


def main():
    products = load_latest_products()

    print(
        f"Products: {len(products)}"
    )

    # --------------------------------------------------
    # Duplicate IDs
    # --------------------------------------------------

    print(
        "\n--- DUPLICATE IDs ---"
    )

    duplicate_ids = find_duplicates(
        products,
        "id",
    )

    print(duplicate_ids)

    # --------------------------------------------------
    # Duplicate URLs
    # --------------------------------------------------

    print(
        "\n--- DUPLICATE URLs ---"
    )

    duplicate_urls = find_duplicates(
        products,
        "productUrl",
    )

    print(duplicate_urls)

    # --------------------------------------------------
    # Duplicate names
    # --------------------------------------------------

    print(
        "\n--- DUPLICATE NAMES ---"
    )

    duplicate_names = find_duplicates(
        products,
        "name",
    )

    print(
        list(
            duplicate_names.items()
        )[:20]
    )

    print(
        "\n--- DUPLICATE NAME DETAILS ---"
    )

    show_duplicate_name_details(
        products
    )

    # --------------------------------------------------
    # Brand variations
    # --------------------------------------------------

    print(
        "\n--- BRAND VARIATIONS ---"
    )

    brand_variations = analyze_brands(
        products
    )

    print(brand_variations)

    # --------------------------------------------------
    # Name formatting issues
    # --------------------------------------------------

    print(
        "\n--- NAME FORMATTING ISSUES ---"
    )

    name_formatting = (
        analyze_name_formatting(
            products
        )
    )

    for product in name_formatting[:15]:
        print(
            f"id={product['id']} "
            f"name={product['name']}"
        )

    print(
        f"Total formatting examples: "
        f"{len(name_formatting)}"
    )

    # --------------------------------------------------
    # Missing values
    # --------------------------------------------------

    print(
        "\n--- MISSING VALUES ---"
    )

    fields = [
        "id",
        "name",
        "price",
        "brand",
        "imageUrl",
        "productUrl",
    ]

    for field in fields:
        missing = [
            product
            for product in products
            if product.get(field)
            in (None, "")
        ]

        print(
            f"{field}: "
            f"{len(missing)}"
        )

    # --------------------------------------------------
    # Suspicious old prices
    # --------------------------------------------------

    print(
        "\n--- SUSPICIOUS OLD PRICES ---"
    )

    suspicious_old_prices = [
        product
        for product in products
        if product.get("priceOld")
        is not None
        and product["priceOld"]
        <= product["price"]
    ]

    if not suspicious_old_prices:
        print("None")

    for product in (
        suspicious_old_prices[:20]
    ):
        print(
            f"id={product['id']} "
            f"price={product['price']} "
            f"priceOld={product['priceOld']} "
            f"name={product['name']}"
        )

    # --------------------------------------------------
    # Extreme prices
    # --------------------------------------------------

    print(
        "\n--- EXTREME PRICES ---"
    )

    sorted_products = sorted(
        products,
        key=lambda product: (
            product["price"]
        ),
    )

    print("\nLowest prices:")

    for product in sorted_products[:10]:
        print(
            product["id"],
            product["price"],
            product["name"],
        )

    print("\nHighest prices:")

    for product in sorted_products[-10:]:
        print(
            product["id"],
            product["price"],
            product["name"],
        )


if __name__ == "__main__":
    main()