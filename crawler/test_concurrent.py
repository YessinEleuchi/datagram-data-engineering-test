import asyncio
from datetime import datetime

from pydantic import ValidationError

from crawler.config import get_config
from crawler.crawler import crawl_category
from crawler.models import Product


async def main():
    config = get_config()

    raw_products, page_results = (
        await crawl_category(
            config
        )
    )

    valid_products = []
    rejected_products = []

    created = datetime.now()

    for rank, raw_product in enumerate(
        raw_products,
        start=1,
    ):
        candidate = {
            **raw_product,
            "rank": rank,
            "created": created,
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

    print()
    print("----- SUMMARY -----")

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

    if valid_products:
        print()
        print("First product:")

        print(
            valid_products[0].model_dump(
                mode="json"
            )
        )

        print()
        print("Last product:")

        print(
            valid_products[-1].model_dump(
                mode="json"
            )
        )

    if failed_pages:
        print()
        print("Failed pages:")

        for result in failed_pages:
            print(
                result.page_number,
                result.error,
            )


if __name__ == "__main__":
    asyncio.run(main())