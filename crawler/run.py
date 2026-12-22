from __future__ import annotations

import asyncio
import json
import uuid
from datetime import datetime
from pathlib import Path

from pydantic import ValidationError

from crawler.config import get_config
from crawler.crawler import crawl_category
from crawler.models import Product
from crawler.quality import run_quality_checks


def serialize_product(product: Product) -> dict:
    data = product.model_dump(mode="json")

    data["created"] = product.created.strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    return data


async def main() -> None:
    config = get_config()

    run_id = str(uuid.uuid4())
    started_at = datetime.now()

    print(f"Run ID: {run_id}")
    print(f"Started at: {started_at}")
    print(f"Category: {config.category_url}")

    # --------------------------------------------------
    # Crawl
    # --------------------------------------------------

    raw_products, page_results = await crawl_category(
        config
    )

    # --------------------------------------------------
    # Validation
    # --------------------------------------------------

    valid_products: list[Product] = []
    rejected_products: list[dict] = []

    created_at = datetime.now()

    for rank, raw_product in enumerate(
        raw_products,
        start=1,
    ):
        candidate = {
            **raw_product,
            "rank": rank,
            "created": created_at,
        }

        try:
            product = Product(
                **candidate
            )

            valid_products.append(
                product
            )

        except ValidationError as exc:
            rejected_products.append(
                {
                    "record": candidate,
                    "reason": exc.errors(),
                }
            )

    failed_pages = [
        result
        for result in page_results
        if result.error
    ]

    # --------------------------------------------------
    # Serialization
    # --------------------------------------------------

    serialized_products = [
        serialize_product(product)
        for product in valid_products
    ]

    # --------------------------------------------------
    # Data quality
    # --------------------------------------------------

    quality_results = run_quality_checks(
        products=serialized_products,
        failed_pages=len(failed_pages),
        previous_count=None,
    )

    print()
    print("----- DATA QUALITY -----")

    for result in quality_results:
        status = (
            "PASS"
            if result.passed
            else "FAIL"
        )

        print(
            f"[{status}] "
            f"{result.name}: "
            f"{result.message}"
        )

    quality_passed = all(
        result.passed
        for result in quality_results
    )

    print()
    print(
        "Quality status:",
        "PASSED"
        if quality_passed
        else "FAILED",
    )

    # --------------------------------------------------
    # Output directories
    # --------------------------------------------------

    run_directory = (
        Path("data")
        / "runs"
        / run_id
    )

    reject_directory = (
        Path("data")
        / "rejects"
        / run_id
    )

    run_directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    reject_directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    products_path = (
        run_directory
        / "products.json"
    )

    rejects_path = (
        reject_directory
        / "rejects.json"
    )

    # --------------------------------------------------
    # Write JSON files
    # --------------------------------------------------

    with products_path.open(
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(
            serialized_products,
            file,
            ensure_ascii=False,
            indent=2,
        )

    with rejects_path.open(
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(
            rejected_products,
            file,
            ensure_ascii=False,
            indent=2,
            default=str,
        )

    # --------------------------------------------------
    # Summary
    # --------------------------------------------------

    finished_at = datetime.now()

    print()
    print("----- RUN SUMMARY -----")

    print(
        f"Run ID: {run_id}"
    )

    print(
        f"Pages attempted: "
        f"{len(page_results)}"
    )

    print(
        f"Failed pages: "
        f"{len(failed_pages)}"
    )

    print(
        f"Raw products: "
        f"{len(raw_products)}"
    )

    print(
        f"Valid products: "
        f"{len(valid_products)}"
    )

    print(
        f"Rejected products: "
        f"{len(rejected_products)}"
    )

    print(
        f"Quality status: "
        f"{'PASSED' if quality_passed else 'FAILED'}"
    )

    print()

    print(
        f"Products file: "
        f"{products_path}"
    )

    print(
        f"Reject file: "
        f"{rejects_path}"
    )

    print()

    print(
        f"Duration: "
        f"{finished_at - started_at}"
    )

    if failed_pages:
        print()
        print("Failed pages:")

        for page in failed_pages:
            print(
                f"- page {page.page_number}: "
                f"{page.error}"
            )


if __name__ == "__main__":
    asyncio.run(main())