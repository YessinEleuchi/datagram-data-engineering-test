from __future__ import annotations

import argparse
import hashlib
import json
import uuid
from pathlib import Path

from crawler.config import get_config
from crawler.quality import run_quality_checks
from ingestion.database import get_connection
from ingestion.runs import (
    create_run,
    find_run_by_file_hash,
    finish_run,
    get_previous_count,
    update_crawl_result,
)


INSERT_PRODUCT = """
    INSERT INTO scraping.raw_data (
        run_id,
        product_id,
        name,
        price,
        price_old,
        brand,
        rank,
        image_url,
        product_url,
        created
    )
    VALUES (
        %(run_id)s,
        %(id)s,
        %(name)s,
        %(price)s,
        %(priceOld)s,
        %(brand)s,
        %(rank)s,
        %(imageUrl)s,
        %(productUrl)s,
        %(created)s
    )
"""


def calculate_file_hash(
    file_path: Path,
) -> str:
    return hashlib.sha256(
        file_path.read_bytes()
    ).hexdigest()


def load_products(
    file_path: Path,
) -> list[dict]:
    data = json.loads(
        file_path.read_text(encoding="utf-8")
    )

    if not isinstance(data, list):
        raise ValueError(
            "Products file must contain a JSON array"
        )

    return data


def check_products(
    products: list[dict],
    source_url: str,
    failed_pages: int = 0,
    total_pages: int = 0,
    extracted: int | None = None,
    rejected: int = 0,
    max_rejection_rate: float = 0.10,
) -> None:
    """Run the pre-load checks and raise if one of them fails."""

    results = run_quality_checks(
        products=products,
        failed_pages=failed_pages,
        total_pages=total_pages,
        previous_count=get_previous_count(
            source_url
        ),
        extracted=extracted,
        rejected=rejected,
        max_rejection_rate=max_rejection_rate,
    )

    for result in results:
        print(
            f"[{'PASS' if result.passed else 'FAIL'}] "
            f"{result.name}: {result.message}",
            flush=True,
        )

    failed = [
        f"{result.name} ({result.message})"
        for result in results
        if not result.passed
    ]

    if failed:
        raise RuntimeError(
            "Quality checks failed: "
            + ", ".join(failed)
        )

def insert_products(
    run_id: uuid.UUID,
    products: list[dict],
    file_hash: str,
) -> None:
    """Load the rows and record the file in a single transaction."""
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.executemany(
                INSERT_PRODUCT,
                [
                    {**product, "run_id": run_id}
                    for product in products
                ],
            )

            cursor.execute(
                """
                UPDATE scraping.scrape_runs
                SET
                    records_loaded = %s,
                    file_hash = %s
                WHERE run_id = %s
                """,
                (
                    len(products),
                    file_hash,
                    run_id,
                ),
            )


def ingest_file(
    file_path: Path,
    source_url: str,
) -> None:
    """Check and load a single file, outside of the scheduled pipeline."""
    products = load_products(file_path)
    file_hash = calculate_file_hash(file_path)

    existing_run = find_run_by_file_hash(file_hash)

    if existing_run:
        print(
            f"File already loaded by run {existing_run}, "
            "nothing to do."
        )
        return

    run_id = uuid.uuid4()

    create_run(run_id, source_url)

    try:
        update_crawl_result(
            run_id=run_id,
            extracted=len(products),
            valid=len(products),
            rejected=0,
            output_file=str(file_path),
            reject_file=None,
        )

        check_products(products, source_url)
        insert_products(run_id, products, file_hash)

    except Exception as exc:
        finish_run(run_id, error_message=f"ingest: {exc}")
        raise

    finish_run(run_id)

    print(f"Run {run_id}: {len(products)} rows loaded")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Load a crawler JSON file into PostgreSQL."
    )

    parser.add_argument(
        "products_file",
        type=Path,
        help="Path to products.json",
    )

    args = parser.parse_args()

    ingest_file(
        file_path=args.products_file,
        source_url=get_config().category_url,
    )


if __name__ == "__main__":
    main()
